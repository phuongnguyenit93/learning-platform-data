# Bộ nhớ do chương trình quản lý và bộ nhớ được thu gom tự động

Khi một chương trình tạo biến, cấu trúc dữ liệu hoặc đối tượng, nó cần vùng nhớ để lưu trạng thái. Vùng nhớ đó phải tồn tại đủ lâu để chương trình sử dụng và cần được thu hồi khi không còn cần thiết. Nếu thu hồi quá sớm, chương trình có thể truy cập vùng nhớ không còn hợp lệ. Nếu không thu hồi, bộ nhớ đã cấp phát sẽ tiếp tục chiếm chỗ và làm chương trình tiêu thụ tài nguyên ngày càng nhiều.

Các ngôn ngữ lập trình giải quyết vòng đời bộ nhớ bằng nhiều cách. Với **quản lý bộ nhớ tường minh**, chương trình hoặc lập trình viên chịu trách nhiệm yêu cầu và giải phóng vùng nhớ. Với **thu gom rác (garbage collection, GC)**, môi trường chạy theo dõi các đối tượng còn có thể được sử dụng và thu hồi những đối tượng không còn truy cập được. Một số ngôn ngữ dùng cơ chế sở hữu và kiểm tra lúc biên dịch để tự động giải phóng bộ nhớ khi phạm vi sử dụng kết thúc.

Hiểu các cơ chế này giúp giải thích vì sao chương trình có thể rò rỉ bộ nhớ, truy cập vùng nhớ đã giải phóng, bị gián đoạn bởi hoạt động thu gom rác hoặc tiêu thụ nhiều bộ nhớ dù không còn xử lý nhiều dữ liệu.

## 1. Vòng đời của một vùng nhớ

Một vùng nhớ được sử dụng thường trải qua ba giai đoạn:

1. **Cấp phát:** chương trình hoặc môi trường chạy dành một vùng nhớ có kích thước phù hợp.
2. **Sử dụng:** chương trình đọc, ghi dữ liệu trong thời gian vùng nhớ còn hợp lệ.
3. **Thu hồi:** vùng nhớ được trả lại cho bộ cấp phát để có thể phục vụ những lần sử dụng khác.

Ví dụ, một chương trình xử lý ảnh có thể cấp phát một mảng để lưu các điểm ảnh, ghi dữ liệu đã giải mã vào mảng, rồi giải phóng mảng sau khi hoàn tất thao tác. Nếu mảng bị giải phóng trước khi bộ mã hóa đọc xong, chương trình có thể gặp lỗi. Nếu mảng không được giải phóng dù không còn được dùng, bộ nhớ bị lãng phí.

Hai khái niệm thường gặp là **stack** và **heap**. Stack thường lưu các khung gọi hàm và dữ liệu cục bộ có thời gian sống gắn với lời gọi hàm. Heap thường phục vụ các vùng nhớ có thời gian sống linh hoạt, chẳng hạn đối tượng được tạo trong lúc chương trình chạy. Đây là cách tổ chức phổ biến, nhưng không nên đồng nhất vị trí lưu trữ với quyền sở hữu: một biến con trỏ nằm trên stack có thể trỏ đến vùng nhớ trên heap, và nhiều biến có thể cùng tham chiếu một đối tượng.

Trong C, biến cục bộ thông thường có thời gian lưu trữ tự động: vùng nhớ của biến được thu hồi khi luồng điều khiển rời khỏi phạm vi của biến. Ngược lại, vùng nhớ lấy từ `malloc` tồn tại cho đến khi chương trình gọi `free` hoặc tiến trình kết thúc. Vì vậy, “tự động” trong bài học này chủ yếu nói đến việc hệ thống quản lý vòng đời đối tượng, đặc biệt là thu gom rác, chứ không chỉ nói đến biến cục bộ trên stack.

## 2. Quản lý bộ nhớ tường minh

Trong mô hình tường minh, mã chương trình quyết định khi nào cấp phát và khi nào giải phóng vùng nhớ. Cung cấp quyền kiểm soát này giúp lập trình viên chủ động về thời điểm thu hồi, nhưng cũng tạo ra trách nhiệm phải quản lý chính xác vòng đời của từng vùng nhớ.

### 2.1. Cấp phát và giải phóng trong C

Hàm `malloc` yêu cầu một vùng nhớ có kích thước tính bằng byte. Hàm trả về con trỏ đến vùng nhớ hoặc `NULL` nếu không cấp phát được. Khi không còn sử dụng vùng nhớ, chương trình gọi `free` để trả nó về bộ cấp phát.

```c
#include <stdlib.h>

int main(void) {
    size_t count = 4;
    int *values = malloc(count * sizeof *values);

    if (values == NULL) {
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < count; ++i) {
        values[i] = (int)i;
    }

    free(values);
    values = NULL;

    return EXIT_SUCCESS;
}
```

Đoạn mã thực hiện các bước sau:

- Yêu cầu đủ chỗ cho bốn phần tử `int`.
- Kiểm tra kết quả cấp phát trước khi truy cập vùng nhớ.
- Ghi dữ liệu trong giới hạn chỉ số từ `0` đến `count - 1`.
- Gọi `free` đúng một lần cho vùng nhớ đã được cấp phát.
- Gán con trỏ cục bộ thành `NULL` sau khi giải phóng để tránh vô tình dùng lại chính biến con trỏ đó.

Việc gán `values = NULL` không làm các bản sao con trỏ khác tự động mất hiệu lực. Nếu một biến khác đã lưu địa chỉ cũ, biến đó vẫn là con trỏ treo sau khi vùng nhớ được giải phóng.

### 2.2. Quyền sở hữu và các lỗi thường gặp

Một quy tắc quan trọng của quản lý tường minh là phải xác định ai chịu trách nhiệm giải phóng vùng nhớ. Khi nhiều phần của chương trình cùng giữ một con trỏ, cần có hợp đồng rõ ràng: bên nào sở hữu vùng nhớ, bên nào chỉ mượn để đọc hoặc ghi, và vùng nhớ còn hợp lệ đến thời điểm nào.

| Lỗi | Nguyên nhân | Hậu quả có thể xảy ra |
|---|---|---|
| Rò rỉ bộ nhớ (memory leak) | Đã cấp phát nhưng mất khả năng truy cập hoặc quên giải phóng | Mức sử dụng bộ nhớ tăng dần |
| Con trỏ treo (dangling pointer) | Con trỏ vẫn giữ địa chỉ sau khi vùng nhớ đã bị giải phóng | Truy cập dữ liệu không còn hợp lệ |
| Sử dụng sau giải phóng (use-after-free) | Đọc hoặc ghi qua con trỏ sau `free` | Dữ liệu sai, lỗi khó tái hiện hoặc lỗ hổng bảo mật |
| Giải phóng hai lần (double free) | Gọi `free` nhiều lần cho cùng một vùng nhớ | Làm hỏng trạng thái bộ cấp phát, có thể khiến chương trình dừng |
| Giải phóng sai địa chỉ | Truyền cho `free` một địa chỉ không phải địa chỉ trả về từ thao tác cấp phát tương ứng | Hành vi không xác định trong C |

Ví dụ sau có lỗi vì chương trình tiếp tục đọc vùng nhớ sau khi giải phóng:

```c
#include <stdlib.h>

int main(void) {
    int *number = malloc(sizeof *number);
    if (number == NULL) {
        return EXIT_FAILURE;
    }

    *number = 42;
    free(number);

    /* Lỗi: vùng nhớ không còn thuộc quyền sử dụng của chương trình. */
    /* printf("%d\n", *number); */

    return EXIT_SUCCESS;
}
```

Để tránh nhóm lỗi này, cần xây dựng quy ước sở hữu nhất quán, giới hạn phạm vi con trỏ, giải phóng trên mọi nhánh kết thúc phù hợp và ưu tiên cấu trúc dữ liệu có vòng đời rõ ràng. Với dữ liệu có kích thước thay đổi, cần kiểm tra cả kích thước yêu cầu và kết quả cấp phát trước khi sử dụng.

## 3. Thu gom rác tự động

Trong môi trường có GC, chương trình thường tạo đối tượng mà không phải gọi hàm giải phóng cho từng đối tượng. Bộ thu gom rác chạy trong môi trường thực thi để xác định đối tượng nào còn có thể được chương trình truy cập. Những đối tượng không còn đường tham chiếu từ các điểm bắt đầu được xem là không thể truy cập và có thể được thu hồi.

Các điểm bắt đầu này thường được gọi là **GC roots**, có thể bao gồm biến cục bộ đang hoạt động, tham chiếu tĩnh và các tham chiếu được môi trường chạy giữ trong thanh ghi hoặc cấu trúc nội bộ. Chi tiết cụ thể phụ thuộc vào ngôn ngữ và bộ thu gom rác.

### 3.1. Khả năng truy cập của đối tượng

Giả sử một ứng dụng có tham chiếu từ một biến đang hoạt động đến đối tượng phiên làm việc, rồi từ đối tượng phiên làm việc đến hồ sơ người dùng. Cả ba đối tượng đều còn có thể truy cập. Nếu một đối tượng khác không có đường tham chiếu nào từ các GC roots, bộ thu gom rác có thể xem đối tượng đó là không còn cần thiết.

```mermaid
flowchart TD
    R[GC root: biến đang hoạt động] --> S[Đối tượng phiên làm việc]
    S --> P[Hồ sơ người dùng]
    X[Đối tượng không còn đường tham chiếu]
    style X stroke-dasharray: 5 5
```

GC không nhất thiết thu hồi đối tượng ngay tại thời điểm tham chiếu cuối cùng biến mất. Đối tượng lúc đó chỉ trở thành **đủ điều kiện để thu gom**. Bộ thu gom có thể chờ đến chu kỳ phù hợp để thực hiện công việc, tùy chính sách của môi trường chạy.

Ví dụ trong Java:

```java
import java.util.ArrayList;
import java.util.List;

class MemoryExample {
    static void process() {
        List<byte[]> cache = new ArrayList<>();
        byte[] block = new byte[1024];

        cache.add(block);
        block = null;

        // Mảng vẫn có thể truy cập qua cache.
        cache.clear();

        // Nếu không còn tham chiếu nào khác, mảng đủ điều kiện để GC thu gom.
    }
}
```

Gán `block = null` chưa làm mảng mất khả năng truy cập vì danh sách `cache` vẫn giữ tham chiếu. Sau khi danh sách được xóa, nếu không còn tham chiếu nào khác thì mảng có thể được thu gom. Thời điểm thu gom do môi trường chạy quyết định.

### 3.2. Các cách triển khai GC phổ biến

Không có một thuật toán thu gom rác duy nhất phù hợp với mọi chương trình. Các bộ thu gom thường kết hợp nhiều kỹ thuật để cân bằng thông lượng, mức sử dụng bộ nhớ và độ trễ.

**Đánh dấu và quét (mark-and-sweep):** bộ thu gom bắt đầu từ GC roots, lần theo các tham chiếu và đánh dấu đối tượng có thể truy cập. Sau đó, nó quét vùng quản lý và thu hồi các đối tượng không được đánh dấu. Cách này xử lý được các nhóm đối tượng tham chiếu vòng tròn nếu cả nhóm không còn đường đi từ roots. Tuy nhiên, vùng nhớ có thể bị phân mảnh tùy cách triển khai.

**Sao chép (copying):** bộ thu gom chuyển các đối tượng còn sống từ vùng này sang vùng khác, cập nhật các tham chiếu rồi tái sử dụng vùng cũ. Cách này có thể tạo vùng nhớ liên tục và giảm phân mảnh, nhưng cần không gian dự phòng để sao chép.

**Thu gom theo thế hệ (generational):** bộ thu gom chia đối tượng theo thời gian tồn tại, thường có thế hệ trẻ và thế hệ già. Vì nhiều đối tượng trong ứng dụng chỉ sống trong thời gian ngắn, bộ thu gom có thể kiểm tra vùng đối tượng trẻ thường xuyên hơn và kiểm tra đối tượng lâu năm ít thường xuyên hơn. Chiến lược này tận dụng đặc điểm vòng đời đối tượng phổ biến, nhưng cần cơ chế theo dõi tham chiếu giữa các thế hệ.

**Đếm tham chiếu (reference counting):** mỗi đối tượng duy trì số lượng tham chiếu đang trỏ đến nó. Khi số đếm giảm về không, vùng nhớ của đối tượng có thể được thu hồi ngay. Cách này có thể thu hồi khá kịp thời, nhưng tham chiếu vòng tròn tạo ra vấn đề: hai đối tượng chỉ trỏ đến nhau vẫn giữ số đếm lớn hơn không dù không còn được phần còn lại của chương trình truy cập. Một số môi trường kết hợp đếm tham chiếu với bộ phát hiện chu trình để xử lý trường hợp đó.

Các kỹ thuật có thể được kết hợp. Bộ thu gom hiện đại còn có thể thực hiện một phần công việc đồng thời với chương trình hoặc chia công việc thành nhiều giai đoạn để giảm thời gian tạm dừng. Điều đó làm tăng độ phức tạp của bộ thu gom và không có nghĩa là mọi chu kỳ GC đều không gây ảnh hưởng đến độ trễ.

## 4. Quản lý tự động bằng phạm vi và quyền sở hữu

Thu gom rác không phải cách duy nhất để tránh việc lập trình viên phải gọi giải phóng thủ công cho từng đối tượng. Một số ngôn ngữ dùng phạm vi, bộ hủy và hệ thống quyền sở hữu để xác định thời điểm thu hồi ngay trong quá trình biên dịch hoặc khi chương trình rời khỏi phạm vi.

### 4.1. RAII trong C++

RAII (Resource Acquisition Is Initialization) gắn thời gian sở hữu tài nguyên với thời gian sống của đối tượng. Khi đối tượng rời khỏi phạm vi, hàm hủy của nó được gọi và tài nguyên được giải phóng. Cơ chế này hoạt động với bộ nhớ và nhiều loại tài nguyên khác.

```cpp
#include <vector>

int main() {
    std::vector<int> values(4);
    values[0] = 42;

    // Khi rời khỏi phạm vi main, values bị hủy và bộ nhớ của nó được trả lại.
    return 0;
}
```

`std::vector` quản lý vùng nhớ của mảng bên trong. Người viết chương trình có thể thêm, xóa phần tử qua giao diện của container mà không cần tự gọi `free`. Với vùng nhớ đơn lẻ, `std::unique_ptr` biểu diễn quyền sở hữu độc quyền và tự giải phóng đối tượng khi chủ sở hữu bị hủy.

RAII có thời điểm giải phóng xác định theo vòng đời đối tượng. Nó cũng giúp xử lý các đường thoát sớm và ngoại lệ tốt hơn so với việc rải các lệnh giải phóng thủ công ở nhiều nhánh.

### 4.2. Quyền sở hữu trong Rust

Rust dùng hệ thống ownership và borrowing để kiểm tra cách chương trình sử dụng dữ liệu. Mỗi giá trị có một chủ sở hữu chính; khi chủ sở hữu kết thúc phạm vi hoặc quyền sở hữu được chuyển đi, giá trị được xử lý theo quy tắc của kiểu dữ liệu. Trình biên dịch kiểm tra các quy tắc mượn để ngăn nhiều dạng tham chiếu không hợp lệ.

```rust
fn main() {
    {
        let values = vec![10, 20, 30];
        println!("{}", values[0]);
    } // values hết phạm vi và bộ nhớ của vector được thu hồi.
}
```

Ví dụ này không cần một bộ thu gom rác theo dõi khả năng truy cập của vector. Việc thu hồi gắn với quyền sở hữu và thời điểm kết thúc phạm vi. Vì vậy, cần phân biệt **quản lý tự động theo quyền sở hữu** với **thu gom rác lúc chạy**: cả hai đều giảm công việc giải phóng thủ công, nhưng sử dụng cơ chế và có đặc tính thời gian khác nhau.

## 5. So sánh các mô hình quản lý bộ nhớ

| Tiêu chí | Quản lý tường minh | Thu gom rác | Quyền sở hữu và phạm vi |
|---|---|---|---|
| Ai xác định thời điểm thu hồi? | Mã chương trình hoặc lập trình viên | Bộ thu gom trong môi trường chạy | Quy tắc ngôn ngữ và vòng đời đối tượng |
| Khả năng dự đoán thời điểm | Có thể xác định nếu quy ước được tuân thủ | Không nhất thiết biết chính xác chu kỳ thu gom | Thường xác định theo phạm vi hoặc thời điểm chuyển quyền sở hữu |
| Trách nhiệm của người viết mã | Cao; phải quản lý cấp phát, giải phóng và bí danh con trỏ | Thấp hơn với vòng đời bộ nhớ đối tượng được GC quản lý | Phải thiết kế quyền sở hữu và cách mượn dữ liệu |
| Lỗi đặc trưng | Rò rỉ, giải phóng hai lần, dùng sau giải phóng | Giữ tham chiếu không cần thiết, tăng bộ nhớ, độ trễ do GC | Khó thiết kế mô hình sở hữu; một số cách chia sẻ có thể phức tạp |
| Đặc điểm hiệu năng | Kiểm soát chi tiết, nhưng chi phí và lỗi phụ thuộc cách triển khai | Có chi phí theo dõi và thu gom; có thể phát sinh tạm dừng | Thường tránh được chu kỳ GC toàn heap, nhưng vẫn có chi phí cấp phát và hủy |

Không có mô hình nào luôn nhanh nhất hoặc phù hợp nhất. Kết quả phụ thuộc vào kích thước dữ liệu, tần suất cấp phát, thời gian sống của đối tượng, yêu cầu độ trễ, khả năng của môi trường chạy và chất lượng triển khai.

### 5.1. Ưu điểm và giới hạn trong thực tế

Quản lý tường minh hữu ích khi chương trình cần kiểm soát sát thời điểm cấp phát và thu hồi, chẳng hạn một số thành phần hệ điều hành, thư viện hiệu năng cao hoặc phần mềm nhúng. Tuy nhiên, lỗi vòng đời bộ nhớ có thể gây sự cố khó tái hiện và tạo ra lỗ hổng bảo mật.

GC giúp mã nguồn tập trung hơn vào quan hệ giữa các đối tượng, đặc biệt với cấu trúc dữ liệu có nhiều nhánh hoặc tham chiếu vòng. Đổi lại, bộ thu gom cần tài nguyên để theo dõi và thu hồi đối tượng. Chu kỳ thu gom có thể làm tăng độ trễ hoặc khiến mức sử dụng bộ nhớ tăng tạm thời. Chương trình vẫn có thể rò rỉ bộ nhớ nếu vô tình giữ tham chiếu đến dữ liệu không còn hữu ích, chẳng hạn lưu mọi yêu cầu cũ vào một danh sách toàn cục.

Quản lý theo quyền sở hữu cho phép thu hồi có thời điểm rõ ràng mà không yêu cầu gọi giải phóng cho từng giá trị. Đổi lại, người viết chương trình cần hiểu quan hệ sở hữu và mượn. Một cấu trúc chia sẻ dữ liệu phức tạp có thể cần thiết kế kỹ hơn để thể hiện đúng vòng đời.

## 6. Bộ nhớ và các tài nguyên khác

Thu hồi bộ nhớ của một đối tượng không đồng nghĩa mọi tài nguyên mà đối tượng sử dụng đều được giải phóng đúng lúc. Tệp đang mở, socket mạng, khóa đồng bộ và kết nối cơ sở dữ liệu có vòng đời riêng. Một đối tượng Java không còn tham chiếu có thể đủ điều kiện để GC thu gom, nhưng chương trình vẫn nên đóng tệp hoặc kết nối theo quy trình xác định.

Vì vậy, cần phân biệt hai trách nhiệm:

- **Quản lý bộ nhớ:** bảo đảm vùng nhớ được cấp phát, sử dụng và thu hồi đúng cách.
- **Quản lý tài nguyên:** bảo đảm tài nguyên bên ngoài bộ nhớ được đóng hoặc trả lại khi hoàn tất.

Các cơ chế như RAII trong C++, `try-with-resources` trong Java và `with` trong Python giúp gắn việc đóng tài nguyên với một phạm vi thực thi. Không nên dựa vào thời điểm GC chạy để đóng tệp hoặc giải phóng kết nối.

## 7. Chọn và kiểm tra mô hình quản lý bộ nhớ

Khi thiết kế một thành phần, hãy xem xét vòng đời dữ liệu trước khi chọn cơ chế:

1. Xác định dữ liệu được tạo ở đâu, ai có quyền sở hữu và dữ liệu cần tồn tại đến khi nào.
2. Xác định dữ liệu có được chia sẻ giữa nhiều thành phần hay không; nếu có, làm rõ cách kết thúc quyền truy cập.
3. Xem xét yêu cầu về độ trễ, thông lượng, mức sử dụng bộ nhớ và khả năng dự đoán thời điểm thu hồi.
4. Ưu tiên container, kiểu dữ liệu và cơ chế quản lý tài nguyên chuẩn của ngôn ngữ trước khi tự xây dựng bộ cấp phát riêng.
5. Đo mức sử dụng bộ nhớ trong tải thực tế và kiểm tra các đường xử lý lỗi, kết thúc sớm hoặc ngoại lệ.

Với chương trình C hoặc C++, công cụ phân tích bộ nhớ như AddressSanitizer hoặc Valgrind có thể giúp phát hiện một số lỗi truy cập và giải phóng. Với ứng dụng dùng GC, cần theo dõi heap, đường tham chiếu giữ đối tượng và tần suất thu gom. Trong cả hai trường hợp, cần phân biệt mức dùng bộ nhớ cao do dữ liệu đang thực sự được sử dụng với mức dùng cao do đối tượng hoặc vùng nhớ không còn cần thiết.

### Tình huống minh họa: bộ nhớ của máy chủ xử lý yêu cầu

Một máy chủ nhận yêu cầu từ nhiều máy khách. Mỗi yêu cầu tạo ra một đối tượng chứa thông tin đầu vào và kết quả xử lý. Sau khi gửi phản hồi, dữ liệu tạm của yêu cầu không còn cần thiết.

- Trong C, thành phần xử lý phải giải phóng các vùng nhớ tạm trên mọi đường kết thúc, kể cả khi yêu cầu không hợp lệ hoặc xử lý gặp lỗi.
- Trong Java, các đối tượng tạm có thể được GC thu gom sau khi không còn tham chiếu. Tuy nhiên, nếu một bộ nhớ đệm toàn cục vẫn giữ chúng, chúng tiếp tục tồn tại và có thể làm heap tăng liên tục.
- Trong C++ dùng RAII, các đối tượng cục bộ và container tự giải phóng tài nguyên khi phạm vi xử lý yêu cầu kết thúc.
- Trong Rust, quyền sở hữu của dữ liệu yêu cầu có thể được chuyển giữa các hàm; khi chủ sở hữu cuối cùng kết thúc vòng đời, dữ liệu được thu hồi theo quy tắc của kiểu.

Tình huống này cho thấy việc chọn cơ chế quản lý bộ nhớ cần gắn với kiến trúc xử lý yêu cầu và cách dữ liệu được chia sẻ. Dù dùng cơ chế nào, chương trình vẫn cần tránh giữ dữ liệu lâu hơn thời gian cần thiết.

## 8. Những điểm cần ghi nhớ

- Mọi vùng nhớ đều có vòng đời cấp phát, sử dụng và thu hồi.
- Với quản lý tường minh, chương trình phải bảo đảm giải phóng đúng vùng nhớ, đúng thời điểm và đúng số lần.
- GC thu gom đối tượng không còn khả năng truy cập từ các GC roots; đối tượng đủ điều kiện thu gom không nhất thiết được thu hồi ngay lập tức.
- GC không loại bỏ mọi dạng rò rỉ bộ nhớ: tham chiếu không cần thiết vẫn có thể giữ đối tượng sống.
- RAII và ownership tự động quản lý vòng đời theo phạm vi hoặc quyền sở hữu; chúng khác với GC theo dõi khả năng truy cập lúc chạy.
- Bộ nhớ và tài nguyên như tệp, socket hoặc kết nối cần được quản lý theo vòng đời phù hợp của từng loại.

Khi đọc hoặc thiết kế một chương trình, hãy lần theo một đối tượng từ lúc được tạo, qua các nơi giữ tham chiếu hoặc quyền sở hữu, đến lúc không còn được sử dụng. Nếu xác định được đường đi này, bạn sẽ dễ đánh giá chương trình có thể giải phóng vùng nhớ đúng cách hay không và chọn được mô hình quản lý phù hợp.
