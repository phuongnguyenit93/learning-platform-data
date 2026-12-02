# Argon2i và Argon2d

**Chương:** Argon2  
**Chủ đề:** Argon2i và Argon2d  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí và nâng cấp hash trong luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **Argon2i** và **Argon2d** ở cơ chế chọn vị trí truy cập bộ nhớ (*memory addressing*).
2. Phân tích đánh đổi giữa khả năng hạn chế **rò rỉ kênh kề** (*side-channel leakage*) và khả năng chống **đánh đổi thời gian–bộ nhớ** (*time–memory trade-off*).
3. Mô tả vì sao **Argon2id kết hợp hai cơ chế** và thường là lựa chọn phù hợp cho password hashing của ứng dụng.
4. Đọc cấu trúc hash Argon2 và diễn giải các tham số `m`, `t`, `p`, salt, phiên bản thuật toán.
5. Thử tạo hash của từng biến thể trong môi trường học tập, đồng thời triển khai verify và chuyển đổi hash cũ sang Argon2id một cách có kiểm soát.

## 1. Bối cảnh: vì sao Argon2 có nhiều biến thể?

Khi lưu mật khẩu, máy chủ không nên giữ mật khẩu gốc hoặc mã hóa mật khẩu bằng một khóa để sau này giải mã. Thay vào đó, ứng dụng dùng **password KDF** tạo một bộ xác minh một chiều, sau đó kiểm tra mật khẩu người dùng nhập bằng API xác minh.

Hàm hash tổng quát như SHA-256 được thiết kế để tính nhanh. Nếu kẻ tấn công lấy được cơ sở dữ liệu chứa các SHA-256 hash mật khẩu, họ có thể thử một lượng lớn ứng viên offline. **Argon2** được thiết kế để mỗi lần thử cần một khối lượng công việc và **bộ nhớ đáng kể**; điều này làm cho các đợt đoán hàng loạt trên phần cứng song song đắt hơn.

Tuy nhiên, cách một chương trình dùng bộ nhớ cũng tạo các rủi ro khác. Nếu vị trí truy cập bộ nhớ phụ thuộc vào bí mật, một tác nhân có thể quan sát thời gian thực thi hoặc dấu vết cache trong một số môi trường. Nếu vị trí truy cập được định trước và không phụ thuộc bí mật, việc đánh đổi bộ nhớ lấy phép tính lại có thể có đặc tính khác. Vì vậy họ thuật toán Argon2 có các biến thể:

| Biến thể | Cách chọn vị trí truy cập bộ nhớ | Trọng tâm đánh đổi |
| --- | --- | --- |
| **Argon2i** | *Data-independent addressing*: mẫu truy cập không phụ thuộc mật khẩu/dữ liệu bí mật đang xử lý | Hạn chế rò rỉ qua mẫu truy cập bộ nhớ, thích hợp khi cần quan tâm đến loại kênh kề này |
| **Argon2d** | *Data-dependent addressing*: mẫu truy cập chịu ảnh hưởng của dữ liệu nội bộ đã được tính | Tăng mức khó khăn đối với một số kiểu đánh đổi thời gian–bộ nhớ; cần thận trọng với kênh kề |
| **Argon2id** | Kết hợp giai đoạn truy cập độc lập và phụ thuộc dữ liệu | Cân bằng hai mục tiêu; lựa chọn mặc định thực tiễn cho nhiều hệ thống lưu mật khẩu |

Tên thuật toán phải được hiểu chính xác. `Argon2i`, `Argon2d` và `Argon2id` là **ba chế độ vận hành của họ Argon2**, không phải tên của ba hãng phần mềm hay ba cách mã hóa hai chiều.

## 2. Argon2 xử lý mật khẩu và bộ nhớ như thế nào?

Ở mức khái niệm, Argon2 nhận mật khẩu và salt, cùng tham số chi phí; sau đó điền và cập nhật một vùng bộ nhớ làm việc trước khi tạo kết quả dẫn xuất.

Các đầu vào/cấu hình đáng chú ý:

- **Password**: chuỗi bí mật do người dùng nhập, phải xử lý Unicode/byte nhất quán và không ghi log.
- **Salt**: giá trị ngẫu nhiên riêng từng lần tạo hash; **không cần giữ bí mật** và thường được lưu ngay trong chuỗi hash.
- **`m` — memory cost**: quy định mức bộ nhớ làm việc; ở nhiều API thông dụng đơn vị là KiB.
- **`t` — time cost**: số lượt xử lý qua vùng bộ nhớ (*passes*).
- **`p` — parallelism**: số lane xử lý song song trong một phép dẫn xuất.
- **Variant/version**: cho biết dùng Argon2i/d/id và phiên bản kỹ thuật của thuật toán.
- **Hash length**: độ dài kết quả dẫn xuất, khác với giới hạn độ dài mật khẩu đầu vào.

Một phép Argon2 sử dụng nhiều khối bộ nhớ, mỗi khối cơ bản 1 KiB. Thuật toán xử lý các khối thông qua nhiều lượt, trong đó **quy tắc chọn khối tham chiếu** là điểm phân biệt Argon2i và Argon2d.

```mermaid
flowchart TD
    A["Password + salt + tham số m/t/p"] --> B["Khởi tạo trạng thái và vùng bộ nhớ"]
    B --> C{"Chế độ truy cập bộ nhớ"}
    C -->|Argon2i| D["Chọn vị trí tham chiếu độc lập với nội dung bí mật"]
    C -->|Argon2d| E["Chọn vị trí tham chiếu phụ thuộc dữ liệu đã tính"]
    C -->|Argon2id| F["Kết hợp hai chiến lược theo giai đoạn"]
    D --> G["Điền/cập nhật các khối qua t lượt"]
    E --> G
    F --> G
    G --> H["Xuất kết quả password KDF"]
```

Sơ đồ mô tả tư tưởng chính, **không phải đặc tả thuật toán từng vòng**. Để triển khai, chỉ nên dùng thư viện Argon2 được duy trì và kiểm thử; không tự lập trình thao tác khối, hàm nén hoặc chỉ số bộ nhớ bằng sơ đồ trên.

## 3. Argon2i: truy cập bộ nhớ độc lập dữ liệu

### 3.1. Data-independent memory addressing là gì?

Với Argon2i, các địa chỉ khối được truy cập được sinh theo quy tắc **không phụ thuộc vào nội dung bí mật của các khối đã tính**. Điều này khiến dấu vết về **vị trí** truy cập bộ nhớ ít tiết lộ thông tin mật khẩu hơn so với chế độ truy cập phụ thuộc dữ liệu.

Một ví dụ để hình dung:

```text
Argon2i — minh họa ý tưởng, không phải địa chỉ thực:
  Đầu vào P1 -> lịch truy cập: [khối 3, khối 7, khối 1, ...]
  Đầu vào P2 -> lịch truy cập: [khối 3, khối 7, khối 1, ...]

Khi các tham số và điều kiện công khai liên quan như nhau,
quy tắc tạo chỉ số không lấy nội dung bí mật của P1/P2 làm đầu vào.
```

**Lưu ý:** ví dụ cố tình đơn giản hóa. Không có nghĩa toàn bộ việc tính Argon2i diễn ra giống hệt giữa hai mật khẩu, và cũng **không có nghĩa Argon2i miễn nhiễm mọi side channel**. Thời gian chương trình, hệ điều hành, phần cứng, lỗi triển khai hoặc các thao tác bên ngoài thuật toán vẫn cần được bảo vệ.

### 3.2. Khi nào ưu điểm này quan trọng?

Khi kẻ tấn công có khả năng quan sát dấu vết cache/bộ nhớ của tiến trình đang xác minh mật khẩu, **mẫu truy cập phụ thuộc dữ liệu** là một nguồn thông tin có thể bị khai thác, tùy môi trường và giả định tấn công. Ví dụ hệ thống đa tenant, máy chủ dùng chung tài nguyên, môi trường có đối tượng không đáng tin cùng chạy hoặc bối cảnh cần đánh giá kỹ kênh kề.

Argon2i giảm bề mặt rò rỉ cụ thể đó. Đây là cơ sở để hiểu vì sao một biến thể được thiết kế theo hướng tránh địa chỉ phụ thuộc dữ liệu vẫn hữu ích dù nó có những đánh đổi khác.

### 3.3. Đánh đổi về time–memory trade-off

Một kẻ tấn công không nhất thiết phải giữ đủ bộ nhớ mà thuật toán dự tính; họ có thể thử **giữ ít bộ nhớ hơn và tính lại các giá trị trung gian**. Đây gọi là *time–memory trade-off* (TMTO). Tùy cấu trúc truy cập, số lượt và tham số, cách tiết kiệm RAM có thể khả thi với chi phí tính toán bổ sung.

Các phân tích về Argon2i đã cho thấy cần chú ý đến TMTO và cấu hình đủ số lượt/chi phí. **Không kết luận đơn giản rằng Argon2i luôn mạnh hơn Argon2d**, hoặc cứ `t=1` là phù hợp cho mọi mục đích. Tham số phải theo các khuyến nghị chuyên môn hiện hành và phần cứng triển khai.

## 4. Argon2d: truy cập bộ nhớ phụ thuộc dữ liệu

### 4.1. Data-dependent memory addressing là gì?

Với Argon2d, lựa chọn khối bộ nhớ tiếp theo phụ thuộc vào các giá trị nội bộ đã được tính. Những giá trị đó có liên hệ mật mã với mật khẩu và dữ liệu xử lý. Vì vậy hai mật khẩu khác nhau có thể dẫn đến **mẫu truy cập bộ nhớ khác nhau**.

```text
Argon2d — minh họa ý tưởng, không phải địa chỉ thực:
  Đầu vào P1 -> dữ liệu trung gian A -> [khối 2, khối 8, khối 6, ...]
  Đầu vào P2 -> dữ liệu trung gian B -> [khối 5, khối 1, khối 9, ...]
```

Mẫu truy cập phụ thuộc nội dung tạo thêm trở ngại cho một số cách cắt giảm bộ nhớ bằng việc tính lại trạng thái. Đây là lý do Argon2d được xem xét trong các bối cảnh mà **kháng đánh đổi thời gian–bộ nhớ** là ưu tiên và nguy cơ quan sát truy cập bộ nhớ được kiểm soát chặt.

### 4.2. Rủi ro side-channel

Điểm đánh đổi là dấu vết cache hoặc vị trí truy cập có thể phụ thuộc dữ liệu bí mật. Trong môi trường có kẻ tấn công cùng chia sẻ phần cứng hoặc quan sát thực thi, cần thận trọng với nguy cơ rò rỉ.

Không khẳng định một cách máy móc rằng “chỉ cần chạy Argon2d thì mật khẩu sẽ bị lộ”. Kênh kề phải có **điều kiện quan sát và khai thác cụ thể**. Nhưng với ứng dụng xác thực thông thường, tránh được loại rủi ro này ngay từ lựa chọn biến thể thường là quyết định hợp lý hơn.

### 4.3. Có nên chọn Argon2d để lưu mật khẩu người dùng?

**Thông thường không.** Với các ứng dụng web, mobile, API hoặc môi trường đa tenant, **Argon2id** là lựa chọn cân bằng và được khuyến nghị rộng rãi cho password hashing. Argon2d có thể được cân nhắc trong bối cảnh chuyên biệt mà người thiết kế có mô hình đe dọa rõ ràng và bảo đảm kênh kề không phải yếu tố đáng lo, nhưng không nên chọn chỉ vì cho rằng chữ “d” đồng nghĩa với “độ mạnh cao hơn”.

## 5. Argon2id kết hợp hai biến thể ra sao?

Argon2id sử dụng **data-independent addressing** ở **nửa đầu của lượt đầu tiên** qua bộ nhớ, rồi sử dụng **data-dependent addressing** cho phần còn lại. Cách kết hợp này nhằm hạn chế một số kiểu rò rỉ kênh kề ở giai đoạn đầu, đồng thời đạt các đặc tính chống TMTO tốt hơn so với việc chỉ dùng một chiến lược trong nhiều mô hình.

```text
Argon2i:
  [ độc lập dữ liệu ] [ độc lập dữ liệu ] ... qua các lượt

Argon2d:
  [ phụ thuộc dữ liệu ] [ phụ thuộc dữ liệu ] ... qua các lượt

Argon2id:
  Lượt đầu: [ độc lập dữ liệu: nửa đầu ] [ phụ thuộc dữ liệu: nửa sau ]
  Các lượt sau: [ phụ thuộc dữ liệu ] [ phụ thuộc dữ liệu ] ...
```

Đây là diễn giải khái niệm dựa trên mô tả của Argon2id; không biểu diễn toàn bộ logic lane/slice hoặc phép nén trong đặc tả. **Argon2id không phải là “hash Argon2i xong rồi hash Argon2d”** và cũng không phải cách tự ghép hai chuỗi hash ở cấp ứng dụng. Nó là biến thể có cơ chế trộn được định nghĩa ở cấp thuật toán.

| Câu hỏi | Argon2i | Argon2d | Argon2id |
| --- | --- | --- | --- |
| Vị trí đọc bộ nhớ phụ thuộc dữ liệu bí mật? | Không theo cơ chế đánh địa chỉ của Argon2i | Có | Một phần, theo giai đoạn |
| Giảm nguy cơ lộ qua mẫu truy cập bộ nhớ? | Được thiết kế hướng tới mục tiêu đó | Ít phù hợp hơn khi side channel là mối lo | Kết hợp yếu tố truy cập độc lập để cân bằng |
| Có tính memory-hard? | Có | Có | Có |
| Cần salt riêng và cấu hình m/t/p? | Có | Có | Có |
| Thích hợp làm mặc định lưu mật khẩu ứng dụng mới? | Chỉ khi có lý do/mô hình phù hợp | Thường không | **Thường có** |
| Tự loại bỏ mọi rủi ro brute force? | Không | Không | Không |

Hãy diễn đạt chính xác: **Argon2id giảm bớt những đánh đổi đã biết giữa hai cách truy cập bộ nhớ, chứ không chứng minh hệ thống miễn nhiễm kênh kề hay brute force**.

## 6. Mô hình đe dọa: offline guessing khác side channel

Hai nhóm tấn công có điểm xuất phát khác nhau:

### 6.1. Kẻ tấn công có bản sao hash và salt (offline)

Đối phương có thể thử nhiều mật khẩu trên hạ tầng của họ. Họ không cần quan sát tiến trình xác thực của máy chủ. Lúc này điều quan trọng là:

- Mật khẩu người dùng có khó đoán và khác với mật khẩu dịch vụ khác không?
- Mỗi bản ghi có salt ngẫu nhiên riêng không?
- Password KDF có thông số `m/t/p` đủ phù hợp để tăng chi phí từng phép thử không?
- Có hash yếu cũ như MD5/SHA-256 trực tiếp hoặc bcrypt cost thấp còn nằm trong DB không?
- Có pepper giữ riêng ngoài database không, nếu kiến trúc sử dụng cơ chế đó?

Rate limit của trang đăng nhập **không chặn được** kẻ tấn công chạy Argon2 trên máy riêng khi hash bị lộ.

### 6.2. Kẻ tấn công quan sát thực thi (side channel)

Đối phương cố suy ra thông tin từ thời gian, dấu vết cache, tranh chấp bộ nhớ hoặc hành vi phần cứng trong quá trình máy chủ xử lý mật khẩu. Đây là mối đe dọa khác với việc chỉ sở hữu bản sao DB.

Đối với loại rủi ro này, cách tạo địa chỉ truy cập bộ nhớ có ý nghĩa:

- Argon2i dùng lịch đánh địa chỉ độc lập dữ liệu.
- Argon2d sử dụng dữ liệu trung gian để chọn địa chỉ và cần đánh giá thêm rủi ro.
- Argon2id cung cấp sự cân bằng được thiết kế dành cho nhiều mục đích, trong đó có password hashing.

Các khía cạnh khác vẫn quan trọng: thư viện an toàn, cô lập workload, không log mật khẩu, quản lý bộ nhớ/secret, TLS, quyền truy cập hệ thống và cập nhật bản vá.

```mermaid
flowchart TD
    A["Đánh giá ứng dụng lưu mật khẩu"] --> B{"Rủi ro chính đang xem xét?"}
    B -->|Lộ DB và dò đoán offline| C["Salt riêng + memory-hard KDF + m/t/p thích hợp"]
    B -->|Quan sát mẫu truy cập bộ nhớ| D["Chọn biến thể có mô hình side channel phù hợp"]
    C --> E["Argon2id thường là lựa chọn thực tiễn"]
    D --> E
    E --> F["Benchmark và giới hạn tài nguyên server"]
    F --> G["Rate limit/MFA và kế hoạch nâng cấp hash"]
```

## 7. Tham số m, t, p ảnh hưởng các biến thể thế nào?

Ba biến thể dùng cùng nhóm tham số cơ bản, nhưng hiệu quả và đánh đổi không thể được đánh giá chỉ bằng tên biến thể.

| Tham số | Ý nghĩa | Sai lầm hay gặp |
| --- | --- | --- |
| `m` | Mức bộ nhớ làm việc của **một phép KDF**; trong nhiều thư viện tính theo KiB | Nhầm KiB thành byte hoặc nhân `m` với `p` dù `m` là tổng bộ nhớ |
| `t` | Số pass đi qua vùng nhớ | Cho rằng `t=3` của Argon2 tương đương ba vòng PBKDF2 hoặc bcrypt cost 3 |
| `p` | Số lane/mức song song trong một phép tính | Nhầm với số request đăng nhập có thể chạy cùng lúc |
| `salt_len` | Độ dài salt ngẫu nhiên | Cho rằng salt là bí mật hoặc cần dùng lại salt cũ khi rehash |
| `hash_len` | Độ dài kết quả dẫn xuất | Nghĩ tăng độ dài hash thay thế được tăng memory cost/time cost |

Ví dụ **tham số minh họa** khi dùng `argon2-cffi`:

```text
memory_cost = 65536  # KiB = 64 MiB
time_cost   = 3      # 3 passes
parallelism = 1      # 1 lane
salt_len    = 16     # 16 byte ngẫu nhiên cho salt
hash_len    = 32     # 32 byte kết quả
```

Đây không phải mức tối ưu áp dụng cho mọi hệ thống. RFC 9106 cung cấp các cấu hình tham chiếu cho Argon2id, trong đó có trường hợp dùng nhiều bộ nhớ với ít pass và trường hợp hạn chế bộ nhớ; yêu cầu thực tế phải đối chiếu với môi trường và hướng dẫn hiện hành. Nếu có yêu cầu triển khai riêng như FIPS, cần đánh giá thuật toán được phép dùng trong bối cảnh đó.

### 7.1. Hiểu đúng bộ nhớ khi chạy đồng thời

Nếu một lần Argon2id cần xấp xỉ **64 MiB**, thì **50 lần hash/verify đồng thời** có thể yêu cầu khoảng **3.200 MiB (3,125 GiB)** cho các vùng nhớ chính của KDF, chưa tính overhead, runtime và dịch vụ khác.

```text
Bộ nhớ KDF gần đúng = số phép thực thi đồng thời × memory_cost mỗi phép
                    = 50 × 64 MiB
                    = 3.200 MiB
```

**Tăng `p` không nhất thiết nhân `m` lên p lần**; `m` biểu diễn tổng bộ nhớ theo cấu hình Argon2. Nhưng **nhiều yêu cầu song song độc lập** vẫn nhân mức bộ nhớ và có thể gây cạn RAM.

### 7.2. Tối ưu theo phần cứng không đồng nghĩa giảm work factor

Một máy chủ CPU mạnh có thể chạy phép KDF nhanh hơn. Một đối phương sử dụng GPU hoặc nhiều máy có hệ số tăng tốc khác. Chọn tham số cần kết hợp benchmark server với mô hình đe dọa; không suy từ một con số độ trễ rằng kẻ tấn công sẽ cần chính xác bao nhiêu giờ để phá mật khẩu.

## 8. Nhận diện các biến thể từ chuỗi hash

Nhiều thư viện Argon2 xuất chuỗi mã hóa theo dạng PHC có tên biến thể, phiên bản, tham số, salt và kết quả:

```text
$argon2i$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
$argon2d$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Đây là **mẫu cấu trúc**, không phải hash thực tế. Dấu phân cách, cách mã hóa salt/hash và tham số được thư viện xử lý. `v=19` là giá trị phiên bản Argon2 tương ứng version 0x13, không phải phiên bản ứng dụng.

Ba prefix khác nhau **phản ánh chế độ thuật toán khác nhau**. Khi xác minh bản ghi cũ, cần đúng biến thể, salt và tham số đã dùng lúc tạo. Không thể đổi prefix từ `$argon2d$` thành `$argon2id$` rồi coi hash đã được nâng cấp — kết quả dẫn xuất khác nhau.

**Không tự xử lý hash bằng cách tách chuỗi rồi so sánh `SHA256(candidate)` với phần cuối.** Dùng hàm `verify` của thư viện được duy trì, và hạn chế những định dạng/phương thức mà hệ thống có chủ đích hỗ trợ.

## 9. Ví dụ Python: quan sát khác biệt Argon2i và Argon2d

Ví dụ sử dụng `argon2-cffi`. Đoạn đầu **chỉ dành cho học tập hoặc kiểm thử tương thích**, không phải hướng dẫn triển khai Argon2d làm mặc định trong ứng dụng web.

```python
# Cài trong môi trường dự án: python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type

def create_example_hash(password: str, variant: Type) -> str:
    ph = PasswordHasher(
        type=variant,
        memory_cost=65536,  # KiB = 64 MiB; tham số ví dụ
        time_cost=3,
        parallelism=1,
        salt_len=16,
        hash_len=32,
    )
    return ph.hash(password)  # Salt được thư viện tạo riêng mỗi lần.

synthetic_password = "chi-la-mat-khau-gia-lap-trong-test"

for variant in (Type.I, Type.D, Type.ID):
    encoded = create_example_hash(synthetic_password, variant)
    print(encoded.split("$")[1])  # argon2i, argon2d, argon2id
```

Khi chạy đoạn ví dụ trong môi trường phù hợp, ba giá trị prefix cho biết chế độ được chọn. **Không so sánh hai chuỗi hash** để quyết định biến thể nào “mạnh nhất”: do salt mới được tạo ở mỗi lần hash và các thuật toán khác nhau, hash sẽ khác nhau theo thiết kế, không phải thước đo bảo mật.

### 9.1. Lưu mật khẩu mới bằng Argon2id

Đối với ứng dụng password hashing thông thường, chọn Argon2id khi thư viện và môi trường cho phép:

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,   # KiB = 64 MiB, cần benchmark
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def hash_password_new(plaintext: str) -> str:
    # Kiểm tra kích thước, chuẩn hóa và chính sách mật khẩu ở tầng ứng dụng.
    # Không log plaintext.
    return current_hasher.hash(plaintext)

def verify_and_maybe_upgrade(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        # Thư viện đọc thông tin biến thể và tham số từ encoded hash.
        current_hasher.verify(stored_hash, candidate)
    except (InvalidHashError, VerificationError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        return True, current_hasher.hash(candidate)

    return True, None
```

**Chú ý về tương thích:** kiểm thử phiên bản `argon2-cffi` thực tế với các hash `argon2i`/`argon2d` hiện có. Nếu ứng dụng đã dùng các định dạng khác ngoài Argon2 hoặc quy tắc tiền xử lý/pepper riêng, phải có tầng dispatch theo định dạng đã cho phép; không mặc định một ví dụ ngắn xử lý mọi cơ chế legacy.

Các đường **đăng ký, đổi mật khẩu, reset mật khẩu và rehash sau đăng nhập** nên dùng cùng cấu hình Argon2id hiện hành. Khi nâng cấp, chỉ tạo hash mới từ **mật khẩu gốc đã xác minh thành công**, sử dụng salt mới.

### 9.2. Những việc ví dụ không tự bảo vệ

- Không bao gồm rate limit, MFA/passkey, CSRF protection hoặc phát hành phiên.
- Không kiểm tra mật khẩu bị lộ, giới hạn kích thước body và xử lý Unicode nhất quán.
- Không xử lý tình trạng DB bị ghi đồng thời. Khi có hash mới, cần **compare-and-swap** để tránh ghi đè một lần đổi mật khẩu vừa xảy ra.
- Không mô tả cách thêm pepper. Nếu có pepper, phải quản lý bí mật ngoài DB và xác minh đúng scheme/version cũ trước khi chuyển đổi.
- Không giới hạn concurrency của KDF; production cần ngân sách bộ nhớ và giới hạn lưu lượng.

## 10. Khi hệ thống đang dùng Argon2i hoặc Argon2d

Một ứng dụng cũ có thể đã sử dụng Argon2i hoặc Argon2d với salt và tham số hợp lệ. Khi chuyển sang Argon2id, **không cần xóa tài khoản** và không nên tự ý thay đổi prefix trong DB.

Một chiến lược chuyển đổi:

1. Ghi nhận định dạng hash cũ được hỗ trợ, xác định chính xác biến thể, version, tham số và quy tắc xử lý mật khẩu cũ.
2. Khi đăng nhập, xác minh mật khẩu theo **đúng bộ xác minh đã lưu**.
3. Nếu đúng và cần nâng cấp, dùng mật khẩu vừa xác minh để tạo **Argon2id hash mới** với salt mới và tham số hiện hành.
4. Cập nhật DB **có điều kiện** để không ghi đè kết quả của giao dịch đổi mật khẩu/reset chạy song song.
5. Theo dõi tỷ lệ hash theo biến thể và cấu hình; cân nhắc quy trình đặt lại mật khẩu an toàn cho tài khoản lâu không hoạt động.
6. Kiểm thử các hash legacy thực tế bằng dữ liệu giả lập/fixture kiểm thử, bao gồm thay đổi thư viện và chính sách Unicode.

```mermaid
flowchart TD
    A["Người dùng đăng nhập"] --> B["Đọc encoded hash cũ"]
    B --> C["Verify bằng biến thể/phiên bản/tham số trong hash"]
    C --> D{"Mật khẩu hợp lệ?"}
    D -->|Không| E["Từ chối đăng nhập; kiểm soát thử sai"]
    D -->|Có| F{"Hash cần nâng cấp?"}
    F -->|Không| G["Tiếp tục MFA/chính sách phiên"]
    F -->|Có| H["Hash lại mật khẩu vừa verify bằng Argon2id + salt mới"]
    H --> I["Cập nhật có điều kiện; tránh ghi đè"]
    I --> G
```

**Lưu ý bảo mật:** việc thay đổi từ Argon2d sang Argon2id không có nghĩa tất cả rủi ro cũ đã biến mất. Nếu từng có sự cố lộ hash, xử lý sự cố và đánh giá mật khẩu yếu vẫn cần thực hiện; rehash thành công không tự thu hồi dữ liệu cũ đã bị sao chép.

## 11. Argon2i, Argon2d và hai lựa chọn khác trong module

Để đặt các biến thể vào đúng bức tranh tổng thể:

| Giải pháp | Đặc điểm bảo vệ password hash | Khi nào cân nhắc |
| --- | --- | --- |
| **Argon2id** | Memory-hard, kết hợp cách truy cập độc lập và phụ thuộc dữ liệu | Lựa chọn thường dùng cho ứng dụng mới nếu được hỗ trợ |
| **Argon2i** | Memory-hard, dữ liệu không quyết định địa chỉ truy cập | Khi mô hình kênh kề và yêu cầu tương thích có lý do cụ thể |
| **Argon2d** | Memory-hard, địa chỉ truy cập phụ thuộc dữ liệu | Chỉ trường hợp chuyên biệt đã đánh giá side channel |
| **scrypt** | Memory-hard với tham số chi phí riêng | Phương án thay thế khi không thể dùng Argon2id |
| **bcrypt** | Có cost điều chỉnh, không memory-hard tương đương Argon2id/scrypt; nhiều thư viện giới hạn 72 byte | Tiếp tục hỗ trợ/migration của hệ thống hiện có |
| **PBKDF2-HMAC** | Cost theo số vòng HMAC; không memory-hard | Khi có yêu cầu tương thích, nền tảng hoặc tiêu chuẩn riêng |
| **SHA-256 trực tiếp** | Tính rất nhanh, không phải password KDF chuyên dụng | **Không dùng riêng để lưu mật khẩu** |

Tất cả password KDF phù hợp đều cần **salt riêng**, tham số được lựa chọn đúng, thư viện được duy trì và quy trình tăng chi phí khi phần cứng thay đổi. Không so sánh các con số `t`, `cost`, `N`, `iterations` giữa thuật toán bằng phép so sánh số học đơn giản.

## 12. Kiểm soát tài nguyên và chống lạm dụng đăng nhập

Argon2id có thể dùng bộ nhớ đáng kể cho **mỗi** lần verify. Điều này làm offline guessing đắt hơn, nhưng cũng tạo rủi ro nếu kẻ tấn công gửi nhiều request đăng nhập hợp lệ về cú pháp.

Các điểm cần thiết kế:

- **Rate limit nhiều chiều** theo tài khoản, nguồn truy cập và dấu hiệu rủi ro; tránh chỉ dựa vào IP hoặc khóa tài khoản vô thời hạn sau vài lần sai.
- **Giới hạn kích thước đầu vào** và HTTP body trước khi đưa dữ liệu vào KDF. Mật khẩu/passphrase phải được phép đủ dài, nhưng không cho phép payload khổng lồ.
- **Giới hạn số KDF đồng thời** theo ngân sách CPU/RAM của cả dịch vụ, không chỉ của endpoint đăng nhập. Đăng ký, đăng nhập, reset và đổi mật khẩu có thể chia sẻ tài nguyên.
- **Thử tải thực tế** bằng độ trễ p50/p95/p99, CPU, memory peak, hàng đợi và timeout; tránh chọn `m/t/p` bằng cảm giác.
- **MFA/passkey** và quản lý phiên giúp giảm tác động của mật khẩu bị đoán/đã lộ, nhưng không thay thế password hashing.
- **Thông báo lỗi chung** để tránh tiết lộ sự tồn tại tài khoản; cân nhắc chênh lệch thời gian với ngân sách tài nguyên để không biến yêu cầu tới tài khoản không tồn tại thành đường gây DoS.
- **Không ghi mật khẩu, prehash, pepper hoặc token vào log**; hash cũng là dữ liệu nhạy cảm cần kiểm soát truy cập.

Không nên chọn Argon2d rồi kỳ vọng tăng tốc hoặc giảm bộ nhớ hơn Argon2id. Biến thể nào cũng phải được benchmark theo môi trường cụ thể và mô hình rủi ro đã xác định.

## 13. Những nhận định sai thường gặp

| Nhận định | Vì sao chưa đúng | Cách hiểu phù hợp |
| --- | --- | --- |
| “Argon2d mạnh hơn vì truy cập phụ thuộc dữ liệu” | Bỏ qua nguy cơ side channel, so sánh thiếu mô hình tấn công | Argon2d có đánh đổi bảo mật riêng; Argon2id thường phù hợp hơn cho password hashing |
| “Argon2i luôn an toàn vì không có data-dependent access” | Không loại bỏ mọi kênh kề hoặc tấn công trên ứng dụng/thư viện | Chỉ giảm một nhóm rủi ro liên quan mẫu truy cập |
| “Argon2id là hai hàm hash lồng nhau” | Hiểu sai đặc tả chế độ kết hợp | Argon2id là biến thể được định nghĩa ở cấp thuật toán |
| “Chỉ cần chọn Argon2id, không cần salt” | Thiếu salt làm tăng khả năng tái sử dụng kết quả tính trước và lộ trùng mật khẩu | Sinh salt ngẫu nhiên riêng mỗi lần hash |
| “Tăng `p` từ 1 lên 4 làm RAM gấp bốn” | `m` là ngân sách tổng bộ nhớ cho một phép tính, không phải nhân trực tiếp với p | Đọc đúng đơn vị API và benchmark |
| “`t=3` của Argon2 mạnh bằng bcrypt cost=3” | Khác thuật toán và thang đo | Chọn tham số độc lập theo tài liệu và benchmark |
| “Đổi tiền tố hash là xong migration” | Xác minh sẽ sai và không tạo được hash của biến thể mới | Verify hash cũ; rehash từ mật khẩu đúng sau đó |
| “Argon2 chặn hoàn toàn brute force” | Kẻ tấn công vẫn có thể thử mật khẩu yếu; KDF tăng chi phí, không tạo entropy | Kết hợp passphrase mạnh, salt, KDF, rate limit và MFA |
| “Tăng memory_cost vô hạn sẽ an toàn hơn” | Có thể gây OOM, nghẽn đăng nhập và DoS | Đặt ngân sách tài nguyên, benchmark dưới tải |
| “Hash Argon2 có thể giải mã để di chuyển sang Argon2id” | Password hash là bộ xác minh một chiều | Chuyển đổi khi có mật khẩu gốc đúng hoặc qua reset có kiểm soát |

## 14. Bài tập tình huống

Một doanh nghiệp có ba dịch vụ dùng chung hệ xác thực. Hệ thống cũ lưu Argon2i, một dịch vụ thử nghiệm từng dùng Argon2d; bản triển khai mới dự kiến Argon2id. Các bản ghi có encoded hash kèm salt và tham số.

**Câu hỏi 1.** Vì sao không nên chỉ đổi tên `argon2i` trong DB thành `argon2id`?

**Gợi ý:** Vì thuật toán dùng cách truy cập bộ nhớ khác nhau và kết quả dẫn xuất không tương đương. Phải verify mật khẩu bằng hash cũ rồi tạo hash Argon2id mới từ mật khẩu vừa xác minh.

**Câu hỏi 2.** Dịch vụ mới chạy ở môi trường có nhiều workload cùng chia sẻ CPU/cache. Có nên chọn Argon2d làm mặc định vì cho rằng chống tấn công GPU tốt nhất?

**Gợi ý:** Không nên chọn theo một tiêu chí duy nhất. Data-dependent memory addressing tạo nguy cơ side channel cần xem xét trong môi trường dùng chung. Argon2id là lựa chọn mặc định cân bằng hơn cho password hashing.

**Câu hỏi 3.** Nếu mỗi Argon2id verify dùng 64 MiB và có 40 phép chạy đồng thời, chỉ tính bộ nhớ chính của KDF cần khoảng bao nhiêu?

**Gợi ý:** `40 × 64 MiB = 2.560 MiB = 2,5 GiB`, chưa gồm bộ nhớ hệ điều hành, runtime và các dịch vụ khác.

**Câu hỏi 4.** Hai tài khoản cùng mật khẩu có bắt buộc cùng hash khi dùng cùng Argon2id m/t/p không?

**Gợi ý:** Không. Mỗi lần tạo hash phải dùng salt ngẫu nhiên riêng, khiến kết quả lưu khác nhau.

**Câu hỏi 5.** Khi DB hash và salt bị lấy cắp, giới hạn API 5 lần đăng nhập sai/phút có ngăn việc thử ứng viên trên GPU của kẻ tấn công không?

**Gợi ý:** Không. Đó là offline guessing. Password KDF memory-hard, salt và chất lượng mật khẩu mới là lớp phòng vệ chính cho bản sao DB; rate limit áp dụng ở đường đăng nhập trực tuyến.

**Câu hỏi 6.** Một ứng dụng đã chọn Argon2id nhưng có rất nhiều login request lỗi gây nghẽn RAM. Có nên chuyển ngay sang SHA-256 để tăng thông lượng không?

**Gợi ý:** Không. Phải điều tiết request và số KDF đồng thời, benchmark lại tham số và năng lực máy chủ. SHA-256 trực tiếp tạo rủi ro lớn nếu DB bị lộ.

## 15. Câu hỏi tự kiểm tra

**1. Điểm khác biệt quan trọng nhất giữa Argon2i và Argon2d là gì?**  
Argon2i đánh địa chỉ bộ nhớ độc lập với dữ liệu bí mật; Argon2d dùng cách truy cập phụ thuộc dữ liệu nội bộ, tạo đánh đổi khác về TMTO và side channel.

**2. Argon2i có bảo đảm mọi thao tác của ứng dụng chạy constant-time không?**  
Không. Nó giảm phụ thuộc bí mật ở **mẫu truy cập bộ nhớ của thuật toán**, nhưng không bảo đảm mọi thao tác, thư viện hoặc nền tảng không rò rỉ.

**3. Vì sao Argon2id thường được chọn khi lưu password hash?**  
Vì đây là chế độ kết hợp của Argon2, cân bằng các đặc tính chống đoán offline và giảm rủi ro kênh kề, có hỗ trợ rộng rãi trong thư viện password hashing hiện đại.

**4. Trong Argon2id, giai đoạn nào dùng cơ chế đánh địa chỉ độc lập dữ liệu?**  
Nửa đầu lượt đầu tiên qua bộ nhớ; phần còn lại sử dụng cơ chế phụ thuộc dữ liệu.

**5. Salt và memory_cost có thể thay thế nhau không?**  
Không. Salt làm các lần dẫn xuất độc lập hơn và giảm lợi ích tính trước; memory cost làm mỗi phép tính dùng nhiều bộ nhớ hơn.

**6. Tăng parallelism từ 1 lên 4 có nghĩa luôn dùng gấp bốn lần RAM cho một phép Argon2 không?**  
Không. Trong Argon2, `m` là tham số tổng bộ nhớ làm việc. Phải phân biệt song song **trong một phép KDF** với nhiều phép verify **đồng thời**.

**7. Làm sao nâng cấp Argon2d hash sang Argon2id mà không biết mật khẩu gốc từ DB?**  
Không thể trực tiếp chuyển hash thành kết quả của thuật toán khác. Có thể dùng mật khẩu người dùng vừa nhập và đã xác minh thành công để tạo hash mới, hoặc quy trình đặt lại mật khẩu được xác thực an toàn.

**8. Nếu KDF đủ mạnh, cần gì rate limit hoặc MFA?**  
KDF tăng chi phí đoán mật khẩu, đặc biệt offline; rate limit/MFA bảo vệ các đường tấn công online hoặc trường hợp mật khẩu đúng đã bị lộ.

## Ghi nhớ cốt lõi

**Argon2i** và **Argon2d** khác nhau chủ yếu ở chiến lược truy cập bộ nhớ: Argon2i tránh sự phụ thuộc dữ liệu bí mật trong mẫu đánh địa chỉ để giảm một nhóm nguy cơ kênh kề, còn Argon2d dùng truy cập phụ thuộc dữ liệu và có đánh đổi khác trước các cuộc tấn công tiết kiệm bộ nhớ. **Argon2id** kết hợp hai cơ chế nên thường là mặc định thực tiễn để lưu mật khẩu. Dù chọn biến thể nào, hệ thống vẫn cần salt riêng, tham số m/t/p đo theo phần cứng thực, bảo vệ luồng đăng nhập, tránh lộ password và kế hoạch nâng cấp hash có kiểm soát.

## Tài liệu tham khảo

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — đặc tả Argon2i/Argon2d/Argon2id, cách đánh địa chỉ bộ nhớ, tham số và chế độ kết hợp.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn Argon2id, salt, pepper, cấu hình và nâng cấp hash.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — nguyên tắc quản lý bộ xác minh mật khẩu và bảo vệ xác thực.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — API `PasswordHasher`, biến thể `Type.I`/`Type.D`/`Type.ID` và xác minh hash.
