# Chuyển yêu cầu bằng ngôn ngữ tự nhiên thành bài toán rõ ràng

“Học viên có thể đăng ký lớp khi còn chỗ, không được đăng ký trùng và phải được thông báo kết quả ngay.” Đây là một yêu cầu có vẻ dễ hiểu. Tuy nhiên, khi bắt tay vào viết chương trình, hàng loạt câu hỏi xuất hiện: “Còn chỗ” được tính ở thời điểm nào? Nếu học viên đã đăng ký trước đó nhưng lớp vừa đầy thì thông báo nào được ưu tiên? Nếu hai người cùng đăng ký chỗ cuối cùng, ai được nhận? “Ngay” nghĩa là bao nhiêu giây? Khi đầu vào bị thiếu mã học viên, hệ thống từ chối hay tự tạo mã?

**Chuyển yêu cầu bằng ngôn ngữ tự nhiên thành bài toán rõ ràng** là quá trình biến một mong muốn có thể có nhiều cách hiểu thành **hợp đồng hành vi đủ cụ thể để hiện thực hóa, kiểm tra và thống nhất giữa những người liên quan**. Kết quả cần có không chỉ là danh sách tính năng, mà còn gồm dữ liệu, quy tắc, điều kiện đúng, trường hợp biên, cách xử lý lỗi và tiêu chí kiểm chứng.

Bài học thuộc chương **Bài toán và đặc tả** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Kỹ năng đặc tả là nền tảng để học logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; cũng là cầu nối giữa yêu cầu thực tế với phần mềm chạy trên hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Phân biệt **mục tiêu**, **yêu cầu**, **giả định**, **ràng buộc**, **đặc tả** và **giải pháp kỹ thuật**.
2. Phát hiện chỗ mơ hồ, thiếu thông tin hoặc xung đột trong một yêu cầu viết bằng tiếng Việt thông thường.
3. Viết một bài toán có **đầu vào, đầu ra, tiền điều kiện, hậu điều kiện, bất biến, trường hợp biên và quy tắc lỗi** rõ ràng.
4. Chuyển các câu mô tả thành **điều kiện logic**, bảng quyết định, ví dụ có kết quả dự kiến và tiêu chí chấp nhận có thể kiểm thử.
5. Tách **đặc tả hành vi** khỏi cách cài đặt, rồi đánh giá tác động của độ phức tạp thuật toán, dữ liệu và xử lý đồng thời.

## 2. Vì sao một câu “nghe hợp lý” vẫn chưa đủ để lập trình?

Ngôn ngữ tự nhiên giúp con người trao đổi linh hoạt, nhưng linh hoạt cũng tạo ra nhiều khả năng diễn giải. Một thuật toán cần phân biệt chính xác khi nào mỗi nhánh điều kiện được thực hiện.

| Cách viết trong yêu cầu | Vấn đề có thể ẩn bên trong | Cần xác định |
| --- | --- | --- |
| “Khi còn chỗ” | Có tính chỗ đang giữ tạm? Lấy số chỗ ở thời điểm nào? | Định nghĩa chính xác của “còn chỗ”, dữ liệu nguồn và thời điểm kiểm tra. |
| “Không được đăng ký trùng” | Trùng theo email, tài khoản, mã học viên hay yêu cầu gửi đi? | Khóa định danh dùng để phát hiện trùng. |
| “Thông báo ngay” | “Ngay” mang nghĩa giao diện không bị treo hay một giới hạn thời gian? | Điều kiện đo lường, ví dụ ngưỡng độ trễ và bối cảnh kiểm thử. |
| “Ưu tiên người đến trước” | Thời gian thiết bị hay thời gian máy chủ? Trùng thời điểm thì sao? | Cách xác định thứ tự và quy tắc hòa. |
| “Học viên hợp lệ” | Hợp lệ dựa trên những chính sách nào? | Danh sách điều kiện bắt buộc và nơi kiểm tra. |
| “Dữ liệu gần đây” | Gần đây là bảy ngày, 30 ngày hay học kỳ hiện tại? | Mốc thời gian, múi giờ và cách tính biên. |
| “Điểm đủ cao” | Cao hơn 70 hay từ 70 trở lên? Là điểm nào? | Ngưỡng số, dấu so sánh và quy tắc làm tròn. |

Một vài từ thường gây lỗi: **“tất cả”**, **“ít nhất”**, **“không quá”**, **“mới nhất”**, **“trùng”**, **“tự động”**, **“thành công”**. Không thể viết phép so sánh đúng nếu chưa xác định chúng có ý nghĩa nào trong bài toán.

### Sáu khái niệm dễ nhầm

- **Mục tiêu** (*goal*): kết quả con người mong muốn, chẳng hạn giảm đăng ký trùng và không vượt số chỗ.
- **Yêu cầu** (*requirement*): hành vi hoặc thuộc tính hệ thống cần có, chẳng hạn một học viên chỉ chiếm một chỗ trong một lớp.
- **Đặc tả** (*specification*): diễn đạt yêu cầu bằng điều kiện đủ chính xác để đối chiếu hành vi thực tế.
- **Giả định** (*assumption*): điều tạm coi là đúng nhưng phải được người có thẩm quyền xác nhận khi cần, chẳng hạn chưa hỗ trợ danh sách chờ.
- **Ràng buộc** (*constraint*): giới hạn phải tuân theo, chẳng hạn số chỗ không được âm hoặc dữ liệu phải lưu trên hệ quản trị đã chọn.
- **Giải pháp** (*implementation/solution*): cách hiện thực hóa, chẳng hạn dùng Python, một bảng SQL hoặc một hàng đợi thông điệp.

Một đặc tả tốt cho phép nhiều cách cài đặt khác nhau nhưng vẫn **đồng ý về kết quả**. Chọn cấu trúc dữ liệu trước khi hiểu quy tắc nghiệp vụ có thể khiến ta tối ưu rất tốt cho một bài toán bị hiểu sai.

## 3. Quy trình chuyển một yêu cầu thành bài toán có thể kiểm chứng

Có thể áp dụng quy trình lặp gồm bảy bước:

```mermaid
flowchart TD
    A["1. Ghi mục tiêu và phạm vi"] --> B["2. Chỉ ra từ mơ hồ, trường hợp thiếu"]
    B --> C["3. Xác nhận quy tắc và quyết định"]
    C --> D["4. Mô tả đầu vào, đầu ra, trạng thái"]
    D --> E["5. Viết điều kiện logic và bất biến"]
    E --> F["6. Lập ví dụ, trường hợp biên, tiêu chí chấp nhận"]
    F --> G["7. Rà soát và truy vết yêu cầu"]
    G -->|Phát hiện cách hiểu khác nhau| B
```

**Bước 1 — Xác định bài toán thật sự cần giải.** Viết một hoặc hai câu về người sử dụng, hành động và kết quả. Phân biệt “cấp quyền đăng ký lớp” với “xây dựng toàn bộ hệ thống đào tạo”; đây là hai phạm vi rất khác nhau.

**Bước 2 — Đánh dấu những chỗ có nhiều cách hiểu.** Hỏi về giới hạn, định danh, thời điểm, thứ tự xử lý, dữ liệu sai, ngoại lệ và kết quả khi không có gì để làm.

**Bước 3 — Ghi lại quyết định.** Mỗi chỗ mơ hồ cần được giải quyết bằng một quy tắc có thể diễn đạt khách quan. Nếu chưa có câu trả lời từ người phụ trách sản phẩm, ghi rõ đó là **câu hỏi còn mở**, không lặng lẽ coi một cách hiểu là sự thật.

**Bước 4 — Định nghĩa mô hình dữ liệu.** Liệt kê các đại lượng được nhận, các trạng thái cần lưu và các dạng kết quả. Ghi cả đơn vị, kiểu dữ liệu, phạm vi giá trị và ý nghĩa của khóa định danh.

**Bước 5 — Chuyển thành quy tắc logic.** Nêu tiền điều kiện (*preconditions*), hậu điều kiện (*postconditions*) và bất biến (*invariants*). Một yêu cầu thường gồm nhiều nhánh; cần cho biết thứ tự ưu tiên khi các nhánh có thể cùng đúng.

**Bước 6 — Tạo ví dụ kiểm chứng.** Mỗi quy tắc có ít nhất một đầu vào và đầu ra dự kiến; thêm biên bằng, nhỏ hơn, lớn hơn, đầu vào rỗng và dữ liệu mâu thuẫn. Có thể diễn đạt bằng bảng quyết định hoặc kịch bản Given–When–Then.

**Bước 7 — Nhờ người liên quan xác nhận.** Đối chiếu quy tắc với mục tiêu ban đầu; rà soát xem có điều kiện nào không thể kiểm thử, có quy tắc nào mâu thuẫn hay có tình huống chưa được định nghĩa.

Quy trình này không đòi hỏi một tài liệu dài cho mọi chức năng. Một hàm nhỏ có thể đủ với vài dòng hợp đồng và bảng ví dụ; một hệ thống có nhiều tác nhân và trạng thái cần đặc tả chi tiết hơn.

## 4. Tình huống xuyên suốt: đăng ký một chỗ trong lớp học

### 4.1. Yêu cầu ban đầu

> “Học viên có thể đăng ký lớp nếu còn chỗ. Một người không được đăng ký hai lần. Hệ thống cần thông báo đã đăng ký hay hết chỗ.”

Ta chưa thể biết chính xác chương trình phải trả gì trong mọi trường hợp. Ví dụ, nếu học viên đã đăng ký và lớp hiện đã đầy thì “đã đăng ký” hay “hết chỗ” là câu trả lời đúng?

### 4.2. Những câu hỏi cần giải quyết

| Câu hỏi | Một số lựa chọn | Quyết định **dùng trong bài học này** |
| --- | --- | --- |
| Mỗi học viên được xác định bằng gì? | Email, tài khoản, mã học viên | Mã `student_id`, duy nhất trong phạm vi một lớp. |
| “Còn chỗ” tính ra sao? | Theo số chỗ tổng, đã đăng ký, hoặc giữ chỗ | `số_đã_đăng_ký < sức_chứa`. Không có giữ chỗ tạm. |
| Đã đăng ký nhưng lớp đầy thì sao? | Báo hết chỗ hoặc đã đăng ký | Ưu tiên trả `ALREADY_REGISTERED`. |
| Học viên mới khi lớp đầy thì sao? | Đợi chờ, từ chối, ghi nhận yêu cầu | Trả `FULL`; không có danh sách chờ. |
| Đầu vào sai thì sao? | Tự sửa, bỏ qua, ném lỗi | Từ chối bằng lỗi dữ liệu; không thay đổi trạng thái. |
| Có hủy đăng ký, nhiều lớp cùng lúc không? | Có/không, nhiều điều kiện | Ngoài phạm vi **một thao tác** đang đặc tả. |
| Hai người cùng lấy chỗ cuối? | Ai đến trước, bốc thăm, khóa xử lý | Ở mức thuật toán, mô tả thao tác tuần tự; việc bảo đảm đồng thời thuộc lớp lưu trữ và được phân tích riêng. |

Các quyết định trong cột cuối **là lựa chọn minh họa để hoàn chỉnh bài toán**, không phải quy tắc mặc nhiên của mọi nền tảng đào tạo. Trong dự án thực tế, những quyết định ảnh hưởng nghiệp vụ phải được người có thẩm quyền xác nhận.

### 4.3. Phát biểu lại thành đặc tả hành vi

Một thao tác **đăng ký một học viên vào một lớp** nhận sức chứa, tập mã học viên đã đăng ký và mã học viên yêu cầu đăng ký.

- Nếu mã học viên đã có trong tập, trả `ALREADY_REGISTERED` và giữ nguyên tập.
- Nếu chưa đăng ký và số học viên đã đăng ký bằng sức chứa, trả `FULL` và giữ nguyên tập.
- Nếu chưa đăng ký và vẫn còn chỗ, thêm mã học viên vào tập, trả `REGISTERED`.
- Nếu dữ liệu không hợp lệ hoặc trạng thái đầu vào đã vi phạm sức chứa, thao tác báo lỗi. Không có “đăng ký thành công một phần”.

Chỉ vài câu trên đã cho một đặc tả có thể kiểm thử. Ta có thể dùng nó để viết chương trình, thảo luận API hoặc xây dựng bảng kiểm thử mà chưa cần chọn ngôn ngữ lập trình.

## 5. Đặt tên, kiểu và ý nghĩa cho đầu vào – đầu ra

Đầu vào/đầu ra cần được mô tả như **hợp đồng dữ liệu** chứ không chỉ là danh sách biến.

| Ký hiệu / tên | Kiểu | Ý nghĩa và miền giá trị |
| --- | --- | --- |
| `C` / `capacity` | Số nguyên | Tổng số chỗ; `C ≥ 0`. Không chấp nhận số thực hay giá trị logic. |
| `E` / `enrolled_ids` | Tập hợp chuỗi | Mỗi phần tử là một mã học viên đã đăng ký, không rỗng và được chuẩn hóa. |
| `s` / `student_id` | Chuỗi | Mã của học viên đang yêu cầu; bỏ khoảng trắng ở hai đầu trước khi đối chiếu. |
| `status` | Một trong ba giá trị | `REGISTERED`, `ALREADY_REGISTERED`, `FULL` khi đầu vào hợp lệ. |
| `E'` / `updated_enrolled` | Tập hợp chuỗi | Trạng thái sau thao tác: giữ nguyên hoặc thêm đúng học viên `s`. |

Trong ví dụ, mã phân biệt chữ hoa/chữ thường; `sv-01` và `SV-01` là hai mã khác nhau. Nếu thực tế phải coi chúng là cùng một người, quy tắc chuẩn hóa cần được xác nhận và cập nhật; không nên ngầm đổi trong chương trình.

**Tiền điều kiện — dữ liệu đầu vào hợp lệ:**

1. `C` là số nguyên không âm.
2. `E` là một tập các mã học viên hợp lệ, không rỗng và không có khoảng trắng ở hai đầu.
3. Trạng thái hiện tại không vượt sức chứa: `0 ≤ |E| ≤ C`.
4. `s` là chuỗi có ít nhất một ký tự khác khoảng trắng, được chuẩn hóa bằng cách cắt khoảng trắng ở hai đầu.

**Hậu điều kiện — kết quả phải thỏa:** với dữ liệu đầu vào hợp lệ:

| Điều kiện trước thao tác | `status` | Trạng thái sau `E'` |
| --- | --- | --- |
| `s ∈ E` | `ALREADY_REGISTERED` | `E` |
| `s ∉ E` và `len(E) = C` | `FULL` | `E` |
| `s ∉ E` và `len(E) < C` | `REGISTERED` | `E ∪ {s}` |

**Bất biến (invariant)**: `0 ≤ |E'| ≤ C`; mỗi mã học viên xuất hiện nhiều nhất một lần; đăng ký lại một mã không chiếm thêm chỗ. Trạng thái đầu vào và đầu ra đều phải đáp ứng bất biến. Nếu đầu vào sai, chương trình báo lỗi thay vì cố gắng hợp thức hóa âm thầm.

Tập hợp (*set*) được chọn vì yêu cầu “một mã chỉ xuất hiện một lần” là thuộc tính tự nhiên của kiểu dữ liệu này. Nhưng sự lựa chọn tập hợp **không thay thế** yêu cầu giữ tính duy nhất ở hệ thống dữ liệu thật: nhiều tiến trình có thể cùng nhìn thấy một bản sao trạng thái cũ.

### 5.1. Một ví dụ nhỏ: phân biệt “còn” và “không còn”

Giả sử `C = 3`, `E = {A, B}`. Số chỗ còn lại là `3 - 2 = 1`. Học viên `C` mới có thể đăng ký, trạng thái trở thành `{A, B, C}`. Sau đó học viên `D` phải nhận `FULL`. Nếu học viên `A` gửi lại yêu cầu, kết quả là `ALREADY_REGISTERED` dù lớp đã đầy.

Nếu bỏ quy tắc ưu tiên này, hai nhóm lập trình có thể đưa ra kết quả khác nhau cho cùng dữ liệu mà đều tin mình đã làm đúng câu yêu cầu ban đầu.

## 6. Biểu diễn bằng logic và bảng quyết định

Từ ngôn ngữ tự nhiên, ta chuyển sang biểu thức để **mọi nhánh có điều kiện rõ ràng**. Đặt:

- `A`: “học viên đã đăng ký”, tương đương `s ∈ E`.
- `F`: “lớp đã đầy”, tương đương `|E| = C`.

Khi đầu vào thỏa tiền điều kiện, bảng quyết định là:

| `A`: Đã đăng ký? | `F`: Đã đầy? | Kết quả | Thay đổi số chỗ đã dùng |
| --- | --- | --- | --- |
| Có | Có | `ALREADY_REGISTERED` | 0 |
| Có | Không | `ALREADY_REGISTERED` | 0 |
| Không | Có | `FULL` | 0 |
| Không | Không | `REGISTERED` | +1 |

Việc liệt kê **cả bốn tổ hợp** quan trọng vì nó làm rõ trường hợp “đã đăng ký nhưng lớp đầy” vốn dễ bị quên khi chỉ nhìn mô tả ban đầu.

Có thể viết ba luật dưới dạng vị từ:

```text
Nếu s thuộc E:
    kết quả = ALREADY_REGISTERED; E' = E
Nếu s không thuộc E và |E| = C:
    kết quả = FULL; E' = E
Nếu s không thuộc E và |E| < C:
    kết quả = REGISTERED; E' = E hợp {s}
```

**Cẩn thận với lượng từ và dấu so sánh:**

| Cụm từ | Điều kiện toán học | Ví dụ |
| --- | --- | --- |
| “Ít nhất 70 điểm” | `score ≥ 70` | 70 được chấp nhận. |
| “Cao hơn 70 điểm” | `score > 70` | 70 không được chấp nhận. |
| “Không quá ba lần” | `attempts ≤ 3` | Ba lần vẫn hợp lệ. |
| “Có ít nhất một bài hoàn thành” | `∃ bài: completed(bài)` | Chỉ cần một bài thỏa. |
| “Tất cả bài đều hoàn thành” | `∀ bài: completed(bài)` | Mọi bài trong phạm vi đều phải thỏa. |

Nếu tập bài học rỗng, mệnh đề “tất cả bài đều hoàn thành” có thể đúng theo logic hình thức (đúng một cách rỗng). Tuy nhiên, chính sách cấp chứng nhận có thể yêu cầu **ít nhất một bài học**. Đây là ví dụ cho thấy một đặc tả nghiệp vụ phải kết hợp cả ý nghĩa miền bài toán với logic, thay vì sao chép máy móc công thức.

### 6.1. Tiền điều kiện, hậu điều kiện và bất biến khác nhau thế nào?

- **Tiền điều kiện** nói về dữ liệu và trạng thái mà thao tác có quyền giả định trước khi xử lý; ngoài tiền điều kiện, hệ thống cần quy tắc từ chối hoặc xử lý riêng.
- **Hậu điều kiện** nói về điều phải đúng sau khi thao tác trả kết quả; với mỗi nhánh, trạng thái và mã trả về có quan hệ xác định.
- **Bất biến** nói về thuộc tính phải duy trì qua mọi trạng thái hợp lệ, chẳng hạn không vượt sức chứa.

Trong ký pháp Hoare, một phép xử lý có thể được mô tả khái quát là:

```text
{ tiền điều kiện }  ĐĂNG_KÝ  { hậu điều kiện }
```

Ký pháp này không tự chứng minh chương trình đúng; nó chỉ tạo khung để người viết và người kiểm thử biết cần chứng minh hay đối chiếu những gì.

## 7. Biến đặc tả thành trường hợp kiểm thử và tiêu chí chấp nhận

Mục tiêu là mọi cách diễn giải đều có thể được phân xử bằng **một đầu vào cụ thể và kết quả mong đợi**.

| Mã | Dữ liệu trước thao tác | Yêu cầu | Kết quả mong đợi |
| --- | --- | --- | --- |
| T01 | `C=3, E={A,B}` | Học viên `C` đăng ký | `REGISTERED`, `E'={A,B,C}` |
| T02 | `C=2, E={A,B}` | Học viên `D` đăng ký | `FULL`, `E'={A,B}` |
| T03 | `C=2, E={A,B}` | Học viên `A` đăng ký lại | `ALREADY_REGISTERED`, `E'={A,B}` |
| T04 | `C=1, E={}` | Học viên `A` đăng ký | `REGISTERED`, `E'={A}` |
| T05 | `C=0, E={}` | Học viên `A` đăng ký | `FULL`, trạng thái không đổi |
| T06 | `C=3, E={A}` | Mã `" A "` đăng ký | `ALREADY_REGISTERED` sau khi chuẩn hóa |
| T07 | `C=2, E={A,B,C}` | Học viên `D` đăng ký | Báo lỗi: trạng thái đầu vào vượt sức chứa |
| T08 | `C=-1, E={}` | Học viên `A` đăng ký | Báo lỗi: sức chứa không hợp lệ |
| T09 | `C=2, E={}` | Mã chỉ chứa khoảng trắng | Báo lỗi: mã không hợp lệ |

Các kiểm thử T02 và T03 cùng có lớp đầy nhưng phải trả **hai trạng thái khác nhau**. Đây là lý do cần cả bảng quyết định lẫn ví dụ.

### 7.1. Viết tiêu chí Given–When–Then

```gherkin
Feature: Đăng ký một chỗ trong lớp

  Scenario: Học viên mới đăng ký khi còn chỗ
    Given sức chứa lớp là 2
    And danh sách đã đăng ký gồm A
    When học viên B yêu cầu đăng ký
    Then trạng thái là REGISTERED
    And danh sách đã đăng ký gồm A và B

  Scenario: Học viên cũ đăng ký lại khi lớp đã đầy
    Given sức chứa lớp là 2
    And danh sách đã đăng ký gồm A và B
    When học viên A yêu cầu đăng ký
    Then trạng thái là ALREADY_REGISTERED
    And danh sách đã đăng ký vẫn gồm A và B
```

Đoạn Given–When–Then chỉ là **một cách diễn đạt tiêu chí chấp nhận**, không tự động trở thành kiểm thử chạy được nếu chưa có công cụ và các bước triển khai tương ứng.

### 7.2. Kiểm thử tính chất thay vì chỉ liệt kê ví dụ

Ngoài các ca T01–T09, có thể xác định các tính chất đúng với **mọi** đầu vào hợp lệ:

- Không có kết quả thành công nào làm số đăng ký vượt `C`.
- Nếu `s ∈ E`, thao tác không thay đổi `E`.
- Nếu `s ∉ E` và `|E| < C`, tập đầu ra có đúng một phần tử mới là `s`.
- Áp dụng hai lần cùng yêu cầu cho trạng thái trả về của lần thứ nhất không thêm hai chỗ.
- Với đầu vào sai, không có trạng thái đăng ký mới được chấp nhận.

Những tính chất này rất thích hợp cho kiểm thử sinh dữ liệu (*property-based testing*) hoặc kiểm chứng mô hình ở quy mô nhỏ. Chúng tập trung vào quy tắc cốt lõi thay vì phụ thuộc vào vài bộ dữ liệu cố định.

## 8. Cài đặt tham chiếu bằng Python để đối chiếu với đặc tả

Đây là một **mô hình thuần túy, tuần tự** cho đúng một thao tác đăng ký. Hàm không gọi mạng hay ghi cơ sở dữ liệu. Mục đích của nó là làm rõ cách chương trình được kiểm tra dựa trên đặc tả, không phải cung cấp một dịch vụ đăng ký hoàn chỉnh.

```python
def register_student(
    capacity: int,
    enrolled_ids: frozenset[str],
    student_id: str,
) -> tuple[str, frozenset[str]]:
    """Trả (trạng thái, tập học viên sau thao tác)."""
    # Kiểm tra tiền điều kiện.
    if isinstance(capacity, bool) or not isinstance(capacity, int):
        raise ValueError("capacity phải là số nguyên")
    if capacity < 0:
        raise ValueError("capacity không được âm")
    if not isinstance(enrolled_ids, frozenset):
        raise ValueError("enrolled_ids phải là frozenset")
    if any(
        not isinstance(value, str)
        or not value
        or value != value.strip()
        for value in enrolled_ids
    ):
        raise ValueError("Danh sách đăng ký chứa mã không hợp lệ")
    if len(enrolled_ids) > capacity:
        raise ValueError("Trạng thái đầu vào vượt sức chứa")
    if not isinstance(student_id, str) or not student_id.strip():
        raise ValueError("student_id phải là chuỗi không rỗng")

    normalized_id = student_id.strip()

    # Nhánh ưu tiên: một học viên đã có chỗ không bị báo hết chỗ.
    if normalized_id in enrolled_ids:
        return "ALREADY_REGISTERED", enrolled_ids

    # Chỉ học viên chưa đăng ký mới cần xét số chỗ.
    if len(enrolled_ids) == capacity:
        return "FULL", enrolled_ids

    return "REGISTERED", enrolled_ids | {normalized_id}
```

Ví dụ dùng hàm:

```python
initial = frozenset({"sv-01"})

status, updated = register_student(2, initial, " sv-02 ")
assert status == "REGISTERED"
assert updated == frozenset({"sv-01", "sv-02"})
assert initial == frozenset({"sv-01"})  # Đầu vào không bị sửa.

status, again = register_student(2, updated, "sv-02")
assert status == "ALREADY_REGISTERED"
assert again == updated

status, unchanged = register_student(2, updated, "sv-03")
assert status == "FULL"
assert unchanged == updated
```

Điểm đáng chú ý: hàm trả về một tập mới (bất biến) khi thành công, giúp quan sát trạng thái trước/sau dễ hơn. Đầu vào `frozenset` làm rõ rằng một thao tác kiểm tra không được sửa ngầm trạng thái ban đầu.

Các bước trong hàm tương ứng trực tiếp với bảng quyết định:

1. Kiểm tra tiền điều kiện.
2. Xét “đã đăng ký” trước.
3. Xét “đã đầy”.
4. Thêm một thành viên nếu còn chỗ.

**Một chương trình có vẻ chạy đúng vài ví dụ không đồng nghĩa với một đặc tả đầy đủ.** Code chỉ cho thấy người lập trình đã *chọn* cách xử lý nào. Nếu cách chọn chưa được xác nhận, kiểm thử có thể cùng khẳng định một hành vi sai so với mong muốn thực tế.

### 8.1. Phân tích độ phức tạp gắn với lựa chọn biểu diễn

Gọi `m = |E|` là số học viên đã đăng ký:

- Kiểm tra mọi mã trong `E` có hợp lệ hay không mất `O(m)` thời gian.
- Kiểm tra phần tử tồn tại trong tập bằng bảng băm thường có chi phí trung bình `O(1)` cho mỗi lần tra cứu, giả sử mã có độ dài được giới hạn và phép băm hoạt động thông thường.
- Tạo `enrolled_ids | {normalized_id}` cần một tập kết quả mới; trong cách cài đặt trên, việc này tốn `O(m)` thời gian và bộ nhớ ở nhánh `REGISTERED`.
- Vì vậy tổng thời gian cho một lời gọi ở mô hình này là **`O(m)`**, bộ nhớ phụ có thể đến **`O(m)`** khi đăng ký thành công (không tính dữ liệu đầu vào).

Không nên tuyên bố “đăng ký chỉ mất `O(1)`” chỉ vì thao tác tra cứu tập hợp có chi phí trung bình hằng số; việc **kiểm tra dữ liệu** và **tạo bản sao trạng thái** cũng là một phần của thuật toán hiện tại. Với dữ liệu được quản lý bền vững, cách cài đặt và phân tích sẽ khác.

## 9. Đặc tả ở mức thuật toán chưa đủ cho hệ thống nhiều người dùng

Lớp học trong thực tế có thể nhận nhiều yêu cầu qua API ở cùng thời điểm. Giả sử chỉ còn một chỗ, hai yêu cầu cùng đọc trạng thái “đã đăng ký 29/30”, và đều kết luận còn chỗ. Nếu mỗi yêu cầu tự cập nhật bộ nhớ hoặc ghi cơ sở dữ liệu mà không điều phối đúng, hệ thống có nguy cơ cấp hai chỗ.

Đó là **race condition**: kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác đồng thời. Muốn yêu cầu “không bao giờ vượt sức chứa” đúng với hệ thống thực, cần làm rõ thêm:

| Thành phần | Điều cần đặc tả thêm |
| --- | --- |
| **API** | Yêu cầu phải mang mã lớp, mã học viên, danh tính xác thực và cách trả lỗi; ý nghĩa khi khách gửi lại yêu cầu. |
| **Cơ sở dữ liệu** | Ràng buộc duy nhất theo cặp `(class_id, student_id)`; cách lưu số chỗ và trạng thái đăng ký. |
| **Tính nguyên tử** | Kiểm tra còn chỗ và ghi đăng ký phải thuộc một thao tác/transaction được đồng bộ thích hợp để tránh vượt chỗ. |
| **Đồng thời** | Quy tắc phân xử khi hai yêu cầu cùng tranh một chỗ; điều kiện nhất quán sau khi mọi giao dịch hoàn thành. |
| **Mạng** | Xử lý khi yêu cầu đã thành công nhưng phản hồi thất lạc, khiến phía khách gửi lại. |
| **Hệ điều hành/tiến trình** | Không giả định các tiến trình có chung một tập dữ liệu trong bộ nhớ; cần nguồn trạng thái được chia sẻ một cách an toàn. |

Một đặc tả hệ thống có thể bổ sung:

> “Mỗi yêu cầu đăng ký hợp lệ được xử lý như một thao tác nguyên tử trên trạng thái chung của lớp. Sau bất kỳ số lượng yêu cầu đồng thời nào, số đăng ký đã xác nhận không vượt quá sức chứa. Cùng một học viên chỉ có tối đa một đăng ký xác nhận trong lớp.”

Đây là **yêu cầu hành vi ở mức hệ thống**. Việc chọn transaction, khóa hoặc cách cập nhật có điều kiện là quyết định thiết kế. Trong cơ sở dữ liệu quan hệ, có thể cần kết hợp **unique constraint** cho cặp lớp/học viên với **transaction và chiến lược đồng bộ** khi kiểm tra số chỗ. Ràng buộc duy nhất một mình chưa bảo đảm không vượt sức chứa, vì hai học viên khác nhau không vi phạm khóa trùng.

Đồng thời, cần nói rõ ý nghĩa của “ai đăng ký trước”: trước theo thời gian gửi tại thiết bị, thời gian máy chủ tiếp nhận, hay theo thứ tự giao dịch được xác nhận? Nếu tính công bằng là yêu cầu nghiệp vụ, quy tắc thứ tự phải được đặc tả và kiểm thử riêng; ví dụ tuần tự ở phần trước chưa giải quyết điều này.

### 9.1. Từ “thông báo ngay” đến yêu cầu phi chức năng

“Hệ thống phản hồi nhanh” là một cảm nhận, không phải điều kiện kiểm thử khách quan. Một **mục tiêu minh họa** có thể là:

> “Trong môi trường kiểm thử đã mô tả, ở tải 100 yêu cầu/giây và dữ liệu một lớp có tối đa 1.000 đăng ký, ít nhất 95% yêu cầu hợp lệ nhận phản hồi trong không quá 300 ms, đo từ khi API nhận đủ yêu cầu đến khi API trả phản hồi.”

Con số này chỉ là **ví dụ về cách viết mục tiêu đo lường**, không phải mức cam kết thực tế. Khi viết yêu cầu phi chức năng, cần thống nhất tải, kích thước dữ liệu, phần trăm đo, môi trường, công cụ đo và cách tính lỗi/thời gian chờ.

Đặc tả có thể tách:

- **Đúng chức năng:** người mới đăng ký được khi còn chỗ, không vượt sức chứa và không trùng.
- **Đúng chất lượng:** mức độ đáp ứng, độ tin cậy, khả năng phục hồi, khả năng quan sát và bảo mật đạt tiêu chí đã đo được.

Một hệ thống nhanh nhưng cấp dư chỗ vẫn sai; một hệ thống luôn đúng nhưng phản hồi quá chậm cũng có thể không đáp ứng nhu cầu người dùng.

## 10. Tránh biến giả định thành “sự thật”

Người viết yêu cầu và người lập trình thường biết những phần khác nhau của hệ thống. Vì vậy, một tài liệu đặc tả nên đánh dấu trạng thái của mỗi phát biểu:

| Loại | Ví dụ | Xử lý phù hợp |
| --- | --- | --- |
| **Đã xác nhận** | “Mỗi học viên chỉ đăng ký một lần trong một lớp.” | Đưa vào quy tắc và kiểm thử bắt buộc. |
| **Giả định cần xác nhận** | “Không có chức năng giữ chỗ tạm.” | Ghi rõ người cần trả lời; tránh xem là chính sách chính thức. |
| **Câu hỏi còn mở** | “Nếu hai người cùng yêu cầu chỗ cuối, ưu tiên ai?” | Chưa thể chốt tiêu chí chấp nhận tương ứng. |
| **Ngoài phạm vi** | “Chuyển lớp và hoàn tiền.” | Ghi rõ để tránh người đọc tưởng đã được giải quyết. |
| **Ràng buộc kỹ thuật** | “Dữ liệu phải lưu trong một hệ quản trị được quy định.” | Kiểm tra khả năng hỗ trợ các bất biến đã nêu. |

Khi hai phát biểu xung đột, không thể “lấy trung bình” hai yêu cầu. Ví dụ:

1. “Bất kỳ học viên hợp lệ nào cũng có thể đăng ký.”
2. “Một lớp đã đủ người thì không nhận thêm học viên.”

Hai câu chỉ tương thích nếu câu đầu được hiểu là **học viên hợp lệ *có thể yêu cầu* đăng ký**, và khả năng đăng ký thành công còn phụ thuộc sức chứa. Đặc tả phải sửa cách phát biểu, thay vì để mỗi phía hiểu khác nhau.

Một trường hợp khác: “không bao giờ vượt chỗ” và “mọi yêu cầu đều phải thành công” mâu thuẫn nếu số yêu cầu có thể vượt sức chứa hữu hạn. Cần quyết định yêu cầu nào có ưu tiên hoặc thay đổi phạm vi, ví dụ cho phép danh sách chờ nhưng không xác nhận chỗ vượt hạn mức.

## 11. Truy vết: từ câu yêu cầu tới quy tắc và phép kiểm tra

Để tránh trường hợp đặc tả viết rất kỹ nhưng bỏ sót mục tiêu gốc, có thể tạo **bảng truy vết** (*traceability matrix*):

| Mã yêu cầu | Phát biểu đã làm rõ | Quy tắc đặc tả | Trường hợp kiểm tra |
| --- | --- | --- | --- |
| R01 | Học viên chưa đăng ký và lớp còn chỗ phải được thêm. | `s ∉ E ∧ len(E) < C → REGISTERED` | T01, T04 |
| R02 | Không nhận thêm học viên khi lớp đã đầy. | `s ∉ E ∧ len(E) = C → FULL` | T02, T05 |
| R03 | Yêu cầu đăng ký lại không chiếm thêm chỗ. | `s ∈ E → ALREADY_REGISTERED` | T03, T06 |
| R04 | Trạng thái không được vượt sức chứa. | `0 ≤ len(E') ≤ C` | T01–T09 và kiểm thử tính chất |
| R05 | Dữ liệu đầu vào không hợp lệ phải bị từ chối. | Tiền điều kiện + lỗi dữ liệu | T07, T08, T09 |

Với mỗi thay đổi, lần theo chuỗi **yêu cầu → quy tắc → ví dụ → đoạn mã/kiểm thử**. Chẳng hạn, nếu sản phẩm muốn người đăng ký lại nhận `REGISTERED` kèm cờ “đã tồn tại”, cần sửa R03, bảng quyết định, các kịch bản chấp nhận và phần cài đặt. Không nên chỉ đổi tên trạng thái trong mã rồi để tài liệu mô tả hành vi cũ.

### 11.1. Thế nào là một đặc tả “đủ rõ”?

Không có quy tắc máy móc rằng tài liệu càng dài càng tốt. Với phạm vi đã chọn, người đọc nên trả lời được:

- Đầu vào nào được chấp nhận, đầu vào nào bị từ chối?
- Với **mỗi** tổ hợp điều kiện hợp lệ, kết quả và trạng thái sau thao tác là gì?
- Giá trị ở ranh giới được xử lý thế nào?
- Khi dữ liệu hoặc các quy tắc mâu thuẫn, hành vi là gì?
- Có thể viết một kiểm thử mà hai người độc lập sẽ đồng ý kết quả mong đợi không?
- Các giả định còn mở có ảnh hưởng tới tính đúng đắn hay chỉ là phần triển khai có thể quyết định sau?

Nếu hai người vẫn đưa ra kết quả khác nhau cho cùng một đầu vào mà đều cho rằng mình tuân thủ tài liệu, đặc tả chưa đủ rõ hoặc chưa bao phủ trường hợp đó.

## 12. Một ví dụ khác: xét hoàn thành khóa học

Để kiểm tra kỹ năng chuyển đổi không phụ thuộc vào bài toán đăng ký lớp, xét yêu cầu:

> “Cấp chứng nhận cho học viên đã học hết các bài và có điểm thi đạt yêu cầu.”

Ta phải xác định ít nhất:

1. “Học hết các bài” được đo bằng mở bài, xem đủ thời lượng hay đánh dấu hoàn thành?
2. “Tất cả bài” là tập bài đã xuất bản, bài bắt buộc, hay bài trong phiên bản khóa học mà học viên theo học?
3. Điểm đạt yêu cầu là số nào, tính theo lần thi cuối hay điểm cao nhất, điểm bằng ngưỡng có đạt không?
4. Nếu khóa học hiện không có bài bắt buộc thì có cấp chứng nhận được không?
5. Điểm thiếu, dữ liệu hoàn thành sai hoặc kết quả thi chưa công bố phải được xử lý thế nào?

**Một phương án đặc tả để luyện tập** (các giá trị chỉ mang tính minh họa):

- Đầu vào: tập `R` các mã bài bắt buộc, tập `D` các mã bài đã hoàn thành và điểm thi `score` từ 0 đến 100.
- Yêu cầu `R` khác rỗng; `score` là số hợp lệ; các mã bài không rỗng.
- Học viên đạt điều kiện nếu và chỉ nếu `R ⊆ D` **và** `score ≥ 70`.
- Nếu không đạt điều kiện, trả `NOT_ELIGIBLE`; nếu đạt, trả `ELIGIBLE`; dữ liệu không hợp lệ bị từ chối.

Điều kiện logic:

```text
eligible = (R không rỗng) AND (R là tập con của D) AND (score >= 70)
```

Giả sử `R={cs-01,cs-02}` và `D={cs-01,cs-02}`:

| Điểm | Kết quả | Lý do |
| --- | --- | --- |
| 69,99 | `NOT_ELIGIBLE` | Dưới ngưỡng. |
| 70 | `ELIGIBLE` | Ngưỡng có tính bằng. |
| 100 | `ELIGIBLE` | Đủ bài bắt buộc và đạt điểm. |

Nếu `D={cs-01}`, kể cả đạt 100 điểm cũng là `NOT_ELIGIBLE`. Từ đây, ta có thể xây dựng hàm kiểm tra độc lập với cách lưu tiến độ trong cơ sở dữ liệu. Hệ thống thực còn phải bổ sung quy tắc dữ liệu tin cậy, phiên bản khóa học và thời điểm cấp chứng nhận.

Ví dụ này cho thấy việc đặc tả tốt giúp **nhận diện cấu trúc dữ liệu** thích hợp (tập hợp để kiểm tra quan hệ tập con), **logic điều kiện** (AND và dấu ≥), và **trường hợp biên** (điểm đúng bằng ngưỡng, tập bài rỗng). Đó chính là bước nối từ tư duy bài toán sang thuật toán.

## 13. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ mô tả “hệ thống làm gì” ở trường hợp thuận lợi. | Bỏ sót lỗi, dữ liệu rỗng, trùng, hết chỗ. | Bổ sung bảng quyết định và các giá trị biên. |
| Dùng từ “nhanh”, “đúng”, “an toàn” mà không có phép đo. | Không thể kết luận đã đạt yêu cầu hay chưa. | Quy định điều kiện kiểm chứng, ngưỡng và bối cảnh đo. |
| Đồng nhất mục tiêu với cách cài đặt. | Khóa giải pháp vào một công nghệ quá sớm. | Viết hợp đồng hành vi trước, chọn thuật toán và kiến trúc sau. |
| Không ghi ai quyết định một điểm mơ hồ. | Nhiều nhóm hiểu khác nhau, phát hiện muộn khi tích hợp. | Gắn câu hỏi còn mở với người có quyền xác nhận. |
| Không định nghĩa dữ liệu sai và trạng thái bất hợp lệ. | Chương trình âm thầm cho ra kết quả sai. | Đặt tiền điều kiện và kết quả lỗi rõ ràng. |
| Chỉ kiểm thử ví dụ thông thường. | Không phát hiện nhánh bị thiếu hoặc dấu so sánh sai. | Kiểm tra giá trị bằng ngưỡng, ngoài ngưỡng và tính chất tổng quát. |
| Dùng đặc tả của một hàm tuần tự để tuyên bố hệ thống đồng thời luôn đúng. | Gặp lỗi tranh chấp khi nhiều yêu cầu chạy cùng lúc. | Nêu phạm vi bảo đảm và bổ sung yêu cầu nguyên tử ở mức lưu trữ. |
| Không đồng bộ tài liệu khi yêu cầu đổi. | Test và mã có thể đúng theo phiên bản khác nhau. | Dùng mã yêu cầu và bảng truy vết khi cập nhật. |

## 14. Bài tập thực hành

### Bài tập 1 — Làm rõ một yêu cầu rút gọn

Yêu cầu: “Hiển thị năm bài học phổ biến nhất trong tháng gần đây.”

Hãy viết ít nhất tám câu hỏi để làm rõ: phổ biến đo bằng lượt xem hay người xem duy nhất? Một lượt xem được xác định thế nào? Tháng gần đây là 30 ngày lùi từ hiện tại hay tháng lịch trước đó? Dùng múi giờ nào? Tính lượt truy cập bằng bot không? Nếu bằng lượt thì xếp theo tiêu chí nào? Nếu chỉ có ba bài thì trả ba hay thêm dòng rỗng? Dữ liệu không hợp lệ xử lý ra sao?

Sau khi chốt các giả định **rõ là giả định minh họa**, lập bảng gồm đầu vào, đầu ra và ít nhất bốn ca kiểm thử.

### Bài tập 2 — Tìm lỗ hổng của một đặc tả

Một đặc tả viết: “Nếu điểm học viên lớn hơn 70 thì đỗ, ngược lại trượt. Điểm chỉ nằm trong khoảng 0–100.”

Hãy trả lời: học viên đúng 70 điểm có đỗ không? Đây có thực sự là điều sản phẩm mong muốn? Khi điểm là 70,5 hoặc là chuỗi `"85"` thì sao? Khi điểm bị thiếu, quy tắc “ngược lại trượt” có nên áp dụng không? Viết lại để phân biệt **dữ liệu không hợp lệ** với **dữ liệu hợp lệ nhưng không đạt**.

### Bài tập 3 — Chuyển chính sách thành bảng quyết định

Một thư viện cho phép mượn sách khi: sách còn bản cho mượn; độc giả chưa quá hạn trả sách; số sách đang mượn **ít hơn năm**. Hãy liệt kê các tổ hợp điều kiện quan trọng, kết quả mượn/thất bại và thông báo khi có nhiều điều kiện không thỏa cùng lúc. Viết ít nhất một bất biến về số bản sách còn lại và một quy tắc khi hai người cùng mượn bản cuối.

### Bài tập 4 — Viết một hợp đồng hàm

Thiết kế hàm nhận danh sách điểm số và trả điểm cao nhất. Tự đặt câu hỏi về danh sách rỗng, điểm âm, điểm lớn hơn 100, dữ liệu `null` và các giá trị kiểu chuỗi. Sau đó viết:

- Tiền điều kiện đối với danh sách đầu vào.
- Hậu điều kiện cho danh sách không rỗng.
- Quy tắc lỗi cho danh sách rỗng hoặc phần tử không hợp lệ.
- Ít nhất năm ca kiểm thử có kết quả mong đợi.

**Gợi ý:** không cần chọn `max()` hay thuật toán duyệt vòng lặp trước khi định nghĩa hành vi với đầu vào rỗng và dữ liệu sai.

## 15. Mẫu đặc tả ngắn có thể tái sử dụng

```text
TÊN BÀI TOÁN:
  ...

MỤC TIÊU / NGƯỜI SỬ DỤNG:
  ...

PHẠM VI / NGOÀI PHẠM VI:
  ...

THUẬT NGỮ VÀ ĐỊNH DANH:
  ...

ĐẦU VÀO:
  Tên, kiểu, ý nghĩa, miền giá trị, đơn vị.

ĐẦU RA:
  Kiểu kết quả, mã trạng thái, quy tắc trả lỗi.

TIỀN ĐIỀU KIỆN:
  ...

QUY TẮC XỬ LÝ:
  Điều kiện 1 -> hành động / kết quả 1
  Điều kiện 2 -> hành động / kết quả 2
  ...

HẬU ĐIỀU KIỆN VÀ BẤT BIẾN:
  ...

TRƯỜNG HỢP BIÊN / LỖI / ĐỒNG THỜI:
  ...

TIÊU CHÍ CHẤP NHẬN:
  Đầu vào -> kết quả dự kiến, có thể kiểm chứng.

YÊU CẦU PHI CHỨC NĂNG:
  Ngưỡng đo, điều kiện đo, môi trường (nếu áp dụng).

GIẢ ĐỊNH / CÂU HỎI CÒN MỞ / NGƯỜI XÁC NHẬN:
  ...

TRUY VẾT:
  Mã yêu cầu -> quy tắc -> bài kiểm tra.
```

Mẫu trên có thể rút gọn theo độ phức tạp của bài toán. Điểm cốt lõi là làm cho người đọc biết **điều gì được bảo đảm, trong phạm vi nào và bằng cách nào kiểm tra được**.

## 16. Ghi nhớ

1. **Ngôn ngữ tự nhiên diễn đạt mong muốn; đặc tả chuyển mong muốn thành những điều kiện có thể xác minh.**
2. Đặc tả tốt nêu **phạm vi, dữ liệu, quy tắc, tiền điều kiện, hậu điều kiện, bất biến, lỗi và trường hợp biên**; không chỉ mô tả trường hợp thành công.
3. Các từ “còn”, “trùng”, “tất cả”, “ít nhất”, “ngay” và “ưu tiên” phải được định nghĩa theo bài toán cụ thể.
4. **Bảng quyết định và ví dụ có đầu ra dự kiến** giúp phát hiện sự mơ hồ trước khi viết mã.
5. **Giả định minh họa khác với quy tắc đã được xác nhận**. Câu hỏi còn mở cần được xử lý công khai để mọi nhóm thống nhất.
6. Một hợp đồng đúng cho hàm tuần tự chưa tự bảo đảm hệ thống đúng khi nhiều tiến trình, mạng và cơ sở dữ liệu cùng tham gia; phạm vi bảo đảm phải được nói rõ.

Một bài toán được phát biểu rõ giúp người phân tích, người lập trình và người kiểm thử cùng trả lời được một câu hỏi: **“Với đầu vào và trạng thái này, chương trình bắt buộc phải trả kết quả gì, và dựa trên quy tắc nào?”** Khi câu trả lời đã xác định, việc chọn thuật toán, cấu trúc dữ liệu và công nghệ mới có nền tảng vững chắc.
