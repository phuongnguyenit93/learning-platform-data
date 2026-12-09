# Quản lý position, limit và capacity của bộ đệm

Trong Java NIO, bộ đệm (buffer) là vùng chứa dữ liệu trung gian giữa ứng dụng và một nguồn hoặc đích I/O. Khi đọc tệp bằng **FileChannel**, dữ liệu được đưa vào **ByteBuffer**; khi ghi, ứng dụng đặt byte vào buffer rồi chuyển chúng xuống kênh. Để dùng buffer đúng, cần hiểu ba thuộc tính cốt lõi: **position**, **limit** và **capacity**.

Ba thuộc tính này xác định vùng dữ liệu có thể đọc hoặc ghi tại thời điểm hiện tại. Chúng thay đổi theo từng thao tác và tạo thành một chu trình chuyển đổi giữa chế độ ghi dữ liệu vào buffer và chế độ đọc dữ liệu ra khỏi buffer. Nếu gọi sai thứ tự các thao tác như **flip**, **clear** hoặc **compact**, ứng dụng có thể bỏ sót dữ liệu, đọc nhầm phần chưa được ghi hoặc ghi đè dữ liệu còn cần xử lý.

## 1. Buffer dùng để làm gì?

Buffer là một vùng nhớ chứa các phần tử cùng kiểu. Trong Java NIO, lớp **Buffer** định nghĩa trạng thái chung; các lớp cụ thể như **ByteBuffer**, **CharBuffer**, **IntBuffer**, **LongBuffer** và **DoubleBuffer** lưu các kiểu phần tử tương ứng.

Trong bài toán lưu trữ tệp, **ByteBuffer** được dùng thường xuyên vì dữ liệu trên tệp được đọc và ghi theo byte. Buffer giúp ứng dụng:

- Gom nhiều byte vào một vùng nhớ trước khi ghi xuống tệp.
- Đọc một phần dữ liệu vào RAM rồi phân tích hoặc chuyển đổi.
- Giữ lại phần dữ liệu chưa xử lý hết giữa hai lần đọc.
- Kết hợp với **FileChannel** để đọc ghi tuần tự hoặc tại một vị trí cụ thể trong tệp.

Có thể hình dung luồng dữ liệu như sau:

~~~mermaid
flowchart LR
    A["Tệp / FileChannel"] -->|read| B["ByteBuffer"]
    B --> C["Ứng dụng phân tích dữ liệu"]
    C --> B
    B -->|write| A
~~~

Buffer không tự biết nội dung là bản ghi, JSON, ảnh hay dữ liệu nén. Ứng dụng chịu trách nhiệm xác định ranh giới bản ghi và diễn giải byte theo định dạng đã chọn.

## 2. Ba thuộc tính position, limit và capacity

Mỗi buffer có ba thuộc tính trạng thái quan trọng:

- **capacity:** tổng số phần tử mà buffer có thể chứa. Với **ByteBuffer**, capacity được tính bằng byte. Giá trị này cố định sau khi buffer được tạo.
- **position:** vị trí của phần tử tiếp theo sẽ được đọc hoặc ghi. Khi đọc hoặc ghi phần tử, position thường tăng theo số phần tử đã xử lý.
- **limit:** ranh giới không được vượt qua trong chế độ hiện tại. Khi ghi, limit thường bằng capacity. Khi đọc, limit thường là vị trí ngay sau phần dữ liệu hợp lệ.

Ba thuộc tính luôn tuân theo bất biến:

\[
0 \leq position \leq limit \leq capacity
\]

Ví dụ buffer có capacity bằng 8:

~~~text
capacity = 8
position = 3
limit = 8

Chỉ số:      0   1   2   3   4   5   6   7
             [D] [D] [D] [ ] [ ] [ ] [ ] [ ]
                          ^
                       position

Vùng được phép ghi: position ... limit - 1
~~~

Ba byte đầu đã được ghi; position trỏ đến ô tiếp theo có thể ghi. Các ô còn lại chưa chứa dữ liệu hợp lệ do ứng dụng tạo ra.

### remaining và hasRemaining

Hai phương thức giúp xác định lượng dữ liệu còn có thể xử lý:

- **remaining()** trả về **limit - position**.
- **hasRemaining()** trả về **true** khi position nhỏ hơn limit.

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);

System.out.println(buffer.position());   // 3
System.out.println(buffer.limit());      // 8
System.out.println(buffer.capacity());   // 8
System.out.println(buffer.remaining());  // 5
System.out.println(buffer.hasRemaining()); // true
~~~

Trong chế độ ghi, remaining là dung lượng còn trống có thể ghi. Sau khi chuyển sang chế độ đọc bằng **flip**, remaining là số byte còn có thể đọc.

## 3. Trạng thái ban đầu khi tạo buffer

Có thể tạo **ByteBuffer** bằng **allocate**, **allocateDirect** hoặc **wrap**:

~~~java
ByteBuffer heapBuffer = ByteBuffer.allocate(1024);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(1024);

byte[] source = {10, 20, 30, 40};
ByteBuffer wrappedBuffer = ByteBuffer.wrap(source);
~~~

Sau khi tạo:

| Cách tạo | capacity | position | limit | Đặc điểm |
|---|---:|---:|---:|---|
| **allocate(1024)** | 1024 | 0 | 1024 | Bộ nhớ heap do JVM quản lý |
| **allocateDirect(1024)** | 1024 | 0 | 1024 | Bộ nhớ direct, thường nằm ngoài heap |
| **wrap(array)** | **array.length** | 0 | **array.length** | Buffer dùng chung mảng byte được truyền vào |

**allocate** phù hợp cho phần lớn trường hợp thông thường. **allocateDirect** có thể hữu ích khi thực hiện I/O lớn và lặp lại, vì provider có thể truyền dữ liệu hiệu quả hơn giữa buffer và hệ điều hành. Tuy nhiên, direct buffer có chi phí cấp phát và quản lý cao hơn; không nên mặc định nó luôn nhanh hơn. Hãy đo hiệu năng với workload thực tế.

**wrap(array)** không sao chép mảng. Thay đổi byte qua buffer có thể làm thay đổi chính mảng ban đầu và ngược lại. Buffer được wrap có capacity bằng độ dài mảng, position bằng 0 và limit bằng độ dài mảng.

## 4. Chuyển giữa chế độ ghi và chế độ đọc

Một buffer thường được dùng theo chu trình:

1. Chuẩn bị vùng nhớ để ghi.
2. Đưa dữ liệu vào buffer.
3. Chuyển buffer sang chế độ đọc.
4. Đọc hoặc xử lý phần dữ liệu hợp lệ.
5. Chuẩn bị lại buffer để ghi tiếp.

Ba thao tác cần nắm là **flip**, **clear** và **rewind**.

### flip(): chuyển từ ghi sang đọc

Khi ghi dữ liệu vào buffer, position tăng dần. Sau khi ghi xong, position đang đứng ngay sau byte cuối cùng. Gọi **flip()** để đặt limit bằng position hiện tại và đưa position về 0:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);

System.out.println(buffer.position()); // 3
System.out.println(buffer.limit());    // 8

buffer.flip();

System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 3
System.out.println(buffer.remaining()); // 3
~~~

Sau flip:

~~~text
capacity = 8
position = 0
limit = 3

Chỉ số:      0   1   2   3   4   5   6   7
             [10][20][30]|   [ ] [ ] [ ] [ ]
              ^
           position       ^
                           limit
~~~

Buffer lúc này chỉ cho phép đọc ba byte đã ghi. Phần còn lại không nằm trong vùng dữ liệu hợp lệ của lượt đọc.

Nếu gọi **flip()** lần thứ hai mà chưa ghi thêm dữ liệu, limit có thể trở thành 0 vì position đang là 0. Đây là lỗi thường gặp khiến vòng lặp đọc không xử lý byte nào.

### clear(): chuẩn bị ghi lại toàn bộ buffer

Sau khi đã xử lý xong dữ liệu và muốn tái sử dụng buffer, gọi **clear()**:

~~~java
buffer.clear();

System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 8
System.out.println(buffer.capacity()); // 8
~~~

**clear()** đặt position về 0 và limit về capacity. Phương thức này không xóa hoặc đặt các byte trong vùng nhớ thành 0; nó chỉ thay đổi trạng thái để ứng dụng có thể ghi đè toàn bộ buffer. Dữ liệu cũ vẫn có thể còn trong bộ nhớ, nhưng không được xem là dữ liệu hợp lệ của lượt mới.

### rewind(): đọc lại dữ liệu hiện có

Nếu muốn đọc lại từ đầu mà không thay đổi ranh giới limit, dùng **rewind()**:

~~~java
buffer.flip(); // position = 0, limit = số byte hợp lệ

// Đọc một phần dữ liệu.
byte first = buffer.get();

// Đưa position về 0 để đọc lại.
buffer.rewind();

byte firstAgain = buffer.get();
~~~

**rewind()** giữ nguyên limit và đặt position về 0. Nó phù hợp khi cần duyệt lại cùng vùng dữ liệu. Nó không đưa limit về capacity như **clear()**.

So sánh nhanh:

| Thao tác | position sau thao tác | limit sau thao tác | Mục đích |
|---|---:|---:|---|
| **flip()** | 0 | position cũ | Chuyển sang đọc phần vừa ghi |
| **clear()** | 0 | capacity | Chuẩn bị ghi lại toàn bộ buffer |
| **rewind()** | 0 | Giữ nguyên | Đọc lại vùng dữ liệu hiện tại |

## 5. compact(): giữ phần chưa xử lý để ghi thêm

Trong xử lý luồng, buffer có thể chứa nhiều bản ghi nhưng lần đọc hiện tại chỉ xử lý được một số bản ghi hoàn chỉnh. Phần byte cuối có thể chưa đủ để tạo thành một bản ghi. Nếu gọi **clear()**, phần byte còn lại sẽ bị bỏ qua về mặt trạng thái.

**compact()** giải quyết tình huống này: nó sao chép các phần tử còn lại trong vùng từ position đến limit về đầu buffer, đặt position ngay sau phần được giữ lại và limit về capacity.

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put(new byte[] {10, 20, 30, 40, 50});
buffer.flip();

// Đã xử lý hai byte đầu.
buffer.get();
buffer.get();

// Giữ lại ba byte chưa xử lý.
buffer.compact();

System.out.println(buffer.position()); // 3
System.out.println(buffer.limit());    // 8
System.out.println(buffer.capacity()); // 8
~~~

Trạng thái trước compact:

~~~text
capacity = 8, position = 2, limit = 5

Chỉ số:      0   1   2   3   4   5   6   7
             [10][20][30][40][50]|[ ] [ ] [ ]
                          ^           ^
                       position      limit
~~~

Trạng thái sau compact:

~~~text
capacity = 8, position = 3, limit = 8

Chỉ số:      0   1   2   3   4   5   6   7
             [30][40][50][ ] [ ] [ ] [ ] [ ]
                          ^
                       position
~~~

Ba byte chưa xử lý được giữ lại ở đầu buffer. Ứng dụng có thể đọc thêm byte mới vào phần còn trống rồi gọi flip để tiếp tục xử lý.

### Khi nào dùng compact thay cho clear?

- Dùng **clear()** khi tất cả dữ liệu trong buffer đã được xử lý hoặc có thể bỏ đi.
- Dùng **compact()** khi cần giữ lại phần dữ liệu chưa xử lý và đọc thêm dữ liệu mới vào sau nó.

Đây là mẫu thường gặp khi dữ liệu đến theo từng khối nhưng ranh giới bản ghi không trùng với ranh giới mỗi lần đọc.

## 6. Đọc và ghi phần tử theo vị trí tương đối hoặc tuyệt đối

ByteBuffer cung cấp hai nhóm thao tác:

- **Relative operation:** thao tác tại position hiện tại và tự tăng position.
- **Absolute operation:** thao tác tại chỉ số được chỉ định, không thay đổi position.

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 11);        // Ghi tại position 0, position thành 1
buffer.put((byte) 22);        // Ghi tại position 1, position thành 2

buffer.put(5, (byte) 99);     // Ghi trực tiếp tại index 5, position vẫn là 2

byte first = buffer.get();    // Đọc tại position 2, position thành 3
byte valueAtFive = buffer.get(5); // Đọc index 5, position vẫn là 3
~~~

Lưu ý: thao tác tuyệt đối vẫn phải nằm trong giới hạn limit, không phải chỉ trong capacity. Nếu index nằm ngoài vùng hợp lệ, buffer có thể ném **IndexOutOfBoundsException**.

| Phương thức | Dùng position hiện tại? | Tăng position? |
|---|---|---|
| **get()** | Có | Có |
| **get(byte[])** | Có | Có |
| **get(index)** | Không | Không |
| **put(byte)** | Có | Có |
| **put(byte[])** | Có | Có |
| **put(index, byte)** | Không | Không |

Thao tác tuyệt đối hữu ích khi một cấu trúc bản ghi có trường ở offset cố định. Ví dụ, ứng dụng có thể đọc header trước, kiểm tra phiên bản tại một byte xác định rồi mới quyết định cách phân tích phần payload.

Không dùng absolute get/put để vượt qua limit. Limit thể hiện ranh giới dữ liệu hợp lệ trong trạng thái hiện tại; capacity chỉ thể hiện kích thước vùng nhớ đã cấp phát.

## 7. mark và reset: đánh dấu vị trí để quay lại

Buffer còn hỗ trợ **mark()** và **reset()**:

- **mark()** lưu position hiện tại.
- **reset()** đưa position trở về mark đã lưu.
- Nếu buffer thay đổi limit theo cách làm mark không còn hợp lệ, hoặc gọi clear/flip/rewind/compact, mark có thể bị loại bỏ.

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.wrap(
    new byte[] {10, 20, 30, 40}
);

buffer.get(); // position = 1
buffer.mark(); // Đánh dấu position = 1

buffer.get(); // position = 2
buffer.get(); // position = 3

buffer.reset(); // Quay lại position = 1
byte value = buffer.get(); // Đọc lại 20
~~~

Mark hữu ích khi phân tích một header có nhiều trường và cần quay lại điểm bắt đầu của một đoạn. Tuy nhiên, với parser phức tạp, nên thiết kế rõ trạng thái và offset để tránh phụ thuộc vào mark bị vô hiệu khi buffer chuyển chế độ.

## 8. Kết hợp ByteBuffer với FileChannel khi đọc tệp

**FileChannel.read(ByteBuffer)** đọc byte từ kênh vào buffer. Mỗi byte được đọc sẽ làm position của buffer tăng lên. Sau khi đọc, buffer đang ở chế độ ghi vì position chỉ đến vị trí ngay sau dữ liệu vừa nhận. Cần gọi **flip()** trước khi đọc các byte đó từ buffer.

Ví dụ đọc tệp theo khối:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "records.bin");
ByteBuffer buffer = ByteBuffer.allocate(4096);

try (FileChannel channel = FileChannel.open(
        file,
        StandardOpenOption.READ)) {

    int bytesRead;
    while ((bytesRead = channel.read(buffer)) != -1) {
        if (bytesRead == 0) {
            continue;
        }

        buffer.flip();

        while (buffer.hasRemaining()) {
            byte value = buffer.get();
            processByte(value);
        }

        buffer.clear();
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể đọc tệp", e);
}
~~~

Trong ví dụ này:

1. Buffer bắt đầu ở position 0 và limit bằng capacity.
2. FileChannel ghi byte vào buffer, làm position tăng.
3. flip đặt position về 0 và limit bằng số byte vừa đọc.
4. Vòng lặp xử lý các byte trong vùng hợp lệ.
5. clear chuẩn bị buffer cho lần đọc tiếp theo.

**processByte** đại diện cho logic xử lý dữ liệu. Nếu ứng dụng phân tích bản ghi nhiều byte, không nên xử lý từng byte độc lập; hãy dùng parser có trạng thái và giữ lại phần chưa đủ bản ghi bằng **compact()**.

### Không giả định một lần read lấp đầy buffer

Một lần gọi **channel.read(buffer)** có thể đọc ít byte hơn capacity. Kết quả trả về là số byte thực tế đã đọc hoặc **-1** nếu gặp EOF. Vì thế, chỉ xử lý vùng từ 0 đến số byte đã đọc sau khi flip.

Khi làm việc với channel không chặn (non-blocking), read có thể trả về 0 nếu hiện tại chưa có dữ liệu. Không được coi 0 là EOF. Với FileChannel thông thường, I/O là blocking; vòng lặp vẫn nên xử lý đúng các giá trị trả về theo hợp đồng API.

## 9. Giữ lại bản ghi chưa hoàn chỉnh bằng compact

Giả sử định dạng tệp dùng bản ghi cố định gồm 4 byte. Một lần đọc có thể kết thúc sau 6 byte: ứng dụng xử lý được bản ghi đầu tiên, còn 2 byte đầu của bản ghi tiếp theo phải được giữ lại để ghép với dữ liệu lần đọc sau.

Mẫu xử lý:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

while (true) {
    int count = channel.read(buffer);

    if (count == -1) {
        break;
    }

    buffer.flip();

    while (buffer.remaining() >= Integer.BYTES) {
        int record = buffer.getInt();
        processRecord(record);
    }

    // Dời phần còn lại chưa đủ 4 byte về đầu buffer.
    buffer.compact();
}

// Khi EOF, dữ liệu còn lại phải được kiểm tra.
// Nếu định dạng yêu cầu bản ghi 4 byte, phần dư là bản ghi bị cắt cụt.
if (buffer.position() != 0) {
    throw new IOException("Tệp kết thúc giữa một bản ghi");
}
~~~

Sau khi gọi compact, position bằng số byte còn giữ lại. Lần đọc tiếp theo sẽ ghi dữ liệu mới sau phần byte này. Khi flip lại, parser nhìn thấy cả phần cũ chưa hoàn chỉnh lẫn phần mới.

Trong một ứng dụng thực tế, cần xử lý trường hợp buffer đầy nhưng parser vẫn không thể tiêu thụ byte nào. Khi đó bản ghi có thể lớn hơn capacity hoặc header khai báo kích thước không hợp lệ. Cần kiểm tra độ dài bản ghi trước khi chờ thêm dữ liệu để tránh vòng lặp không tiến triển hoặc cấp phát bộ nhớ quá lớn.

## 10. Ghi dữ liệu qua FileChannel và xử lý partial write

Khi ghi, ứng dụng đặt byte vào buffer, gọi flip rồi ghi buffer ra FileChannel. **FileChannel.write(buffer)** có thể ghi ít byte hơn số byte còn lại. Vì vậy, phải lặp đến khi **hasRemaining()** trả về false nếu muốn ghi hết buffer.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "message.bin");
byte[] bytes = "Persistent data".getBytes(StandardCharsets.UTF_8);

try (FileChannel channel = FileChannel.open(
        file,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {

    ByteBuffer buffer = ByteBuffer.allocate(bytes.length);
    buffer.put(bytes);
    buffer.flip();

    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể ghi dữ liệu", e);
}
~~~

Sau mỗi lần write, position của buffer tăng theo số byte đã ghi. Nếu write chỉ ghi một phần, vòng lặp tiếp theo tiếp tục từ position hiện tại. Khi buffer hết dữ liệu, position bằng limit.

Nếu muốn tái sử dụng buffer để ghi khối tiếp theo:

~~~java
buffer.clear();
buffer.put(nextChunk);
buffer.flip();

while (buffer.hasRemaining()) {
    channel.write(buffer);
}
~~~

Không gọi clear trước khi dữ liệu cũ được ghi hết; clear sẽ làm mất trạng thái vùng dữ liệu còn lại cần ghi.

## 11. Phân biệt vị trí của FileChannel và position của ByteBuffer

Có hai vị trí khác nhau khi dùng FileChannel:

- **FileChannel.position():** offset hiện tại trong tệp, tính bằng byte.
- **ByteBuffer.position():** vị trí tiếp theo trong vùng nhớ buffer sẽ được đọc hoặc ghi.

Hai giá trị này thường cùng thay đổi trong thao tác I/O tuần tự nhưng không phải cùng một khái niệm.

| Thao tác | Vị trí kênh | Position của buffer |
|---|---|---|
| **channel.read(buffer)** | Tăng theo số byte đọc | Tăng theo số byte nhận |
| **channel.write(buffer)** | Tăng theo số byte ghi | Tăng theo số byte đã gửi |
| **channel.read(buffer, fileOffset)** | Không đổi vị trí hiện tại của kênh | Tăng theo số byte đọc |
| **channel.write(buffer, fileOffset)** | Không đổi vị trí hiện tại của kênh | Tăng theo số byte ghi |
| **buffer.flip()** | Không đổi | Đặt về 0 và limit bằng position cũ |
| **buffer.clear()** | Không đổi | Đặt về 0 và limit bằng capacity |

### Đọc tại offset cụ thể

FileChannel có overload đọc tại vị trí chỉ định:

~~~java
ByteBuffer header = ByteBuffer.allocate(16);

int count = channel.read(header, 0L);

if (count == -1) {
    throw new IOException("Tệp không có header");
}

header.flip();
~~~

Tham số thứ hai là vị trí byte trong tệp. Thao tác này không thay đổi vị trí hiện tại của FileChannel, nhưng vẫn làm position của **header** tăng theo số byte nhận được. Nếu header cần đủ 16 byte, phải lặp đọc cho đến khi đủ hoặc EOF; một lần đọc không bảo đảm nhận đủ.

Đọc positional hữu ích khi nhiều luồng cần truy cập các vùng độc lập của cùng tệp hoặc khi định dạng có header, index và payload nằm ở các offset đã biết. Nếu nhiều luồng dùng chung một ByteBuffer, chúng vẫn có thể xung đột trên position của buffer; hãy dùng buffer riêng hoặc bản sao trạng thái phù hợp.

## 12. Các lỗi thường gặp khi quản lý trạng thái buffer

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Quên gọi flip sau khi ghi | Limit vẫn bằng capacity; có thể đọc cả vùng chưa được ghi | Gọi flip trước khi đọc dữ liệu vừa ghi |
| Gọi flip hai lần | Limit có thể về 0 | Chỉ flip khi buffer đang ở chế độ ghi |
| Gọi clear khi còn dữ liệu chưa xử lý | Mất phần dữ liệu còn lại về mặt trạng thái | Dùng compact nếu cần giữ dữ liệu |
| Gọi compact khi chưa ở chế độ đọc | Sao chép sai vùng hoặc giữ dữ liệu không mong muốn | Chuyển sang chế độ đọc trước |
| Giả định read/write xử lý hết buffer | Bỏ sót byte khi channel chỉ xử lý một phần | Lặp với hasRemaining hoặc kiểm tra số byte |
| Nhầm buffer position với file position | Đọc hoặc ghi sai offset | Theo dõi hai trạng thái riêng |
| Dùng capacity thay cho remaining | Có thể đọc vùng ngoài dữ liệu hợp lệ | Dùng limit và remaining |
| Nghĩ clear xóa byte | Dữ liệu cũ vẫn còn trong bộ nhớ | Xem clear là thao tác đặt lại trạng thái, không phải xóa nội dung |

Các ngoại lệ có thể gặp:

- **BufferUnderflowException:** đọc nhiều phần tử hơn remaining.
- **BufferOverflowException:** ghi nhiều phần tử hơn remaining.
- **InvalidMarkException:** gọi reset khi mark không còn hợp lệ.
- **ReadOnlyBufferException:** cố ghi vào buffer chỉ đọc.

Khi gặp các lỗi này, hãy kiểm tra chu trình trạng thái trước khi tăng capacity hoặc thêm điều kiện tùy tiện. Phần lớn lỗi đến từ việc dùng sai position hoặc limit.

## 13. Kiểm thử các chuyển đổi trạng thái

Có thể kiểm thử buffer mà không cần tạo tệp. Ví dụ sau xác minh flip, đọc và compact:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.ByteBuffer;

import org.junit.jupiter.api.Test;

class ByteBufferStateTest {
    @Test
    void flipAndCompactPreserveUnreadBytes() {
        ByteBuffer buffer = ByteBuffer.allocate(8);

        buffer.put(new byte[] {10, 20, 30, 40, 50});
        assertEquals(5, buffer.position());
        assertEquals(8, buffer.limit());

        buffer.flip();
        assertEquals(0, buffer.position());
        assertEquals(5, buffer.limit());

        assertEquals(10, buffer.get());
        assertEquals(20, buffer.get());

        buffer.compact();
        assertEquals(3, buffer.position());
        assertEquals(8, buffer.limit());

        buffer.put((byte) 60);
        buffer.flip();

        assertEquals(30, buffer.get());
        assertEquals(40, buffer.get());
        assertEquals(50, buffer.get());
        assertEquals(60, buffer.get());
        assertEquals(0, buffer.remaining());
    }
}
~~~

Bài kiểm thử xác nhận ba byte chưa đọc được compact về đầu buffer, sau đó một byte mới được ghi tiếp và cả bốn byte được đọc đúng thứ tự.

Nên có thêm kiểm thử cho:

- Buffer rỗng, buffer vừa đầy và buffer có đúng một phần dữ liệu.
- Gọi flip, clear và rewind đúng chu trình.
- Relative get/put làm thay đổi position; absolute get/put không làm thay đổi position.
- Channel đọc EOF và channel chỉ đọc được một phần buffer.
- Channel write chỉ ghi một phần và vòng lặp tiếp tục đến khi buffer cạn.
- Bản ghi bị cắt cụt ở cuối tệp và bản ghi lớn hơn capacity.

## 14. Nguyên tắc cần nhớ

- Capacity là kích thước vùng chứa cố định; position là vị trí tiếp theo; limit là ranh giới đọc hoặc ghi hiện tại.
- Luôn giữ bất biến **0 ≤ position ≤ limit ≤ capacity**.
- Ghi vào buffer rồi gọi **flip()** trước khi đọc.
- Gọi **clear()** khi dữ liệu cũ đã xử lý xong; clear không xóa byte.
- Dùng **rewind()** để đọc lại vùng dữ liệu hiện tại.
- Dùng **compact()** để giữ phần chưa xử lý và tiếp tục nhận dữ liệu.
- Relative get/put thay đổi position; absolute get/put dùng index riêng và không thay đổi position.
- FileChannel position và ByteBuffer position là hai trạng thái độc lập.
- Đọc ghi channel có thể xử lý một phần; hãy kiểm tra kết quả và lặp khi còn dữ liệu.
- Kiểm thử các chuyển đổi trạng thái và tình huống dữ liệu bị chia giữa nhiều lần đọc.

## Bài tập tự kiểm tra

1. Một ByteBuffer có capacity 16, position 7 và limit 12. Có bao nhiêu byte còn có thể đọc hoặc ghi?
2. Sau khi ghi 5 byte vào buffer mới, vì sao cần gọi flip trước khi đọc?
3. Điểm khác nhau giữa clear, rewind và flip là gì?
4. Khi parser mới xử lý được một phần dữ liệu, vì sao compact phù hợp hơn clear?
5. Relative get và absolute get khác nhau thế nào về position?
6. FileChannel.read(buffer, offset) thay đổi những vị trí nào? Vì sao cần phân biệt với channel.read(buffer)?
7. Vì sao vòng lặp ghi FileChannel cần kiểm tra buffer.hasRemaining()?
8. Nếu cuối tệp còn 2 byte trong khi mỗi bản ghi cần 4 byte, ứng dụng nên xử lý thế nào?
9. Capacity có tăng khi buffer position tăng không? Vì sao?

Khi xử lý dữ liệu tệp theo khối, hãy xem position, limit và capacity như một hợp đồng trạng thái. Mỗi lần chuyển giữa ghi, đọc và giữ lại dữ liệu cần có thao tác tương ứng; nhờ đó ứng dụng có thể xử lý tệp lớn theo từng phần mà không bỏ sót hoặc đọc nhầm byte.

