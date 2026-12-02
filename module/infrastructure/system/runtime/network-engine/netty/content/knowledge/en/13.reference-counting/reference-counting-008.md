# ByteBufHolder và quan hệ với vùng dữ liệu chứa bên trong

> **Chương:** Quản lý tham chiếu  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Hiểu ByteBufHolder là đối tượng bao một ByteBuf, cách quyền sở hữu và reference counting được chuyển qua wrapper, cùng các lỗi vòng đời dữ liệu trong Netty.

Một ứng dụng Netty không phải lúc nào cũng trao đổi trực tiếp các đối tượng **ByteBuf**. Với UDP, handler thường nhận **DatagramPacket** chứa cả địa chỉ gửi/nhận và phần byte của datagram. Với HTTP, một nội dung HTTP có thể đi kèm thông tin giao thức. Những đối tượng này thường sử dụng mô hình **ByteBufHolder**: giữ **một ByteBuf làm payload** và bổ sung ngữ cảnh cần thiết cho việc xử lý.

Điểm dễ sai là tưởng holder và ByteBuf bên trong là **hai vùng dữ liệu có reference count độc lập**. Với triển khai **DefaultByteBufHolder** của Netty, các thao tác **refCnt()**, **retain()**, **release()** và **touch()** được ủy quyền xuống ByteBuf chứa bên trong. Vì vậy, gọi **holder.release()** rồi gọi thêm **holder.content().release()** với giả định “mỗi đối tượng release một lần” có thể dẫn đến **double release**. Ngược lại, đọc **holder.content()** không phải là thao tác giữ thêm quyền sống cho dữ liệu: nếu đưa content cho một thread khác xử lý sau callback, nó có thể đã hết hạn.

Bài viết thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**, phục vụ xây dựng client/server mạng bất đồng bộ với EventLoop, ChannelPipeline, handler, codec, TCP/UDP; đồng thời rèn kỹ năng quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

**Sau bài học, người học cần:**

1. Phân biệt **ByteBufHolder**, **ByteBuf** và một số holder cụ thể như **DefaultByteBufHolder**, **DatagramPacket**.
2. Hiểu quyền sở hữu dữ liệu và vòng đời **refCnt** đi qua **holder.content()** như thế nào.
3. Dùng đúng **retain/release**, **copy/duplicate/retainedDuplicate** và **replace**.
4. Chuyển tiếp, tiêu thụ hoặc giữ holder để xử lý bất đồng bộ mà không rò rỉ hoặc double release.
5. Viết UDP server và các test **JUnit 5 + EmbeddedChannel** xác minh ownership.
6. Nhận biết khi nào cần ByteBuf độc lập, khi nào chỉ cần wrapper/view dùng chung dữ liệu.

## 1. ByteBufHolder dùng để giải quyết bài toán gì?

**ByteBuf** là một vùng byte được Netty quản lý, có **readerIndex**, **writerIndex**, **capacity** và thường có **reference count**. Nó lưu nội dung nhưng bản thân không nhất thiết biểu diễn đầy đủ ngữ nghĩa của một thông điệp mạng.

**ByteBufHolder** là interface cho một đối tượng **giữ một ByteBuf** làm content và cung cấp các thao tác quản lý reference counting cũng như các biến thể copy/duplicate ở cấp holder.

~~~text
+--------------------------------------------------+
| DatagramPacket  (một ByteBufHolder cụ thể)         |
|                                                  |
| recipient = 127.0.0.1:9000                        |
| sender    = 127.0.0.1:45000                       |
|                                                  |
| content()  -----------------------------------+   |
+----------------------------------------------|---+
                                               v
                                +-----------------------+
                                | ByteBuf payload       |
                                | bytes: "PING"         |
                                | readerIndex / writer  |
                                | reference counting    |
                                +-----------------------+
~~~

Các thông tin **recipient** và **sender** thuộc wrapper dành cho datagram; dữ liệu byte thuộc **content()**. Bên cạnh đó, nhiều thông điệp HTTP/WebSocket trong Netty cũng sử dụng ByteBufHolder hoặc những interface mở rộng có content ByteBuf.

### So sánh nhanh các khái niệm

| Khái niệm | Lưu nội dung gì? | Có thêm metadata? | Quản lý vòng đời thế nào? |
| --- | --- | --- | --- |
| **ByteBuf** | Dãy byte + indices/capacity | Không có địa chỉ UDP hay HTTP headers theo định nghĩa chung | Được quản lý theo reference counting của buffer |
| **ByteBufHolder** | Tham chiếu đến một ByteBuf | Phụ thuộc class triển khai | Interface kế thừa **ReferenceCounted** |
| **DefaultByteBufHolder** | Một ByteBuf làm content | Wrapper cơ bản, không có protocol metadata đặc thù | Phần lớn thao tác ref count được ủy quyền cho **content** |
| **DatagramPacket** | ByteBuf payload | Địa chỉ người gửi/nhận | Là holder có nội dung reference-counted |
| **DefaultFullHttpRequest/DefaultFullHttpResponse** | ByteBuf body cùng thông tin HTTP | Headers và các thuộc tính HTTP khác | Đối tượng thông điệp sở hữu content theo contract tương ứng |

**Không đồng nhất hai loại metadata:** Các class HTTP có thể giữ header/trailer hoặc metadata giao thức; thao tác copy/replace phải được hiểu theo class cụ thể. Còn đối với **DefaultByteBufHolder** cơ bản, trọng tâm là vùng ByteBuf được bao.

## 2. Hợp đồng của ByteBufHolder

Các phương thức quan trọng (API Netty nhánh **4.1.x**) gồm:

| Phương thức | Ý nghĩa | Điểm cần lưu ý |
| --- | --- | --- |
| **content()** | Trả về ByteBuf đang được holder bao | **Không tự retain()**, không cấp phát bản copy |
| **refCnt()** | Đọc số tham chiếu còn sống | Với DefaultByteBufHolder gắn với refCnt của content |
| **retain()**, **retain(int)** | Giữ thêm quyền sử dụng dữ liệu | Phải có release tương ứng khi quyền giữ kết thúc |
| **release()**, **release(int)** | Trả quyền sở hữu reference-counted | Không release tiếp content nếu cùng một reference đã trả |
| **touch()**, **touch(hint)** | Gắn dấu vết hỗ trợ leak detector | Không tăng refCnt, không trả ownership |
| **copy()** | Tạo holder mới với bản copy của content theo class triển khai | Vùng dữ liệu thường độc lập, cần release owner mới |
| **duplicate()** | Holder mới với view duplicate của content | Không tự tạo quyền retain cho lifetime mới |
| **retainedDuplicate()** | Duplicate nhưng giữ reference để dùng độc lập về vòng đời | Dùng chung byte, không phải deep copy |
| **replace(ByteBuf)** | Tạo holder cùng kiểu/ý nghĩa với content mới | Không nên giả định replace tự copy hoặc retain input |

Do **ByteBufHolder extends ReferenceCounted**, các API Netty như **ReferenceCountUtil.release(msg)** có thể làm việc với một holder. Điều đó không có nghĩa tất cả các triển khai thứ ba đều sử dụng cách delegate y hệt DefaultByteBufHolder; luôn đọc hợp đồng của class thực tế.

### Interface và class cụ thể

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.buffer.DefaultByteBufHolder;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

ByteBuf content = Unpooled.copiedBuffer(
    "PING", StandardCharsets.UTF_8);
ByteBufHolder holder = new DefaultByteBufHolder(content);

try {
    // content() trả đúng buffer, không tạo bản sao.
    assert holder.content() == content;
    assert holder.refCnt() == content.refCnt();
    assert holder.content().readableBytes() == 4;
} finally {
    // Trả 1 owner ở cấp holder; không release content thêm lần nữa.
    holder.release();
}
~~~

**Quy tắc owner:** Mã tạo **DefaultByteBufHolder(content)** ở đây chuyển quyền quản lý của tham chiếu content ban đầu cho holder. **Không tự động retain content trước constructor** nếu chỉ cần một owner; cũng không release content riêng sau khi đã release holder.

## 3. Quan hệ refCnt giữa holder và content

Với **DefaultByteBufHolder**, các thao tác cơ bản **refCnt, retain, release** chuyển tới **content**. Đây là lý do một wrapper Java bổ sung **không** tương đương một bộ đếm sở hữu độc lập.

~~~mermaid
flowchart TD
    H["DefaultByteBufHolder"] -->|"content()"| B["ByteBuf bên trong"]
    H -->|"retain()"| R["Tăng quyền giữ ByteBuf"]
    H -->|"release()"| D["Trả quyền giữ ByteBuf"]
    B -->|"refCnt()"| C["Số reference còn hiệu lực"]
    R --> C
    D --> C
~~~

Ví dụ vòng đời:

~~~java
ByteBufHolder holder = new DefaultByteBufHolder(
    Unpooled.copiedBuffer("HELLO", StandardCharsets.UTF_8));

assert holder.refCnt() == 1;
holder.retain();           // Một quyền giữ bổ sung.
assert holder.refCnt() == 2;

boolean freedFirst = holder.release();
assert !freedFirst;        // Còn ít nhất một quyền giữ.
assert holder.refCnt() == 1;

boolean freedLast = holder.release();
assert freedLast;          // Quyền giữ cuối đã được trả.
assert holder.refCnt() == 0;
~~~

**Không đồng nghĩa “release holder trước, release content sau”.** Hai lần release trong ví dụ **chỉ hợp lệ** vì đã có **một lần retain()** trước đó. Nếu không retain, lần release thứ hai có thể gây **IllegalReferenceCountException**.

### Đọc content không nhận thêm ownership

~~~java
ByteBuf content = holder.content();
~~~

Dòng này chỉ lấy reference đến cùng ByteBuf. Nó **không** tăng refCnt. Nếu nguồn holder bị một handler khác release ngay sau callback, **content** cũng mất hiệu lực. Khi cần giữ dữ liệu sau lifetime của holder, phải **retain** một quyền mới, hoặc **copy** dữ liệu sang buffer riêng.

Ví dụ, khi cần đưa content cho worker nhưng holder gốc được handler auto-release:

~~~java
ByteBuf retainedContent = holder.content().retain();
try {
    // Giao retainedContent cho chủ sở hữu mới theo quy tắc ứng dụng.
} finally {
    // Chỉ release ở đây nếu CHƯA chuyển ownership sang bên nhận.
    retainedContent.release();
}
~~~

Đoạn này chỉ minh họa local scope. Trong mô hình thực tế, bên nhận mới phải là chủ thể gọi **release()** khi xử lý xong; **không** giữ try/finally ở caller rồi release trước khi worker thật sự sử dụng. Phần xử lý bất đồng bộ hoàn chỉnh nằm ở mục sau.

### Lưu ý về derived/pooled buffers

Nếu content là một **slice** hoặc **duplicate**, có thể có nhiều wrapper tham chiếu cùng backing storage. Một số dạng **retained derived ByteBuf** có cơ chế đếm tham chiếu riêng ở lớp view nhưng vẫn giữ parent bên dưới. Không suy từ **holder.refCnt()** của một implementation rằng toàn bộ hệ thống có bao nhiêu object Java hoặc vùng bộ nhớ vật lý. Cần quan sát **quyền sở hữu và thời điểm release** thay vì coi số refCnt là số holder.

## 4. Những thao tác thường gây double release

### Sai: release holder và content như hai owner độc lập

~~~java
ByteBufHolder holder = new DefaultByteBufHolder(
    Unpooled.copiedBuffer("DATA", StandardCharsets.UTF_8));

// SAI nếu chỉ có một ownership ban đầu:
holder.release();
holder.content().release();  // Double release / IllegalReferenceCountException.
~~~

Cách đúng khi holder là owner duy nhất:

~~~java
ByteBufHolder holder = new DefaultByteBufHolder(
    Unpooled.copiedBuffer("DATA", StandardCharsets.UTF_8));
try {
    process(holder.content());
} finally {
    holder.release();
}
~~~

**process** là hàm xử lý đồng bộ do ứng dụng cung cấp và không giữ content sau khi return.

### Sai: giữ lại content sau khi holder bị giải phóng

~~~java
ByteBufHolder holder = new DefaultByteBufHolder(buffer);
ByteBuf borrowed = holder.content();
holder.release();

// SAI: borrowed không có retain và có thể đã mất hiệu lực.
consume(borrowed);
~~~

Cách sửa có hai hướng:

- Nếu chỉ cần xử lý trong callback: hoàn thành xử lý **trước** khi holder bị release.
- Nếu cần dùng về sau: tạo **holder.retainedDuplicate()**, **content.retain()** hoặc **copy()** rồi bàn giao với owner rõ ràng. Nếu đưa vào cache lâu dài, copy thường dễ quản lý bộ nhớ hơn một view giữ backing storage lớn.

### Sai: không dọn holder khi tự tiêu thụ

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof DatagramPacket) {
        inspect(((DatagramPacket) msg).content());
        return; // SAI: ChannelInboundHandlerAdapter không auto-release.
    }
    ctx.fireChannelRead(msg);
}
~~~

Với **ChannelInboundHandlerAdapter**, handler quyết định tiêu thụ message phải tự giải phóng reference-counted message nếu không forward:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof DatagramPacket) {
        try {
            inspect(((DatagramPacket) msg).content());
        } finally {
            ReferenceCountUtil.release(msg);
        }
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

**inspect** là hàm minh họa. Nếu đã **ctx.fireChannelRead(msg)** chuyển quyền sở hữu cho downstream, handler hiện tại không được tự **ReferenceCountUtil.release(msg)** lần nữa. Chỉ một trong hai đường **consume và release** hoặc **forward** được chọn cho cùng ownership.

## 5. SimpleChannelInboundHandler và quyền autoRelease

Netty cung cấp **SimpleChannelInboundHandler<T>** để xử lý một kiểu message. Mặc định nó bật **autoRelease** với message đã khớp kiểu và được handler xử lý.

~~~java
new SimpleChannelInboundHandler<DatagramPacket>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        String body = packet.content().toString(
            StandardCharsets.UTF_8);
        System.out.println(body);
        // Không gọi packet.release() ở đây:
        // SimpleChannelInboundHandler auto-release packet khi return.
    }
};
~~~

Trong callback này **packet.content()** còn sống, nên có thể đọc ngay. Sau khi callback kết thúc, handler sẽ release holder đầu vào theo cơ chế autoRelease; **không được lưu content()** vào field hoặc đưa vào worker mà không tạo owner mới.

### Muốn forward cả holder cho handler sau

~~~java
new SimpleChannelInboundHandler<DatagramPacket>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        // Retain cho downstream vì handler này sẽ auto-release bản đầu.
        ctx.fireChannelRead(packet.retain());
    }
};
~~~

Ở đây **retain()** trên packet bảo đảm một quyền giữ tồn tại sau khi handler đầu tiên auto-release. Handler phía sau nhận packet và chịu trách nhiệm release hoặc forward tiếp. Không gọi **packet.release()** thêm trong callback đầu.

**Tùy chọn thiết kế khác:** Dùng **ChannelInboundHandlerAdapter** và gọi **ctx.fireChannelRead(packet)** để bàn giao trực tiếp. Với adapter, Netty không tự auto-release message trong phương thức channelRead do bạn override.

### Khi đổi cả content hoặc metadata

Nếu handler muốn biến đổi datagram thành một datagram khác, có thể tạo một **holder mới** với ByteBuf mới và địa chỉ phù hợp, rồi release inbound holder gốc theo contract. Nếu dùng SimpleChannelInboundHandler, inbound packet sẽ tự release; outbound packet mới do Netty nhận ownership sau khi gửi.

Điều không được làm là gửi **packet.content()** ra outbound mà **không retain** rồi để inbound packet auto-release, bởi outbound có thể truy cập buffer đã mất hiệu lực hoặc gặp double release. Mọi nhánh cần xác định rõ ai đang sở hữu **mỗi reference** chứ không chỉ ai đang giữ object wrapper.

## 6. copy, duplicate, retainedDuplicate và replace ở cấp holder

**ByteBufHolder** không chỉ có **content()**. Các phương thức biến đổi holder cho phép bạn tạo một message mới giữ những thông tin ngữ cảnh tương ứng, nhưng lifetime và vùng nhớ của content khác nhau tùy lựa chọn.

| API | Vùng byte của holder mới | Tăng/giữ quyền sống độc lập? | Khi sử dụng |
| --- | --- | --- | --- |
| **holder.copy()** | Bản copy của ByteBuf content | Holder mới sở hữu vùng byte riêng theo hợp đồng copy | Muốn dữ liệu không bị thay đổi khi parent bị sửa/release |
| **holder.duplicate()** | View duplicate của content, dùng chung byte | **Không tự retain** một quyền mới | Dùng ngay trong lifetime của parent |
| **holder.retainedDuplicate()** | View duplicate dùng chung byte | Có quyền giữ retained hợp lệ để bàn giao | Chuyển holder cho task/queue hoặc outbound |
| **holder.replace(newContent)** | Chính ByteBuf được cung cấp làm content | **Không tự được hiểu là copy/retain** | Thay payload mà vẫn giữ kiểu/metadata thích hợp |
| **holder.retain()** | Vẫn cùng holder/content | Tăng quyền giữ cho content hiện tại | Giữ cùng message cho bên sử dụng tiếp theo |
| **holder.touch(hint)** | Không đổi nội dung | Không thay refCnt | Hỗ trợ leak detection và dấu mốc ownership |

**Lưu ý:** Contract chung của **ByteBufHolder** mô tả các phép biến đổi và khả năng sở hữu nội dung. Từng class cụ thể có thể ghi đè **replace/copy** để bảo toàn metadata, ví dụ địa chỉ của DatagramPacket. Không được giả định mọi subclass bên ngoài Netty giữ tất cả metadata bằng cùng một cách.

### duplicate: một holder mới nhưng không thêm một reference

~~~java
ByteBufHolder original = new DefaultByteBufHolder(
    Unpooled.copiedBuffer("HELLO", StandardCharsets.UTF_8));
try {
    ByteBufHolder dup = original.duplicate();

    dup.content().readerIndex(1);
    assert original.content().readerIndex() == 0;

    dup.content().setByte(1, (byte) 'a');
    assert original.content().getByte(1) == (byte) 'a';

    // Không release dup vì dup chưa retain một quyền mới.
} finally {
    original.release();
}
~~~

**duplicate** tạo một object holder khác có một ByteBuf view; các **readerIndex/writerIndex** độc lập nhưng **nội dung byte được chia sẻ**. Nó không phải deep copy và không sở hữu một reference count mới cần release. Việc release original khiến duplicate không còn đảm bảo dùng được.

### retainedDuplicate: thêm quyền giữ cho holder mới

~~~java
ByteBufHolder original = new DefaultByteBufHolder(
    Unpooled.copiedBuffer("HELLO", StandardCharsets.UTF_8));
ByteBufHolder retained = original.retainedDuplicate();

original.release();   // Owner gốc kết thúc.

try {
    // Retained holder vẫn giữ nội dung hợp lệ.
    assert "HELLO".equals(retained.content().toString(
        StandardCharsets.UTF_8));
} finally {
    retained.release(); // Owner retained kết thúc.
}
~~~

Đây là trường hợp thường gặp khi chuyển message cho một subsystem khác xử lý sau callback. **retainedDuplicate không tách nội dung**; nếu hai owner cùng tồn tại và cùng chỉnh sửa byte, các thay đổi có thể ảnh hưởng lẫn nhau. Reference counting chỉ bảo đảm lifetime, không cung cấp tính bất biến hoặc đồng bộ dữ liệu.

### copy: độc lập cả nội dung và ownership

~~~java
ByteBufHolder original = new DefaultByteBufHolder(
    Unpooled.copiedBuffer("HELLO", StandardCharsets.UTF_8));
ByteBufHolder snapshot = original.copy();

try {
    original.content().setByte(0, (byte) 'y');
    assert snapshot.content().getByte(0) == (byte) 'H';
} finally {
    snapshot.release(); // Nội dung copy được cấp phát độc lập.
    original.release();
}
~~~

Copy giúp tránh giữ backing memory gốc khi cần lưu dữ liệu lâu dài. Nhưng nó tốn chi phí cấp phát và sao chép byte; khi làm việc với frame lớn hoặc lưu lượng cao, phải cân nhắc throughput, bộ nhớ và quota.

### replace(newContent): thay payload chứ không giữ thêm owner tự động

~~~java
ByteBufHolder original = new DefaultByteBufHolder(
    Unpooled.copiedBuffer("OLD", StandardCharsets.UTF_8));

ByteBuf replacementContent =
    Unpooled.copiedBuffer("NEW", StandardCharsets.UTF_8);
ByteBufHolder replacement = original.replace(replacementContent);

try {
    assert "OLD".equals(original.content().toString(
        StandardCharsets.UTF_8));
    assert "NEW".equals(replacement.content().toString(
        StandardCharsets.UTF_8));
} finally {
    replacement.release(); // Đã giao quyền sở hữu replacementContent.
    original.release();    // Content gốc do original sở hữu.
}
~~~

**replacementContent không được release riêng** sau khi đã được giao làm nội dung của holder mới. Với **DefaultByteBufHolder**, **replace** sử dụng ByteBuf được đưa vào, không có nghĩa nó sao chép hay retain ByteBuf đó.

Nếu cố dùng lại **chính ByteBuf của original** làm content của một holder khác:

~~~java
// SAI nếu coi hai holder này là hai owner độc lập:
// ByteBufHolder sibling = original.replace(original.content());
// original.release(); sibling.release(); // Có thể double-release.
~~~

Nếu cả hai holder cần cùng nội dung sống độc lập:

~~~java
ByteBufHolder sibling =
    original.replace(original.content().retain());

// Có thêm một quyền giữ hợp lệ:
original.release();
sibling.release();
~~~

Cách khác là **original.copy()** hoặc **original.retainedDuplicate()** tùy bạn cần tách nội dung hay chỉ cần thêm ownership.

## 7. DatagramPacket: holder có địa chỉ gửi và nhận

**io.netty.channel.socket.DatagramPacket** là ví dụ thực tế dễ quan sát về ByteBufHolder trong UDP. Nó bao một ByteBuf và mang thông tin định tuyến datagram:

- **content()**: byte của datagram.
- **sender()**: địa chỉ/port của bên gửi, khi có thông tin đó.
- **recipient()**: địa chỉ/port đích.
- **copy()/duplicate()/retainedDuplicate()/replace(...)**: tạo gói tương ứng với content mới hoặc view mới, và giữ metadata địa chỉ theo cách DatagramPacket triển khai.

Ví dụ tạo một packet mới:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.socket.DatagramPacket;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

InetSocketAddress remote =
    new InetSocketAddress("127.0.0.1", 9000);
ByteBuf bytes = Unpooled.copiedBuffer(
    "PING", StandardCharsets.UTF_8);

DatagramPacket outbound = new DatagramPacket(bytes, remote);
try {
    assert outbound.recipient().equals(remote);
    assert outbound.content().readableBytes() == 4;
} finally {
    // Release Packet thay cho release bytes riêng.
    outbound.release();
}
~~~

Ở đoạn trên, **outbound chưa được đưa cho Netty write**, vì vậy code tạo packet vẫn là owner và phải release trong finally. **Nếu đã gọi ctx.writeAndFlush(outbound) thành công ở mức bàn giao message**, ownership của packet được chuyển cho outbound pipeline; đừng đặt **outbound.release()** vô điều kiện trong finally sau khi write, nếu không có thể double release.

### Gói inbound và outbound có địa chỉ khác mục đích

Với một DatagramPacket **nhận được** từ UDP server, thường có:

~~~text
request.sender()     = IP:port client
request.recipient()  = IP:port local server
request.content()    = payload bytes
~~~

Khi trả lời, endpoint đích của gói phản hồi là **request.sender()**, không phải **request.recipient()**:

~~~java
ByteBuf reply = Unpooled.copiedBuffer(
    "PONG", StandardCharsets.UTF_8);
DatagramPacket response =
    new DatagramPacket(reply, request.sender());
ctx.writeAndFlush(response);
~~~

Đoạn này nằm trong callback nhận request; **request** là gói inbound còn sống. Không dùng **request.content()** làm reply nếu chưa retain/copy và chưa thống nhất quyền sở hữu, vì request có thể được auto-release ngay khi callback kết thúc.

### Vì sao copy DatagramPacket có ý nghĩa khác copy ByteBuf?

Khi **packet.copy()**, bạn muốn giữ một datagram đúng nghĩa, với content đã copy và thông tin đích/nguồn phù hợp cho gói đó. Nếu chỉ gọi **packet.content().copy()**, bạn nhận **ByteBuf** và mất metadata địa chỉ; phải tự xây lại DatagramPacket nếu tiếp tục gửi qua UDP. Điều tương tự có thể xảy ra với các holder thuộc HTTP hoặc WebSocket: chọn API ở **cấp holder** khi còn cần giữ thông tin giao thức.

## 8. Ví dụ TCP/UDP: lúc nào holder được release?

Điểm đặc biệt của UDP là **một DatagramChannel có thể nhận dữ liệu từ nhiều remote peer**. Mỗi DatagramPacket đến là một message chứa byte và địa chỉ; Channel không tạo một connection con cho từng sender giống TCP server.

~~~mermaid
sequenceDiagram
    participant Client as UDP client
    participant Ch as DatagramChannel
    participant H as SimpleChannelInboundHandler
    participant Out as Outbound transport
    Client->>Ch: Datagram PING
    Ch->>H: DatagramPacket (content + sender)
    H->>H: Đọc packet.content() trong callback
    H->>Out: writeAndFlush(new DatagramPacket(reply, sender))
    Note over H: Auto-release inbound packet
    Out-->>H: Write Future hoàn tất
    Note over Out: Outbound packet được release theo hợp đồng
~~~

Hai ownership độc lập tồn tại trong hình:
- **Inbound request packet**: thuộc đường nhận; SimpleChannelInboundHandler autoRelease sau khi callback xử lý.
- **Outbound response packet**: được tạo từ một ByteBuf mới; sau khi gửi vào Netty, outbound pipeline sở hữu và release theo contract.

Nếu muốn phản hồi bằng **chính nội dung byte của request**, có thể dùng **packet.content().retainedDuplicate()** rồi tạo response packet mới từ view retained. Khi đó, outbound có quyền giữ riêng; inbound packet vẫn auto-release đúng lịch. Nếu không muốn chia sẻ dữ liệu hoặc worker khác còn có thể sửa nội dung, hãy dùng **packet.content().copy()**.

### So sánh ba đường xử lý incoming holder

| Mục đích | Handler nhận | Hành động đúng | Ai giải phóng? |
| --- | --- | --- | --- |
| Chỉ ghi metric và chuyển tiếp | ChannelInboundHandlerAdapter | **ctx.fireChannelRead(packet)** | Downstream |
| Nhận xử lý ngay, không forward | SimpleChannelInboundHandler<DatagramPacket> | Đọc **packet.content()**, không retain | Handler autoRelease |
| Giữ gói cho worker async | SimpleChannelInboundHandler<DatagramPacket> | **packet.retain()** trước khi submit, hoặc copy | Worker/owner mới |
| Tạo phản hồi UDP mới | Handler nhận request | Cấp phát reply ByteBuf, bọc DatagramPacket, gửi outbound | Netty sau bàn giao |
| Forward từ SimpleChannelInboundHandler | Handler có autoRelease | **ctx.fireChannelRead(packet.retain())** | Downstream + autoRelease cân bằng |
| Chặn payload không hợp lệ | ChannelInboundHandlerAdapter | Release holder, không forward | Handler chặn |
| Thay payload và giữ địa chỉ | Handler transform | **packet.replace(newContent)** với owner rõ ràng | Handler/Netty sau bàn giao |

**Đừng cùng lúc vừa forward packet và release packet khi không retain**. Tương tự, đừng giữ **content()** ra ngoài vòng đời của request nếu không có ownership mới.

## 9. Chương trình UDP echo bằng Netty 4.1.x

Ví dụ server UDP trả về chuỗi có tiền tố **echo:** cho mỗi datagram. Mục đích là làm rõ **DatagramPacket là ByteBufHolder** và phân chia trách nhiệm release giữa inbound/outbound.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramChannel;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

import java.nio.charset.StandardCharsets;

public final class ByteBufHolderUdpEchoServer {
    static final class UdpEchoHandler
            extends SimpleChannelInboundHandler<DatagramPacket> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, DatagramPacket request) {
            // request.content() không được giữ sau callback trừ khi retain/copy.
            String text = request.content().toString(
                StandardCharsets.UTF_8);
            System.out.println("Received from "
                + request.sender() + ": " + text);

            ByteBuf payload = Unpooled.copiedBuffer(
                "echo: " + text, StandardCharsets.UTF_8);

            // DatagramPacket sở hữu payload; response hướng tới sender.
            DatagramPacket response =
                new DatagramPacket(payload, request.sender());

            // Outbound nhận ownership ngay khi đã bàn giao thành công.
            ctx.writeAndFlush(response)
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println(
                           "UDP send failed: " + future.cause());
                       // Không release response ở listener; outbound
                       // pipeline chịu trách nhiệm theo contract.
                   }
               });

            // KHÔNG gọi request.release() tại đây:
            // SimpleChannelInboundHandler autoRelease request khi return.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("UDP pipeline error: " + cause);
            // Tùy chính sách, có thể giữ endpoint sống sau một gói lỗi
            // hoặc đóng nếu là lỗi không phục hồi được.
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new ChannelInitializer<DatagramChannel>() {
                    @Override
                    protected void initChannel(DatagramChannel channel) {
                        channel.pipeline().addLast(new UdpEchoHandler());
                    }
                });

            // Bind và chờ trên main, không chặn EventLoop callback.
            Channel channel = bootstrap.bind("127.0.0.1", 9999)
                                       .sync().channel();
            System.out.println("UDP echo listening 127.0.0.1:9999");
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Ví dụ dựa trên Netty **4.1.x**; có thể dùng các module **netty-buffer**, **netty-transport**, **netty-common** cùng version hoặc **io.netty:netty-all** trong bài thực hành. Có thể dùng một UDP client (ví dụ **nc -u 127.0.0.1 9999** trên hệ có netcat hỗ trợ UDP) để gửi **PING** và quan sát phản hồi **echo: PING**; cú pháp và hành vi netcat tùy hệ điều hành/phiên bản.

### Phân tích ownership của ví dụ

1. **NioDatagramChannel** đưa vào pipeline một DatagramPacket inbound có **content ByteBuf**.
2. **UdpEchoHandler** đọc nội dung bằng **toString** trong khi callback đang sở hữu packet. Không giữ ByteBuf tham chiếu sang thread khác.
3. Handler cấp phát một ByteBuf mới cho reply rồi bọc bằng **DatagramPacket** mới.
4. **ctx.writeAndFlush(response)** chuyển quyền sở hữu response tới outbound pipeline; ChannelFutureListener chỉ quan sát lỗi.
5. Khi **channelRead0** trả về, **SimpleChannelInboundHandler** autoRelease inbound request, tức release holder và content theo contract.
6. Outbound xử lý response và release buffer theo contract dù write thành công hoặc thất bại qua đường Netty bình thường.
7. Không có lời gọi **sync/await/get** trong callback UDP; EventLoop không bị chặn bởi việc chờ Future.

**Giới hạn:** Đây là echo server minh họa. UDP có thể mất/trùng/đảo thứ tự datagram; Future gửi thành công không chứng minh client nhận và xử lý dữ liệu. Trong ứng dụng thực tế, cần giới hạn kích thước packet, xác thực, kiểm soát log, bảo vệ trước flood và giới hạn message đang giữ.
## 10. Chuyển ByteBufHolder sang thread khác một cách an toàn

Trong Netty, callback I/O thường chạy trên **EventLoop**. Nếu cần thực hiện tác vụ blocking hoặc CPU-heavy, ứng dụng có thể sử dụng worker pool riêng. Nhưng **SimpleChannelInboundHandler<DatagramPacket> sẽ auto-release packet** ngay sau callback, do đó một worker chạy sau không thể giữ tham chiếu borrowed tới packet gốc.

### Sai: đưa packet trực tiếp vào worker rồi cho autoRelease

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    workers.execute(() -> {
        // SAI: callback gốc có thể đã trả về và auto-release packet.
        process(packet.content());
    });
}
~~~

Ngay cả khi worker đôi lúc chạy sớm và test có vẻ thành công, đây vẫn là lỗi lifetime. Race condition chỉ khiến lỗi khó tái hiện, không làm thiết kế đúng.

### Đúng: retainedDuplicate trước khi bàn giao

Trong ví dụ dưới đây, **workers** là một **Executor** của ứng dụng có queue giới hạn và được quản lý theo vòng đời server; hàm **processDatagram** chỉ là phép tính nghiệp vụ đã được triển khai phù hợp.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {

    // Tạo một holder mới còn quyền giữ riêng cho worker.
    DatagramPacket retained = packet.retainedDuplicate();

    try {
        workers.execute(() -> {
            try {
                processDatagram(retained.content());
            } finally {
                // Worker trả quyền sở hữu gói sau khi hoàn tất.
                retained.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Task không được worker chấp nhận: caller vẫn là owner.
        retained.release();
        ctx.close(); // Chính sách quá tải ví dụ, không bắt buộc cho mọi UDP app.
    }

    // packet gốc vẫn được auto-release bởi SimpleChannelInboundHandler.
}
~~~

Mẫu có ba quy tắc:

1. **packet.retainedDuplicate()** tạo một quyền giữ cho bên nhận mới; dù inbound holder gốc được auto-release, dữ liệu của worker vẫn còn sống.
2. Nếu worker được nhận task, **worker sở hữu retained** và release trong **finally**, kể cả khi xử lý lỗi.
3. Nếu worker từ chối task **trước khi nhận ownership**, thread submit phải release ngay. Không để lại một holder retained không có người dọn.

**Không dùng DefaultEventExecutorGroup hoặc một Executor khác như giấy phép đọc/ghi cùng ByteBuf đồng thời.** Retain bảo vệ lifetime, không bảo vệ nội dung khỏi data race. Nếu một phía còn sửa cùng bytes trong lúc worker đọc, hãy bàn giao độc quyền hoặc tạo **copy/immutable DTO**.

### Muốn gửi phản hồi từ worker?

Khi worker xử lý xong, có thể điều phối kết quả về **ctx.executor()** hoặc **channel.eventLoop()** phù hợp. Không cần gửi lại retained packet cũ nếu chỉ cần một chuỗi phản hồi. Chẳng hạn:

~~~java
// Đoạn nằm bên trong Runnable của worker ở ví dụ trên:
String result = computeResult(retained.content());
java.net.InetSocketAddress replyTo = retained.sender();

try {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) return;

        ByteBuf response = Unpooled.copiedBuffer(
            result, StandardCharsets.UTF_8);
        ctx.writeAndFlush(new DatagramPacket(response, replyTo));
    });
} catch (RejectedExecutionException stopping) {
    // Context executor đã ngừng; không tạo ByteBuf reply
    // trước khi task được thực thi, nên không có reply cần release.
}
~~~

Đây là đoạn minh họa thêm về đường hoàn tất, không phải chương trình chạy độc lập. Chú ý giải phóng **retained** trong finally của worker, kể cả khi **execute** bị từ chối. Không xây response ByteBuf rồi giữ nó qua một ranh giới submit không được bảo đảm thành công nếu chưa thiết kế rõ cleanup khi submit bị từ chối.

Nếu một holder phải sống trong hàng đợi nhiều giây hoặc phút, cân nhắc **copy()** để tránh giữ backing storage lớn không cần thiết; giới hạn số holder in-flight và tổng byte retained theo Channel/peer.

## 11. replace và loại thông điệp: đừng đánh mất contract giao thức

**replace(ByteBuf)** trả về một holder gắn với ByteBuf mới. Nhưng ở một số protocol, chỉ giữ nội dung byte là chưa đủ; wrapper còn mang thông tin định tuyến hoặc metadata bắt buộc.

Ví dụ DatagramPacket:

~~~java
DatagramPacket original = new DatagramPacket(
    Unpooled.copiedBuffer("PING", StandardCharsets.UTF_8),
    new InetSocketAddress("127.0.0.1", 9000),
    new InetSocketAddress("127.0.0.1", 45000));

DatagramPacket changed = original.replace(
    Unpooled.copiedBuffer("PONG", StandardCharsets.UTF_8));

try {
    assert changed.recipient().equals(original.recipient());
    assert changed.sender().equals(original.sender());
    assert "PING".equals(original.content().toString(
        StandardCharsets.UTF_8));
    assert "PONG".equals(changed.content().toString(
        StandardCharsets.UTF_8));
} finally {
    changed.release();
    original.release();
}
~~~

Ở đây **changed** có content mới độc lập do caller tạo. Thay nội dung bằng **original.content()** mà không retain sẽ tạo hai wrapper chia sẻ một quyền sở hữu duy nhất, nguy hiểm nếu cả hai đều release.

Với HTTP, một **FullHttpRequest** có thể bao ByteBuf body nhưng còn có request line, headers và trailing headers. Với WebSocket, một frame có metadata như loại frame và trạng thái fragment. Vì thế, nếu ứng dụng đổi content mà vẫn cần giữ ngữ nghĩa của holder, sử dụng **API đúng lớp thông điệp** thay vì bỏ wrapper rồi chỉ forward ByteBuf. Cũng cần phân biệt **shallow copy metadata** với deep copy content theo contract từng class khi chỉnh sửa header đồng thời.

### Không phải mọi đối tượng ReferenceCounted đều là ByteBufHolder

Các kiểu này không đồng nhất:

- **ByteBuf**: nội dung byte và các chỉ số.
- **ByteBufHolder**: đối tượng bao content ByteBuf, triển khai ReferenceCounted.
- **AddressedEnvelope<M, A>**: thông điệp và địa chỉ liên quan (DatagramPacket kết hợp khả năng này với holder).
- **ReferenceCounted**: giao diện vòng đời mà nhiều loại object khác có thể triển khai, không bắt buộc phải có content ByteBuf.

Khi viết handler generic, không cast mọi **ReferenceCounted** thành **ByteBufHolder**. Có thể dùng **ReferenceCountUtil.release(msg)** để giải phóng đối tượng đã sở hữu, nhưng khi cần đọc content phải kiểm tra **msg instanceof ByteBufHolder** hoặc kiểu protocol chính xác.

## 12. JUnit 5: xác minh release, copy và retainedDuplicate

Dùng **Netty 4.1.x** và **JUnit Jupiter 5**. Các test dưới đây tách trường hợp ủy quyền reference count, view dùng chung bytes, copy tách dữ liệu và replace có content riêng.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.buffer.DefaultByteBufHolder;
import io.netty.buffer.Unpooled;
import io.netty.channel.socket.DatagramPacket;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufHolderOwnershipTest {
    @Test
    void retainAndReleaseAreDelegatedToContent() {
        ByteBuf bytes = Unpooled.copiedBuffer(
            "HELLO", StandardCharsets.UTF_8);
        ByteBufHolder holder = new DefaultByteBufHolder(bytes);

        assertSame(bytes, holder.content());
        assertEquals(1, holder.refCnt());
        assertEquals(1, bytes.refCnt());

        holder.retain();
        assertEquals(2, holder.refCnt());
        assertEquals(2, bytes.refCnt());

        assertFalse(holder.release());
        assertEquals(1, bytes.refCnt());
        assertTrue(holder.release());
        assertEquals(0, bytes.refCnt());

        // Không bytes.release() thêm: hai lần release đã cân bằng
        // với một owner ban đầu + một retain bổ sung.
    }

    @Test
    void duplicateSharesBytesCopyDoesNotAndRetainedOutlivesOriginal() {
        ByteBufHolder original = new DefaultByteBufHolder(
            Unpooled.copiedBuffer("ABCDE", StandardCharsets.UTF_8));
        ByteBufHolder duplicate = original.duplicate();
        ByteBufHolder retained = original.retainedDuplicate();
        ByteBufHolder copy = original.copy();
        boolean originalOwnerReleased = false;

        try {
            duplicate.content().setByte(0, (byte) 'x');

            assertEquals((byte) 'x', original.content().getByte(0));
            assertEquals((byte) 'x', retained.content().getByte(0));
            assertEquals((byte) 'A', copy.content().getByte(0));

            duplicate.content().readerIndex(2);
            assertEquals(0, original.content().readerIndex());
            assertEquals(2, duplicate.content().readerIndex());

            // duplicate() không retain; không release duplicate.
            original.release();
            originalOwnerReleased = true;

            // retainedDuplicate còn hợp lệ sau original.release().
            assertEquals("xBCDE",
                retained.content().toString(StandardCharsets.UTF_8));
            assertEquals("ABCDE",
                copy.content().toString(StandardCharsets.UTF_8));
        } finally {
            if (!originalOwnerReleased) {
                original.release();
            }
            retained.release();
            copy.release();
        }
    }

    @Test
    void replaceOnDatagramPacketPreservesAddressesWithNewContent() {
        InetSocketAddress remote =
            new InetSocketAddress("127.0.0.1", 9000);
        InetSocketAddress local =
            new InetSocketAddress("127.0.0.1", 45000);

        DatagramPacket original = new DatagramPacket(
            Unpooled.copiedBuffer("PING", StandardCharsets.UTF_8),
            remote, local);

        DatagramPacket changed = original.replace(
            Unpooled.copiedBuffer("PONG", StandardCharsets.UTF_8));

        try {
            assertEquals(original.sender(), changed.sender());
            assertEquals(original.recipient(), changed.recipient());
            assertEquals("PING", original.content().toString(
                StandardCharsets.UTF_8));
            assertEquals("PONG", changed.content().toString(
                StandardCharsets.UTF_8));
        } finally {
            changed.release();
            original.release();
        }
    }
}
~~~

**Lưu ý kiểm thử:** Không bắt buộc mọi derived implementation có chung cách biểu diễn refCnt, nên test nên kiểm tra **content còn hợp lệ khi đã retain đúng và không còn owner sau khi release**, thay vì suy diễn cấu trúc nội bộ của Netty. Test ở đây dùng **Unpooled** để quan sát cơ chế trực tiếp.

Một test cố tình tạo double release để xác minh **IllegalReferenceCountException** cũng có thể hữu ích khi học, nhưng nên dùng **assertThrows** và bảo đảm test không làm ảnh hưởng những buffer khác. Trong mã sản xuất, không nên bắt IllegalReferenceCountException rồi bỏ qua; đó thường là lỗi ownership thực sự cần được sửa.

## 13. EmbeddedChannel: kiểm tra inbound autoRelease và phản hồi UDP

**EmbeddedChannel** giúp kiểm tra pipeline nhận **DatagramPacket** và phát outbound response trong bộ nhớ, không mở socket UDP thật. Dùng **UdpEchoHandler** từ server ở mục 9.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.DatagramPacket;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class DatagramHolderPipelineTest {
    @Test
    void inboundHolderIsAutoReleasedOutboundHasOwnContent() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ByteBufHolderUdpEchoServer.UdpEchoHandler());

        InetSocketAddress server =
            new InetSocketAddress("127.0.0.1", 9999);
        InetSocketAddress sender =
            new InetSocketAddress("127.0.0.1", 45678);

        DatagramPacket incoming = new DatagramPacket(
            Unpooled.copiedBuffer("PING", StandardCharsets.UTF_8),
            server, sender);

        try {
            // Handler tiêu thụ request, không chuyển vào inbound queue.
            assertFalse(channel.writeInbound(incoming));

            // SimpleChannelInboundHandler đã release inbound packet.
            assertEquals(0, incoming.refCnt());

            DatagramPacket response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(sender, response.recipient());
                assertEquals("echo: PING", response.content().toString(
                    StandardCharsets.UTF_8));
            } finally {
                // Test đã lấy ownership của outbound packet.
                response.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void retainedForwardSurvivesFirstHandlersAutoRelease() {
        final int[] received = {0};

        EmbeddedChannel channel = new EmbeddedChannel(
            new io.netty.channel.SimpleChannelInboundHandler<DatagramPacket>() {
                @Override
                protected void channelRead0(
                        io.netty.channel.ChannelHandlerContext ctx,
                        DatagramPacket packet) {
                    ctx.fireChannelRead(packet.retain());
                }
            },
            new io.netty.channel.SimpleChannelInboundHandler<DatagramPacket>() {
                @Override
                protected void channelRead0(
                        io.netty.channel.ChannelHandlerContext ctx,
                        DatagramPacket packet) {
                    received[0]++;
                    assertEquals("DATA", packet.content().toString(
                        StandardCharsets.UTF_8));
                    // Handler thứ hai cũng auto-release.
                }
            }
        );

        DatagramPacket incoming = new DatagramPacket(
            Unpooled.copiedBuffer("DATA", StandardCharsets.UTF_8),
            new InetSocketAddress("127.0.0.1", 9999),
            new InetSocketAddress("127.0.0.1", 45679));

        try {
            assertFalse(channel.writeInbound(incoming));
            assertEquals(1, received[0]);
            assertEquals(0, incoming.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Test chứng minh ba điều:**
1. Handler autoRelease trả ownership inbound sau callback.
2. Response mới có nội dung và vòng đời độc lập; test nhận và release output qua **readOutbound()**.
3. Handler đầu **retain()** trước khi forward, do đó handler sau có thể đọc và autoRelease đúng một reference còn lại.

**Giới hạn của EmbeddedChannel:** Nó kiểm tra logic pipeline và ownership nhưng không mô phỏng đầy đủ thread I/O, socket UDP, packet loss, backpressure của kernel, sự đồng thời giữa worker và EventLoop hoặc lifecycle của native transport. Với môi trường thực, bổ sung integration test UDP và load test.
## 14. Các tình huống lỗi khó và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| **IllegalReferenceCountException** khi đọc holder.content() | Holder đã được release, content chỉ là borrowed reference | Retain/copy trước khi bàn giao, không dùng sau vòng đời owner |
| **IllegalReferenceCountException** khi release lần hai | Release holder rồi release content, tưởng hai vùng nhớ độc lập | Chỉ release mỗi ownership một lần |
| Direct memory tăng theo lượng request | Handler dùng ChannelInboundHandlerAdapter consume packet nhưng quên release | Dùng ReferenceCountUtil.release(msg) khi không forward |
| Retained holder rò rỉ khi worker queue đầy | Retain trước submit nhưng không release khi bị RejectedExecutionException | Release ngay ở nhánh submit bị từ chối |
| Retained holder rò rỉ khi worker ném lỗi | Worker không có finally | Dùng try/finally, kiểm soát cancel và shutdown |
| Gói UDP outbound sai địa chỉ | Dùng request.recipient() thay vì request.sender() làm đích phản hồi | Tạo DatagramPacket(reply, request.sender()) |
| Outbound packet có payload rỗng hoặc hỏng | Đưa content inbound trực tiếp vào outbound rồi autoRelease | Tạo ByteBuf mới hoặc retainedDuplicate hợp lệ |
| Hai holder release làm hỏng một content dùng chung | Dùng replace(original.content()) mà không retain | replace(original.content().retain()) hoặc copy/retainedDuplicate |
| Data race làm thay đổi payload đang gửi | Một owner sửa bytes sau khi chuyển holder outbound | Dừng sửa sau bàn giao hoặc copy để tách vùng byte |
| Test dùng holder sau khi close | Test lấy content() nhưng không giữ quyền sống | Kiểm tra refCnt, giữ/copy dữ liệu đúng thời điểm |
| Một object holder nhỏ giữ nhiều MiB bộ nhớ | Retained view tham chiếu backing buffer lớn | Copy dữ liệu nhỏ cần lưu lâu, giới hạn thời gian giữ |
| Lệnh write thất bại nhưng không phát hiện | Chỉ quan sát exceptionCaught, bỏ qua ChannelFuture | Gắn ChannelFutureListener cho write |
| Copy DatagramPacket xong mất peer address | Chỉ copy packet.content() rồi không bọc lại | Dùng holder.copy() hoặc tạo DatagramPacket mới với địa chỉ đúng |
| Memory leak trong TLS/HTTP | Giữ FullHttpMessage/SslHandler state sai lifetime | Áp dụng ownership cho từng message và phân biệt tài nguyên shared |
| Chặn EventLoop trong callback UDP | Gọi DB đồng bộ, sleep hoặc Future.sync() | Offload có giới hạn, trả kết quả về executor thích hợp |
| CPU/memory tăng dù refCnt không leak | Queue/thông điệp in-flight tăng không giới hạn | Backpressure, quota byte và timeout theo request |

### Khi nào dùng ReferenceCountUtil?

**ReferenceCountUtil.release(msg)** hữu ích cho handler xử lý generic Object, vì nó nhận biết những object triển khai **ReferenceCounted**, bao gồm ByteBufHolder. Nếu msg không reference-counted, thao tác có thể là no-op.

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean consumed = false;
    try {
        if (msg instanceof ByteBufHolder && shouldDiscard(msg)) {
            consumed = true;
            // Không forward object bị từ chối.
            return;
        }

        // Khi forward, quyền sở hữu chuyển cho downstream.
        ctx.fireChannelRead(msg);
    } finally {
        if (consumed) {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

**shouldDiscard** là chính sách nghiệp vụ do ứng dụng định nghĩa. Đoạn này cho thấy handler chỉ release nhánh mà nó đã quyết định consume. Trong code sản xuất, cần bảo đảm nếu **ctx.fireChannelRead(msg)** xảy ra ngoại lệ đồng bộ trước lúc ownership được bàn giao thì đường dọn dẹp vẫn được xử lý theo contract của Netty/handler. Điều quan trọng là **không tự động release msg trong finally cho mọi nhánh** khi đã forward thành công.

**ReferenceCountUtil.safeRelease(msg)** tồn tại để giải phóng theo hướng best effort và log vấn đề, nhưng không nên sử dụng nó nhằm che một lỗi double-release thường xuyên. Khắc phục vòng đời mới là mục tiêu.

### touch(hint) để hỗ trợ điều tra

~~~java
// Gắn mốc khi một holder được bàn giao sang worker/pipeline.
packet.touch("handoff-to-business-worker");
~~~

**touch** không giữ thêm quyền sống và không giải phóng gì; nó chỉ là gợi ý dành cho công cụ phát hiện leak khi implementation hỗ trợ. Nếu cần một owner mới, vẫn phải dùng **retain/copy**.

Có thể dùng cấu hình kiểm thử:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Chế độ phát hiện rò rỉ chuyên sâu có chi phí CPU và bộ nhớ, cần cân nhắc khi dùng trong môi trường tải cao. Nó hỗ trợ tìm những tham chiếu chưa được release, nhưng không thay thế được test **double release, content bị sửa đồng thời, peer address sai** hay outbound bị giữ quá lâu.

## 15. Quan hệ với backpressure, TCP, TLS và vòng đời Channel

Mặc dù ByteBufHolder thường được nhắc tới với UDP, vấn đề ownership của nó xuất hiện trong nhiều chỗ của Netty:

**Backpressure:** Một Channel có thể trở nên **không writable** khi outbound buffer vượt ngưỡng **WriteBufferWaterMark**. Nếu application vẫn giữ hàng nghìn ByteBufHolder trong queue riêng, việc Netty báo **isWritable() == false** không tự động giải phóng queue đó. Cần giới hạn pending messages, bytes in-flight, deadline, và có đường hủy/release khi Channel đóng.

**TCP:** TCP truyền dòng byte, vì vậy decoder thường tạo ByteBuf frame hoặc holder giao thức ở tầng ứng dụng. Mỗi frame có thể sử dụng pooled ByteBuf hoặc retained slice của cumulation. Khi decoder phát holder tới downstream, nó phải chuyển giao **một quyền sở hữu hợp lệ**, không phải một view borrowed sẽ mất hiệu lực ngay sau callback.

**HTTP/WebSocket:** FullHttpRequest, FullHttpResponse và một số frame chứa ByteBuf body/payload. Handler nào consume hoặc lưu payload sau callback cần hiểu autoRelease và quyền sở hữu ở cấp **message holder**. Đừng release body và message wrapper độc lập nếu chúng cùng trỏ tới một reference-counted content không có retain riêng.

**TLS:** SslHandler thực hiện mã hóa/giải mã dữ liệu trên đường pipeline. Việc bạn dùng ByteBufHolder hoặc retainedDuplicate trước TLS **không biến toàn bộ đường truyền thành zero-copy**: mã hóa có thể cần xử lý hoặc tạo ByteBuf khác. Dữ liệu đã bàn giao cho outbound không được tự chỉnh sửa cho đến khi ownership/lifecycle cho phép.

**EventLoop:** Nhiều Channel có thể chia sẻ một EventLoop. Handler phải tránh blocking, đồng thời không được chuyển holder chưa-retain sang worker khác rồi cho nguồn autoRelease. Nếu đang dùng executor riêng của handler, lưu ý **ctx.executor()** có thể khác Channel EventLoop.

**Shutdown:** Khi Channel đóng trong lúc còn pending tasks, owner của queue phải quyết định hủy/chạy tiếp và release mọi holder chưa bàn giao. **channelInactive** và **handlerRemoved** có thể là điểm dọn state theo Channel/handler, nhưng một holder đã chuyển hẳn sang worker phải do worker hoặc lifecycle manager được thỏa thuận dọn, không được release lại ở nhiều nơi.

### Bảng ownership theo sự kiện

| Sự kiện | Quyền sở hữu holder/content |
| --- | --- |
| Channel nhận DatagramPacket | Pipeline inbound sở hữu một message reference-counted |
| ChannelInboundHandlerAdapter gọi fireChannelRead | Ownership chuyển downstream |
| Handler adapter consume rồi return | Phải release holder do mình đang sở hữu |
| SimpleChannelInboundHandler channelRead0 xử lý xong | Auto-release holder inbound theo contract |
| SimpleChannelInboundHandler muốn forward | Retain trước khi fire hoặc thiết kế handler khác |
| Handler tạo response DatagramPacket | Owner của response là handler đến khi bàn giao outbound |
| Handler đã bàn giao response vào write pipeline | Đường outbound chịu trách nhiệm release theo contract |
| Handler giữ retainedDuplicate cho worker | Worker được nhận task phải release khi hoàn tất |
| Worker từ chối task | Caller vẫn có quyền sở hữu retained và phải release |
| Handler tạo copy để cache | Cache/session owner phải release copy theo policy |
| Channel đóng khi đang có queue tự quản | Owner queue release message chưa được bàn giao |

## 16. Checklist và câu hỏi thực hành

Trước khi triển khai một handler xử lý ByteBufHolder, hãy đối chiếu các câu hỏi: **Ai cấp phát content? Ai đang sở hữu reference hiện tại? Có autoRelease không? Có chuyển giao ownership chưa? Có callback bất đồng bộ nào cần giữ dữ liệu lâu hơn không? Nếu thất bại ở giữa, ai release? Nếu cần metadata giao thức, holder mới giữ những trường nào?**

**Bài tập tự đánh giá:**

1. Giải thích vì sao **ByteBufHolder** không đồng nghĩa một ByteBuf mới có bộ nhớ riêng.
2. Với **DefaultByteBufHolder**, **holder.release()** có quan hệ gì với **holder.content().release()**?
3. Tại sao gọi **holder.content()** không giúp content còn sống sau khi holder bị release?
4. Sau khi **holder.retain()** một lần và **holder.release()** một lần, refCnt thường ở trạng thái nào? Tại sao?
5. **holder.duplicate()**, **holder.retainedDuplicate()** và **holder.copy()** khác nhau ở vùng byte và quyền sở hữu như thế nào?
6. Giả sử **replace(holder.content())** rồi release cả hai holder. Lỗi gì xảy ra? Nêu hai cách sửa.
7. Một **SimpleChannelInboundHandler<DatagramPacket>** cần forward packet. Vì sao **ctx.fireChannelRead(packet)** thường không đủ khi autoRelease bật?
8. Một **ChannelInboundHandlerAdapter** chỉ đọc DatagramPacket rồi return. Code cần bổ sung điều gì để không leak?
9. UDP server nhận PING từ client A. Khi tạo DatagramPacket phản hồi, sử dụng **sender** hay **recipient** của request làm địa chỉ đích?
10. Khi worker pool từ chối một task đã chuẩn bị bằng **packet.retainedDuplicate()**, ai phải release? Điều gì khác khi task đã được chấp nhận?
11. Khi **retainedDuplicate** của một holder được bàn giao cho worker, người gửi có còn được sửa content gốc đồng thời không?
12. Với một HTTP FullHttpRequest có body ByteBuf, vì sao không nên release cả request lẫn body nếu chỉ có một quyền sở hữu?
13. Viết test EmbeddedChannel cho đường autoRelease inbound và xác minh outbound DatagramPacket có ByteBuf độc lập.
14. Thử thêm handler cố tình quên **ReferenceCountUtil.release(msg)** trong nhánh reject. Bật leak detector và phân tích cảnh báo.
15. Giả sử cần lưu 32 byte từ một buffer 10 MiB trong một cache dài hạn. Vì sao **copy** có thể tốt hơn **retained view** dù tốn một lần sao chép?
16. Nếu Future ghi outbound báo success, điều đó có chứng minh UDP client nhận gói chưa? Bạn cần lớp xác nhận gì ở tầng ứng dụng?
17. Xây dựng bảng ownership cho pipeline: datagram decoder → validator → worker executor → UDP writer. Mỗi nhánh success, failure, timeout, close phải dọn holder thế nào?

## 17. Tài liệu tham khảo và tổng kết

- [Netty 4.1 — ByteBufHolder API](https://netty.io/4.1/api/io/netty/buffer/ByteBufHolder.html): content, copy, duplicate, retainedDuplicate, replace và reference counting.
- [Netty 4.1 — DefaultByteBufHolder API](https://netty.io/4.1/api/io/netty/buffer/DefaultByteBufHolder.html): wrapper cơ bản và cơ chế ủy quyền refCnt/retain/release xuống content.
- [Netty 4.1 — DatagramPacket API](https://netty.io/4.1/api/io/netty/channel/socket/DatagramPacket.html): payload ByteBuf cùng địa chỉ gửi/nhận.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, derived buffer và chống leak.
- [Netty 4.1 — SimpleChannelInboundHandler API](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html): autoRelease và xử lý typed inbound message.

Các đoạn mã dùng API Netty nhánh **4.1.x**. Cần đối chiếu phiên bản cụ thể khi áp dụng vào ứng dụng thật và bổ sung kiểm thử tải, timeout, shutdown và transport thực tế. Bài học xây dựng kiến thức và ví dụ thực hành; nó không thay thế kiểm tra hiệu năng hoặc Content QA chuyên môn.

**Ghi nhớ:** **ByteBufHolder giữ một ByteBuf làm content; không tự tạo một owner bộ nhớ độc lập cho mỗi object wrapper.** Với **DefaultByteBufHolder**, reference counting được ủy quyền xuống ByteBuf chứa bên trong. **content() chỉ trả tham chiếu, không retain**. Hãy chọn **duplicate** khi chỉ cần view ngắn hạn, **retainedDuplicate** khi cần một quyền giữ mới, **copy** khi muốn dữ liệu độc lập và **replace** khi đổi payload có metadata phù hợp. Trong pipeline, mỗi holder phải có một owner rõ ràng cho từng nhánh **forward, consume, reject, offload và outbound**, kèm release cân bằng để tránh leak và double release.
