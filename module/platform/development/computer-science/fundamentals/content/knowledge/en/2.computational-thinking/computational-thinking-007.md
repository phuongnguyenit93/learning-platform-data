# Thiết kế quy trình có thể mô tả, thực hiện và kiểm chứng

Khi giải quyết một vấn đề, câu trả lời “làm lần lượt các bước cho đến khi xong” thường chưa đủ. Người khác có thể hiểu những bước ấy theo cách khác; máy tính càng không thể tự suy ra các trường hợp ngoại lệ mà người thiết kế chưa nói rõ. Trong **tư duy tính toán**, thiết kế quy trình là chuyển một mục tiêu thành chuỗi thao tác có đầu vào, quy tắc, trạng thái và đầu ra xác định để người hoặc máy đều có thể thực hiện và kiểm tra.

Bài học này tập trung vào ba yêu cầu gắn chặt với nhau: **mô tả được** (các bước rõ nghĩa), **thực hiện được** (mọi thao tác có điều kiện và điểm dừng) và **kiểm chứng được** (có tiêu chí độc lập để đánh giá kết quả). Đây là nền tảng kết nối phân rã bài toán, trừu tượng hóa, logic, thuật toán, cấu trúc dữ liệu, độ phức tạp và cách phần mềm thực sự vận hành.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển yêu cầu bằng ngôn ngữ tự nhiên thành đặc tả gồm đầu vào, đầu ra, quy tắc, điều kiện trước và điều kiện sau.
2. Phân rã công việc thành các thao tác đủ cụ thể để mô tả bằng giả mã hoặc sơ đồ.
3. Dùng nhánh rẽ, vòng lặp, trạng thái và bất biến để thiết kế một quy trình thực hiện được.
4. Giải thích vì sao quy trình kết thúc, giữ được những điều kiện quan trọng và tạo kết quả đúng.
5. Thiết kế bộ kiểm thử gồm tình huống bình thường, ranh giới và dữ liệu sai; nhận biết các giới hạn khi triển khai trong hệ thống thật.

## 1. Ba tiêu chí của một quy trình tốt

| Tiêu chí | Câu hỏi cần trả lời | Dấu hiệu đạt yêu cầu |
| --- | --- | --- |
| Mô tả được | Người khác có hiểu giống ta về dữ liệu, thao tác và quy tắc không? | Có tên bước, đầu vào, đầu ra, thứ tự, điều kiện và ngoại lệ rõ ràng |
| Thực hiện được | Với đầu vào hợp lệ, có thể đi từ bước đầu đến bước cuối không? | Mỗi thao tác có ý nghĩa xác định; các nhánh quyết định được; vòng lặp có điểm dừng |
| Kiểm chứng được | Làm sao phân biệt kết quả đúng với kết quả sai? | Có tiêu chí thành công, ví dụ đối chiếu, điều kiện bất biến và phép kiểm thử |

Ba tiêu chí bổ sung cho nhau. Một sơ đồ đẹp nhưng ghi “xử lý dữ liệu cho hợp lý” thì khó thực hiện. Một chương trình chạy được nhưng thiếu quy tắc nghiệp vụ thì khó chứng minh đúng. Một bộ kiểm thử chỉ so sánh với chính kết quả của chương trình thì cũng chưa tạo ra bằng chứng độc lập.

**Quy trình** có thể bao gồm cả thao tác của người, thiết bị và phần mềm (ví dụ, xác minh giấy tờ rồi gửi thông báo). **Thuật toán** là phần các bước xử lý được xác định đủ chặt để tính toán và dừng theo quy tắc. Một quy trình nghiệp vụ có thể gọi nhiều thuật toán và làm việc với nhiều hệ thống bên ngoài.

~~~mermaid
flowchart TD
    A["Nhu cầu thực tế"] --> B["Đặc tả: đầu vào, đầu ra, quy tắc"]
    B --> C["Phân rã thành thao tác và quyết định"]
    C --> D["Giả mã, sơ đồ, mô hình trạng thái"]
    D --> E["Thực hiện hoặc viết chương trình"]
    E --> F["Kiểm thử và đối chiếu tiêu chí"]
    F --> G{"Đạt yêu cầu?"}
    G -- "Chưa" --> B
    G -- "Có" --> H["Vận hành và theo dõi"]
~~~

Trong thực hành, các bước có thể lặp lại. Việc phát hiện một trường hợp chưa được xác định là lý do chính đáng để sửa **đặc tả**, thay vì tự ý “vá” chương trình theo phỏng đoán.

## 2. Ví dụ xuyên suốt: xét đăng ký một workshop có số chỗ giới hạn

Một trung tâm tổ chức workshop, có số chỗ giới hạn. Yêu cầu ban đầu: “Chọn những người đăng ký hợp lệ theo thứ tự, người còn lại vào danh sách chờ”.

Phát biểu này còn nhiều điểm mơ hồ:

- “Hợp lệ” có nghĩa đã xác minh thông tin hay đã thanh toán?
- Hai lượt đăng ký cùng một mã người tham gia có được tính hai lần?
- Nếu lượt đầu chưa hợp lệ nhưng lượt sau hợp lệ, xử lý ra sao?
- Khi hết chỗ, có giữ thứ tự chờ theo thời điểm đăng ký không?
- Nếu số chỗ bằng 0 hoặc dữ liệu mã người tham gia rỗng thì sao?

Để có một lời giải có thể kiểm chứng, ta phải **chốt quy ước cho phiên bản đang thiết kế**.

### 2.1. Đặc tả nghiệp vụ của ví dụ

1. Đầu vào gồm một **danh sách có thứ tự** các lượt đăng ký và sức chứa nguyên không âm C. Thứ tự danh sách đã là thứ tự ưu tiên xử lý; nếu hệ thống nhận dữ liệu từ nhiều nguồn, phải xác lập thứ tự này trước.
2. Mỗi lượt có mã người tham gia và cờ xác minh hợp lệ. Mã được loại bỏ khoảng trắng ở đầu/cuối; phân biệt chữ hoa và chữ thường.
3. Mã rỗng sau khi chuẩn hóa bị từ chối. Lượt chưa xác minh bị từ chối và **không giữ chỗ**, cũng không khóa mã cho một lượt hợp lệ đến sau.
4. Trong những lượt **có mã hợp lệ và đã xác minh**, chỉ **lượt xuất hiện đầu tiên của mỗi mã chuẩn hóa** được xét. Các lượt hợp lệ trùng mã đến sau bị đánh dấu trùng.
5. Những lượt hợp lệ duy nhất được xét theo thứ tự: tối đa C người vào danh sách **được nhận**; các người hợp lệ còn lại vào **danh sách chờ**, cũng theo thứ tự.
6. Với mỗi lượt đầu vào, hệ thống trả đúng một nhãn kết quả: ĐƯỢC_NHẬN, CHỜ, CHƯA_XÁC_MINH, TRÙNG_MÃ hoặc MÃ_KHÔNG_HỢP_LỆ.
7. Phiên bản này chỉ **phân loại một danh sách đầu vào cố định**. Nó chưa gửi email, thu tiền, ghi đặt chỗ hay xử lý đăng ký mới xuất hiện trong lúc chạy.

Đây là một **mô hình**: giữ những đặc điểm cần thiết cho bài toán (thứ tự, điều kiện hợp lệ, sức chứa), bỏ qua thông tin không liên quan (màu áo, nghề nghiệp...). Quy tắc chuẩn hóa mã và cách xử lý lượt chưa xác minh phải được công bố, vì những lựa chọn khác sẽ cho kết quả khác.

### 2.2. Đầu vào và kết quả mẫu

Giả sử C = 2, danh sách đầu vào đã được sắp theo thứ tự đăng ký:

| Vị trí | Mã cung cấp | Đã xác minh? | Kết quả dự kiến | Giải thích |
| ---: | --- | :---: | --- | --- |
| 1 | A01 | Có | ĐƯỢC_NHẬN | Lượt hợp lệ đầu tiên |
| 2 | A02 | Chưa | CHƯA_XÁC_MINH | Không giữ chỗ, chưa khóa mã |
| 3 | A01 | Có | TRÙNG_MÃ | A01 đã được xét ở vị trí 1 |
| 4 | A03 | Có | ĐƯỢC_NHẬN | Suất thứ hai |
| 5 | A04 | Có | CHỜ | Đã hết hai chỗ |
| 6 | A02 | Có | CHỜ | Lần hợp lệ đầu tiên của A02 |
| 7 | chỉ có khoảng trắng | Có | MÃ_KHÔNG_HỢP_LỆ | Mã rỗng sau chuẩn hóa |

Kết quả tổng hợp: **được nhận = [A01, A03]**, **chờ = [A04, A02]**. Bảy lượt đều có nhãn; không ai được nhận quá một lần. Các giá trị này là một “đáp án chuẩn” xây dựng bằng lập luận thủ công trước khi viết mã.

## 3. Chia bài toán thành những phần có trách nhiệm rõ ràng

Tư duy tính toán bắt đầu bằng **phân rã**: thay một nhiệm vụ lớn bằng các nhiệm vụ nhỏ có thể đặt tên, mô tả và kiểm tra riêng.

| Thành phần | Trách nhiệm | Đầu vào → đầu ra |
| --- | --- | --- |
| Kiểm tra cấu hình | Bảo đảm C là số nguyên không âm | C → hợp lệ hoặc lỗi |
| Chuẩn hóa mã | Loại bỏ khoảng trắng hai đầu | Mã gốc → mã chuẩn hóa |
| Kiểm tra lượt | Loại mã rỗng, lượt chưa xác minh, mã đã xét | Lượt + tập mã đã xét → quyết định |
| Phân bổ chỗ | Nhận tối đa C người; còn lại xếp chờ | Mã hợp lệ + số đã nhận → danh sách nhận hoặc chờ |
| Ghi nhận kết quả | Tạo một nhãn cho từng lượt | Quyết định → danh sách nhãn theo thứ tự |
| Tổng hợp | Trả các danh sách và nhãn | Trạng thái cuối → kết quả |

Phân rã làm lộ ra hai loại thao tác:

- **Thao tác thuần tính toán:** chuẩn hóa chuỗi, so sánh sức chứa, kiểm tra mã đã xuất hiện.
- **Thao tác có thay đổi trạng thái:** thêm mã vào tập đã xét, thêm người vào danh sách nhận hoặc chờ, ghi nhãn kết quả.

Khi thiết kế, cần xác định rõ **trạng thái của quy trình**. Trong ví dụ này, trạng thái sau mỗi lượt gồm tập mã hợp lệ đã xét, danh sách được nhận, danh sách chờ và danh sách nhãn đã tạo. Nếu không quản lý trạng thái minh bạch, các lỗi như nhận trùng người hoặc vượt sức chứa rất dễ xuất hiện.

## 4. Mô tả quy trình bằng những bước thực thi được

### 4.1. Giả mã

Giả mã sử dụng từ ngữ có cấu trúc để diễn tả thuật toán nhưng không phụ thuộc ngôn ngữ lập trình:

~~~text
ĐẦU_VÀO: danh sách lượt đăng ký theo thứ tự; sức chứa C
YÊU_CẦU: C là số nguyên không âm

ĐÃ_XÉT       ← tập rỗng
ĐƯỢC_NHẬN    ← danh sách rỗng
DANH_SÁCH_CHỜ ← danh sách rỗng
NHÃN         ← danh sách rỗng

VỚI MỖI lượt trong danh sách đăng ký:
    MÃ ← bỏ khoảng trắng đầu/cuối của mã người tham gia

    NẾU MÃ rỗng:
        THÊM MÃ_KHÔNG_HỢP_LỆ vào NHÃN
        CHUYỂN sang lượt tiếp theo

    NẾU lượt chưa xác minh:
        THÊM CHƯA_XÁC_MINH vào NHÃN
        CHUYỂN sang lượt tiếp theo

    NẾU MÃ thuộc ĐÃ_XÉT:
        THÊM TRÙNG_MÃ vào NHÃN
        CHUYỂN sang lượt tiếp theo

    THÊM MÃ vào ĐÃ_XÉT

    NẾU số người trong ĐƯỢC_NHẬN < C:
        THÊM MÃ vào ĐƯỢC_NHẬN
        THÊM ĐƯỢC_NHẬN vào NHÃN
    NGƯỢC_LẠI:
        THÊM MÃ vào DANH_SÁCH_CHỜ
        THÊM CHỜ vào NHÃN

TRẢ VỀ ĐƯỢC_NHẬN, DANH_SÁCH_CHỜ, NHÃN
~~~

Trong giả mã, “CHUYỂN sang lượt tiếp theo” bỏ qua phần xử lý còn lại của lượt hiện tại; nó không kết thúc toàn bộ quy trình. Vòng lặp duyệt một danh sách hữu hạn nên sau lượt cuối sẽ dừng.

### 4.2. Sơ đồ quyết định của từng lượt

~~~mermaid
flowchart TD
    A["Đọc lượt tiếp theo"] --> B["Chuẩn hóa mã"]
    B --> C{"Mã rỗng?"}
    C -- "Có" --> X["Ghi MÃ_KHÔNG_HỢP_LỆ"]
    C -- "Không" --> D{"Đã xác minh?"}
    D -- "Không" --> Y["Ghi CHƯA_XÁC_MINH"]
    D -- "Có" --> E{"Mã đã được xét?"}
    E -- "Có" --> Z["Ghi TRÙNG_MÃ"]
    E -- "Không" --> F["Thêm mã vào tập đã xét"]
    F --> G{"Đã nhận đủ C người?"}
    G -- "Chưa" --> H["Thêm vào danh sách nhận"]
    G -- "Rồi" --> I["Thêm vào danh sách chờ"]
    H --> J["Ghi nhãn ĐƯỢC_NHẬN"]
    I --> K["Ghi nhãn CHỜ"]
    X --> L["Kết thúc xử lý lượt"]
    Y --> L
    Z --> L
    J --> L
    K --> L
~~~

Sơ đồ này chỉ mô tả **một lượt**. Quy trình hoàn chỉnh lặp sơ đồ ấy cho từng lượt đăng ký. Tránh nhầm một sơ đồ luồng với sự bảo đảm tự động rằng thuật toán đã đúng: vẫn cần xem xét ràng buộc và trường hợp biên.

### 4.3. Chọn độ chi tiết vừa đủ

“Kiểm tra trùng mã” có thể là một thao tác đủ rõ khi người thực hiện đã biết cơ chế kiểm tra. Khi lập trình, ta cần chỉ rõ **so sánh trên mã đã chuẩn hóa** và tra trong **tập các mã hợp lệ đã xét**, không phải tra trong toàn bộ danh sách gốc.

Nguyên tắc thực dụng là: mỗi bước nên có **đầu vào xác định**, **hành động quan sát được** và **điều kiện quyết định rõ**. Không nhất thiết diễn tả từng lệnh CPU hoặc từng thao tác cơ học khi ở mức thiết kế thuật toán.

## 5. Chạy thử bằng tay để phát hiện sai sót sớm

Kỹ thuật **dry run** (mô phỏng bằng tay) giúp theo dõi sự biến đổi của trạng thái trước khi viết chương trình.

| Sau lượt | Mã hợp lệ đã xét | Được nhận | Chờ | Nhãn vừa tạo |
| ---: | --- | --- | --- | --- |
| 0 | ∅ | [] | [] | Chưa có |
| 1 | {A01} | [A01] | [] | ĐƯỢC_NHẬN |
| 2 | {A01} | [A01] | [] | CHƯA_XÁC_MINH |
| 3 | {A01} | [A01] | [] | TRÙNG_MÃ |
| 4 | {A01, A03} | [A01, A03] | [] | ĐƯỢC_NHẬN |
| 5 | {A01, A03, A04} | [A01, A03] | [A04] | CHỜ |
| 6 | {A01, A03, A04, A02} | [A01, A03] | [A04, A02] | CHỜ |
| 7 | {A01, A03, A04, A02} | [A01, A03] | [A04, A02] | MÃ_KHÔNG_HỢP_LỆ |

Một điểm cần quan sát: tại lượt 2, A02 chưa xác minh nên không được thêm vào tập đã xét. Vì thế ở lượt 6, A02 được xét như lượt hợp lệ đầu tiên của mã ấy. Nếu bỏ sót quy tắc này khi viết mã, đầu ra sẽ khác đặc tả.

## 6. Đặt điều kiện trước, điều kiện sau và bất biến

Kiểm chứng thuật toán không chỉ là chạy thử nhiều ví dụ. Ta còn có thể chỉ ra những tính chất cần **luôn đúng**.

### 6.1. Điều kiện trước và điều kiện sau

**Điều kiện trước (precondition)** mô tả những gì lời giải được phép giả định:

- C là một số nguyên không âm; ở ví dụ Python bên dưới, giá trị kiểu bool không được xem là số lượng hợp lệ.
- Danh sách đăng ký là hữu hạn, có thứ tự rõ ràng.
- Mỗi bản ghi có mã dạng chuỗi và cờ xác minh dạng boolean.

**Điều kiện sau (postcondition)** mô tả kết quả bắt buộc nếu điều kiện trước đúng:

- Số người được nhận không vượt C.
- Mọi mã trong danh sách nhận và chờ đều có lượt hợp lệ tương ứng.
- Mỗi mã hợp lệ duy nhất xuất hiện tối đa một lần trong **hợp của hai danh sách**.
- Danh sách nhận là phần đầu tối đa C người của dãy mã hợp lệ duy nhất theo thứ tự; danh sách chờ là phần còn lại.
- Số nhãn kết quả bằng số lượt đầu vào và mỗi nhãn đúng với quy tắc xét lượt.

### 6.2. Bất biến vòng lặp

**Bất biến** là mệnh đề đúng ở đầu vòng lặp và vẫn đúng sau mỗi lượt xử lý. Với ví dụ này, sau khi xử lý i lượt đầu tiên:

1. Số nhãn đã tạo đúng bằng i.
2. Được nhận và chờ không chứa mã trùng nhau, kể cả trùng trong từng danh sách.
3. Số phần tử được nhận không vượt C.
4. Ghép danh sách nhận với danh sách chờ theo thứ tự thu được đúng dãy mã hợp lệ duy nhất trong i lượt đã xử lý.
5. Tập đã xét chứa đúng những mã trong dãy hợp lệ duy nhất ấy.

Có thể lập luận bằng **quy nạp theo số lượt**:

- **Khởi tạo:** khi i = 0, tất cả danh sách và tập đều rỗng; số nhãn là 0; mọi tính chất đều đúng.
- **Duy trì:** nếu lượt mới không hợp lệ hoặc trùng, chỉ thêm một nhãn; các tập/danh sách lựa chọn giữ nguyên. Nếu là lượt hợp lệ mới, thêm đúng một mã vào tập đã xét và **một trong hai** danh sách nhận/chờ. Điều kiện sức chứa quyết định nơi thêm, bảo đảm không vượt C và giữ nguyên thứ tự.
- **Kết thúc:** sau khi duyệt đủ n lượt, bất biến với i = n cho thấy các điều kiện sau về sức chứa, tính duy nhất, thứ tự và số nhãn đều được đáp ứng.

### 6.3. Vì sao quy trình dừng?

Vòng lặp tăng số lượt đã xử lý thêm đúng 1 sau mỗi bước. Đại lượng “số lượt còn chưa xử lý” ban đầu bằng n, không âm, giảm dần và đến 0. Không có nhánh nào thêm lượt mới vào danh sách đầu vào. Do đó quy trình kết thúc sau n lượt.

Một thuật toán tốt cần cả **tính đúng một phần** (nếu kết thúc thì kết quả thỏa đặc tả) và **tính dừng** (trên đầu vào hợp lệ, nó thực sự kết thúc). Hai điều này hợp lại thành khả năng giải quyết bài toán theo mô hình đã chọn.

## 7. Hiện thực quy trình bằng Python

Ví dụ sau dùng **list** để giữ thứ tự và **set** để phát hiện mã lặp. Hàm không gửi thông báo hoặc ghi dữ liệu ra cơ sở dữ liệu: đầu ra là các giá trị có thể kiểm tra độc lập.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Registration:
    person_id: str
    verified: bool


@dataclass(frozen=True)
class Allocation:
    accepted: list[str]
    waiting: list[str]
    decisions: list[str]


def allocate_workshop(
    registrations: list[Registration],
    capacity: int,
) -> Allocation:
    if type(capacity) is not int or capacity < 0:
        raise ValueError("Sức chứa phải là số nguyên không âm")

    seen: set[str] = set()
    accepted: list[str] = []
    waiting: list[str] = []
    decisions: list[str] = []

    for registration in registrations:
        person_id = registration.person_id.strip()

        if not person_id:
            decisions.append("MA_KHONG_HOP_LE")
            continue
        if not registration.verified:
            decisions.append("CHUA_XAC_MINH")
            continue
        if person_id in seen:
            decisions.append("TRUNG_MA")
            continue

        seen.add(person_id)
        if len(accepted) < capacity:
            accepted.append(person_id)
            decisions.append("DUOC_NHAN")
        else:
            waiting.append(person_id)
            decisions.append("CHO")

    return Allocation(accepted, waiting, decisions)


registrations = [
    Registration("A01", True),
    Registration("A02", False),
    Registration("A01", True),
    Registration("A03", True),
    Registration("A04", True),
    Registration("A02", True),
    Registration("   ", True),
]

allocation = allocate_workshop(registrations, capacity=2)
print(allocation.accepted)  # ['A01', 'A03']
print(allocation.waiting)   # ['A04', 'A02']
print(allocation.decisions)
# ['DUOC_NHAN', 'CHUA_XAC_MINH', 'TRUNG_MA',
#  'DUOC_NHAN', 'CHO', 'CHO', 'MA_KHONG_HOP_LE']
~~~

Tên nhãn trong mã nguồn dùng chữ in hoa không dấu để thuận tiện trao đổi qua hệ thống; chúng tương ứng một-một với các nhãn tiếng Việt trong đặc tả. Việc đổi tên biểu diễn không được phép làm đổi **ý nghĩa** của quy tắc.

Chương trình giả định các bản ghi đã có đúng kiểu dữ liệu và thứ tự. Trong một dịch vụ thật, dữ liệu từ biểu mẫu hoặc API phải được xác thực trước khi tạo bản ghi; không nên lấy việc Python cho phép gọi phương thức trên chuỗi làm thay thế cho kiểm tra dữ liệu từ bên ngoài.

### Độ phức tạp và lựa chọn cấu trúc dữ liệu

Gọi n là số lượt đăng ký. Mỗi lượt được xét một lần; thao tác kiểm tra/thêm mã trong tập hợp thường mất thời gian kỳ vọng O(1) với hàm băm phù hợp. Vì vậy thời gian xử lý **kỳ vọng O(n)**, cộng chi phí đọc và chuẩn hóa các chuỗi mã. Bộ nhớ bổ sung tối đa **O(n)** để lưu tập mã, nhãn và danh sách nhận/chờ.

Nếu dùng một danh sách để tra mã trùng bằng cách dò tuyến tính, mỗi lượt có thể phải so với O(n) mã trước đó và tổng thời gian dễ tăng lên **O(n²)**. Đây là ví dụ nhỏ cho thấy việc chọn **cấu trúc dữ liệu** ảnh hưởng trực tiếp đến hiệu năng. O(n) là phân tích theo số lượt với chi phí mã có độ dài được giới hạn; nếu độ dài mã không giới hạn, phải tính thêm chi phí xử lý ký tự.

## 8. Kiểm chứng: từ ví dụ đơn lẻ đến thuộc tính tổng quát

Một bộ kiểm thử nên được viết dựa trên **đặc tả**, không dựa vào cách thuật toán “tình cờ” đang cài đặt.

| Trường hợp | Thiết lập | Điều cần xác minh |
| --- | --- | --- |
| Ví dụ chuẩn | Bảy lượt, C = 2 | Nhận [A01, A03], chờ [A04, A02], bảy nhãn đúng |
| Danh sách rỗng | Không có lượt, C = 2 | Ba danh sách đầu ra đều rỗng |
| Không có chỗ | Hai mã hợp lệ mới, C = 0 | Không ai được nhận; cả hai vào chờ theo thứ tự |
| Vừa đủ chỗ | Hai mã hợp lệ mới, C = 2 | Cả hai được nhận; không ai phải chờ |
| Nhiều mã trùng | Một mã hợp lệ lặp nhiều lần | Chỉ lượt hợp lệ đầu tiên được phân bổ |
| Lượt đầu chưa xác minh | A01 chưa xác minh rồi A01 hợp lệ | Lượt sau vẫn được xét bình thường |
| Mã có khoảng trắng | “ A01 ” rồi “A01” đều hợp lệ | Lượt sau là mã trùng sau chuẩn hóa |
| Mã rỗng | Chuỗi chỉ chứa khoảng trắng | Bị từ chối, không chiếm chỗ |
| C âm hoặc không nguyên | C = -1, C = 1.5 | Báo lỗi đầu vào |
| Chữ hoa khác chữ thường | “a01” rồi “A01” hợp lệ | Là hai mã riêng theo quy ước đã công bố |

Các phép kiểm tra có thể diễn tả ngay bằng Python:

~~~python
assert allocation.accepted == ["A01", "A03"]
assert allocation.waiting == ["A04", "A02"]
assert allocation.decisions == [
    "DUOC_NHAN",
    "CHUA_XAC_MINH",
    "TRUNG_MA",
    "DUOC_NHAN",
    "CHO",
    "CHO",
    "MA_KHONG_HOP_LE",
]

empty = allocate_workshop([], capacity=2)
assert empty.accepted == []
assert empty.waiting == []
assert empty.decisions == []

no_seat = allocate_workshop(
    [Registration("B01", True), Registration("B02", True)],
    capacity=0,
)
assert no_seat.accepted == []
assert no_seat.waiting == ["B01", "B02"]
assert no_seat.decisions == ["CHO", "CHO"]

normalized = allocate_workshop(
    [Registration(" A01 ", True), Registration("A01", True)],
    capacity=1,
)
assert normalized.decisions == ["DUOC_NHAN", "TRUNG_MA"]
~~~

Các đoạn kiểm tra này là **ví dụ học tập để người đọc chạy thử**; việc ghi bài trong tài liệu không đồng nghĩa chúng đã được thực thi trong một bộ kiểm thử dự án.

Ngoài đầu ra cụ thể, ta có thể kiểm tra **thuộc tính** trên nhiều đầu vào sinh tự động:

- Độ dài danh sách nhãn luôn bằng số bản ghi đầu vào.
- Số người được nhận luôn nhỏ hơn hoặc bằng sức chứa.
- Không có mã trùng trong danh sách nhận và chờ ghép lại.
- Nếu tăng C nhưng giữ nguyên đầu vào, thứ tự các mã hợp lệ duy nhất không đổi; chỉ điểm chia giữa nhận và chờ có thể dịch chuyển.
- Chạy lại hàm với cùng một bộ đầu vào và C sẽ cho cùng kết quả, vì hàm không dựa vào thời gian, giá trị ngẫu nhiên hay trạng thái bên ngoài.

Đây là cách kết hợp **kiểm thử theo ví dụ** và **kiểm thử theo tính chất**. Tuy nhiên, mọi kiểm thử đều phải xuất phát từ quy tắc đúng: nếu quy ước nghiệp vụ sai, phần mềm có thể vượt qua toàn bộ kiểm thử mà vẫn không giải quyết được nhu cầu.

## 9. Từ thuật toán trong bộ nhớ đến quy trình vận hành thật

Trong ví dụ, dữ liệu có sẵn trong một danh sách và phép phân bổ không có tác dụng phụ. Khi trở thành chức năng của nền tảng đăng ký, quy trình liên quan đến hệ điều hành, mạng, cơ sở dữ liệu và nhiều hành động có thể thất bại.

~~~mermaid
sequenceDiagram
    participant U as Người đăng ký
    participant W as Giao diện web
    participant S as Dịch vụ đăng ký
    participant D as Cơ sở dữ liệu
    U->>W: Gửi mã và thông tin đăng ký
    W->>S: Gửi yêu cầu qua mạng
    S->>S: Xác thực dữ liệu
    S->>D: Ghi nhận lượt đăng ký
    D-->>S: Kết quả ghi
    S-->>W: Thông báo đã tiếp nhận
    Note over S,D: Khi chốt danh sách, đọc một tập dữ liệu nhất quán
    S->>D: Đọc đăng ký theo thứ tự đã quy định
    D-->>S: Các bản ghi đầu vào
    S->>S: Chạy thuật toán phân bổ
    S->>D: Lưu kết quả có kiểm soát đồng thời
    D-->>S: Xác nhận lưu
~~~

Khi thực hiện trên hệ thống thật, cần định nghĩa thêm:

**Tính nhất quán và thứ tự.** Hai yêu cầu gửi gần như đồng thời có thể không có thứ tự hiển nhiên. Hệ thống phải quy định thứ tự xét dựa vào một khóa có thể sắp xếp xác định, ví dụ thời gian nhận do máy chủ ghi cùng một mã thứ tự duy nhất. Không nên tin tuyệt đối vào thời gian do trình duyệt người dùng cung cấp.

**Tính nguyên tử và xử lý đồng thời.** Nếu số chỗ hoặc danh sách đã nhận thay đổi trong khi đang phân bổ, hai tiến trình có thể cùng cấp một suất cuối. Cần dùng giao dịch, kiểm tra điều kiện khi ghi, khóa hoặc cơ chế tương đương để bảo vệ bất biến **không vượt sức chứa**.

**Thử lại và tính lặp an toàn.** Khi mất mạng, người dùng có thể gửi lại cùng yêu cầu. Dịch vụ cần cách nhận diện yêu cầu trùng, ví dụ khóa idempotency hoặc ràng buộc duy nhất phù hợp, để lần gửi lại không tạo tác dụng phụ không mong muốn. Hàm tính toán cho kết quả lặp lại giống nhau **không tự động** làm cho thao tác gửi thông báo hay thanh toán an toàn khi gọi nhiều lần.

**Khả năng quan sát và xử lý lỗi.** Quy trình cần mô tả làm gì khi xác minh thất bại, cơ sở dữ liệu không phản hồi, ghi thành công nhưng phản hồi bị mất, hoặc gửi thông báo lỗi. Nhật ký và mã trạng thái giúp phân biệt “chưa xử lý”, “đang xử lý”, “đã lưu” và “cần thử lại”.

**Vai trò của nền tảng.** Hệ điều hành cấp tài nguyên cho tiến trình; mạng chuyển yêu cầu và phản hồi; cơ sở dữ liệu lưu thông tin lâu dài và quản lý giao dịch; chương trình thực thi các quy tắc. Một thuật toán đúng là thành phần cần thiết, nhưng **quy trình vận hành đáng tin cậy** còn cần cơ chế phối hợp các thành phần ấy.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm? | Hướng sửa |
| --- | --- | --- |
| Dùng động từ mơ hồ như “xử lý hợp lý” | Người thực hiện không biết nhánh nào cần chọn | Viết điều kiện, kết quả và trường hợp ngoại lệ |
| Chưa xác định đầu vào hợp lệ | Dữ liệu rỗng hoặc sai kiểu làm quy trình dừng bất thường | Nêu điều kiện trước và cách báo lỗi |
| Không nói rõ cách xử lý trùng mã | Người này nhận hai suất, người khác mất cơ hội | Quy định chuẩn hóa và thứ tự xét mã |
| Không quản lý trạng thái | Dễ vượt sức chứa hoặc xếp chờ sai | Xác định biến trạng thái và bất biến |
| Vòng lặp không có điều kiện dừng | Quy trình có thể chạy mãi | Xác định đại lượng giảm dần hoặc điểm dừng |
| Kiểm thử chỉ trường hợp thuận lợi | Không phát hiện lỗi ở C = 0, dữ liệu rỗng, mã trùng | Kiểm thử giá trị biên và thuộc tính |
| Lấy mã nguồn làm đặc tả duy nhất | Không có chuẩn độc lập để biết chương trình sai ở đâu | Viết quy tắc và kết quả mong đợi trước |
| Coi một lần ghi thành công như mọi bước đều thành công | Hệ thống có thể mất mạng hoặc lỗi giữa chừng | Định nghĩa trạng thái, giao dịch, thử lại an toàn |

## 11. Bài tập vận dụng

### Bài 1 — Viết đặc tả

Một cửa hàng muốn xử lý danh sách đơn hàng theo thứ tự nhận, chỉ xuất kho nếu còn đủ số lượng. Hãy viết đầu vào, đầu ra, các trường hợp không hợp lệ, điều kiện trước và điều kiện sau. Chỉ ra ít nhất ba thông tin cần hỏi thêm trước khi có thuật toán rõ ràng.

### Bài 2 — Phát hiện sai trong giả mã

Một bạn đặt lệnh “thêm mã vào tập đã xét” **trước khi** kiểm tra cờ xác minh. Với dữ liệu “A02 chưa xác minh” rồi “A02 đã xác minh”, thuật toán sẽ cho kết quả gì? Kết quả ấy có đúng quy tắc ở phần 2 không?

*Gợi ý:* Lượt sau có thể bị gắn nhãn TRÙNG_MÃ và không được xét, vì lượt chưa xác minh đã khóa mã quá sớm.

### Bài 3 — Tự chứng minh bất biến

Xét bất biến “số người được nhận không vượt C”. Hãy trình bày vì sao mệnh đề đúng lúc khởi tạo và vẫn đúng trong cả bốn trường hợp: mã rỗng, chưa xác minh, mã trùng, mã hợp lệ mới.

### Bài 4 — Thử các ranh giới

Thiết kế tối thiểu năm dữ liệu đầu vào để kiểm tra phiên bản C = 0; danh sách rỗng; hai mã chỉ khác chữ hoa/chữ thường; một mã có khoảng trắng; và toàn bộ lượt đều chưa xác minh. Dự đoán chính xác ba danh sách đầu ra.

### Bài 5 — Nâng cấp quy trình

Ban tổ chức quyết định ưu tiên người có nhu cầu hỗ trợ đặc biệt **trước** thứ tự đăng ký. Hãy chỉ ra bước nào của mô hình, giả mã, lập luận đúng và bộ kiểm thử phải thay đổi. Giải thích vì sao không thể chỉ đổi tên một nhãn trong chương trình.

### Bài 6 — Đặt trong môi trường thật

Hai máy chủ cùng xử lý các lượt đăng ký khi chỉ còn một chỗ. Hãy mô tả tình huống cả hai đều nhìn thấy “còn chỗ” và cho biết cơ chế nào phải bảo vệ quy tắc số người được nhận không vượt C.

## 12. Checklist trước khi bàn giao một quy trình

Bạn có thể tự đối chiếu một quy trình mới với các câu hỏi sau:

1. **Mục tiêu:** Có nêu rõ vấn đề thực tế và thế nào là thành công?
2. **Dữ liệu:** Đầu vào, đầu ra, kiểu dữ liệu, thứ tự và đơn vị đo đã rõ?
3. **Quy tắc:** Mọi điều kiện rẽ nhánh, trường hợp biên và giả định đã được ghi?
4. **Thao tác:** Mỗi bước có thể thực hiện, quan sát và giải thích độc lập?
5. **Trạng thái:** Dữ liệu nào thay đổi; quy tắc nào phải đúng trong toàn bộ quá trình?
6. **Điểm dừng:** Mỗi vòng lặp có lý do chắc chắn sẽ kết thúc trên đầu vào hợp lệ?
7. **Bằng chứng:** Có kết quả tính bằng tay, kiểm thử biên và các thuộc tính cần giữ?
8. **Môi trường:** Nếu có mạng, cơ sở dữ liệu hoặc hành động bên ngoài, đã dự kiến lỗi, thử lại và đồng thời?

## Ghi nhớ

- **Mô tả được** nghĩa là đầu vào, điều kiện, bước xử lý và kết quả không phụ thuộc cách đoán của người đọc.
- **Thực hiện được** nghĩa là mọi nhánh có hành động cụ thể, trạng thái được quản lý và vòng lặp kết thúc trên đầu vào hợp lệ.
- **Kiểm chứng được** nghĩa là có chuẩn đánh giá kết quả, các bất biến và ví dụ kiểm thử được xây dựng từ đặc tả.
- Phân rã, trừu tượng hóa, logic và lựa chọn cấu trúc dữ liệu giúp biến một yêu cầu nghiệp vụ thành thuật toán rõ ràng; phân tích độ phức tạp giúp dự đoán khả năng mở rộng.
- Trong phần mềm thực tế, sự đúng đắn còn phụ thuộc tính nhất quán của dữ liệu, đồng thời, giao dịch và lỗi từ hệ điều hành, mạng hoặc cơ sở dữ liệu.

**Câu hỏi tự kiểm tra:** Nếu hai người cùng đọc một đặc tả mà xử lý một lượt đăng ký trùng theo hai cách khác nhau, bạn cần làm rõ quy tắc nào, sửa bước nào trong quy trình và bổ sung phép kiểm thử gì để ngăn lỗi tái diễn?
