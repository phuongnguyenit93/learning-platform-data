# Đóng gói trường dữ liệu và đánh đổi chi phí giải mã

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Khi chọn một cấu trúc, ta thường bắt đầu từ các thao tác cần hỗ trợ và độ phức tạp thời gian. Tuy nhiên, cách lưu từng trường dữ liệu bên trong cấu trúc cũng ảnh hưởng trực tiếp đến bộ nhớ, tốc độ truy cập và chi phí cập nhật.

**Đóng gói dữ liệu** (data packing) là cách sắp xếp hoặc mã hóa nhiều trường thành một vùng nhớ nhỏ hơn. Ta có thể bỏ phần đệm không cần thiết, ghép các cờ vào bit, dùng số byte biến độ dài hoặc lưu các giá trị theo cột. Đổi lại, chương trình có thể phải dịch bit, đọc nhiều byte, giải mã giá trị hoặc xử lý các trường hợp biên. Thiết kế tốt cần cân bằng dung lượng, tốc độ và độ đơn giản của bất biến dữ liệu.

## 1. Từ trường logic đến bố cục vật lý

Một bản ghi logic mô tả dữ liệu theo ý nghĩa của ứng dụng. Ví dụ, một ô trong bản đồ có thể gồm tọa độ x, tọa độ y và trạng thái. Ở mức logic, ta quan tâm mỗi trường biểu diễn điều gì và giá trị nào hợp lệ.

Bố cục vật lý mô tả cách các trường đó chiếm byte trong bộ nhớ hoặc trong tệp. Hai bản ghi có cùng trường logic vẫn có thể có bố cục vật lý khác nhau:

- **Bản ghi có trường riêng:** mỗi trường được lưu trong kiểu dữ liệu thuận tiện cho CPU và ngôn ngữ.
- **Bản ghi đóng gói:** các trường nhỏ được ghép vào một từ máy hoặc một chuỗi byte.
- **Biểu diễn tuần tự:** dữ liệu được chuyển thành định dạng byte có quy tắc rõ ràng để ghi tệp hoặc truyền qua mạng.

Cần phân biệt ba khái niệm:

- **Kích thước trường:** số bit hoặc byte cần để biểu diễn miền giá trị của trường.
- **Kích thước kiểu:** kích thước mà ngôn ngữ và nền tảng dành cho kiểu đó.
- **Kích thước bản ghi:** tổng dung lượng sau khi tính căn chỉnh, phần đệm và siêu dữ liệu.

Ví dụ, một trạng thái chỉ có bốn giá trị cần tối thiểu hai bit về mặt thông tin. Nhưng nếu lưu bằng kiểu `uint8_t`, trường đó chiếm một byte; nếu lưu bằng `uint32_t`, nó chiếm bốn byte. Chọn kiểu rộng hơn có thể giúp thao tác thuận tiện, nhưng khi có hàng triệu bản ghi, phần chênh lệch sẽ đáng kể.

## 2. Căn chỉnh và phần đệm trong cấu trúc

CPU thường truy cập dữ liệu hiệu quả hơn khi trường nằm tại địa chỉ phù hợp với yêu cầu căn chỉnh của kiểu dữ liệu. Trình biên dịch có thể chèn **padding** (byte đệm) giữa các trường hoặc ở cuối cấu trúc để đáp ứng yêu cầu này.

Xét ví dụ C sau:

~~~c
#include <stdint.h>

struct RecordA {
    uint8_t  status;
    uint64_t timestamp;
    uint32_t user_id;
    uint8_t  flags;
};

struct RecordB {
    uint64_t timestamp;
    uint32_t user_id;
    uint8_t  status;
    uint8_t  flags;
};
~~~

Trên một ABI phổ biến có căn chỉnh `uint64_t` theo 8 byte, `RecordA` thường có bố cục như sau:

| Thành phần | Vị trí byte thường gặp |
|---|---:|
| status | 0 |
| padding | 1–7 |
| timestamp | 8–15 |
| user_id | 16–19 |
| flags | 20 |
| padding cuối | 21–23 |

Kích thước thường là 24 byte. Khi sắp xếp trường lớn trước, RecordB thường có bố cục:

| Thành phần | Vị trí byte thường gặp |
|---|---:|
| timestamp | 0–7 |
| user_id | 8–11 |
| status | 12 |
| flags | 13 |
| padding cuối | 14–15 |

Kích thước thường là 16 byte. Với một triệu bản ghi, chênh lệch minh họa này tương đương khoảng 8 MB bộ nhớ, chưa tính vùng chứa và chi phí cấp phát.

Các con số trên phụ thuộc ABI, trình biên dịch và tùy chọn biên dịch; không phải cam kết của chuẩn C cho mọi nền tảng. Hãy kiểm tra `sizeof`, `_Alignof` (hoặc `alignof` trong C++) và `offsetof` trên đúng môi trường triển khai nếu kích thước là yêu cầu quan trọng.

~~~c
#include <stddef.h>
#include <stdio.h>

printf("size = %zu\n", sizeof(struct RecordB));
printf("timestamp offset = %zu\n",
       offsetof(struct RecordB, timestamp));
printf("status offset = %zu\n",
       offsetof(struct RecordB, status));
~~~

Sắp xếp trường theo kích thước giảm dần thường giảm padding, nhưng không phải lúc nào cũng là thiết kế tốt nhất. Thứ tự trường có thể là một phần của giao thức nhị phân hoặc giao diện nhị phân (ABI). Nếu dữ liệu được ghi ra tệp, truyền qua mạng hoặc chia sẻ giữa các phiên bản chương trình, cần định nghĩa định dạng tuần tự độc lập với bố cục cấu trúc trong bộ nhớ.

Không nên dùng `#pragma pack` một cách tùy tiện để xóa toàn bộ padding. Trường không căn chỉnh có thể làm truy cập chậm hơn, tạo nhiều lần đọc bộ nhớ hoặc không hợp lệ trên một số kiến trúc. Hãy đo đạc và kiểm tra yêu cầu nền tảng trước khi áp dụng.

## 3. Ghép nhiều cờ vào một trường bit

Một nhóm giá trị đúng/sai thường được lưu thành nhiều biến boolean. Nếu số lượng bản ghi lớn, ta có thể biểu diễn mỗi cờ bằng một bit trong một số nguyên. Đây là **bit packing**.

Ví dụ, một tài liệu có ba cờ: đang hoạt động, đã xóa và được ghim. Ta quy ước bit 0, 1 và 2 tương ứng với ba cờ:

~~~c
#include <stdint.h>

enum {
    FLAG_ACTIVE  = 1u << 0,
    FLAG_DELETED = 1u << 1,
    FLAG_PINNED  = 1u << 2
};

uint8_t flags = 0;

/* Bật cờ */
flags |= FLAG_ACTIVE;
flags |= FLAG_PINNED;

/* Kiểm tra cờ */
if ((flags & FLAG_ACTIVE) != 0) {
    /* Tài liệu đang hoạt động */
}

/* Tắt cờ */
flags &= (uint8_t)~FLAG_PINNED;
~~~

Các phép toán chính:

- `flags | mask`: bật các bit được chọn.
- `flags & mask`: kiểm tra các bit được chọn.
- `flags & ~mask`: tắt các bit được chọn.
- `flags ^ mask`: đảo các bit được chọn.

Với một byte, ta có tối đa tám cờ độc lập. Với một từ 32 bit, ta có thể lưu tối đa 32 cờ. Việc đọc hoặc cập nhật một cờ thường chỉ cần một số phép toán bit có chi phí hằng số.

Tuy nhiên, bit packing tạo ra một số bất biến cần bảo vệ:

1. Mỗi vị trí bit phải có ý nghĩa thống nhất trong toàn bộ chương trình.
2. Các bit dành riêng phải được giữ theo quy ước, thường là bằng 0 khi tạo dữ liệu mới.
3. Mã đọc và mã ghi phải dùng cùng mặt nạ bit.
4. Cập nhật đồng thời nhiều cờ cần cơ chế đồng bộ phù hợp; phép đọc-sửa-ghi thông thường không tự động trở thành thao tác nguyên tử.

Một bitmask phù hợp khi các cờ có miền giá trị nhỏ, độc lập và thường được đọc cùng nhau. Nếu một trường có nhiều trạng thái loại trừ lẫn nhau, dùng một trường enum nhỏ có thể rõ ràng hơn nhiều bit boolean.

## 4. Ghép các trường số có miền giá trị cố định

Nếu biết giới hạn của từng trường, ta có thể cấp đúng số bit cần thiết cho mỗi trường. Giả sử một ô bản đồ có:

- x: từ 0 đến 1023, cần 10 bit.
- y: từ 0 đến 1023, cần 10 bit.
- state: từ 0 đến 15, cần 4 bit.

Tổng cộng là 24 bit, tức ba byte. Ta có thể đặt state ở bốn bit cao, y ở mười bit giữa và x ở mười bit thấp:

~~~c
#include <stdint.h>
#include <stdbool.h>

bool encode_cell(uint16_t x, uint16_t y, uint8_t state,
                 uint8_t out[3]) {
    if (x > 1023 || y > 1023 || state > 15) {
        return false;
    }

    uint32_t packed =
        ((uint32_t)state << 20) |
        ((uint32_t)y << 10) |
        (uint32_t)x;

    /* Ghi rõ thứ tự byte: big-endian */
    out[0] = (uint8_t)(packed >> 16);
    out[1] = (uint8_t)(packed >> 8);
    out[2] = (uint8_t)packed;
    return true;
}

void decode_cell(const uint8_t in[3],
                 uint16_t *x, uint16_t *y, uint8_t *state) {
    uint32_t packed =
        ((uint32_t)in[0] << 16) |
        ((uint32_t)in[1] << 8) |
        (uint32_t)in[2];

    *x = (uint16_t)(packed & 0x3FFu);
    *y = (uint16_t)((packed >> 10) & 0x3FFu);
    *state = (uint8_t)((packed >> 20) & 0x0Fu);
}
~~~

Mã hóa và giải mã đều thực hiện số phép dịch và phép AND cố định, nên có độ phức tạp thời gian `O(1)` cho mỗi ô. Mỗi ô dùng ba byte nếu ta thực sự ghi đúng ba byte như ví dụ. Nếu chỉ đặt giá trị vào một biến `uint32_t` trong bộ nhớ, biến đó vẫn thường chiếm bốn byte; không thể tự động kết luận rằng nó chỉ dùng ba byte.

Điểm quan trọng là **kiểm tra miền giá trị trước khi mã hóa**. Nếu `x` vượt quá 1023, các bit của nó có thể lấn sang trường `y` hoặc `state`. Khi giải mã, chương trình không thể biết dữ liệu đã bị lấn bit nếu định dạng không có cách phát hiện lỗi.

Khi định nghĩa định dạng lưu trữ, cần quy định thứ tự byte (endianness), số bit của từng trường, cách biểu diễn số âm, phiên bản định dạng và cách xử lý giá trị không hợp lệ. Không nên ghi trực tiếp một `struct` vào tệp rồi xem bố cục bộ nhớ của nó là định dạng ổn định.

## 5. Biểu diễn số có độ dài biến đổi

Bit packing cố định rất hiệu quả khi miền giá trị đã biết. Nhưng nếu số nguyên có độ lớn thay đổi nhiều, cấp một số byte cố định cho mọi giá trị có thể lãng phí.

**Varint** (variable-length integer) dùng nhiều byte cho một số nguyên. Mỗi byte thường dành một nhóm bit cho dữ liệu và một bit báo còn byte tiếp theo hay không. Số nhỏ thường dùng ít byte; số lớn dùng nhiều byte hơn.

Ví dụ với cách mã hóa unsigned LEB128:

- Giá trị 5 được lưu trong một byte vì vừa trong 7 bit dữ liệu.
- Giá trị 300 cần hai byte vì không vừa trong 7 bit.
- Bộ giải mã đọc từng byte, lấy 7 bit dữ liệu, dịch vào vị trí tương ứng và dừng khi bit tiếp tục bằng 0.

Varint tiết kiệm bộ nhớ khi phần lớn giá trị nhỏ, chẳng hạn ID, độ dài hoặc chênh lệch chỉ mục. Chi phí là bộ giải mã phải đọc số byte chưa biết trước, thực hiện dịch và kiểm tra điều kiện dừng. Giá trị lớn có thể cần nhiều nhánh hơn; truy cập trực tiếp phần tử thứ `i` trong một luồng varint cũng khó hơn nếu không có bảng chỉ mục hoặc điểm bắt đầu đã biết.

Một bộ giải mã an toàn phải kiểm tra ít nhất:

- Luồng có đủ byte hay bị cắt cụt.
- Số byte không vượt giới hạn của kiểu đích.
- Các bit cao không làm tràn số.
- Giá trị kết quả nằm trong miền mà ứng dụng cho phép.

Với mảng cần truy cập ngẫu nhiên thường xuyên, kiểu số nguyên có độ dài cố định có thể phù hợp hơn dù tốn thêm một ít bộ nhớ. Varint thường phù hợp với luồng tuần tự hoặc dữ liệu mà phần lớn giá trị nhỏ.

## 6. Những kỹ thuật biểu diễn gọn thường gặp

Ngoài bit packing và varint, một số kỹ thuật khác cũng giảm dung lượng bằng cách khai thác đặc điểm của dữ liệu.

| Kỹ thuật | Cách tiết kiệm | Chi phí hoặc giới hạn |
|---|---|---|
| Bitmap | Một bit biểu diễn sự hiện diện hoặc trạng thái của một phần tử trong miền chỉ số nhỏ | Cần ánh xạ chỉ số sang bit; miền rất thưa có thể lãng phí |
| Run-length encoding (RLE) | Lưu một giá trị cùng số lần lặp liên tiếp | Dữ liệu thay đổi liên tục có thể không nhỏ hơn |
| Delta encoding | Lưu chênh lệch giữa các giá trị liên tiếp thay vì lưu từng giá trị đầy đủ | Muốn giải mã phần tử ở xa có thể phải giải mã từ một mốc trước đó |
| Dictionary encoding | Thay chuỗi hoặc giá trị lặp bằng mã số ngắn | Cần bảng từ điển và quy tắc quản lý vòng đời của mã |
| Varint | Dùng ít byte cho số nguyên nhỏ | Độ dài biến đổi làm giải mã và truy cập ngẫu nhiên phức tạp hơn |

Bitmap đặc biệt hữu ích khi biểu diễn tập hợp các số nguyên trong một miền nhỏ. Nếu miền có `U` phần tử, bitmap cần khoảng `U` bit, bất kể có bao nhiêu phần tử đang hiện diện. Vì vậy, nó hiệu quả khi tập tương đối dày; với tập rất thưa trên miền cực lớn, hash set hoặc danh sách chỉ số có thể tiết kiệm hơn.

Delta encoding phù hợp với dãy đã sắp xếp hoặc các giá trị gần nhau. Chẳng hạn, thay vì lưu các vị trí 1000, 1004, 1009, 1010, ta lưu giá trị đầu 1000 rồi các chênh lệch 4, 5, 1. Nếu chênh lệch nhỏ, có thể kết hợp với varint để giảm thêm dung lượng. Nhưng việc giải mã một vị trí ở giữa dãy có thể phụ thuộc các giá trị trước đó. Chèn một phần tử cũng có thể làm thay đổi các chênh lệch lân cận.

Nén dữ liệu thường tối ưu dung lượng của một khối dữ liệu lớn và có thể tốn thêm thời gian xử lý. Đóng gói trường dữ liệu thường giữ cấu trúc trường rõ ràng và tập trung vào cách biểu diễn từng bản ghi. Hai cách có thể kết hợp, nhưng cần đo riêng chi phí mã hóa, giải mã và truy cập.

## 7. Bố cục bản ghi: lưu theo hàng hay theo cột

Khi lưu nhiều bản ghi trong một mảng, ta có thể chọn **array of structures (AoS)** hoặc **structure of arrays (SoA)**.

AoS lưu tất cả trường của một bản ghi cạnh nhau:

~~~c
struct Particle {
    float x;
    float y;
    float z;
    float mass;
};

struct Particle particles[1000];
~~~

SoA lưu riêng từng trường thành một mảng:

~~~c
struct ParticleArrays {
    float x[1000];
    float y[1000];
    float z[1000];
    float mass[1000];
};
~~~

Nếu mỗi lần xử lý cần tất cả trường của một đối tượng, AoS thường thuận tiện vì các trường gần nhau trong bộ nhớ. Nếu một phép tính chỉ quét tọa độ x của hàng nghìn đối tượng, SoA có thể tốt hơn: CPU đọc một vùng dữ liệu liên tục và không phải tải các trường y, z, mass không cần thiết. SoA cũng có thể hỗ trợ vector hóa tốt hơn.

Không có bố cục nào luôn thắng. AoS thuận lợi cho thao tác theo từng bản ghi; SoA thuận lợi cho thao tác theo từng trường. Có thể dùng bố cục lai, chẳng hạn chia dữ liệu thành các khối nhỏ, mỗi khối có một nhóm bản ghi. Quyết định nên dựa trên mẫu truy cập phổ biến và phép đo trên dữ liệu thực.

## 8. Liên hệ với các cấu trúc dữ liệu

Biểu diễn gọn thường là một lớp quyết định nằm bên dưới giao diện thao tác của cấu trúc dữ liệu.

- **Mảng và danh sách liên kết:** mảng có thể lưu phần tử liên tục, ít chi phí con trỏ và truy cập theo chỉ số nhanh. Danh sách liên kết cần thêm con trỏ cho mỗi nút; đổi lại, việc nối hoặc tách nút đã có vị trí có thể đơn giản. Nếu mỗi phần tử nhỏ, chi phí con trỏ và cấp phát nút có thể lớn hơn dữ liệu thực.
- **Stack và queue:** nếu dung lượng hoặc giới hạn phần tử đã biết, mảng vòng (circular buffer) lưu phần tử trong một vùng liên tục và dùng hai chỉ số đầu/cuối. Nó tránh cấp phát một nút cho mỗi phần tử, nhưng cần quản lý chỉ số vòng và phân biệt trạng thái đầy/rỗng.
- **Bảng băm:** một bảng có thể dùng mảng metadata nhỏ để đánh dấu ô trống, đã dùng hoặc đã xóa. Việc quét metadata gọn có thể giảm số lần tải khóa và giá trị, nhưng cần giữ nhất quán giữa trạng thái ô và dữ liệu tương ứng.
- **Heap:** heap nhị phân thường lưu trong mảng. Với chỉ số bắt đầu từ 0, con trái của nút `i` ở `2i + 1`, con phải ở `2i + 2`, cha ở `(i - 1) / 2` với `i > 0`. Cách này không cần lưu con trỏ trái/phải cho từng nút và tận dụng tính liên tục của mảng.
- **Đồ thị:** với đồ thị thưa và ít thay đổi, `CSR` (compressed sparse row) lưu `offsets` cùng một mảng `neighbors` liên tục. Các đỉnh kề của đỉnh `v` nằm trong đoạn `neighbors[offsets[v] ... offsets[v+1])`. Cách lưu này giảm chi phí con trỏ và hỗ trợ duyệt tuần tự tốt; thêm hoặc xóa cạnh thường phức tạp hơn vì có thể phải xây dựng lại các mảng.

Ví dụ `CSR` cho một đồ thị vô hướng cần lưu mỗi cạnh ở danh sách kề của cả hai đầu mút. Tổng số phần tử trong `neighbors` vì thế là `2E`, còn `offsets` có `V + 1` phần tử. Duyệt toàn bộ danh sách kề vẫn có độ phức tạp `O(V + E)`, nhưng bố cục liên tục có thể cải thiện tính cục bộ bộ nhớ và giảm chi phí cấp phát.

Các ví dụ này cho thấy giảm bộ nhớ không chỉ là đổi kiểu số nguyên. Ta cần xem cả cấu trúc bao quanh, chi phí metadata, số lần cấp phát và kiểu thao tác mà ứng dụng thực hiện.

## 9. Mô hình hóa đánh đổi bộ nhớ và thời gian

Có thể ước lượng dung lượng của một tập hợp bản ghi bằng:

`M ≈ N × (B_payload + B_padding + B_overhead) + M_aux`

Trong đó:

- N là số bản ghi.
- B_payload là số byte dữ liệu hữu ích trung bình.
- B_padding là phần đệm do căn chỉnh.
- B_overhead là chi phí phụ trên mỗi bản ghi, chẳng hạn con trỏ hoặc header.
- M_aux là bộ nhớ bổ sung như bảng chỉ mục, từ điển hoặc vùng đệm.

Đối với biểu diễn đã mã hóa, cần tính thêm dung lượng của thông tin phụ để giải mã và truy cập. Ví dụ, delta encoding có thể cần các mốc định kỳ; dictionary encoding cần bảng từ điển; CSR cần mảng offset.

Thời gian xử lý cũng nên được tách thành các phần:

`T_total = T_encode + T_decode + T_access + T_update`

Tùy workload, một phần có thể xuất hiện nhiều hơn phần còn lại. Nếu dữ liệu chỉ được ghi một lần rồi đọc hàng nghìn lần, tăng nhẹ chi phí mã hóa có thể đáng giá nếu giải mã nhanh. Nếu dữ liệu được cập nhật liên tục, biểu diễn gọn khiến việc sửa một trường phải giải mã rồi mã hóa lại toàn bộ bản ghi có thể không phù hợp.

Đóng gói thường không thay đổi độ phức tạp tiệm cận của thao tác: đọc một trường bằng mặt nạ bit vẫn là `O(1)`, duyệt một mảng vẫn là `O(N)`. Tuy nhiên, nó thay đổi hằng số, số byte phải di chuyển, khả năng tận dụng cache và đôi khi thay đổi cách truy cập ngẫu nhiên. Với dữ liệu lớn, các yếu tố này có thể ảnh hưởng rõ đến hiệu năng.

## 10. Quy trình chọn cách đóng gói

Khi thiết kế một biểu diễn gọn, hãy đi theo các bước sau:

1. **Xác định miền giá trị.** Ghi rõ giá trị nhỏ nhất, lớn nhất, số trạng thái và khả năng tăng miền trong tương lai. Chỉ cấp ít bit khi giới hạn đó là một phần được bảo đảm của mô hình dữ liệu.
2. **Xác định thao tác chính.** Phân biệt truy cập ngẫu nhiên, duyệt tuần tự, cập nhật từng trường, tìm kiếm và truyền dữ liệu. Tần suất của mỗi thao tác quyết định chi phí nào cần ưu tiên.
3. **Chọn biểu diễn đơn giản nhất đáp ứng yêu cầu.** Thử sắp xếp trường để giảm padding, dùng kiểu số phù hợp hoặc gom cờ trước khi chọn định dạng mã hóa phức tạp.
4. **Định nghĩa bất biến và định dạng.** Quy định vị trí bit, thứ tự byte, giá trị dành riêng, cách biểu diễn số âm, phiên bản và quy tắc xử lý dữ liệu sai.
5. **Đo trên workload đại diện.** So sánh dung lượng thực tế, tốc độ đọc/ghi, thời gian giải mã, mức sử dụng bộ nhớ đệm và chi phí cập nhật. Đo cả trường hợp dữ liệu nhỏ lẫn dữ liệu lớn nếu cả hai đều xuất hiện.
6. **Giữ đường giải mã có thể kiểm tra.** Kiểm tra độ dài đầu vào, tràn số, chỉ số và miền giá trị trước khi dùng dữ liệu. Viết kiểm thử cho giá trị biên và dữ liệu bị cắt cụt.

Một định dạng nhỏ hơn không tự động là định dạng tốt hơn. Nếu việc giải mã làm mã nguồn khó hiểu, tăng lỗi dữ liệu hoặc cản trở cập nhật, phần tiết kiệm bộ nhớ có thể không đáng giá. Với dữ liệu cần lưu lâu dài, khả năng tương thích giữa phiên bản thường quan trọng ngang với kích thước.

## 11. Kết luận

Đóng gói trường dữ liệu giúp giảm padding, gom cờ, biểu diễn miền giá trị nhỏ bằng ít bit và tận dụng các mẫu lặp hoặc chênh lệch. Đổi lại, chương trình phải tuân thủ quy tắc mã hóa và trả chi phí giải mã, kiểm tra miền giá trị hoặc quản lý chỉ mục phụ.

Khi lựa chọn cấu trúc dữ liệu, hãy xem xét đồng thời giao diện thao tác, bất biến, dung lượng và mẫu truy cập. Mảng, hash table, heap hay đồ thị có thể dùng những biểu diễn vật lý khác nhau tùy workload. Một thiết kế phù hợp là thiết kế có thể giải thích rõ, kiểm tra được, đáp ứng giới hạn bộ nhớ và giữ chi phí thời gian hợp lý cho các thao tác thực tế.
