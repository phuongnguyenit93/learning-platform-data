# slice, duplicate và bộ nhớ dùng chung

> **Chương:** ByteBuf  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Tạo các view của ByteBuf không sao chép dữ liệu, phân biệt vùng nhớ chia sẻ với chỉ số đọc/ghi độc lập, và quản lý reference counting khi chuyển quyền sở hữu.

Trong Netty, một thông điệp mạng thường đi qua nhiều lớp: transport nhận byte, decoder tách frame, handler đọc field, encoder tạo phản hồi rồi Channel ghi dữ liệu ra socket. Nếu cứ sao chép toàn bộ byte tại mỗi bước, ứng dụng có thể tốn bộ nhớ và CPU. Đó là lý do **ByteBuf** cung cấp các thao tác tạo *view* như **slice()** và **duplicate()**: tạo góc nhìn khác trên cùng dữ liệu, thường không sao chép các byte bên dưới.

Tuy nhiên, “không sao chép” kéo theo hai ràng buộc lớn. Thứ nhất, **thay đổi nội dung qua một view có thể làm thay đổi nội dung nhìn thấy qua các view khác**. Thứ hai, **view không được quyền tồn tại lâu hơn vùng nhớ mà nó tham chiếu**, trừ khi có quyền sở hữu reference-counted phù hợp. Nhiều lỗi **IllegalReferenceCountException**, memory leak hoặc dữ liệu bị sửa bất ngờ bắt nguồn từ việc nhầm hai điều này.

Bài thuộc module **RUNTIME_NETWORK_ENGINE_NETTY** (client/server bất đồng bộ với EventLoop, Channel, pipeline handler, codec, TCP/UDP). Kỹ năng chọn slice/duplicate/copy còn quyết định cách xử lý **ByteBuf và reference counting**, **backpressure**, **TLS**, làm việc ngoài EventLoop và kiểm thử bằng **EmbeddedChannel**.

**Kết quả học tập:**

1. Giải thích cách **readerIndex, writerIndex, capacity** tương tác với dữ liệu dùng chung.
2. Phân biệt **slice()**, **duplicate()**, **readSlice()**, **copy()** và các biến thể **retained**.
3. Dự đoán view nào nhìn thấy thay đổi nội dung từ một view khác; chỉ số nào thay đổi độc lập.
4. Chọn đúng API khi decoder phát frame, khi handler echo, hoặc khi giữ dữ liệu để xử lý bất đồng bộ.
5. Thiết kế quyền sở hữu rõ ràng để tránh double release, use-after-release và giữ một vùng nhớ lớn quá lâu.

## 1. Nhắc lại cấu trúc của ByteBuf

ByteBuf là lớp trừu tượng bộ đệm byte của Netty, có thể sử dụng bộ nhớ heap hoặc direct, pooled hoặc unpooled tùy allocator và triển khai. Khác với chỉ một mảng byte thô, ByteBuf theo dõi **vùng nhớ**, **capacity** và các chỉ số:

- **readerIndex**: vị trí bắt đầu đọc tương đối hiện tại.
- **writerIndex**: vị trí kết thúc phần đã ghi; khi đọc tuần tự không được vượt quá giá trị này.
- **capacity**: số byte mà buffer hiện có thể chứa theo view; không nhất thiết bằng số byte đã có dữ liệu hợp lệ.
- **maxCapacity**: giới hạn tăng capacity của buffer theo loại triển khai.
- **readableBytes() = writerIndex - readerIndex**.
- **writableBytes() = capacity - writerIndex**.

~~~text
ByteBuf với capacity = 12
         0       3           8          12
         |-------|-----------|-----------|
         | đọc   | còn đọc   | chưa ghi   |
         |-------|-----------|-----------|
                 ^           ^
             readerIndex  writerIndex

readableBytes = 8 - 3 = 5
writableBytes = 12 - 8 = 4
~~~

Các API liên quan đến chỉ số:

| API | Đọc/ghi byte tại đâu? | Có thay chỉ số? |
| --- | --- | --- |
| **getByte(i)** | Đọc byte ở offset tuyệt đối tương đối với *view hiện tại* | Không |
| **setByte(i, value)** | Ghi byte ở offset tuyệt đối tương đối với view hiện tại | Không |
| **readByte()** | Đọc tại readerIndex hiện tại | Tăng readerIndex |
| **writeByte(value)** | Ghi tại writerIndex hiện tại | Tăng writerIndex |
| **readerIndex(i)** | Đặt vị trí đọc | Có |
| **writerIndex(i)** | Đặt vị trí ghi | Có |

**Quan trọng:** “offset tuyệt đối” trong API **getByte(index)** nghĩa là offset trong chính ByteBuf đang dùng, không nhất thiết là địa chỉ byte từ đầu buffer gốc. Đối với slice, index 0 của view có thể tương ứng với index 5 của parent.

### Tình huống ví dụ

~~~java
ByteBuf original = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    // readerIndex = 0; writerIndex = 8; readableBytes = 8.
    original.readByte(); // Đọc 'A', readerIndex = 1.
    assert original.readerIndex() == 1;
    assert original.writerIndex() == 8;
} finally {
    original.release();
}
~~~

**Unpooled.copiedBuffer** cấp phát một ByteBuf sở hữu dữ liệu của nó; sau khi dùng xong, ví dụ release buffer trong finally. Ở phần còn lại, bạn sẽ thấy **view không tự động sở hữu một bản sao** của vùng nhớ đó.

## 2. slice(): chỉ một phần vùng nhớ, không copy dữ liệu

**slice(int index, int length)** tạo một ByteBuf mới đại diện cho **một khoảng liên tục của buffer gốc**. Về mặt byte, đó là một *view* trên cùng vùng nhớ, không phải bản sao.

~~~text
Parent bytes:
index:    0 1 2 3 4 5 6 7
data:     A B C D E F G H
                |-----|
slice(2, 4):    C D E F

Slice index:    0 1 2 3
Parent index:   2 3 4 5
~~~

**Các tính chất:**

1. **slice(2, 4)** có capacity bằng **4**, thấy byte gốc ở offset **2..5**.
2. **readerIndex của slice = 0, writerIndex = 4** với view vừa tạo.
3. **readerIndex/writerIndex của parent không bị thay đổi** chỉ vì tạo slice.
4. **slice có chỉ số riêng**; đọc trên slice không kéo readerIndex của parent đi theo.
5. **Nội dung được chia sẻ**; **slice.setByte(0, 'x')** làm parent nhìn thấy 'x' tại index 2 và ngược lại.
6. **slice() không gọi retain()** và không tăng reference count cho một owner mới. Nếu parent bị release hoàn toàn, slice thường không còn hợp lệ.

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    ByteBuf part = parent.slice(2, 4); // CDEF.
    assert part.capacity() == 4;
    assert part.readerIndex() == 0;
    assert part.writerIndex() == 4;

    part.setByte(0, (byte) 'x');
    assert parent.getByte(2) == (byte) 'x';

    part.readByte();
    assert part.readerIndex() == 1;
    assert parent.readerIndex() == 0;
} finally {
    parent.release(); // part không có ownership retained riêng.
}
~~~

### slice() không tham số

**buf.slice()** tạo view của **phần còn đọc được**: từ **buf.readerIndex()** với độ dài **buf.readableBytes()**. Nó **không** tự tăng readerIndex của buf và không tăng reference count.

~~~java
// parent chứa ABCDEFGH; đã đọc 2 byte nên readerIndex = 2.
ByteBuf remaining = parent.slice();  // view "CDEFGH".
assert remaining.readerIndex() == 0;
assert remaining.readableBytes() == 6;
assert parent.readerIndex() == 2;    // Không bị thay đổi.
~~~

Trong cả hai dạng slice, **vùng nhớ được dùng chung nhưng index trên view độc lập**. Khi cần giữ view sau callback mà parent có thể bị release, không dùng slice thường theo kiểu “tạo rồi lưu lại”: xem các biến thể retained ở mục 6.

### Slice không phải một buffer tự tăng kích thước theo parent

Kích thước vùng hiển thị của slice được cố định theo khoảng đã chọn. Một **slice(2,4)** không thể tự truy cập byte index 6 chỉ vì parent có capacity lớn hơn; **slice.getByte(4)** vượt giới hạn view.

Không nên dựa vào việc thay đổi capacity/reallocate parent trong khi các view còn sống. View có thể dựa trên vùng nhớ hoặc cấu trúc buffer cũ; hãy thiết kế vòng đời sao cho vùng nền không bị giải phóng hoặc tái sử dụng trước khi các view hoàn tất.

## 3. duplicate(): toàn bộ vùng nhớ, chỉ số riêng

**duplicate()** tạo một view trên **toàn bộ vùng có thể truy cập của ByteBuf gốc**, thay vì chỉ một đoạn. Giá trị **readerIndex** và **writerIndex** ban đầu của duplicate tương ứng với parent tại thời điểm tạo view, nhưng **được theo dõi độc lập từ đó**.

~~~text
Parent:    capacity 8, readerIndex 2, writerIndex 8
           A B C D E F G H
               ^           ^
            reader         writer

Duplicate khi tạo:
           A B C D E F G H   (chung byte và vùng nhớ)
               ^           ^
            reader         writer

Sau duplicate.readByte():
  Duplicate.readerIndex = 3
  Parent.readerIndex    = 2
~~~

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    parent.readerIndex(2);
    ByteBuf dup = parent.duplicate();

    assert dup.capacity() == parent.capacity();
    assert dup.readerIndex() == 2;
    assert dup.writerIndex() == 8;

    dup.readByte(); // Đọc 'C'.
    assert dup.readerIndex() == 3;
    assert parent.readerIndex() == 2;

    dup.setByte(4, (byte) 'x');
    assert parent.getByte(4) == (byte) 'x';
} finally {
    parent.release(); // dup() không tự retain.
}
~~~

**duplicate() không gọi retain()** và không làm reference count tăng. Parent và duplicate có **nội dung dùng chung**; đánh dấu reader/writer độc lập không có nghĩa có hai bản copy dữ liệu.

### Không nhầm duplicate với clone/deep copy

Các thao tác này trả về những thứ khác nhau:

~~~text
duplicate()  = view toàn vùng, chung byte, index riêng, không retain
copy()       = vùng byte mới, độc lập cả nội dung lẫn reference count
~~~

Nếu muốn một snapshot bất biến về mặt dữ liệu trước khi chuyển tới thread nghiệp vụ khác, **duplicate() không đáp ứng**: thread khác có thể sửa dữ liệu chung. Cân nhắc **copy()**, tạo byte[] độc lập, hoặc bàn giao quyền sở hữu và bảo đảm không bên nào sửa đồng thời.

## 4. readSlice và readRetainedSlice: vừa tạo view vừa dịch readerIndex

Tên **readSlice(int length)** dễ bị nhầm với **slice(index, length)**. Cả hai cùng tạo view trên một đoạn byte không copy, nhưng **readSlice** còn **tăng readerIndex của buffer nguồn**.

~~~text
Input:  A B C D E F G H
        ^               ^
     reader=0        writer=8

readSlice(3) trả view "ABC"
        Parent readerIndex = 3

readSlice(2) tiếp theo trả view "DE"
        Parent readerIndex = 5
~~~

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    ByteBuf first = parent.readSlice(3); // ABC
    ByteBuf second = parent.readSlice(2); // DE

    assert parent.readerIndex() == 5;
    assert first.readerIndex() == 0;
    assert second.readerIndex() == 0;
    assert first.readableBytes() == 3;
    assert second.readableBytes() == 2;

    // Chỉ dùng các view trong khi parent còn sống.
} finally {
    parent.release();
}
~~~

**So sánh nhanh:**

| Phương thức | Parent readerIndex | View index ban đầu | Reference count |
| --- | --- | --- | --- |
| **slice(index, length)** | Không đổi | 0..length | Không tăng |
| **slice()** | Không đổi | 0..readableBytes | Không tăng |
| **duplicate()** | Không đổi | Sao chép vị trí read/write ban đầu | Không tăng |
| **readSlice(length)** | Tăng length | 0..length | Không tăng |
| **readRetainedSlice(length)** | Tăng length | 0..length | Retain cho view |
| **retainedSlice(index, length)** | Không đổi | 0..length | Retain cho view |
| **retainedDuplicate()** | Không đổi | Sao chép vị trí read/write ban đầu | Retain cho view |
| **copy()** | Không đổi | Chỉ số của bản copy độc lập | Cấp phát vùng nhớ mới |

Các API **readSlice/readRetainedSlice** chỉ hợp lệ khi **length <= readableBytes()**. Một phương thức get/slice theo index lại xét giới hạn vị trí trong buffer; **đừng coi mọi byte nằm trong capacity đều là thông điệp đã được ghi**. Parser giao thức phải kiểm tra số byte đọc được và độ dài hợp lệ trước khi tạo view.

### readBytes(length) khác readSlice(length)

**readBytes(int length)** tạo một **ByteBuf mới chứa bản copy** của các byte đã đọc và dịch readerIndex, còn **readSlice(int length)** dịch readerIndex nhưng trả về view dùng chung vùng nhớ. Cả hai có thể cần giải phóng theo các quy tắc ownership khác nhau:

- Buffer do **readBytes** trả về sở hữu vùng nhớ riêng và phải release khi không còn dùng.
- View do **readSlice** trả về không tự tăng refCnt; đừng release cả parent và view như hai owner độc lập.
- Nếu cần vừa tiêu thụ byte ở parent vừa chuyển view cho downstream, dùng **readRetainedSlice** hoặc **readSlice(...).retain()** theo đúng ownership.

## 5. copy(): tách dữ liệu thật sự khi cần độc lập

**copy()** và **copy(index, length)** trả về một ByteBuf mới với dữ liệu được **sao chép**, không chia sẻ các byte với parent. Việc sửa dữ liệu trên copy không làm thay đổi parent và ngược lại.

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
ByteBuf copied = parent.copy(2, 4); // CDEF, vùng nhớ riêng.
try {
    copied.setByte(0, (byte) 'x'); // xDEF.
    assert parent.getByte(2) == (byte) 'C';

    parent.setByte(3, (byte) 'y'); // Parent = ABCyEFGH.
    assert copied.getByte(1) == (byte) 'D';
} finally {
    copied.release();
    parent.release();
}
~~~

**copy()** tốn chi phí phân bổ buffer mới và sao chép byte, nhưng hữu ích khi:

- Dữ liệu sẽ tồn tại lâu hơn vòng đời buffer gốc.
- Cần đưa dữ liệu sang thread khác trong khi parent vẫn được sửa hoặc tái sử dụng.
- Muốn giữ chỉ một frame nhỏ từ một vùng nhớ lớn mà không giữ toàn bộ vùng đó còn sống.
- Cần snapshot trước khi hash, ký số, mã hóa hoặc lưu cache bất biến.
- Muốn đơn giản hóa quyền sở hữu giữa các subsystem.

**copy() không tự biến ByteBuf thành immutable**: người nhận vẫn có thể sửa copy; nó chỉ độc lập về vùng dữ liệu so với parent. Nếu yêu cầu bất biến thực sự, dùng DTO immutable, byte[] không để lộ quyền sửa, hoặc thiết kế rõ đối tượng sở hữu duy nhất.

## 6. Biến thể retained: quyền sống sót sau khi parent được release

Các phương thức **slice()**, **duplicate()** và **readSlice()** không tự tăng reference count. Nếu buffer nguồn được release hoàn toàn, view chưa retain có thể trỏ vào vùng nhớ đã bị thu hồi hoặc tái sử dụng.

Khi cần **chuyển view ra ngoài phạm vi sở hữu ban đầu**, sử dụng một trong các API:

- **retainedSlice()** hoặc **retainedSlice(index, length)**.
- **retainedDuplicate()**.
- **readRetainedSlice(length)**.
- Hoặc **slice(...).retain()**, **duplicate().retain()** nếu cần, nhưng các biến thể retained là cách biểu đạt rõ ràng hơn và có thể tối ưu số object trung gian.

~~~text
Ban đầu:
  Parent owns buffer                 refCount đủ cho 1 owner

Tạo retainedSlice:
  Parent + retained view             thêm 1 quyền giữ dữ liệu

Owner parent kết thúc:
  Parent.release()                   view vẫn sở hữu dữ liệu hợp lệ

Owner view kết thúc:
  retainedView.release()             quyền giữ cuối được trả
~~~

**Lưu ý kỹ thuật:** Cơ chế đếm tham chiếu cụ thể của derived ByteBuf có thể khác giữa pooled và unpooled implementation; một retained derived buffer có thể được triển khai với **reference count riêng** và giữ parent ở bên dưới. Vì vậy không suy diễn từ một con số **view.refCnt()** rằng parent và view là hai vùng nhớ khác nhau. Hợp đồng quan trọng là **retained view có quyền giữ nội dung còn sống cho đến khi chính nó được release**.

### Ví dụ giữ slice sau khi parent không còn sở hữu buffer

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
ByteBuf retained = null;

try {
    retained = parent.retainedSlice(2, 4); // CDEF.
} finally {
    parent.release(); // Trả quyền sở hữu ban đầu.
}

try {
    // Vùng byte vẫn hợp lệ vì retained view còn ownership.
    assert "CDEF".equals(
        retained.toString(StandardCharsets.US_ASCII));
} finally {
    retained.release(); // Trả quyền giữ cuối.
}
~~~

Ví dụ này minh họa một lượt release đúng owner. Trong ứng dụng có thể có nhiều retained view, queue outbound, decoder và task async, tất cả phải được release hoặc chuyển quyền sở hữu rõ ràng; **không release parent và các view chưa-retain như thể chúng là những bản sao độc lập**.

### Một lát cắt nhỏ vẫn có thể giữ cả vùng nhớ lớn

Retained slice dài **32 byte** của một parent dài **10 MiB** không có nghĩa bộ nhớ thực tế tiêu thụ chỉ còn 32 byte. View có thể tiếp tục **giữ toàn bộ vùng backing storage/chunk liên quan** tồn tại cho đến khi reference cuối được giải phóng.

Đó là đánh đổi của “zero-copy”:

- Truyền frame nhỏ trong phạm vi pipeline ngắn hạn → **retainedSlice** thường hữu ích.
- Lưu frame nhỏ vào cache kéo dài nhiều phút, còn parent rất lớn → **copy()** thường hợp lý hơn dù có một lần cấp phát/sao chép.
- Giữ payload không giới hạn khi client đọc chậm → cả view lẫn copy đều có thể gây áp lực bộ nhớ; phải có **backpressure** và quota.
## 7. Chương trình Java đầy đủ: quan sát sự khác nhau

Ví dụ này dùng các API Netty thuộc nhánh **4.1.x**. Nó tạo parent, slice, duplicate và copy rồi lần lượt thay đổi dữ liệu/chỉ số để chứng minh cái gì được chia sẻ, cái gì không. Chạy với dependency Netty phù hợp như **io.netty:netty-buffer** và các dependency transitives đồng phiên bản.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class ByteBufViewsDemo {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ByteBuf original = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        ByteBuf copied = null;

        try {
            ByteBuf slice = original.slice(2, 4);  // CDEF.
            ByteBuf duplicate = original.duplicate(); // ABCDEFGH.
            copied = original.copy(2, 4);         // CDEF, độc lập.

            System.out.println("Original: " +
                original.toString(StandardCharsets.US_ASCII));
            System.out.println("Slice: " +
                slice.toString(StandardCharsets.US_ASCII));
            System.out.println("Duplicate: " +
                duplicate.toString(StandardCharsets.US_ASCII));
            System.out.println("Copy: " +
                copied.toString(StandardCharsets.US_ASCII));

            check(slice.capacity() == 4,
                "Slice phải giới hạn vùng nhìn thấy");
            check(duplicate.capacity() == original.capacity(),
                "Duplicate phải nhìn thấy toàn vùng parent");

            // Dữ liệu sửa ở slice cũng đổi trong original/duplicate.
            slice.setByte(0, (byte) 'x');
            check(original.getByte(2) == (byte) 'x',
                "Original phải thấy thay đổi từ slice");
            check(duplicate.getByte(2) == (byte) 'x',
                "Duplicate phải thấy thay đổi từ slice");
            check(copied.getByte(0) == (byte) 'C',
                "Copy phải giữ dữ liệu ban đầu");

            // Chỉ số đọc là độc lập, không chạy cùng nhau.
            slice.readByte();
            check(slice.readerIndex() == 1, "Slice readerIndex tăng");
            check(original.readerIndex() == 0,
                "Original readerIndex không đổi");

            duplicate.readerIndex(2);
            check(duplicate.readerIndex() == 2,
                "Duplicate readerIndex được thay đổi riêng");
            check(original.readerIndex() == 0,
                "Original readerIndex vẫn không đổi");

            // Ghi qua original phản ánh ngược lại trên slice.
            original.setByte(3, (byte) 'y');
            check(slice.getByte(1) == (byte) 'y',
                "Slice phải thấy thay đổi từ original");
            check(copied.getByte(1) == (byte) 'D',
                "Copy không thấy thay đổi từ original");

            System.out.println("All assertions passed.");
        } finally {
            if (copied != null) {
                copied.release(); // Copy có ownership độc lập.
            }
            original.release(); // Slice và duplicate KHÔNG tự retain.
        }
    }
}
~~~

**Giải thích thao tác cleanup:** Chỉ gọi **release()** đối với **copied** và **original**. Trong ví dụ này, slice và duplicate được dùng **trong khi original còn sống**, và chưa được retain; do đó **không release thêm từng view**. Nếu bạn gọi **slice.release()** rồi vẫn gọi **original.release()**, có thể vô tình trừ reference count hai lần cho cùng backing memory.

**Phân biệt dữ liệu với cursor:** Sau **slice.readByte()**, giá trị **slice.readerIndex()** tăng từ 0 lên 1, nhưng những byte mà slice có thể thấy vẫn nằm trên cùng backing storage; việc đổi cursor không phải thao tác copy dữ liệu.

## 8. Vì sao decoder thường cần readRetainedSlice?

**ByteToMessageDecoder** nhận các ByteBuf inbound có thể chứa một phần frame, nhiều frame, hoặc nhiều mảnh đến ở các lần đọc khác nhau. Decoder thường ghép byte vào một **cumulation buffer** và phát một hoặc nhiều message về phía downstream.

Khi decoder đã tiêu thụ toàn bộ cumulation, Netty có thể **release buffer nguồn**. Vì vậy nếu phát một **readSlice() không retained** cho handler sau, view có thể mất hiệu lực khi decoder giải phóng parent. Đây là lỗi lifetime rất thường gặp.

### Sai: trả view không có ownership

~~~java
// SAI: view phụ thuộc vào lifetime của ByteBuf cumulation.
// Đây là phần của ByteToMessageDecoder, không phải class đầy đủ.
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in, List<Object> out) {
    if (in.readableBytes() < 4) {
        return;
    }

    out.add(in.readSlice(4)); // Không giữ thêm ref count.
}
~~~

Khi caller/decoder tiến hành release cumulation, downstream có thể nhận một view đã không còn hợp lệ. Lỗi có thể xuất hiện dưới dạng **IllegalReferenceCountException**, hoặc dữ liệu không còn đáng tin cậy khi vùng nhớ được tái sử dụng.

### Đúng: readRetainedSlice chuyển ownership cho downstream

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;

import java.util.List;

public final class Fixed4Decoder extends ByteToMessageDecoder {
    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 4) {
            return; // Chờ đủ một frame 4 byte.
        }

        // Dịch readerIndex của in và giữ vùng byte cho downstream.
        out.add(in.readRetainedSlice(4));
    }
}
~~~

Ở đây **ByteToMessageDecoder** là owner của cumulation còn phần **ByteBuf frame** được đưa vào out là một retained view dành cho downstream. Các handler tiếp theo phải **consume/release** hoặc **forward** nó đúng hợp đồng.

### Đừng tự release cumulation của decoder

Bên trong **decode(...)**, ByteToMessageDecoder quản lý đầu vào. Bạn **không tự gọi in.release()** trừ khi đang thực hiện một API/hợp đồng chuyên biệt nói rõ điều đó. Nếu release thủ công, decoder có thể tiếp tục sử dụng vùng nhớ đã hết reference hoặc release thêm lần nữa.

**Độ dài frame 4 byte ở ví dụ là cố định để minh họa.** Với giao thức length-prefix, phải kiểm tra số byte để đọc header, tính hợp lệ của length, giới hạn kích thước tối đa rồi mới readRetainedSlice(payloadLength). Nếu attacker gửi length rất lớn hoặc không hợp lệ, không được cấp phát hoặc giữ queue vô hạn để chờ.

## 9. Echo và outbound: retainedDuplicate để bàn giao vùng nhớ

Với **SimpleChannelInboundHandler<ByteBuf>**, mặc định handler **autoRelease** message sau khi **channelRead0** kết thúc. Nếu muốn echo lại cùng nội dung mà không copy byte, không thể chuyển raw msg outbound rồi để handler tự release reference vốn đã được chuyển đi: đường gửi có thể truy cập buffer đã release hoặc xảy ra double release.

Sử dụng **retainedDuplicate()** để tạo một view có ownership outbound:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        // Outbound có quyền giữ riêng. frame gốc vẫn auto-release.
        ByteBuf outbound = frame.retainedDuplicate();

        // Từ đây outbound thuộc đường ghi Netty.
        ctx.writeAndFlush(outbound)
           .addListener((ChannelFutureListener) future -> {
               if (!future.isSuccess()) {
                   System.err.println("Write failed: " + future.cause());
                   future.channel().close();
               }
           });
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Pipeline error: " + cause);
        ctx.close();
    }
}
~~~

**Không gọi outbound.release() trong listener trên**: khi message đã được Netty chấp nhận vào outbound pipeline, ownership được bàn giao; Netty và handler tương ứng phải xử lý reference theo contract, kể cả lúc ghi thất bại. Release thêm từ mã caller thường dẫn đến double release. Nếu một custom outbound handler chủ động chặn message, chính handler đó phải release nó và hoàn tất promise bằng failure.

Dù **retainedDuplicate** không copy byte, nó vẫn dùng chung vùng dữ liệu. Sau khi phát outbound, **không chỉnh sửa frame hoặc vùng backing storage** cho đến khi những owner liên quan hoàn thành. Gửi dữ liệu chưa ổn định có thể khiến peer nhận byte khác với nội dung mong đợi.

### Tại sao duplicate thay vì slice?

Nếu frame chứa đúng payload cần echo, cả **retainedSlice()** (của readable bytes) và **retainedDuplicate()** có thể phù hợp. Nhưng chúng khác nhau về vùng nhìn thấy và vị trí cursor:

- **retainedDuplicate()** giữ view trên toàn capacity của frame, với readerIndex/writerIndex tương ứng tại thời điểm gọi.
- **retainedSlice()** tạo view mới của **phần còn đọc được**, bắt đầu readerIndex = 0, writerIndex = readableBytes.
- **retainedSlice(index,length)** dùng khi chỉ gửi một đoạn byte cụ thể, chẳng hạn payload bỏ header.
- **copy()** dùng khi muốn tách nội dung khỏi vùng nhớ cha, chấp nhận thêm một lần copy.

Để tránh gửi thêm header hoặc byte không thuộc thông điệp, hãy xác định rõ đoạn readable cần gửi; đừng chọn duplicate chỉ vì tên giống “sao chép”.

## 10. Chương trình Netty TCP đầy đủ dùng retained frame

Từ **Fixed4Decoder** và **EchoFrameHandler** ở trên, ta xây dựng một TCP echo server với frame cố định **4 byte**. Đây là ví dụ học tập về ownership; một giao thức sản phẩm thường cần framing có length-prefix, timeout, TLS và bảo vệ kích thước.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class RetainedFrameEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frame", new Fixed4Decoder())
                            .addLast("echo", new EchoFrameHandler());
                    }
                });

            // Chỉ main chờ Future của bind/close.
            Channel listening = bootstrap.bind("127.0.0.1", 8080)
                                         .sync().channel();
            System.out.println("4-byte echo: 127.0.0.1:8080");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Ba class **Fixed4Decoder**, **EchoFrameHandler** và **RetainedFrameEchoServer** là ba class Java riêng, có thể đặt trong cùng package. Cùng một phiên bản Netty 4.1.x nên được dùng cho **netty-buffer**, **netty-codec**, **netty-transport** và các module liên quan.

Nếu có netcat, thử kết nối bằng **nc 127.0.0.1 8080**. Gửi đúng 8 byte ASCII như **ABCDEFGH**, server sẽ trả về 8 byte đó dưới dạng **hai frame 4 byte**. Nếu chỉ gửi **ABC**, decoder sẽ giữ dữ liệu để chờ byte thứ tư; đây là hành vi của framing, không phải lỗi mạng.

**Luồng ownership:**

~~~mermaid
sequenceDiagram
    participant Kernel as TCP socket
    participant Decoder as Fixed4Decoder
    participant Echo as EchoFrameHandler
    participant Out as Outbound transport
    Kernel->>Decoder: ByteBuf inbound (có thể phân mảnh)
    Decoder->>Decoder: readRetainedSlice(4)
    Decoder->>Echo: retained frame
    Note over Decoder: Cumulation có thể được release
    Echo->>Echo: frame.retainedDuplicate()
    Echo->>Out: ctx.writeAndFlush(outbound)
    Note over Echo: Auto-release frame gốc
    Out-->>Echo: Write future completion
    Note over Out: Outbound buffer được release theo contract
~~~

Những chỗ ownership “đổi tay” mới là điểm quan trọng của zero-copy pipeline; không được nhầm **sự kiện callback** với **thời điểm một vùng nhớ đã an toàn để release**.

## 11. Chuyển view qua thread khác và backpressure

**EventLoop** của Netty có thể phục vụ nhiều Channel. Nếu handler cần xử lý file/DB blocking hoặc tác vụ CPU nặng, nên offload khỏi EventLoop. Nhưng việc giữ một ByteBuf làm dữ liệu của task khiến bài toán lifetime phức tạp hơn:

- Khi handler nhận frame, **SimpleChannelInboundHandler** có thể autoRelease nó ngay sau callback.
- Nếu worker cần dữ liệu sau callback, phải **retain view** hoặc **copy** trước lúc callback kết thúc.
- Nếu worker queue bị từ chối, nhánh submit phải **release view đã retain** vì ownership chưa được chuyển.
- Nếu worker nhận task, **worker phải release** trong finally, kể cả lỗi hoặc hủy.
- Không truy cập cùng vùng nhớ đồng thời từ nhiều thread với giả định reference count sẽ làm nó thread-safe.

### Ví dụ handler xử lý checksum trên pool có giới hạn

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class OffloadChecksumHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor workers; // Được server tạo và quản lý vòng đời.

    public OffloadChecksumHandler(Executor workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Giữ chỉ phần byte đọc được cho task chạy sau callback.
        ByteBuf ownedByWorker =
            msg.retainedSlice(msg.readerIndex(), msg.readableBytes());

        try {
            workers.execute(() -> {
                try {
                    long checksum = 0;
                    for (int i = ownedByWorker.readerIndex();
                         i < ownedByWorker.writerIndex(); i++) {
                        checksum += ownedByWorker.getUnsignedByte(i);
                    }
                    System.out.println("Checksum = " + checksum);
                } finally {
                    ownedByWorker.release(); // Worker trả ownership.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            ownedByWorker.release(); // Chưa submit, worker không sở hữu.
            ctx.close(); // Chính sách overload đơn giản cho ví dụ.
        }
        // msg gốc được SimpleChannelInboundHandler auto-release.
    }
}
~~~

Đoạn handler trên không tự tạo thread pool, cũng không shutdown executor chia sẻ trong **handlerRemoved**. Server tạo một **ThreadPoolExecutor có queue giới hạn** rồi quản lý nó khi shutdown, sau khi giải quyết các task pending.

**Lưu ý:** Nếu cùng lúc có hàng nghìn request, mỗi view retained có thể giữ backing memory đáng kể. Một pool có queue giới hạn chỉ là điều kiện cần; nên giới hạn số byte in-flight theo Channel, áp dụng timeout, và liên hệ **Channel.isWritable() / channelWritabilityChanged** với tốc độ tạo outbound. Việc chuyển view không ngăn vấn đề memory pressure.

### Khi nào nên copy sang byte[]?

Nếu tác vụ kéo dài, dữ liệu nhỏ nhưng backing storage lớn, hoặc nguồn vẫn bị các thread khác chỉnh sửa, sao chép thường dễ kiểm soát hơn:

~~~java
// Bên trong channelRead0; msg là ByteBuf còn sống trong callback.
byte[] snapshot = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), snapshot);

// Worker nhận byte[] độc lập; không cần retain ByteBuf nguồn.
// Vẫn cần giới hạn queue và số byte[] đang giữ.
workers.execute(() -> compute(snapshot));
~~~

**compute** là logic nghiệp vụ do ứng dụng cung cấp. Dữ liệu byte[] độc lập với lifecycle của ByteBuf, nhưng nếu code tiết lộ mảng cho nhiều thread cùng ghi, vẫn có thể xuất hiện data race; tính độc lập vùng nhớ không thay thế thiết kế bất biến.
## 12. Kiểm thử bằng JUnit 5 và EmbeddedChannel

Những khác biệt về nội dung, chỉ số và reference count nên được kiểm tra bằng **assertions** chứ không chỉ đọc log. **EmbeddedChannel** giúp thử một pipeline ByteBuf mà không mở cổng mạng thật; các phép thử đơn vị khác có thể dùng trực tiếp **Unpooled**.

### Kiểm tra slice, duplicate và copy

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufViewTest {
    @Test
    void contentIsSharedButIndicesAreIndependent() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        ByteBuf copy = null;

        try {
            ByteBuf slice = parent.slice(2, 4); // CDEF.
            ByteBuf duplicate = parent.duplicate();
            copy = parent.copy(2, 4);

            assertEquals(4, slice.capacity());
            assertEquals(0, slice.readerIndex());
            assertEquals(4, slice.writerIndex());
            assertEquals(0, duplicate.readerIndex());
            assertEquals(8, duplicate.writerIndex());

            slice.setByte(0, (byte) 'x');
            assertEquals((byte) 'x', parent.getByte(2));
            assertEquals((byte) 'x', duplicate.getByte(2));
            assertEquals((byte) 'C', copy.getByte(0));

            slice.readByte();
            assertEquals(1, slice.readerIndex());
            assertEquals(0, parent.readerIndex());

            duplicate.readerIndex(3);
            assertEquals(3, duplicate.readerIndex());
            assertEquals(0, parent.readerIndex());

            parent.setByte(3, (byte) 'y');
            assertEquals((byte) 'y', slice.getByte(1));
            assertEquals((byte) 'D', copy.getByte(1));
        } finally {
            if (copy != null) {
                copy.release();
            }
            parent.release(); // Non-retained slice/duplicate không release.
        }
    }

    @Test
    void readSliceMovesOnlyTheSourcesReaderIndex() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        try {
            ByteBuf first = parent.readSlice(3);
            ByteBuf second = parent.readSlice(2);

            assertEquals(5, parent.readerIndex());
            assertEquals("ABC",
                first.toString(StandardCharsets.US_ASCII));
            assertEquals("DE",
                second.toString(StandardCharsets.US_ASCII));
            assertEquals(0, first.readerIndex());
            assertEquals(0, second.readerIndex());
        } finally {
            parent.release();
        }
    }

    @Test
    void retainedSliceSurvivesTheOriginalOwnersRelease() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        ByteBuf retained = parent.retainedSlice(2, 4);

        // Owner gốc trả quyền sở hữu ngay, nhưng retained view còn sống.
        parent.release();
        try {
            assertEquals("CDEF",
                retained.toString(StandardCharsets.US_ASCII));
        } finally {
            retained.release();
        }
    }
}
~~~

Các test trên **không** dựa vào con số refCnt cố định của mọi derived implementation; chúng kiểm tra hành vi hợp đồng, lifetime và ownership. Với view không retained, mọi phép truy cập được thực hiện **trước khi parent.release()**.

### EmbeddedChannel kiểm tra decoder và outbound không copy

Sử dụng hai class **Fixed4Decoder** và **EchoFrameHandler** đã trình bày ở mục 8–9:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class RetainedFramePipelineTest {
    @Test
    void fragmentedInputProducesTwoValidOutboundFrames() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new Fixed4Decoder(),
            new EchoFrameHandler()
        );

        try {
            // Chưa đủ 4 byte, decoder giữ lại để đợi.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer(
                    "AB", StandardCharsets.US_ASCII)));
            assertNull(channel.readOutbound());

            // Cộng với "AB" thành hai frame: ABCD và EFGH.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer(
                    "CDEFGH", StandardCharsets.US_ASCII)));

            ByteBuf first = channel.readOutbound();
            ByteBuf second = channel.readOutbound();

            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("ABCD",
                    first.toString(StandardCharsets.US_ASCII));
                assertEquals("EFGH",
                    second.toString(StandardCharsets.US_ASCII));
            } finally {
                first.release();
                second.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            // Release những thông điệp còn nằm trong queue khi test kết thúc.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Vì sao hai lần writeInbound trả false?** Đầu vào được decoder gom lại, sau đó mỗi frame được **EchoFrameHandler** tiêu thụ; không có thông điệp nào được để lại trong **inbound queue** của EmbeddedChannel. Kết quả mà test cần khẳng định nằm ở **outbound queue**.

**Đường reference:**

1. Decoder giữ cumulation từ các lần đọc đến.
2. **readRetainedSlice(4)** phát một frame còn quyền giữ dữ liệu dù cumulation được Netty xử lý/release.
3. Echo handler tạo **retainedDuplicate** cho outbound.
4. SimpleChannelInboundHandler autoRelease frame đầu vào sau callback.
5. EmbeddedChannel giữ ByteBuf outbound; test nhận quyền sở hữu qua **readOutbound()** và **release()** sau khi assert.

Không gọi **first.release()** nếu trước đó chưa lấy quyền sở hữu first, và không release lại ByteBuf mà bạn đã gửi cho outbound path rồi. Khi dùng test có lỗi chủ đích, **finishAndReleaseAll()** giúp giải phóng message tồn trong queue, nhưng không thay thế việc dọn những reference mà test đã lấy ra.

### Test lifetime trên socket thật

EmbeddedChannel có thể xác nhận logic, nhưng không mô phỏng hoàn toàn các yếu tố I/O thực tế như fragmentation của TCP kernel, sự chậm của peer, direct buffer pooling, TLS handshake hoặc race giữa EventLoop và worker. Với integration test:

- Gửi frame qua TCP thật bằng nhiều lần ghi để kiểm tra decoder khi dữ liệu bị chia mảnh.
- Dùng ByteBuf direct/pooled và chạy tải đủ lâu để phát hiện leak không xuất hiện trong test ngắn.
- Mô phỏng peer đọc chậm để thấy sự tồn tại của outbound retained buffers và memory pressure.
- Đóng Channel trong khi worker đang giữ view để xác minh không double release hoặc dùng sau release.
- Nếu có TLS, bảo đảm handler không chỉnh sửa payload shared sau khi bàn giao cho **SslHandler**/transport.

## 13. Chọn API theo mục đích

| Nhu cầu | API thường phù hợp | Điều phải kiểm soát |
| --- | --- | --- |
| Đọc một subregion ngay trong callback, parent còn sống | **slice(index,length)** | Không giữ view sau parent release |
| Tạo view phần còn đọc được, không dịch cursor của parent | **slice()** | Vẫn dùng chung vùng nhớ |
| Tạo cursor độc lập để parse lại toàn bộ buffer | **duplicate()** | Không copy byte; không tự retain |
| Tiêu thụ N byte từ nguồn, xử lý ngay trong scope hiện tại | **readSlice(N)** | Dịch readerIndex parent, lifetime view ngắn |
| Decoder tiêu thụ N byte và chuyển frame cho downstream | **readRetainedSlice(N)** | Downstream nhận quyền sở hữu/release |
| Chuyển một subregion cho outbound hoặc worker async | **retainedSlice(i,N)** | Release ở owner cuối, tránh sửa shared content |
| Echo toàn bộ vùng readable, cần ownership outbound | **retainedDuplicate()** hoặc **retainedSlice()** | Tách ownership với autoRelease inbound |
| Lưu một frame nhỏ rất lâu, nguồn là buffer lớn | **copy(index,length)** | Trả chi phí copy và release copy riêng |
| Muốn phần còn đọc được thành bản copy độc lập | **copy()** | Không chia sẻ backing memory |
| Đọc N byte và lấy buffer mới độc lập, đồng thời dịch cursor nguồn | **readBytes(N)** | Release buffer mới, phân biệt với readSlice |
| Truyền dữ liệu qua threads có khả năng ghi đè nội dung | **copy()** hoặc immutable DTO | Đồng bộ và ownership rõ ràng |
| Tạo nhiều view chỉ để tính checksum đồng bộ | **slice/duplicate không retained** | Không release view, không thoát khỏi scope owner |
| Cần giữ view lâu hơn callback của SimpleChannelInboundHandler | **retainedSlice/retainedDuplicate** hoặc copy | Nhánh async luôn release / xử lý submit bị từ chối |

**Quy tắc chọn nhanh:** Hỏi ba câu: “Có cần **giữ dữ liệu** sau khi parent bị release không?”, “Có cần **độc lập nội dung** với parent không?”, “Có cần **dịch readerIndex của parent** không?”. Ba câu trả lời này thường đủ để chọn nhóm API thích hợp.

## 14. Các lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| **IllegalReferenceCountException** khi downstream dùng frame | Decoder phát readSlice không retained, rồi cumulation được release | Phát **readRetainedSlice** khi cần bàn giao ownership |
| Buffer gốc bị hỏng nội dung sau khi parser sửa header | Parser dùng slice/duplicate và tưởng có bản copy | Dùng **copy** hoặc không sửa shared content |
| parent.readerIndex bất ngờ đổi | Code gọi **readSlice** thay vì **slice** | Kiểm tra API và thời điểm dịch readerIndex |
| Một slice readerIndex thay đổi nhưng parent không đổi | Đây là hành vi đúng của view | Không trông đợi cursor chung |
| Outbound echo thất bại sau autoRelease | Handler chuyển msg không retain/copy | Dùng **retainedDuplicate** hoặc giải quyết ownership khác |
| Double release lúc ghi lỗi | Caller release lại ByteBuf đã giao outbound | Xác định lúc chuyển ownership và không release lặp |
| Direct memory liên tục tăng | Retained view/worker queue không release | Giới hạn queue, release trong finally, leak detection |
| Giữ 30 byte nhưng memory tăng mạnh | Retained slice giữ backing memory lớn | Dùng copy cho dữ liệu cần sống lâu |
| Data race, frame thay đổi khi worker đọc | Các view chung vùng byte bị sửa đồng thời | Chuyển quyền sở hữu đơn nhất hoặc snapshot độc lập |
| Slice ném IndexOutOfBoundsException | index/length vượt capacity của view, hoặc readSlice vượt readableBytes | Validate length và giới hạn protocol trước khi slice |
| Parser đọc byte không thuộc thông điệp | Slice dựa vào capacity thay vì writerIndex/readableBytes | Validate vùng byte đã ghi và length từ framing |
| Buffer lỗi sau khi parent tăng/giảm capacity | View dựa trên vùng backing có thể thay đổi/reallocate | Giữ layout ổn định khi view còn được sử dụng |
| Thread mới không xử lý được frame | Truyền non-retained view rồi callback nguồn autoRelease | Retain/copy trước khi submit; xử lý rejection |
| Mọi thứ đúng ở EmbeddedChannel nhưng lỗi dưới tải | Pooled/direct memory, EventLoop concurrency, backpressure, TLS | Bổ sung integration/load test và leak metrics |

### Bật leak detection có kiểm soát

Netty có công cụ phát hiện rò rỉ tài nguyên tham chiếu, đặc biệt hữu ích khi test nhánh exception, cancel hoặc thay pipeline. Có thể chạy test/điều tra với cấu hình JVM:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Các mức kiểm tra sâu hơn có chi phí, không nên bật chế độ tốn kém nhất vô điều kiện ở môi trường tải cao. API **ByteBuf.touch(hint)** có thể cung cấp gợi ý tại một số điểm bàn giao ownership để hỗ trợ báo cáo leak detector. Một báo cáo leak cần được phân tích theo nơi đã **retain** mà không có release tương ứng, không chỉ theo nơi đối tượng được cấp phát.

**Lưu ý:** Leak detector hỗ trợ tìm một nhóm lỗi reference counting; nó không thay thế việc xác minh nội dung shared bị sửa đồng thời, parser đọc quá giới hạn hoặc view nhỏ giữ vùng backing lớn lâu hơn dự kiến.

## 15. Bài thực hành và câu hỏi tự đánh giá

1. Với parent chứa **ABCDEFGH**, kết quả của **slice(2,4)** là gì? View có capacity, readerIndex và writerIndex ban đầu bằng bao nhiêu?
2. Tạo **duplicate()** khi parent.readerIndex = 3. Sau đó gọi **duplicate.readByte()**. Chỉ số của parent có thay đổi không? Nội dung vùng nhớ có được copy không?
3. Giải thích khác nhau giữa **slice()**, **slice(index,length)** và **readSlice(length)**. API nào dịch readerIndex của nguồn?
4. Một handler cần giữ 64 byte từ một ByteBuf 8 MiB trong 10 phút. Giữa **retainedSlice** và **copy**, lựa chọn nào có thể tiết kiệm bộ nhớ tổng thể hơn và vì sao?
5. Một **ByteToMessageDecoder** phát **out.add(in.readSlice(4))**, rồi Netty release cumulation. Bug lifetime có thể xuất hiện ở đâu? Sửa bằng API nào?
6. Dùng **SimpleChannelInboundHandler<ByteBuf>** để echo mà không sao chép byte. Vì sao **frame.retainedDuplicate()** thường là một đường đi hợp lệ hơn dùng raw frame với autoRelease?
7. Dựa vào ví dụ ở mục 7, đổi thứ tự gọi **slice.setByte** và **parent.copy**. Kết quả bản copy sẽ thay đổi thế nào? Vì sao?
8. Nếu hai worker thread dùng chung một retainedSlice và cùng setByte trên vùng nhớ, retain có làm tác vụ thread-safe không?
9. Nếu worker pool từ chối Runnable sau khi handler đã tạo **retainedSlice**, phía nào phải release view? Điều gì khác khi submit thành công?
10. Giải thích tại sao không được giải phóng **parent** và **non-retained slice** như hai reference được cấp phát riêng.
11. Viết JUnit test xác nhận **copy** không bị ảnh hưởng bởi thay đổi ở parent, trong khi slice và duplicate có thể nhìn thấy thay đổi.
12. Mô phỏng TCP nhận 2 byte rồi 6 byte qua EmbeddedChannel với Fixed4Decoder. Vì sao output là hai frame bốn byte dù input tới bằng hai phần không trùng ranh giới frame?
13. Với TLS, vì sao tạo view không copy byte ở decoder **không** chứng minh toàn bộ đường truyền đến socket là zero-copy?
14. Thiết kế một bảng ghi ownership cho pipeline gồm frame decoder, validator, executor nghiệp vụ và outbound encoder: ai sở hữu từng retained view, khi nào release, xử lý lỗi ra sao?
15. Hãy mô tả cách kiểm tra rò rỉ ByteBuf bằng leak detector, metric bộ nhớ direct và load test khi client đọc phản hồi chậm.

## 16. Tài liệu tham khảo

- [Netty 4.1 — ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): phương thức slice, duplicate, retained variants, readSlice, readRetainedSlice và copy.
- [Netty — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html): derived buffers, refCnt, retain/release và quyền sở hữu.
- [Netty 4.1 — ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html): tách frame từ luồng byte và lưu ý ownership của decoder.

Các mẫu trong bài dựa trên API của dòng Netty **4.1.x**; khi đưa vào dự án cụ thể, kiểm tra API và dependency đúng phiên bản đang sử dụng. Chưa coi một demo chạy được là bằng chứng về hiệu năng của hệ thống sản xuất.

**Ghi nhớ:** **slice()** tạo view của một đoạn, **duplicate()** tạo view toàn vùng, và cả hai **dùng chung byte nhưng có cursor riêng**. **readSlice()** còn dịch readerIndex của nguồn; **copy()** tách vùng nhớ thật sự. Non-retained view không có quyền giữ parent sống độc lập; khi chuyển qua handler, thread hoặc outbound để dùng sau callback, hãy chọn **retainedSlice/retainedDuplicate/readRetainedSlice** hay **copy** theo đúng hợp đồng. Zero-copy hiệu quả chỉ khi **vòng đời reference count, quyền sở hữu, thread safety và backpressure** đều được kiểm soát.
