# get/set và read/write khác nhau ở ảnh hưởng chỉ mục

## 1. Tại sao cùng đọc một byte mà Netty có cả getByte và readByte?

Một TCP server nhận được 12 byte từ socket. Bốn byte đầu là **chiều dài payload**; tám byte sau là thông điệp. Server phải kiểm tra xem đã đủ dữ liệu chưa trước khi quyết định lấy thông điệp. Nếu dùng **readInt()** để đọc chiều dài khi payload còn thiếu, vị trí đọc đã bị đẩy lên bốn byte; nếu không xử lý rollback đúng cách, lần có dữ liệu tiếp theo có thể bị giải mã sai. Với **getInt(readerIndex())**, server có thể *nhìn trước* chiều dài mà **không tiêu thụ** bất kỳ byte nào.

Đó là khác biệt cốt lõi:

- **get/set** là truy cập **tại vị trí tuyệt đối**: không di chuyển hai chỉ mục đọc/ghi của **ByteBuf đang thao tác**.
- **read/write** là thao tác **tuần tự theo chỉ mục**: đọc làm tăng **readerIndex**, ghi làm tăng **writerIndex** tương ứng số byte.

Hiểu sai cặp API này thường dẫn đến **TCP framing lỗi, lặp dữ liệu, mất byte, ghi header sai, IndexOutOfBoundsException**, hoặc vô tình đưa vùng nhớ chưa được xác lập là payload ra mạng.

Đây là bài học thuộc chương **ByteBuf** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module hướng tới xây dựng client/server bất đồng bộ bằng **Netty**, làm chủ **EventLoop, Channel, ChannelPipeline, codec, TCP/UDP**, quản lý **ByteBuf, reference counting, backpressure, TLS**, kiểm thử **EmbeddedChannel** và tránh chặn event loop.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ và duy trì bất biến **0 ≤ readerIndex ≤ writerIndex ≤ capacity** của ByteBuf.
2. Giải thích tại sao **getByte/setByte** không đổi chỉ mục còn **readByte/writeByte** có thay đổi.
3. Tính chính xác chỉ mục sau chuỗi thao tác **get/set/read/write**, kể cả thao tác nhiều byte như **readInt** và **writeShort**.
4. Dùng **getInt(readerIndex())** để đọc trước length prefix khi một TCP frame chưa đầy đủ.
5. Dùng **setInt(headerOffset, length)** để điền lại header đã đặt chỗ mà không làm mất vị trí ghi hiện tại.
6. Phân biệt **slice/copy**, **readSlice/readRetainedSlice**, ownership, **retain/release**, và kiểm thử các trường hợp bằng **JUnit 5 + EmbeddedChannel**.

## 2. ByteBuf có hai con trỏ logic, không chỉ một con trỏ vị trí

**ByteBuf** của Netty có các thông tin cơ bản:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **capacity()** | Số byte hiện có thể đánh địa chỉ bằng chỉ mục tuyệt đối trong buffer |
| **maxCapacity()** | Giới hạn dung lượng tối đa được buffer cho phép |
| **readerIndex()** | Vị trí bắt đầu của vùng **chưa đọc** |
| **writerIndex()** | Vị trí kết thúc của vùng **đã ghi hợp lệ** |
| **readableBytes()** | **writerIndex - readerIndex** |
| **writableBytes()** | **capacity - writerIndex** |
| **isReadable()** | Có ít nhất một byte chưa đọc |
| **isWritable()** | Còn vùng ghi theo điều kiện của buffer hiện tại |
| **refCnt()** | Reference count nếu là ByteBuf reference-counted |

Giữa các chỉ mục luôn phải duy trì:

\[
0 \le \text{readerIndex} \le \text{writerIndex} \le \text{capacity}.
\]

Sơ đồ với **capacity = 10**, **readerIndex = 3**, **writerIndex = 7**:

~~~text
Chỉ mục tuyệt đối:
   0   1   2   3   4   5   6   7   8   9
 +---+---+---+---+---+---+---+---+---+---+
 | X | X | X | A | B | C | D | ? | ? | ? |
 +---+---+---+---+---+---+---+---+---+---+
              ^               ^           ^
        readerIndex=3    writerIndex=7  capacity=10

 [0, 3)   : bytes đã được tiêu thụ về mặt logic
 [3, 7)   : bytes có thể đọc (4 byte)
 [7, 10)  : vùng còn có thể ghi
~~~

Ký hiệu **X** là byte đã đi qua readerIndex, **?** là vùng **không được xem là dữ liệu hợp lệ** mặc dù chỉ mục tuyệt đối có thể truy cập được trong capacity.

**Đọc không xóa byte.** Khi readerIndex tăng, byte cũ có thể vẫn nằm trong bộ nhớ vật lý nhưng không còn thuộc phần readable. **Ghi không tự phát dữ liệu lên mạng**: nó chỉ cập nhật ByteBuf; việc gửi cần thao tác qua Channel/transport.

### Hai dạng điều kiện biên khác nhau

- **Truy cập tuyệt đối** như **getByte(index)** kiểm tra index có thuộc phạm vi địa chỉ hợp lệ của dung lượng buffer hay không. Nó không tự bảo vệ bạn khỏi việc đọc vùng **chưa được xác lập là payload** ngoài writerIndex.
- **Đọc tuần tự** như **readByte()** yêu cầu có đủ byte trong **[readerIndex, writerIndex)**; nếu thiếu có thể ném **IndexOutOfBoundsException**.

Điểm này cực kỳ quan trọng trong bảo mật: **getBytes ở vùng sau writerIndex không phải một cách hợp lệ để lấy payload**. Với pooled buffer, vùng nhớ có thể được tái sử dụng; không được gửi, log hoặc xử lý byte chưa được viết hợp lệ.

## 3. get*: nhìn tại offset tuyệt đối, không di chuyển chỉ mục

Các lệnh như **getByte(index)**, **getUnsignedByte(index)**, **getShort(index)**, **getInt(index)**, **getLong(index)** lấy dữ liệu từ một offset được truyền vào:

~~~java
ByteBuf buf = Unpooled.buffer(8, 8);
try {
    buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});

    int first = buf.getUnsignedByte(0);  // 0x10
    int third = buf.getUnsignedByte(2);  // 0x30
    int value = buf.getUnsignedShort(1); // 0x2030, big-endian

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 4;
} finally {
    buf.release();
}
~~~

Các lệnh **get** phía trên **không đổi readerIndex hoặc writerIndex**, dù nhiều lệnh get liên tiếp cùng nhìn vào vùng dữ liệu.

### get theo index tuyệt đối, không theo readerIndex

Giả sử readerIndex đã tăng từ 0 lên 2. **getByte(0)** vẫn nhìn byte ở offset tuyệt đối 0, **không phải byte đang ở đầu vùng readable**. Nếu muốn nhìn **byte kế tiếp sẽ được read** mà không di chuyển chỉ mục, dùng:

~~~java
byte next = buf.getByte(buf.readerIndex());
~~~

Nếu cần nhìn trước một header 4 byte, phải kiểm tra **readableBytes() >= 4** trước khi gọi **getInt(readerIndex())**. Kiểm tra này mạnh hơn việc chỉ xác nhận capacity còn đủ: nó bảo đảm bốn byte thuộc vùng **đã ghi và chưa tiêu thụ**.

### Endianness

Các thao tác số nguyên tiêu chuẩn như **getInt** và **readInt** trong ByteBuf dùng biểu diễn big-endian mặc định. Với giao thức little-endian, dùng các phương thức tương ứng như **getIntLE** hoặc **readIntLE**. **Sự khác biệt get/read vẫn là chỉ mục**, không phải byte order.

## 4. set*: sửa byte ở offset tuyệt đối, không công bố vùng ghi mới

**setByte(index, value)**, **setShort**, **setInt**, **setLong** ghi dữ liệu vào offset cụ thể nhưng **không làm tăng writerIndex**:

~~~java
ByteBuf buf = Unpooled.buffer(8, 8);
try {
    buf.writeBytes(new byte[] {0x10, 0x20, 0x30});
    // Ban đầu: reader=0, writer=3.

    buf.setByte(1, 0x7F); // Sửa byte đã viết ở offset 1.

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 3;
    assert buf.getUnsignedByte(1) == 0x7F;
} finally {
    buf.release();
}
~~~

**Cảnh báo quan trọng:** **setByte(6, 0x55)** có thể hợp lệ vì offset 6 nằm trong capacity=8, nhưng nó **không làm writerIndex nhảy lên 7**. Đối với logic đọc/ghi tuần tự, buffer vẫn chỉ có **3 byte payload hợp lệ**.

~~~text
Trước setByte(6, 0x55):
  [10 20 30 ?? ?? ?? ?? ??]  reader=0 writer=3 capacity=8

Sau setByte(6, 0x55):
  [10 20 30 ?? ?? ?? 55 ??]  reader=0 writer=3 capacity=8
             ^                         ^
      vùng hợp lệ vẫn chỉ là [0,3)
~~~

Không được gọi **writerIndex(7)** chỉ để “xuất bản” byte ở offset 6 khi các vị trí 3–5 chưa được khởi tạo hợp lệ; làm vậy có thể khiến ứng dụng coi vùng nhớ không xác định là dữ liệu và phát tán ra mạng.

### Khi nào set* rất hữu ích?

Khi viết frame nhị phân có header chứa độ dài, đôi khi ta **đặt chỗ header trước**, ghi payload sau, rồi quay lại điền đúng chiều dài bằng **setInt**. Trong tình huống này, header đã thuộc vùng được write hợp lệ; setInt chỉ cập nhật giá trị, không di chuyển vị trí ghi cuối.

## 5. read*: đọc tuần tự và tăng readerIndex

**readByte()** lấy byte tại **readerIndex hiện tại**, sau đó tăng readerIndex **1**. **readShort()** lấy **2 byte**, tăng readerIndex **2**. **readInt()** tăng **4**; **readLong()** tăng **8**. Tất cả yêu cầu có đủ byte đọc được.

~~~java
ByteBuf buf = Unpooled.wrappedBuffer(
    new byte[] {0x10, 0x20, 0x30, 0x40});
try {
    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 4;

    int first = buf.readUnsignedByte();  // 0x10
    assert buf.readerIndex() == 1;

    int nextTwo = buf.readUnsignedShort(); // 0x2030
    assert buf.readerIndex() == 3;

    int last = buf.readUnsignedByte();   // 0x40
    assert buf.readerIndex() == 4;
    assert buf.readableBytes() == 0;
} finally {
    buf.release();
}
~~~

Nếu tiếp tục gọi **readByte()** khi readerIndex == writerIndex, Netty báo thiếu dữ liệu đọc được (thường **IndexOutOfBoundsException**). Không được cho rằng một ByteBuf đầy capacity thì vẫn còn dữ liệu để đọc: **capacity không đồng nghĩa readableBytes**.

### readUnsignedByte khác readByte về kiểu giá trị, không về chỉ mục

- **readByte()** trả **byte có dấu** (-128 đến 127), readerIndex tăng 1.
- **readUnsignedByte()** trả **short** biểu diễn 0–255, readerIndex cũng tăng 1.

Nếu byte vật lý là **0xFF**, readByte cho -1 còn readUnsignedByte cho 255. **Cả hai đều tiêu thụ một byte**. Với getByte/getUnsignedByte, sự khác biệt dấu tương tự nhưng hai chỉ mục vẫn đứng yên.

## 6. write*: ghi tuần tự và tăng writerIndex

**writeByte(value)** ghi tại **writerIndex hiện tại**, sau đó tăng writerIndex **1**. Tương tự, **writeShort** tăng 2, **writeInt** tăng 4, **writeLong** tăng 8 và **writeBytes(byte[])** tăng đúng số byte trong mảng.

~~~java
ByteBuf buf = Unpooled.buffer(16, 16);
try {
    buf.writeByte(0x01);          // writer=1
    buf.writeShort(0x0203);       // writer=3
    buf.writeInt(0x04050607);     // writer=7
    buf.writeBytes(new byte[] {8, 9}); // writer=9

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 9;
    assert buf.readableBytes() == 9;
} finally {
    buf.release();
}
~~~

### write có luôn tăng capacity không?

Không nên suy rằng mọi ByteBuf đều tự mở rộng vô hạn. Một số buffer **có thể tăng capacity** khi write và còn nhỏ hơn **maxCapacity**; buffer cố định, chỉ đọc hoặc đã chạm giới hạn có thể từ chối thao tác. Cần phân biệt:

- **writerIndex**: điểm ghi kế tiếp, tăng khi write thành công.
- **capacity**: dung lượng hiện tại, có thể thay đổi ở buffer hỗ trợ mở rộng.
- **maxCapacity**: trần dung lượng được cấu hình, không phải số byte đang có dữ liệu.

Trong ví dụ dùng **Unpooled.buffer(8, 8)**, capacity và maxCapacity đều là 8. Nếu writerIndex đang 6, **writeInt(...)** cần 4 byte nhưng chỉ còn 2 byte khả dụng; thao tác sẽ thất bại vì không thể đảm bảo đủ vùng ghi.

### writeBytes và các nguồn dữ liệu

**writeBytes(byte[])** tăng writerIndex của ByteBuf đích theo số byte ghi. Với **writeBytes(ByteBuf src)**, một số overload còn **tiêu thụ byte từ readerIndex của ByteBuf nguồn**. Vì thế, câu “write chỉ ảnh hưởng writerIndex” phải được hiểu trong phạm vi **ByteBuf nhận thao tác write**, còn **đối tượng nguồn/đích phụ** có thể có thay đổi riêng theo overload.

Khi cần giữ nguyên chỉ mục của ByteBuf nguồn, có thể dùng overload có **srcIndex** và **length** rõ ràng, sau khi kiểm tra bounds. Đọc JavaDoc của đúng overload, không suy tác động của một phương thức chỉ từ tên.

## 7. Bảng đối chiếu get/set và read/write

| Tác vụ | API minh họa | Chỉ mục được chọn | readerIndex của buf | writerIndex của buf |
| --- | --- | --- | --- | --- |
| Xem 1 byte | **getByte(i)** | Vị trí tuyệt đối **i** | Không đổi | Không đổi |
| Xem 4 byte | **getInt(i)** | **i..i+3** | Không đổi | Không đổi |
| Sửa 1 byte | **setByte(i,x)** | Vị trí tuyệt đối **i** | Không đổi | Không đổi |
| Sửa 4 byte | **setInt(i,x)** | **i..i+3** | Không đổi | Không đổi |
| Lấy byte tiếp theo | **readByte()** | **readerIndex** | **+1** | Không đổi |
| Lấy 4 byte tiếp theo | **readInt()** | Từ **readerIndex** | **+4** | Không đổi |
| Ghi 1 byte mới | **writeByte(x)** | **writerIndex** | Không đổi | **+1** |
| Ghi 4 byte mới | **writeInt(x)** | Từ **writerIndex** | Không đổi | **+4** |
| Bỏ qua n byte đọc được | **skipBytes(n)** | Từ readerIndex | **+n** | Không đổi |
| Đặt lại vị trí logic | **clear()** | Không nhất thiết ghi/xóa bộ nhớ | Đặt về 0 | Đặt về 0 |

**Bảng mô tả các thao tác trên chính buffer được gọi và các thao tác thành công.** Đối với API thao tác với **ByteBuf khác** làm nguồn/đích, cũng phải xét chỉ mục của đối tượng thứ hai:

- **getBytes(index, byte[])**: không thay đổi readerIndex/writerIndex của ByteBuf nguồn; đọc từ offset tuyệt đối.
- **getBytes(index, ByteBuf dst)**: **ByteBuf nguồn** không đổi chỉ mục, nhưng overload có thể **tăng writerIndex của dst**.
- **setBytes(index, byte[])**: không tăng writerIndex của ByteBuf đích đang nhận set.
- **setBytes(index, ByteBuf src)**: **ByteBuf đích** không đổi hai chỉ mục, nhưng overload không truyền srcIndex có thể **tăng readerIndex của src**.
- **readBytes(byte[])**: tăng readerIndex của buffer nguồn; mảng Java không có chỉ mục ByteBuf.
- **writeBytes(byte[])**: tăng writerIndex của buffer đích; mảng Java không có chỉ mục ByteBuf.

Một API tên **get** không mặc nhiên bảo đảm mọi đối tượng liên quan đều không đổi trạng thái. Cần xem hợp đồng của **overload chính xác**.

## 8. Thực hành tính chỉ mục theo từng lệnh

Cho một ByteBuf có **capacity=8, maxCapacity=8**, ban đầu readerIndex=writerIndex=0. Thực hiện các lệnh theo đúng thứ tự sau:

~~~java
buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});
int x = buf.getUnsignedByte(2);
buf.setByte(1, 0x7F);
int y = buf.readUnsignedByte();
int z = buf.readUnsignedShort();
buf.writeByte(0x55);
~~~

| Bước | Giá trị/chuyển đổi | readerIndex | writerIndex | readableBytes |
| --- | --- | ---: | ---: | ---: |
| Khởi tạo | Rỗng | 0 | 0 | 0 |
| writeBytes(4 byte) | Nội dung hợp lệ: **10 20 30 40** (hex) | 0 | 4 | 4 |
| getUnsignedByte(2) | **x = 0x30** | 0 | 4 | 4 |
| setByte(1, 0x7F) | Nội dung: **10 7F 30 40** | 0 | 4 | 4 |
| readUnsignedByte() | **y = 0x10** | 1 | 4 | 3 |
| readUnsignedShort() | **z = 0x7F30** (big-endian) | 3 | 4 | 1 |
| writeByte(0x55) | Nội dung: **10 7F 30 40 55** | 3 | 5 | 2 |

Vậy sau lệnh cuối:

- **readerIndex = 3**
- **writerIndex = 5**
- **readableBytes = 2**
- Hai byte đọc được tiếp theo là **0x40** và **0x55**.

**get** không tạo tiến triển cho parser; **set** không công bố dữ liệu mới; **read** tiêu thụ dữ liệu; **write** bổ sung vào cuối vùng đã ghi. Người đọc nên tự tính bảng trước khi chạy code.

### Lớp Java độc lập để quan sát

**ByteBufIndexWalkthrough.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class ByteBufIndexWalkthrough {
    static void printState(String step, ByteBuf b) {
        System.out.printf("%s: reader=%d writer=%d readable=%d capacity=%d%n",
            step, b.readerIndex(), b.writerIndex(),
            b.readableBytes(), b.capacity());
    }

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8, 8);
        try {
            printState("start", buf);
            buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});
            printState("after writeBytes", buf);

            int x = buf.getUnsignedByte(2);
            printState("after getUnsignedByte(2)", buf);

            buf.setByte(1, 0x7F);
            printState("after setByte(1)", buf);

            int y = buf.readUnsignedByte();
            printState("after readUnsignedByte", buf);

            int z = buf.readUnsignedShort();
            printState("after readUnsignedShort", buf);

            buf.writeByte(0x55);
            printState("after writeByte", buf);

            System.out.printf("x=0x%02X y=0x%02X z=0x%04X%n", x, y, z);
        } finally {
            buf.release();
        }
    }
}
~~~

Để chạy, ứng dụng cần dependency **Netty 4.1.x** nhất quán với project. Trong chương trình Java bình thường, dùng **assert** chỉ khi chạy JVM với **-ea**; các ví dụ kiểm thử JUnit ở mục sau không phụ thuộc tùy chọn này.

## 9. Tình huống thực tế 1: ghi header trước, quay lại sửa chiều dài bằng setInt

Một protocol TCP ghi frame gồm **4 byte chiều dài payload** và payload UTF-8. Khi bắt đầu tạo frame, ứng dụng chưa biết payload sẽ dài bao nhiêu. Có thể:

1. **writeInt(0)** để dành chỗ cho header, writerIndex tăng 4.
2. **writeBytes(payload)** để ghi payload, writerIndex tăng theo số byte.
3. **setInt(headerOffset, payloadLength)** cập nhật header mà **không làm thay đổi writerIndex**.

~~~mermaid
flowchart LR
    A["reader=0, writer=0"] --> B["writeInt(0): writer=4"]
    B --> C["writeBytes(PING): writer=8"]
    C --> D["setInt(0,4): writer vẫn =8"]
    D --> E["Frame: 00 00 00 04 50 49 4E 47"]
~~~

**LengthPrefixWriter.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixWriter {
    public static void main(String[] args) {
        ByteBuf out = Unpooled.buffer(16, 1024);
        try {
            int headerOffset = out.writerIndex();
            out.writeInt(0); // Đã ghi và công bố 4 byte header.

            int payloadStart = out.writerIndex();
            byte[] payload = "PING".getBytes(StandardCharsets.UTF_8);
            out.writeBytes(payload);

            int payloadLength = out.writerIndex() - payloadStart;
            out.setInt(headerOffset, payloadLength);

            System.out.println("length=" + out.getInt(headerOffset));
            System.out.println("reader=" + out.readerIndex()
                + ", writer=" + out.writerIndex());
            // length=4, reader=0, writer=8.
        } finally {
            out.release();
        }
    }
}
~~~

**Tại sao không dùng writeInt(payloadLength) ở bước cuối?** Vì writeInt ghi tại **writerIndex hiện tại**, tức sau payload; nó sẽ **thêm bốn byte mới vào cuối frame**, không sửa header cũ. **setInt** phù hợp vì cần sửa một vị trí đã được ghi.

### Cảnh báo khi tự điều chỉnh writerIndex

Có thể dùng **writerIndex(...)** thủ công trong những thuật toán chuyên biệt nếu tất cả byte nằm trong vùng được công bố đã được khởi tạo hợp lệ và bảo đảm ranh giới. Tuy nhiên, với người mới học, **đừng dùng writerIndex để “sửa” việc setByte không làm tăng chỉ mục**. Cách an toàn khi nối payload là **writeByte/writeBytes** hoặc reserve header bằng write rồi patch bằng set.

Trong Netty, **LengthFieldPrepender** là handler chuẩn để thêm trường độ dài outbound. Không nhất thiết phải tự viết length header trong mọi ứng dụng; ví dụ ở đây nhằm hiểu sự khác biệt giữa set và write.

## 10. Tình huống thực tế 2: xem trước length prefix khi TCP frame chưa đủ

Giả sử client gửi một frame theo định dạng:

~~~text
4 byte độ dài | N byte payload
00 00 00 04   | 50 49 4E 47
    length=4   |   P  I  N  G
~~~

Do TCP là dòng byte, server có thể nhận:

~~~text
Lần đọc #1: [00 00]
Lần đọc #2: [00 04 50 49]
Lần đọc #3: [4E 47]
~~~

Nếu decoder gọi **readInt()** ngay khi chỉ có hai byte, nó gặp lỗi thiếu dữ liệu. Nếu đã có header bốn byte nhưng payload chưa đủ, gọi readInt trước sẽ đẩy readerIndex lên bốn byte, buộc decoder phải rollback đúng nếu cần chờ thêm.

### Pattern an toàn: get trước, read khi đủ

~~~java
if (in.readableBytes() < Integer.BYTES) {
    return; // Chưa đủ header 4 byte.
}

int payloadLength = in.getInt(in.readerIndex()); // Không consume.
if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Invalid length: " + payloadLength);
}

if (in.readableBytes() < Integer.BYTES + payloadLength) {
    return; // Chưa đủ cả frame, giữ nguyên readerIndex.
}

in.skipBytes(Integer.BYTES); // Consume header khi frame đã đủ.
out.add(in.readRetainedSlice(payloadLength)); // Consume payload.
~~~

Trong logic này, **getInt** là phép xem trước; nó không làm thay đổi chỉ mục khi cần chờ thêm dữ liệu. Chỉ khi đã chắc chắn có đủ byte cho toàn bộ frame, decoder mới dùng **skipBytes** và **readRetainedSlice** để tiêu thụ đúng lượng dữ liệu.

### Bộ giải mã Netty 4.1.x hoàn chỉnh

**LengthFrameDecoder.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class LengthFrameDecoder extends ByteToMessageDecoder {
    public static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        // Absolute peek: không thay đổi readerIndex.
        int length = in.getInt(in.readerIndex());
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }

        if (in.readableBytes() < Integer.BYTES + length) {
            return; // Buffer giữ nguyên readerIndex để chờ byte còn lại.
        }

        in.skipBytes(Integer.BYTES);
        // Derived slice có retain riêng để an toàn sau khi
        // ByteToMessageDecoder dọn buffer tích lũy.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

Trong thực tế, **LengthFieldBasedFrameDecoder** của Netty đã giải quyết rất nhiều logic framing và giới hạn kích thước, thường nên dùng khi format phù hợp. **LengthFrameDecoder** ở đây minh họa lý do cần tách **peek** khỏi **consume**.

### Vì sao cần giới hạn độ dài?

Nếu client gửi length quá lớn, một decoder không kiểm tra giới hạn có thể giữ dữ liệu chờ vô hạn, làm tăng bộ nhớ hoặc tràn số trong phép tính header + payload. Giới hạn **0 ≤ length ≤ MAX_PAYLOAD** và chỉ cộng thêm **Integer.BYTES** sau khi validate giúp bảo vệ phép tính và bộ nhớ trong ví dụ này.

Nếu protocol yêu cầu payload không rỗng, đổi điều kiện thành **length <= 0**. Với giao thức cho phép zero-length frame, **readRetainedSlice(0)** vẫn có thể biểu diễn một message rỗng; ứng dụng phải xác định rõ semantics, không mặc định zero là lỗi.

## 11. mark/reset: một cách khác để xử lý dữ liệu chưa đủ

**markReaderIndex()** và **resetReaderIndex()** cho phép lưu và phục hồi vị trí đọc:

~~~java
buf.markReaderIndex();
int header = buf.readInt();
// Nếu cần quay lại:
buf.resetReaderIndex();
~~~

Tuy nhiên, ví dụ trên **chỉ chạy readInt khi đã có đủ 4 byte**. mark không biến thao tác thiếu dữ liệu thành hợp lệ. Pattern đầy đủ cần kiểm tra:

~~~java
if (buf.readableBytes() < Integer.BYTES) {
    return;
}

buf.markReaderIndex();
int length = buf.readInt(); // readerIndex đã tăng 4.
if (length < 0 || length > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Invalid length");
}
if (buf.readableBytes() < length) {
    buf.resetReaderIndex(); // Cần chờ thêm, rollback cả header.
    return;
}

out.add(buf.readRetainedSlice(length));
~~~

**Trong parser chỉ cần xem trước một số byte**, **getInt(readerIndex())** thường ít trạng thái hơn cách mark/reset. Pattern mark/reset có ích khi một parser có nhiều nhánh speculative read nhưng đòi hỏi quản lý rõ việc reset ở mọi nhánh không đủ dữ liệu.

**markWriterIndex()/resetWriterIndex()** có tác động tương tự ở chỉ mục ghi, nhưng không phải cơ chế undo toàn bộ nội dung bộ nhớ. Reset writerIndex chỉ thay đổi phạm vi byte được công bố; không tự xóa hay hoàn nguyên dữ liệu đã ghi vào vùng nhớ.

## 12. slice, readSlice, retainedSlice, copy: chỉ mục và sở hữu bộ nhớ

Cả việc tách frame và offload nghiệp vụ đều phải biết ByteBuf trả về là **view dùng chung bộ nhớ** hay **bản copy**.

| API | Ảnh hưởng trên ByteBuf nguồn | Dữ liệu trả về | Lưu ý ownership |
| --- | --- | --- | --- |
| **slice(index, length)** | Không đổi reader/writer | View chia sẻ vùng nhớ | Không tự retain; không giữ qua lifetime nguồn nếu không sở hữu |
| **retainedSlice(index, length)** | Không đổi reader/writer | View chia sẻ vùng nhớ | Tăng/quản lý reference phù hợp cho view |
| **readSlice(length)** | **Tăng readerIndex theo length** | View chia sẻ vùng nhớ | Không tự retain; dễ lỗi nếu nguồn được release |
| **readRetainedSlice(length)** | **Tăng readerIndex theo length** | View chia sẻ vùng nhớ | Có reference ownership phù hợp để chuyển tiếp |
| **copy(index, length)** | Không đổi reader/writer | ByteBuf mới chứa bản copy | Bên nhận phải release bản copy |
| **readBytes(length)** | **Tăng readerIndex theo length** | ByteBuf mới chứa bản copy | Bên nhận phải release bản copy |

**Chỉ mục của ByteBuf slice/duplicate là độc lập về mặt logic**, nhưng dữ liệu vật lý có thể được chia sẻ; sửa byte trong view có thể phản ánh ở view khác. **Không nhầm việc độc lập chỉ mục với độc lập bộ nhớ hoặc độc lập reference count**.

### Ví dụ readSlice và readRetainedSlice

~~~java
ByteBuf parent = Unpooled.buffer(8, 8);
try {
    parent.writeBytes(new byte[] {1, 2, 3, 4});

    // Dịch readerIndex của parent từ 0 lên 2.
    ByteBuf view = parent.readSlice(2);
    assert parent.readerIndex() == 2;
    assert view.readUnsignedByte() == 1;

    // Chú ý: view không có retain độc lập; không được
    // dùng view sau khi parent đã release tới refCnt=0.
} finally {
    parent.release();
}
~~~

**Nếu slice phải đi qua handler khác, được xếp queue hoặc sống sau callback**: dùng **readRetainedSlice** hoặc **retainedSlice** theo hợp đồng của decoder, rồi release khi bên nhận hoàn tất. Không tự retain tràn lan vì mỗi retain phải có release cân bằng.

### discardReadBytes không phải xóa dữ liệu

**discardReadBytes()** có thể dồn vùng readable về đầu buffer và thay đổi chỉ mục:

~~~text
Trước:  [A B | C D E | ? ?]   reader=2, writer=5
Sau:    [C D E | ...   ]     reader=0, writer=3
~~~

Đây là tối ưu không gian lưu trữ, **không phải xóa an toàn nội dung cũ**. Những offset đã ghi nhớ trước đó có thể không còn trỏ tới dữ liệu như mong muốn; tránh dùng bừa khi có slice/view còn phụ thuộc vùng nhớ gốc.

**clear()** chỉ đưa readerIndex và writerIndex về 0; nó không nhất thiết ghi số 0 vào tất cả byte. Không dùng clear như một phép bảo vệ bí mật còn lưu trong bộ nhớ.

## 13. Kiểm thử JUnit 5: tác động của chỉ mục

Các test sau dùng **Netty 4.1.x** và **JUnit Jupiter**. Bài thực hành có thể sử dụng dependency **io.netty:netty-all** tương thích; cần thêm JUnit 5 theo build system đang dùng.

**ByteBufIndexTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ByteBufIndexTest {
    @Test
    void getAndSetDoNotMoveIndicesButReadAndWriteDo() {
        ByteBuf buf = Unpooled.buffer(8, 8);
        try {
            buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});
            assertEquals(0, buf.readerIndex());
            assertEquals(4, buf.writerIndex());

            assertEquals(0x30, buf.getUnsignedByte(2));
            buf.setByte(1, 0x7F);
            assertEquals(0, buf.readerIndex());
            assertEquals(4, buf.writerIndex());

            assertEquals(0x10, buf.readUnsignedByte());
            assertEquals(0x7F30, buf.readUnsignedShort());
            assertEquals(3, buf.readerIndex());
            assertEquals(4, buf.writerIndex());

            buf.writeByte(0x55);
            assertEquals(3, buf.readerIndex());
            assertEquals(5, buf.writerIndex());
            assertEquals(2, buf.readableBytes());
            assertEquals(0x40, buf.readUnsignedByte());
            assertEquals(0x55, buf.readUnsignedByte());
            assertEquals(0, buf.readableBytes());
        } finally {
            buf.release();
        }
    }

    @Test
    void setOutsideWriterIndexDoesNotPublishReadableBytes() {
        ByteBuf buf = Unpooled.buffer(8, 8);
        try {
            buf.writeByte(0x11); // writer=1
            buf.setByte(5, 0x66); // Hợp lệ theo capacity, writer vẫn 1.

            assertEquals(0, buf.readerIndex());
            assertEquals(1, buf.writerIndex());
            assertEquals(1, buf.readableBytes());
            assertEquals(0x66, buf.getUnsignedByte(5));

            assertEquals(0x11, buf.readUnsignedByte());
            assertThrows(IndexOutOfBoundsException.class, () -> {
                buf.readUnsignedByte(); // Byte ở offset 5 chưa được công bố.
            });
        } finally {
            buf.release();
        }
    }

    @Test
    void setIntPatchesHeaderWithoutMovingWriterIndex() {
        ByteBuf out = Unpooled.buffer(16, 16);
        try {
            int offset = out.writerIndex();
            out.writeInt(0);
            out.writeBytes(new byte[] {'P', 'I', 'N', 'G'});
            assertEquals(8, out.writerIndex());

            out.setInt(offset, 4);
            assertEquals(8, out.writerIndex());
            assertEquals(0, out.readerIndex());
            assertEquals(4, out.getInt(offset));
            assertEquals(4, out.readInt()); // Lúc này mới tiêu thụ header.
            assertEquals(4, out.readerIndex());
        } finally {
            out.release();
        }
    }
}
~~~

Ba test phân biệt rõ:

1. **get/set không đổi chỉ mục**, trong khi read/write tiến triển đúng lượng byte.
2. **set trong capacity không làm vùng đó tự trở thành readable**.
3. **setInt có thể sửa header đã đặt chỗ**, còn writerIndex vẫn ở cuối payload.

**Không chạy code ở STEP 4** là giới hạn quy trình tạo bài; những đoạn trên được cung cấp để người học và vòng kiểm tra tiếp theo chạy trong môi trường Netty/JUnit phù hợp.

## 14. Kiểm thử parser từng phần bằng EmbeddedChannel

**EmbeddedChannel** chạy handler pipeline trong bộ nhớ. Nó không tạo TCP socket thật, nhưng có thể giả lập các **ByteBuf inbound bị chia theo các điểm tùy ý**, là cách tốt để phát hiện sai chỉ mục trong frame decoder.

### 14.1. Frame đến thành ba lần

**LengthFrameDecoderTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthFrameDecoderTest {
    @Test
    void fragmentedLengthAndPayloadProduceExactlyOneFrame() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LengthFrameDecoder());
        ByteBuf frame = null;
        try {
            // Header mới có 2 trong 4 byte.
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0}));
            assertNull(channel.readInbound());

            // Hoàn tất header, mới có 1 byte payload.
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 4, 'P'}));
            assertNull(channel.readInbound());

            // Ba byte payload cuối đủ tạo một message PING.
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'I', 'N', 'G'}));
            frame = channel.readInbound();
            assertNotNull(frame);
            assertEquals("PING",
                frame.toString(StandardCharsets.UTF_8));
            assertEquals(4, frame.readableBytes());
            assertNull(channel.readInbound());
        } finally {
            if (frame != null) {
                frame.release(); // Test sở hữu frame trả về.
            }
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void twoCompleteFramesInOneReadProduceTwoMessages() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LengthFrameDecoder());
        ByteBuf first = null;
        ByteBuf second = null;
        try {
            ByteBuf input = Unpooled.buffer();
            input.writeInt(2).writeBytes(new byte[] {'O', 'K'});
            input.writeInt(1).writeByte('X');
            channel.writeInbound(input); // Chuyển ownership cho pipeline.

            first = channel.readInbound();
            second = channel.readInbound();
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("OK",
                first.toString(StandardCharsets.UTF_8));
            assertEquals("X",
                second.toString(StandardCharsets.UTF_8));
            assertNull(channel.readInbound());
        } finally {
            if (first != null) first.release();
            if (second != null) second.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Vì sao hai test quan trọng?** Một lần nhận ByteBuf không đồng nghĩa một frame. Test thứ nhất cho thấy nhiều lần nhận có thể hợp thành một message; test thứ hai cho thấy một lần nhận có thể tạo ra nhiều message. **getInt(readerIndex())** giúp decoder không tiêu thụ header khi payload chưa đến, nên nó vẫn giải mã đúng khi đủ byte.

**Giới hạn:** EmbeddedChannel kiểm tra code codec/pipeline và reference counting, không chứng minh hành vi thật của **Selector, EventLoopGroup, TCP kernel buffer, TLS handshake, socket accept** hay backpressure dưới tải. Các yếu tố này cần integration/load test.

## 15. Những hiểu nhầm nguy hiểm

| Nhầm lẫn | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “getByte() đọc byte kế tiếp.” | getByte dùng **offset tuyệt đối**, không dựa trên readerIndex hiện tại | Dùng getByte(readerIndex()) để peek byte kế tiếp |
| “setByte() tự tăng writerIndex.” | set ghi theo offset tuyệt đối, **không công bố thêm dữ liệu** | Dùng writeByte để append |
| “getInt(index) luôn đọc dữ liệu hợp lệ nếu index nằm trong capacity.” | Offset có thể ở vùng **chưa được ghi hợp lệ** | Kiểm tra readableBytes và vị trí offset trước khi parse |
| “readInt() chỉ quan sát header.” | readInt **tăng readerIndex 4** | Dùng getInt(readerIndex()) để peek |
| “writeInt(length) ở cuối sẽ sửa header.” | writeInt chèn thêm 4 byte tại writerIndex | Dùng setInt(headerOffset,length) |
| “capacity bằng readableBytes.” | Chỉ vùng [readerIndex,writerIndex) mới readable | Dùng readableBytes()/writableBytes() |
| “readerIndex tăng thì byte cũ biến mất khỏi RAM.” | Đây là chỉ mục logic, không xóa vật lý | Không coi read/clear/discard là xóa an toàn |
| “Mọi get/set không ảnh hưởng chỉ mục của bất kỳ buffer nào.” | Overload có ByteBuf khác làm src/dst có thể đổi chỉ mục đối tượng kia | Xem JavaDoc của overload chính xác |
| “readSlice có bản copy độc lập.” | readSlice là view dùng chung bộ nhớ | Dùng copy hoặc retained slice khi cần ownership phù hợp |
| “readRetainedSlice chỉ đổi readerIndex.” | Nó còn tạo view có reference ownership cần release | Đảm bảo owner giải phóng đúng |
| “Đọc một lần TCP là một frame.” | TCP là byte stream, phân đoạn không theo message | Dùng framing decoder và partial-input tests |
| “clear() xóa dữ liệu nhạy cảm.” | clear chỉ đặt lại chỉ mục | Thiết kế xử lý secret riêng |
| “Có đủ capacity là có thể readInt.” | readInt cần **readableBytes >= 4**, không chỉ có capacity | Kiểm tra dữ liệu đã được công bố |
| “Set ở offset 10 rồi tăng writerIndex lên 11 là luôn an toàn.” | Có thể để lộ vùng byte chưa được khởi tạo giữa các offset | Ghi tuần tự hoặc khởi tạo đầy đủ rồi mới công bố |

### Chẩn đoán IndexOutOfBoundsException

Khi exception liên quan ByteBuf xuất hiện, log/đo ở mức có giới hạn:

- **readerIndex**, **writerIndex**, **capacity**, **readableBytes**, **writableBytes**.
- Kích thước header/frame đang yêu cầu đọc hoặc ghi.
- Loại thao tác: get/set/read/write và index/length (nếu là truy cập tuyệt đối).
- Protocol state và **Channel ID**, nhưng tránh dump payload nhạy cảm.

Không “sửa” IndexOutOfBoundsException bằng cách tăng writerIndex bừa bãi. Cần xác định đó là **thiếu dữ liệu TCP**, **framing sai**, **buffer đã bị release**, **capacity/maxCapacity không đủ**, hay **lỗi quản lý chỉ mục**.

## 16. Liên hệ với ChannelPipeline, EventLoop, TLS, UDP và backpressure

### Inbound TCP và ChannelPipeline

TCP byte stream đi vào pipeline dưới dạng một hoặc nhiều ByteBuf. **ByteToMessageDecoder** có thể tích lũy byte chưa đủ frame rồi phát message khi đầy đủ. Nếu custom decoder làm thay đổi readerIndex trong trường hợp chưa có đủ frame mà không rollback, việc phân tích sẽ sai khi các byte tiếp theo tới.

Một sơ đồ điển hình:

~~~text
NioSocketChannel
  -> LengthFieldBasedFrameDecoder hoặc LengthFrameDecoder
  -> StringDecoder / MessageDecoder
  -> BusinessHandler
  -> Outbound Encoder
  -> Transport
~~~

Trình tự outbound trong pipeline đi về phía **HeadContext**, khác với inbound. Quy tắc **get/set/read/write** vẫn đúng ở ByteBuf mà decoder/encoder đang giữ, nhưng **ChannelFuture** của write chỉ xác nhận thao tác ghi cục bộ theo Netty, không chứng minh peer đã xử lý dữ liệu.

### Không chặn EventLoop khi parse

EventLoop có thể phục vụ nhiều Channel. Parse phải **có giới hạn kích thước và công việc**; không dùng vòng lặp bận chờ thêm byte, Thread.sleep, JDBC đồng bộ hoặc **writeFuture.sync()/await()** trong callback. Khi chưa đủ frame, decoder chỉ **return** để Netty nhận thêm byte ở vòng xử lý sau.

### Reference counting

**ByteBuf** có thể sử dụng direct memory và reference counting. Handler tự giải phóng inbound khi có auto-release phải **retain** trước khi giữ buffer qua callback. Nếu parser tạo **readRetainedSlice**, bước tiếp theo sở hữu một reference cần release; khi test đọc từ EmbeddedChannel, test phải release kết quả.

Không dùng refCnt như chỉ số “đã đọc bao nhiêu byte”: **readerIndex và writerIndex** là trạng thái đọc/ghi, còn **refCnt** là trạng thái sở hữu bộ nhớ. Chúng hoàn toàn khác nhau.

### TLS

Khi có TLS, **SslHandler** giải mã ciphertext thành plaintext ByteBuf trước khi custom frame decoder hiểu giao thức ứng dụng. Đọc **getInt(0)** trên ciphertext không phải cách lấy length field plaintext; phải parse đúng **sau TLS decrypt**, đúng offset của payload và đúng frame format. TCP connect thành công cũng không đồng nghĩa TLS handshake hoàn tất.

### UDP

UDP thường được Netty biểu diễn thành **DatagramPacket** với **content() là ByteBuf**. Datagram được nhận có ranh giới riêng, nhưng payload vẫn có thể là một cấu trúc nhị phân với header/field; khi parse, quy tắc chỉ mục của **ByteBuf** hoàn toàn giống TCP. Khác biệt là không cần TCP stream framing chỉ để phân biệt hai datagram độc lập.

### Backpressure

Khi ứng dụng nhận payload quá nhanh hoặc tạo outbound quá nhanh, việc tăng capacity hoặc giữ nhiều ByteBuf có thể làm memory tăng. **AUTO_READ**, **Channel.isWritable()**, **WriteBufferWaterMark** và queue có giới hạn điều tiết tải ở các tầng khác nhau; không dùng thao tác tăng writerIndex để “bỏ qua” việc kiểm tra giới hạn. Parser phải từ chối length quá lớn sớm, không đợi tích lũy hàng GB mới phát hiện.

## 17. Bài tập thực hành

### Bài tập A — Tính chỉ mục bằng tay

Buffer capacity=12, ban đầu reader=writer=0. Lần lượt gọi:

~~~java
buf.writeInt(0x01020304);
buf.getUnsignedShort(1);
buf.readUnsignedByte();
buf.setByte(2, 0x7F);
buf.writeShort(0x5566);
~~~

Tính readerIndex/writerIndex/readableBytes sau từng bước. Giá trị của **getUnsignedShort(1)** là gì? Sau setByte, những byte nào có thể đọc tiếp?

### Bài tập B — Sửa frame encoder sai

Cho code:

~~~java
int header = buf.writerIndex();
buf.writeInt(0);
buf.writeBytes(payload);
buf.writeInt(payload.length); // Lỗi ở đâu?
~~~

Hãy sửa bằng **setInt(header, payload.length)**. Giải thích vì sao writerIndex của frame hợp lệ phải bằng **4 + payload.length** nếu buffer bắt đầu từ writerIndex=0.

### Bài tập C — Parser nhận thiếu dữ liệu

Đổi decoder mục 10 để nhận frame bị chia thành bốn lần, trong đó hai lần đầu chưa đủ header. Chứng minh readerIndex không tăng ở những lần thiếu; khi đủ frame, kiểm tra chỉ có **một message** phát ra.

### Bài tập D — So sánh slice và copy

Tạo ByteBuf chứa \`ABCDE\`, đọc \`readSlice(2)\`, rồi tạo \`copy\` của vùng còn lại. Thay một byte trong buffer gốc, kiểm tra slice và copy phản ánh thay đổi khác nhau thế nào. Giải thích tại sao view không được giữ sau khi parent bị release nếu chưa có retain.

### Bài tập E — Overload có hai ByteBuf

Cho **src** có readerIndex=2, writerIndex=8 và **dst** rỗng. So sánh **dst.writeBytes(src)** với overload dùng srcIndex/length cố định. Đo readerIndex của src và writerIndex của dst trước/sau, giải thích vì sao câu “write chỉ làm tăng writerIndex” chưa nói hết hành vi khi có buffer nguồn.

### Bài tập F — Chống độ dài bất thường

Cho client gửi length field bằng **0x7FFFFFFF**. Thiết kế phản ứng của decoder khi **MAX_PAYLOAD=1024**: không cấp phát bộ nhớ theo length, không tăng readerIndex tùy tiện, phát lỗi giao thức và đóng/loại bỏ theo chính sách.

### Câu hỏi tự kiểm tra

1. Bất biến giữa readerIndex, writerIndex và capacity là gì?
2. getByte(0) còn nhìn offset 0 sau khi readerIndex đã tăng lên 5 không?
3. setInt(0, n) có tăng writerIndex thêm 4 không?
4. readInt và getInt(readerIndex) khác nhau thế nào?
5. Vì sao readInt có thể lỗi khi capacity còn 100 byte nhưng readableBytes chỉ bằng 2?
6. writeInt ghi ở offset nào? Nó có chắc mở rộng capacity khi cần không?
7. clear() có xóa dữ liệu vật lý không?
8. Có thể setByte ở offset lớn hơn writerIndex nhưng nhỏ hơn capacity không? Việc này làm vùng đó readable chưa?
9. Vì sao decoder length-prefixed nên xem trước header bằng getInt?
10. readRetainedSlice khác readSlice ở ownership như thế nào?
11. Vì sao một lần TCP read có thể tạo nhiều message hoặc chưa tạo message nào?
12. Khi getBytes/setBytes có thêm tham số ByteBuf nguồn/đích, chỉ mục của buffer kia có thể thay đổi không?
13. Tại sao test đọc ByteBuf từ EmbeddedChannel phải release?
14. ReaderIndex/writerIndex có liên quan trực tiếp tới ChannelFuture write success không?

**Tiêu chí hoàn thành:** Người học dự đoán đúng tác động chỉ mục của get/set/read/write, biết dùng **getInt để peek** và **setInt để patch** mà không làm lệch vùng dữ liệu, xây được decoder xử lý TCP frame chia nhỏ, test bằng **EmbeddedChannel**, quản lý ownership và không dựa vào capacity như thước đo readable data.

## 18. Tài liệu tra cứu

- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — readerIndex, writerIndex, get/set/read/write, capacity và index helpers.
- **Netty 4.1 — ByteBuf API readRetainedSlice:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html#readRetainedSlice-int- — view và ownership.
- **Netty 4.1 — Unpooled:** https://netty.io/4.1/api/io/netty/buffer/Unpooled.html — tạo/wrap ByteBuf.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — tích lũy byte và decode từng phần.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — framing TCP nhị phân.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử decoder không cần socket.
- **Netty 4.1 — ReferenceCountUtil:** https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html — quy tắc release và retain.
