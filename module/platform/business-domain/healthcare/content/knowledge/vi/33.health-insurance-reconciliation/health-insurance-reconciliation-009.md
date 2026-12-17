# Điều chỉnh phân bổ chi phí sau khi có phản hồi chính thức

> **Trọng tâm bài học:** Đọc sự khác nhau giữa hai ảnh chụp điểm được giảng viên cấp sẵn, từ đúng mã dòng đến tổng nhóm, để nhận diện thay đổi bị che bởi các tổng bằng nhau. **Nguyên tắc cốt lõi:** Giữ nguyên cả hai nguồn, chỉ tính chênh lệch khi cặp phiên bản đủ điều kiện so sánh và không dùng nội dung phản hồi để tự tạo giá trị “sau”.

> **Phạm vi bài học:** Tiêu đề mô tả một chủ đề trong chương Đối soát bảo hiểm. Toàn bộ phần thực hành bên dưới chỉ là bài tập **đọc và so sánh hai ảnh chụp dữ liệu giả lập** do giảng viên cấp sẵn. Đơn vị duy nhất là **điểm lớp học**, không quy đổi thành tiền, không có giá trị thanh toán và không đại diện cho quyền lợi hay nghĩa vụ của bất kỳ bên nào. Người học không quyết định cách phân bổ, không điều chỉnh hồ sơ thực tế và không thực hiện giao dịch.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện đúng cặp ảnh chụp trước và sau từ mã bộ bài, phiên bản và danh sách dòng.
2. Tính chênh lệch điểm giữa hai ảnh chụp theo từng dòng, từng nhóm và toàn bộ bài tập.
3. Phân biệt thông báo kết thúc rà soát trong lớp học với bảng điểm sau rà soát được giảng viên cấp riêng.
4. Chỉ ra trường hợp chưa thể so sánh do thiếu phiên bản, sai đơn vị hoặc thiếu dòng.
5. Viết một kết luận đọc dữ liệu có nguồn và giới hạn rõ ràng, không suy ra ai phải chi trả hoặc được hưởng quyền lợi.

## 1. Bối cảnh và giới hạn

Trong phân tích vận hành cơ sở y tế, một thay đổi ở bảng tổng hợp thường liên quan đến nhiều đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả và các bản ghi đối soát. Nếu chỉ nhìn một tổng số mới nhất, người đọc có thể không biết dòng nào thay đổi, phiên bản nào đang được so sánh hoặc thông báo nào được gắn với bộ dữ liệu đó.

Bài học này tách riêng kỹ năng đọc dấu vết dữ liệu khỏi việc xác định trách nhiệm tài chính. Người học sử dụng các nhóm điểm trung tính `NHOM_A`, `NHOM_B`, `NHOM_C`. Ba nhóm này **không ánh xạ thành người bệnh, tổ chức bảo hiểm, cơ sở y tế hoặc một bên chịu chi phí ngoài đời**.

### 1.1. Những việc không thuộc bài học

Không dùng bài này để xác định phạm vi bảo hiểm, suy ra mức được hưởng, chuyển trách nhiệm chi phí, tính tiền phải thu, lập chứng từ, yêu cầu hoàn trả, nộp hồ sơ hoặc xử lý giao dịch. Bài không cung cấp hướng dẫn pháp lý, tài chính, chẩn đoán hay điều trị.

Các từ “trước”, “sau”, “phản hồi chính thức” chỉ có nghĩa trong **bộ tình huống lớp học đang xét**. “Sau” không có nghĩa là bảng dùng được trong vận hành thật. Nếu một hệ thống thực tế xuất hiện trong thảo luận, dừng ở mô tả câu hỏi cần làm rõ; không đưa dữ liệu của hệ thống đó vào bài tập.

## 2. Tách thông báo phản hồi khỏi dữ liệu phân bổ

### 2.1. Ba đầu vào khác nhau

Giảng viên cung cấp ba thành phần độc lập:

| Thành phần | Nội dung trong lớp học | Không được suy ra |
|---|---|---|
| Thông báo `FB-CLASS-09` | Cho biết vòng rà soát giả lập của bộ `CASE-CLASS-09` đã kết thúc; dẫn chiếu hai ảnh chụp `S0` và `S1` | Một tỷ lệ phân bổ, mức quyền lợi hoặc nghĩa vụ chi trả |
| Ảnh chụp `S0` | Các điểm nhóm tại trạng thái trước trong bài | Bảng giá, khoản phải thu hoặc khoản đã thu |
| Ảnh chụp `S1` | Các điểm nhóm tại trạng thái sau, được giảng viên cấp sẵn | Kết quả do người học tự quyết định hoặc suy luận từ thông báo |

Quy tắc trung tâm của bài:

> **Chỉ đọc giá trị “sau” từ `S1` đã được giảng viên cung cấp. Không chuyển nội dung phản hồi thành công thức để tự tạo giá trị “sau”.**

Ví dụ, câu “đã kết thúc rà soát” không chứa đủ thông tin để điền bất kỳ ô điểm nào. Nếu chỉ có `S0` và thông báo, kết luận đúng là “thiếu ảnh chụp sau”; không được tự điền `S1` sao cho tổng bằng nhau.

### 2.2. Nội dung thông báo dùng trong bài

```text
Loại: CLASSROOM_ONLY
Mã bộ: CASE-CLASS-09
Mã phản hồi: FB-CLASS-09
Nội dung: Vòng rà soát giả lập của bài tập đã kết thúc.
Ảnh chụp trước: S0
Ảnh chụp sau: S1
Nguồn số liệu: hai ảnh chụp do giảng viên cấp trong bộ bài này.
Đơn vị: điểm lớp học, không quy đổi.
```

Thông báo không chỉ định một bên phải nhận hay phải trả gì. Việc đối chiếu mã phản hồi với mã ảnh chụp chỉ phục vụ xác định đúng **đầu vào học tập**. Nó không phải quy trình xác thực chứng từ hay cơ sở để hành động ở một tổ chức thực.

## 3. Mô hình dữ liệu đọc hiểu

### 3.1. Các đối tượng không thay thế cho nhau

Để giữ ngữ cảnh nghiệp vụ y tế mà không dùng hồ sơ thật, bộ bài có các mã hoàn toàn hư cấu:

| Loại đối tượng | Mã minh họa | Vai trò trong bài |
|---|---|---|
| Hồ sơ người bệnh giả lập | `SIM-PROFILE-09` | Nhãn ngữ cảnh; không chứa tên hay định danh thật |
| Lịch hẹn giả lập | `SIM-APPT-09` | Nhãn lịch; không làm khóa của dòng điểm |
| Lượt khám giả lập | `SIM-ENCOUNTER-09` | Nhãn phạm vi; không có nội dung lâm sàng |
| Chỉ định dịch vụ giả lập | `SIM-ORDER-01` đến `SIM-ORDER-04` | Nhãn nguồn để phân biệt bốn dòng |
| Kết quả giả lập | `SIM-RESULT-09-V1` | Tham chiếu phiên bản, không có nội dung chẩn đoán |
| Dòng điểm lớp học | `SIM-L01` đến `SIM-L04` | Đối tượng trực tiếp được so sánh |

Một hồ sơ có thể xuất hiện bên cạnh nhiều lịch hẹn trong dữ liệu minh họa. Hai lịch hẹn cùng nhãn hồ sơ không làm cho hai dòng điểm trở thành một dòng. Một phiên bản kết quả khác cũng không tự tạo ra bộ phân bổ điểm mới.

Trong bộ bài này, khóa ghép dòng là:

```text
case_id + line_id
```

Cặp phiên bản được chỉ rõ bằng:

```text
snapshot_before_id = S0
snapshot_after_id  = S1
```

Không ghép dòng theo thứ tự hiển thị, tên dịch vụ gần giống nhau hoặc tổng điểm giống nhau. Ví dụ `SIM-L01` vẫn là `SIM-L01` dù đứng ở cuối bảng `S1`.

### 3.2. Từ điển dữ liệu tối thiểu

| Trường | Ý nghĩa trong bài | Điều kiện đọc hiểu |
|---|---|---|
| `case_id` | Mã bộ tình huống | Cả hai ảnh chụp cùng `CASE-CLASS-09` |
| `snapshot_id` | Mã ảnh chụp | Một phía `S0`, một phía `S1` |
| `line_id` | Mã dòng điểm | Không lặp trong cùng ảnh chụp |
| `source_order_id` | Nhãn chỉ định giả lập | Chỉ dùng truy vết; không thay `line_id` |
| `unit` | Đơn vị điểm | Luôn là `CLASS_POINT_NONCONVERTIBLE` |
| `base_points` | Tổng điểm cố định của dòng | Giảng viên cấp sẵn, không phải đơn giá |
| `group_a_points` | Điểm nhóm A | Số nguyên không âm trong ảnh chụp |
| `group_b_points` | Điểm nhóm B | Số nguyên không âm trong ảnh chụp |
| `group_c_points` | Điểm nhóm C | Số nguyên không âm trong ảnh chụp |
| `fixture_source` | Nguồn bộ số liệu | `INSTRUCTOR_FIXTURE` |
| `feedback_id` | Mã thông báo được dẫn chiếu | `FB-CLASS-09` |

“Không âm” ở đây là ràng buộc của bộ số nguyên phục vụ bài tập, không phải quy tắc mô hình hóa mọi hệ thống thực tế.

### 3.3. Bất biến do đề bài quy định

Đối với **riêng bộ bài này**, giảng viên định nghĩa:

- Tập dòng của hai ảnh chụp đều là `{SIM-L01, SIM-L02, SIM-L03, SIM-L04}`.
- Mỗi dòng giữ nguyên `base_points` giữa `S0` và `S1`.
- Trong mỗi ảnh chụp, tổng ba nhóm của một dòng bằng `base_points` của dòng đó.
- Không có tỷ lệ phần trăm, tiền tệ, tỷ giá hoặc thao tác làm tròn.
- Mọi giá trị “sau” được cấp sẵn; người học chỉ kiểm tra và so sánh.

Không áp dụng các bất biến này như quy định đối soát bảo hiểm thật. Chúng giúp cô lập bài toán đọc chênh lệch để người học không phải tự xây dựng giả định về tài chính.

## 4. Bộ dữ liệu chính: hai ảnh chụp được cấp sẵn

### 4.1. Nhãn đầu vào

```text
case_id: CASE-CLASS-09
feedback_id: FB-CLASS-09
fixture_source: INSTRUCTOR_FIXTURE
unit: CLASS_POINT_NONCONVERTIBLE
before: S0
after: S1
scope: READ_ONLY_CLASSROOM_COMPARISON
```

Tất cả các số trong hai bảng sau là **điểm lớp học không quy đổi**, bao gồm cả các tổng và chênh lệch được tính ở phần sau.

### 4.2. Ảnh chụp trước `S0`

| Dòng | Nhãn chỉ định giả lập | Điểm nền | Nhóm A | Nhóm B | Nhóm C |
|---|---|---:|---:|---:|---:|
| `SIM-L01` | `SIM-ORDER-01` | 480 | 300 | 180 | 0 |
| `SIM-L02` | `SIM-ORDER-02` | 360 | 180 | 120 | 60 |
| `SIM-L03` | `SIM-ORDER-03` | 240 | 60 | 160 | 20 |
| `SIM-L04` | `SIM-ORDER-04` | 120 | 0 | 120 | 0 |
| **Tổng** | | **1.200** | **540** | **580** | **80** |

### 4.3. Ảnh chụp sau `S1`

| Dòng | Nhãn chỉ định giả lập | Điểm nền | Nhóm A | Nhóm B | Nhóm C |
|---|---|---:|---:|---:|---:|
| `SIM-L01` | `SIM-ORDER-01` | 480 | 280 | 180 | 20 |
| `SIM-L02` | `SIM-ORDER-02` | 360 | 160 | 160 | 40 |
| `SIM-L03` | `SIM-ORDER-03` | 240 | 80 | 140 | 20 |
| `SIM-L04` | `SIM-ORDER-04` | 120 | 0 | 100 | 20 |
| **Tổng** | | **1.200** | **520** | **580** | **100** |

Không có quy tắc nào trong thông báo `FB-CLASS-09` cho phép suy ra các số 280, 160 hoặc 20. Các số đó tồn tại vì giảng viên đã đưa chúng vào `S1`. Người học không cần và không được tự giải thích vì sao một nhóm “nên” có số điểm đó.

## 5. Đọc chênh lệch, không thực hiện phân bổ

### 5.1. Định nghĩa chênh lệch có dấu

Với dòng `l` và nhóm `g`, phép tính chỉ có vai trò mô tả:

```text
delta(l, g) = điểm trong S1(l, g) - điểm trong S0(l, g)
```

Quy ước cách đọc:

- Số dương: giá trị trong ảnh chụp `S1` cao hơn giá trị tương ứng trong `S0`.
- Số âm: giá trị trong ảnh chụp `S1` thấp hơn giá trị tương ứng trong `S0`.
- Bằng 0: ô tương ứng có cùng giá trị ở hai ảnh chụp.

Không đọc dấu dương thành “được nhận thêm”, dấu âm thành “được hoàn” hoặc bằng 0 thành “không cần rà soát”. Những diễn giải đó vượt khỏi ý nghĩa của điểm lớp học.

### 5.2. Bảng so sánh tính từ dữ liệu đã cấp

| Dòng | A trước → sau | ΔA | B trước → sau | ΔB | C trước → sau | ΔC | Tổng Δ của dòng |
|---|---|---:|---|---:|---|---:|---:|
| `SIM-L01` | 300 → 280 | -20 | 180 → 180 | 0 | 0 → 20 | +20 | 0 |
| `SIM-L02` | 180 → 160 | -20 | 120 → 160 | +40 | 60 → 40 | -20 | 0 |
| `SIM-L03` | 60 → 80 | +20 | 160 → 140 | -20 | 20 → 20 | 0 | 0 |
| `SIM-L04` | 0 → 0 | 0 | 120 → 100 | -20 | 0 → 20 | +20 | 0 |
| **Tổng** | 540 → 520 | **-20** | 580 → 580 | **0** | 80 → 100 | **+20** | **0** |

Ví dụ kiểm tra riêng `SIM-L02`:

```text
S0: 180 + 120 + 60 = 360 điểm
S1: 160 + 160 + 40 = 360 điểm
Chênh lệch: (-20) + 40 + (-20) = 0 điểm
```

Những phép cộng trên xác minh tính nhất quán số học theo đề. Chúng không chứng minh mức phân bổ là đúng trong một hồ sơ bảo hiểm ngoài đời.

### 5.3. Vì sao phải xem cả dòng và tổng?

Tổng nhóm B không đổi: `580 → 580`. Tuy nhiên, ba dòng của nhóm B thay đổi:

- `SIM-L02`: `120 → 160`, chênh lệch `+40`.
- `SIM-L03`: `160 → 140`, chênh lệch `-20`.
- `SIM-L04`: `120 → 100`, chênh lệch `-20`.

Hai mức giảm trong bảng bù nhau về mặt số học với mức tăng ở dòng khác. Nếu báo cáo chỉ ghi “nhóm B không thay đổi”, người đọc sẽ bỏ sót ba khác biệt cấp dòng.

Tương tự, tổng cả bộ vẫn là 1.200 điểm không có nghĩa hai ảnh chụp giống hệt nhau. Có **9 ô nhóm thay đổi** trên tổng số 12 ô nhóm:

```text
SIM-L01: 2 ô thay đổi
SIM-L02: 3 ô thay đổi
SIM-L03: 2 ô thay đổi
SIM-L04: 2 ô thay đổi
Tổng:     9 ô thay đổi
```

Số ô thay đổi là một thước đo mô tả bổ sung, không phải mức độ ưu tiên hay tiêu chí quyết định trách nhiệm của một bên.

### 5.4. Giới hạn của kết luận số học

Từ hai bảng, có thể kết luận:

- Cặp `S0/S1` của bộ bài có cùng bốn mã dòng.
- Tổng điểm nền giữ nguyên ở 1.200.
- Nhóm A có chênh lệch tổng -20; B bằng 0; C là +20.
- Mỗi dòng có tổng chênh lệch bằng 0.

Không thể kết luận:

- Một cá nhân hoặc tổ chức phải chịu thêm hay bớt một khoản chi phí.
- Một dịch vụ thực tế có được chi trả hay không.
- Cần thu, chi, chuyển, hoàn hoặc hạch toán một khoản nào.
- Các số liệu mô phỏng phản ánh quy tắc của một hợp đồng, chương trình bảo hiểm hay quy định pháp luật.

## 6. Luồng đọc và so sánh chỉ xem

```mermaid
flowchart TD
    A["Nhận bộ bài giả lập từ giảng viên"] --> B{"Có đủ thông báo S0 và S1?"}
    B -->|Không| X["Ghi thiếu đầu vào học tập và dừng so sánh"]
    B -->|Có| C{"Cùng mã bộ và cùng đơn vị điểm?"}
    C -->|Không| Y["Ghi không tương thích và dừng so sánh"]
    C -->|Có| D{"Khớp tập dòng và mã phiên bản?"}
    D -->|Không| Z["Ghi sai khác cấu trúc và dừng so sánh"]
    D -->|Có| E["Đọc bất biến do đề quy định"]
    E --> F{"Hai bảng thỏa bất biến?"}
    F -->|Không| W["Ghi lỗi dữ liệu bài tập không tự sửa"]
    F -->|Có| G["Tính bảng chênh lệch chỉ xem"]
    G --> H["Đối chiếu dòng nhóm và tổng"]
    H --> I["Viết kết luận giới hạn trong điểm lớp học"]
```

Sơ đồ kết thúc ở một sản phẩm đọc hiểu. Không có nhánh cập nhật dữ liệu nguồn, ghi nhận phân bổ mới hoặc thực hiện hành động trong hệ thống nghiệp vụ.

### 6.1. Quan sát lần lượt các lớp

**Lớp nhận diện:** kiểm tra đúng mã bộ, hai phiên bản và đơn vị điểm. Cùng tên tệp hiển thị chưa đủ nếu phần nhãn bên trong thuộc bộ khác.

**Lớp cấu trúc:** kiểm tra `line_id` duy nhất và cùng tập dòng. Không dùng phép ghép theo vị trí vì bảng có thể được sắp xếp khác nhau.

**Lớp số học:** kiểm tra tổng ba nhóm và điểm nền theo quy định của đề. Chênh lệch có dấu được tính sau khi hai bảng đã có thể so sánh.

**Lớp diễn giải:** mô tả điều quan sát được. Không viết thêm lý do thay đổi khi bộ bài không cấp lý do.

### 6.2. Minh họa tư duy kiểm tra chỉ đọc

Đoạn mô tả sau không kết nối hệ thống, không cập nhật nguồn và không quyết định giá trị nhóm:

```text
ĐẦU VÀO: thông báo lớp học, S0 do giảng viên cấp, S1 do giảng viên cấp.

Nếu thiếu một đầu vào: ghi THIEU_DU_LIEU_BAI_TAP; kết thúc.
Nếu mã bộ hoặc đơn vị không khớp: ghi KHONG_TUONG_THICH; kết thúc.
Nếu trùng mã dòng hoặc khác tập dòng: ghi SAI_CAU_TRUC; kết thúc.
Nếu vi phạm bất biến của đề: ghi LOI_DU_LIEU_BAI_TAP; kết thúc.

Với mỗi line_id có sẵn ở cả S0 và S1:
    Đọc A, B, C của S0.
    Đọc A, B, C của S1.
    Ghi vào bảng kết quả phép trừ S1 trừ S0 cho từng nhóm.

Tổng hợp các chênh lệch vào báo cáo lớp học.
Giữ nguyên S0 và S1.
KHÔNG tạo giá trị phân bổ sau từ thông báo.
```

“Ghi vào bảng kết quả” chỉ là điền lời giải bài tập, không phải ghi vào sổ hay hồ sơ nghiệp vụ.

## 7. Phiên bản và dấu vết trong sản phẩm học tập

### 7.1. Bảng so sánh phải mang theo nguồn

Một bảng chỉ có các cột `-20, 0, +20` sẽ khó đọc lại nếu mất nhãn. Sản phẩm học tập cần giữ những trường sau ở phần đầu:

```text
BÁO CÁO SO SÁNH ĐIỂM LỚP HỌC, CHỈ XEM
Bộ: CASE-CLASS-09
Thông báo: FB-CLASS-09
Nguồn: INSTRUCTOR_FIXTURE
Cặp ảnh chụp: S0 -> S1
Đơn vị: điểm lớp học không quy đổi
Số dòng ghép được: 4/4
Trạng thái: SO_SANH_DU_DAU_VAO
Ngoại lệ đầu vào: không phát hiện trong bộ dữ liệu đã cấp
Giới hạn: không xác định quyền lợi hoặc nghĩa vụ tài chính thực tế
```

Đây là nhãn của một **bài giải lớp học**, không phải biểu mẫu gửi đến cơ sở y tế hay tổ chức bảo hiểm.

### 7.2. Không đổi nhãn nguồn thành kết luận nội dung

Mã phản hồi giúp biết bộ bài đang dẫn chiếu thông báo nào. Nó không giải thích vì sao `SIM-L01` có điểm A bằng 280 ở `S1`. Nếu không có giải thích từ giảng viên, ghi “không được cung cấp lý do trong đề”. Không thay bằng giả thuyết như một nhóm “hết quyền lợi” hoặc “phải chịu phần còn lại”.

Nếu giảng viên cấp thêm ảnh chụp `S2`, cần xác định rõ bài tập mới yêu cầu so sánh `S0/S2` hay `S1/S2`. Không tự thay `S1` trong bài giải cũ; một cặp phiên bản khác trả lời một câu hỏi khác. Bài giải cũ vẫn mô tả đúng cặp nguồn cũ nếu các phép tính của nó đúng.

### 7.3. Phân biệt nhật ký đọc với lịch sử nghiệp vụ

Trong môi trường học tập, có thể ghi ai đã xem bộ bài, ai viết bản nhận xét và bản nhận xét dùng cặp ảnh chụp nào. Dấu vết đó chỉ mô tả hoạt động học tập. Không dùng nó để thay thế lịch sử thay đổi trong một hệ thống thực hay để khẳng định rằng ai đó đã phê duyệt trách nhiệm chi phí.

## 8. Quyền truy cập và thông tin nên hiển thị

| Vai trò lớp học | Có thể làm trong bài | Giới hạn |
|---|---|---|
| Giảng viên | Cung cấp bộ điểm, mã phiên bản và giải thích của tình huống | Là nguồn dữ kiện học tập, không đóng vai tổ chức bảo hiểm thật |
| Người học | Đọc bộ được giao, tính chênh lệch và viết nhận xét | Không sửa hai ảnh chụp hoặc tự tạo phân bổ mới |
| Người chấm | Xem bộ bài và bài giải để đánh giá tính khớp nguồn, số học, cách diễn giải | Không xác định nghĩa vụ của cá nhân hay tổ chức ngoài bài |
| Người xem bản tóm tắt | Xem số dòng, chênh lệch và giới hạn được trình bày | Không cần dữ liệu nhận dạng cá nhân |

Chỉ dùng mã giả lập trong mọi hình chụp màn hình hoặc bản trích. Bài tập không cần họ tên, số định danh, thông tin liên hệ, số thẻ bảo hiểm, tài khoản hay nội dung kết quả y tế thật.

Một màn hình so sánh phù hợp cho bài học có thể chia thành ba vùng: nhãn nguồn ở trên, bảng dòng ở giữa, kết luận và ngoại lệ ở dưới. Nhãn “chỉ xem, điểm lớp học không quy đổi” phải còn thấy khi trích riêng bảng. Không bố trí nút chuyển tiền, gửi hồ sơ hoặc áp dụng phân bổ trong minh họa này.

## 9. Các nhánh ngoại lệ cần đọc đúng

Các nhánh dưới đây độc lập. Không cộng gộp chúng vào bộ dữ liệu chính, không tự sửa đầu vào để có một bảng cân bằng.

| Ngoại lệ giả lập | Quan sát được | Kết luận được phép |
|---|---|---|
| Chỉ có `S0` và thông báo | Thiếu bảng `S1` từ giảng viên | Chưa thể tính chênh lệch trước/sau |
| `S1` mang mã bộ khác | Hai nguồn không cùng tình huống | Không tương thích đầu vào học tập |
| `S1` có đơn vị khác | Không còn cùng loại điểm | Dừng, không tự quy đổi |
| `S1` thiếu `SIM-L04` | Tập dòng không khớp | Không điền 0 để thay dòng thiếu |
| `S1` có hai dòng `SIM-L02` | Khóa ghép không duy nhất | Không chọn ngẫu nhiên một dòng |
| Điểm nền `SIM-L02` đổi thành 370 | Vi phạm giả định giữ nguyên điểm nền của bộ bài | Ghi lỗi dữ liệu bài tập, không suy ra có dịch vụ mới |
| Tổng nhóm của một dòng khác điểm nền | Không thỏa bất biến đã cấp | Ghi dòng sai lệch, không tự bù vào nhóm C |
| Thứ tự các dòng thay đổi | Khóa và giá trị vẫn đầy đủ | Có thể so sánh theo mã dòng |
| Thông báo đến lặp lại với cùng nội dung | Không xuất hiện ảnh chụp mới | Không nhân đôi điểm hoặc chênh lệch |
| Có `S2` nhưng đề chưa chỉ rõ cặp cần đọc | Có nhiều cặp phiên bản có thể chọn | Ghi chưa xác định cặp so sánh, cần chỉ định trong đề |

Tình huống “thiếu dòng” khác “dòng có điểm bằng 0”. Một số 0 hiện hữu là một giá trị được cấp; một ô trống hoặc dòng vắng là dữ liệu thiếu. Nhầm lẫn hai trường hợp làm báo cáo có vẻ đầy đủ trong khi nguồn chưa đủ.

## 10. Liên hệ với các đối tượng vận hành y tế, vẫn trong mô phỏng

### 10.1. Hai lịch hẹn gần giống nhau

Giả sử phần nhãn có `SIM-APPT-09-A` và `SIM-APPT-09-B` cùng trỏ tới `SIM-PROFILE-09`. Điều đó không cho phép gộp hai dòng điểm chỉ vì lịch giống nhau. Bài so sánh vẫn dùng `case_id + line_id` do giảng viên quy định; nếu chưa có ánh xạ rõ ràng thì ghi thiếu liên kết dữ liệu. Không xử lý đặt lịch thực tế từ bảng điểm.

### 10.2. Nhãn hồ sơ trùng được giải thích trong đề

Nếu giảng viên cho biết hai nhãn hồ sơ giả lập là bí danh của cùng một nhân vật, chi tiết đó chỉ giúp đọc tham chiếu ngữ cảnh. Nó không tạo quyền gộp hồ sơ, không thay đổi mã dòng và không tự cộng các điểm của hai nhãn. Bài học không thực hiện thao tác gộp trong bất kỳ hệ thống nào.

### 10.3. Dịch vụ mang nhãn hủy

Một nhãn `SIM-SERVICE-CANCELLED` không đủ để thay điểm của dòng thành 0. Chỉ đọc ảnh chụp mà giảng viên đã cấp. Nếu đề nhắc một tình huống hủy sau ghi nhận thu trong mô phỏng, bài này cũng không tính hay hướng dẫn hoàn tiền; chỉ nhận diện rằng trạng thái dịch vụ và bảng điểm là hai đối tượng cần có nguồn riêng.

### 10.4. Kết quả có phiên bản sửa đổi

Thay đổi nhãn từ `SIM-RESULT-09-V1` sang `SIM-RESULT-09-V2` là một dấu vết phiên bản kết quả giả lập. Nó không chứng minh điểm nhóm phải đổi. Muốn so sánh điểm, vẫn cần hai ảnh chụp điểm do giảng viên cấp và cặp so sánh được chỉ định. Không đọc nội dung kết quả để suy ra quyền lợi hoặc hành động lâm sàng.

Những ví dụ này minh họa việc tách hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và dòng điểm. Chúng không mô tả cách xử lý giao dịch hay quyết định nghiệp vụ cho một ca thực.

## 11. Sản phẩm mẫu: bài giải đầu-cuối chỉ xem

### 11.1. Đầu vào và trình tự đọc

Người học được giao nguyên bộ `CASE-CLASS-09`: thông báo `FB-CLASS-09`, ảnh chụp `S0` và `S1` ở mục 4. Yêu cầu là nộp **bài giải so sánh trong lớp**, không chọn giá trị điểm mới và không đưa ra hành động nghiệp vụ. Người học đọc nhãn nguồn trước, kiểm tra đủ bốn khóa dòng, rồi kiểm tra tổng ba nhóm so với điểm nền của từng dòng. Cả hai ảnh chụp thỏa điều kiện đề nên có thể lập bảng chênh lệch; nếu không thỏa, chuyển sang nhánh ngoại lệ ở mục 11.4.

### 11.2. Đầu ra hoàn chỉnh của bộ chính

**Nhãn bài giải:** `CASE-CLASS-09`; nguồn `INSTRUCTOR_FIXTURE`; thông báo `FB-CLASS-09`; cặp `S0 → S1`; đơn vị `CLASS_POINT_NONCONVERTIBLE`; phạm vi `READ_ONLY_CLASSROOM_COMPARISON`. Bốn trong bốn mã dòng ghép được, không có khóa lặp, hai ảnh chụp giữ nguyên tổng điểm nền 1.200.

| Dòng đã ghép theo mã | ΔA | ΔB | ΔC | Tổng Δ | Số ô nhóm thay đổi |
|---|---:|---:|---:|---:|---:|
| `SIM-L01` | -20 | 0 | +20 | 0 | 2 |
| `SIM-L02` | -20 | +40 | -20 | 0 | 3 |
| `SIM-L03` | +20 | -20 | 0 | 0 | 2 |
| `SIM-L04` | 0 | -20 | +20 | 0 | 2 |
| **Tổng** | **-20** | **0** | **+20** | **0** | **9** |

**Kết luận bài giải:** Trong đúng cặp `S0/S1` đã cấp, 9/12 ô nhóm có giá trị khác nhau. Tổng A là `540 → 520`, B là `580 → 580`, C là `80 → 100`; tổng cả bộ giữ ở 1.200 điểm. Riêng B có ba dòng thay đổi dù tổng không đổi. Đề không cấp lý do cho từng thay đổi. Kết quả chỉ mô tả điểm lớp học; không xác định bên chịu chi phí, quyền lợi hay bất kỳ hành động nào trên dữ liệu thực. Hai ảnh chụp đầu vào được giữ nguyên.

Các tiêu chí chấp nhận dưới đây chỉ dùng chấm **bài giải**, không phải biểu mẫu nghiệp vụ:

| Mã | Given: dữ kiện đã cấp | When: thao tác đọc | Then: điều kiện bài giải đạt |
|---|---|---|---|
| `AC-01` | Đủ thông báo và hai ảnh chụp của bộ chính | Xác định cặp nguồn | Ghi đúng `CASE-CLASS-09`, `FB-CLASS-09`, `S0/S1` và đơn vị không quy đổi |
| `AC-02` | Mỗi ảnh chụp có bốn mã dòng duy nhất | Ghép theo `case_id + line_id` | Ghép đủ 4/4 dòng, không dựa vào vị trí hiển thị |
| `AC-03` | Các giá trị của `S0/S1` đã cấp | Trừ điểm sau cho điểm trước | Có đủ 12 chênh lệch ô nhóm như bảng trên; không điền giá trị sau từ thông báo |
| `AC-04` | Tổng B không đổi nhưng ba dòng B khác nhau | Viết nhận xét tổng hợp | Nêu cả tổng B bằng 0 chênh lệch và ba thay đổi cấp dòng; số ô thay đổi toàn bộ là 9 |
| `AC-05` | Một biến thể thiếu dòng ở `S1` | Kiểm tra tập khóa trước số học | Ghi ngoại lệ, không tự điền 0 và không kết luận đầy đủ cho biến thể |
| `AC-06` | Bài giải đã có bảng và kết luận | Soát nguồn và phạm vi | Vẫn giữ nguyên `S0/S1`, không có diễn giải thu, chi, quyền lợi hoặc nghĩa vụ thực tế |

### 11.3. Bốn điểm phân tích thiết kế

1. **Tách mã phản hồi khỏi nguồn giá trị:** Nhãn `FB-CLASS-09` chỉ liên kết ngữ cảnh; mỗi ô sau có nguồn là `S1`. Cách tách này làm lộ ngay lỗi tự tạo số khi chỉ nhận được thông báo.
2. **Dùng khóa ổn định thay vị trí:** Bảng chênh lệch giữ `line_id` vì thứ tự hiển thị có thể đổi. Người chấm có thể tìm về đúng dòng của cả hai nguồn mà không đoán theo tên hoặc tổng điểm.
3. **Giữ hai mức chi tiết và tổng:** Cột đếm ô khác nhau bổ sung cho tổng chênh lệch, giúp phát hiện thay đổi bù trừ. Một con số tổng bằng 0 không thay thế được quan sát cấp dòng.
4. **Tách lỗi đầu vào khỏi phép tính:** Thiếu dòng hoặc sai đơn vị tạo ra kết luận “chưa thể so sánh theo đề”, không tạo số 0. Nhờ vậy bài giải không có vẻ hoàn chỉnh bằng dữ kiện do người học tự thêm.

### 11.4. Nhánh ngoại lệ độc lập

Giữ nguyên thông báo và `S0` của bộ chính, nhưng trong **một biến thể riêng**, giảng viên cấp `S1` thiếu `SIM-L04`. Đầu ra của biến thể chỉ ghi: “Cặp dự kiến `S0/S1`, bộ `CASE-CLASS-09`, cùng đơn vị điểm lớp học; tập dòng chưa khớp vì `S1` thiếu `SIM-L04`; trạng thái `SAI_CAU_TRUC`; chưa lập bảng chênh lệch đầy đủ.” Không sao chép kết luận 4/4 của bộ chính, không cộng biến thể vào bộ chính và không tạo hàng thay thế. Việc dừng này bảo toàn sự khác biệt giữa **dòng thiếu** và **dòng có điểm 0 được cấp sẵn**.

## Lỗi thường gặp và cách sửa

| Lỗi trong bài giải | Hệ quả | Cách sửa trong phạm vi học tập |
|---|---|---|
| Đọc “đã kết thúc rà soát” thành một quy tắc chia điểm | Tự sinh dữ kiện không có trong đề | Chỉ lấy giá trị sau từ `S1` đã cấp |
| Gọi A, B, C là ba bên chịu tiền | Biến điểm lớp học thành diễn giải tài chính | Dùng đúng tên nhóm trung tính và đơn vị điểm |
| Chỉ xem tổng nhóm B | Bỏ sót ba dòng thay đổi dù tổng bằng 0 | Kèm bảng chi tiết theo mã dòng |
| Ghép dòng theo vị trí | Có thể trừ nhầm hai dòng khác nhau | Ghép theo khóa do đề chỉ rõ |
| Ghi đè `S0` bằng số của `S1` | Mất cơ sở đọc chênh lệch | Giữ nguyên hai ảnh chụp trong bộ bài |
| Điền 0 vào dòng thiếu | Giả vờ đầu vào đã đầy đủ | Ghi thiếu dữ liệu và dừng phép so sánh đó |
| Tự chỉnh nhóm C cho tổng cân | Che lỗi bộ đề bằng một số tự đặt | Báo lỗi bất biến, không sửa nguồn |
| Cho rằng tổng cân là đã đúng mọi mặt | Bỏ qua sai mã dòng hoặc sai nguồn | Kiểm tra nhận diện trước số học |
| Cộng chênh lệch của cùng cặp hai lần | Nhân đôi kết quả vì nhận lại thông báo | Ghi nhận một phép so sánh cho đúng cặp nguồn |
| Kể một lý do ngoài dữ kiện | Biến giả thuyết thành kết luận | Ghi rõ lý do chưa được cung cấp |

## Bài thực hành

Các bài độc lập được xếp từ tính toán cơ bản đến đọc ngoại lệ và thiết kế bài giải tổng hợp. Không cộng gộp các bộ hoặc biến thể.

### Bài tập 1. Một dòng giả lập độc lập

Giảng viên cấp cặp `T0/T1` của bộ `CASE-CLASS-Y`. Đơn vị vẫn là điểm lớp học không quy đổi, không liên quan tới bộ chính:

| Ảnh chụp | Dòng | Điểm nền | A | B | C |
|---|---|---:|---:|---:|---:|
| `T0` | `SIM-Y01` | 200 | 70 | 100 | 30 |
| `T1` | `SIM-Y01` | 200 | 90 | 80 | 30 |

1. Kiểm tra tổng nhóm ở mỗi ảnh chụp.
2. Tính `ΔA`, `ΔB`, `ΔC` và tổng chênh lệch.
3. Viết một nhận xét chỉ nói về hai ảnh chụp, không gán nhóm cho bên thực tế.

### Bài tập 2. Phát hiện thay đổi bị che bởi tổng

Dùng hai bảng `S0` và `S1` ở mục 4:

1. Liệt kê các dòng của nhóm B có điểm khác nhau giữa hai ảnh chụp.
2. Tính tổng chênh lệch nhóm B.
3. Viết một câu nhận xét vừa phản ánh tổng, vừa không bỏ qua cấp dòng.
4. Giải thích vì sao không được đổi nhận xét đó thành một chỉ dẫn thu hoặc chi.

### Bài tập 3. Chỉ có thông báo, chưa có bảng sau

Một bộ độc lập `CASE-CLASS-X` có bảng trước và thông báo “vòng rà soát giả lập đã kết thúc”. Giảng viên chưa cung cấp bảng sau.

1. Có đủ dữ kiện để tính chênh lệch không?
2. Có được giữ nguyên mọi ô ở bảng trước và gọi đó là bảng sau không?
3. Viết một kết luận ngắn cho bài giải này.

Không dùng dữ liệu `CASE-CLASS-09` để lấp chỗ trống cho `CASE-CLASS-X`.

### Bài tập 4. Đọc ngoại lệ

Xét riêng từng biến thể sau của bộ chính; không áp dụng đồng thời:

- Biến thể A: bảng sau vẫn đủ bốn dòng nhưng đảo thứ tự hiển thị.
- Biến thể B: bảng sau thiếu `SIM-L03`.
- Biến thể C: bảng sau có đầy đủ số liệu nhưng đơn vị ghi là một đơn vị khác.
- Biến thể D: chỉ cấp thêm nhãn kết quả `SIM-RESULT-09-V2`, không cấp bảng điểm mới.

Với mỗi biến thể, cho biết có thể tiếp tục so sánh điểm hay không và lý do. Ở biến thể D, phân biệt việc đọc cặp `S0/S1` đã có với việc tự suy ra một ảnh chụp điểm mới từ kết quả `V2`.

### Bài tập 5. Thiết kế bài giải có thể kiểm tra nguồn

Giảng viên cấp một bộ độc lập `CASE-CLASS-Z`, thông báo `FB-CLASS-Z` chỉ dẫn chiếu cặp `Z0/Z1`; nguồn `INSTRUCTOR_FIXTURE`, đơn vị `CLASS_POINT_NONCONVERTIBLE`. Các giá trị sau đã được cấp, không cần suy ra từ thông báo. Trong riêng bộ này, hai dòng có điểm nền cố định, khóa là `case_id + line_id`, tổng ba nhóm bằng điểm nền ở mỗi ảnh chụp.

| Ảnh chụp | Dòng | Điểm nền | A | B | C |
|---|---|---:|---:|---:|---:|
| `Z0` | `SIM-Z01` | 100 | 40 | 50 | 10 |
| `Z0` | `SIM-Z02` | 60 | 20 | 40 | 0 |
| `Z1` | `SIM-Z02` | 60 | 25 | 30 | 5 |
| `Z1` | `SIM-Z01` | 100 | 35 | 55 | 10 |

1. Viết nhãn nguồn, bảng chênh lệch từng dòng và tổng, số ô nhóm thay đổi và kết luận giới hạn cho bài giải chỉ xem.
2. Viết ba tiêu chí Given–When–Then để người chấm kiểm tra: ghép đúng khi đảo thứ tự; phát hiện khóa lặp; giữ nguyên nguồn và không gán nhóm cho bên thực tế.
3. Xét riêng biến thể `Z1` có hai bản ghi cùng mã `SIM-Z02`. Nêu kết luận ngoại lệ thay cho bảng so sánh; không tự chọn hoặc cộng hai bản ghi.

## Đáp án gợi ý

<details>
<summary>Mở sau khi tự làm các bài tập</summary>

### Bài tập 1

`T0`: `70 + 100 + 30 = 200`. `T1`: `90 + 80 + 30 = 200`.

`ΔA = +20`, `ΔB = -20`, `ΔC = 0`; tổng chênh lệch bằng 0.

Nhận xét: “Ở dòng `SIM-Y01`, điểm A của `T1` cao hơn `T0` 20 điểm, B thấp hơn 20 điểm, C giữ nguyên 30 điểm; tổng điểm dòng giữ ở 200.”

### Bài tập 2

Nhóm B thay đổi ở `SIM-L02`, `SIM-L03`, `SIM-L04`; các chênh lệch lần lượt là `+40`, `-20`, `-20`. Tổng bằng 0.

Một nhận xét phù hợp: “Trong cặp ảnh chụp lớp học `S0/S1`, tổng điểm nhóm B giữ ở 580, nhưng ba dòng có giá trị khác nhau; tổng chênh lệch của ba dòng bằng 0.”

Các điểm này không đại diện tiền, quyền lợi hay nghĩa vụ. Vì vậy nhận xét không tạo ra chỉ dẫn thu, chi hay chuyển trách nhiệm cho bất kỳ bên nào.

### Bài tập 3

Chưa đủ dữ kiện. Thông báo không cung cấp giá trị sau. Giữ nguyên bảng trước rồi đổi nhãn thành bảng sau sẽ tự tạo dữ liệu mà giảng viên chưa cấp.

Kết luận: “Bộ `CASE-CLASS-X` thiếu ảnh chụp sau do giảng viên cung cấp; chưa thể tính chênh lệch.”

### Bài tập 4

- **A:** Có thể tiếp tục nếu mã bộ, đơn vị, khóa dòng và các điều kiện khác vẫn khớp. Ghép theo mã, không theo vị trí.
- **B:** Chưa đủ tập dòng để so sánh toàn bộ bộ bài theo yêu cầu. Ghi thiếu `SIM-L03`, không tự tạo dòng hoặc điền 0.
- **C:** Dừng vì khác đơn vị. Không tự đưa ra tỷ lệ quy đổi.
- **D:** Vẫn có thể đọc đúng cặp `S0/S1` đã cấp nếu đó là yêu cầu của đề và đầu vào không đổi. Nhãn kết quả `V2` không cung cấp bảng điểm mới; không thể suy ra cặp điểm mới từ nhãn này.

### Bài tập 5

Nhãn nguồn cần có `CASE-CLASS-Z`, `FB-CLASS-Z`, `INSTRUCTOR_FIXTURE`, cặp `Z0/Z1` và đơn vị điểm lớp học không quy đổi. Khớp đủ 2/2 dòng theo mã dù thứ tự khác nhau.

| Dòng | ΔA | ΔB | ΔC | Tổng Δ | Ô nhóm thay đổi |
|---|---:|---:|---:|---:|---:|
| `SIM-Z01` | -5 | +5 | 0 | 0 | 2 |
| `SIM-Z02` | +5 | -10 | +5 | 0 | 3 |
| **Tổng** | **0** | **-5** | **+5** | **0** | **5** |

Mỗi dòng giữ tổng điểm nền, toàn bộ giữ 160 điểm; có 5/6 ô nhóm thay đổi. Tổng A không đổi nhưng cả hai dòng A thay đổi bù trừ nhau. Đây là nhận xét về hai ảnh chụp, không phải đề nghị chia lại điểm hay xác định nghĩa vụ bên ngoài bài; các giá trị sau đều đến từ `Z1`.

Ba tiêu chí gợi ý:

- **Given** đủ `Z0/Z1` cùng bộ và đơn vị, **When** đọc bảng đảo thứ tự, **Then** vẫn ghép `SIM-Z01` với `SIM-Z01`, `SIM-Z02` với `SIM-Z02` và thu được bảng trên. Khóa mã tránh trừ nhầm dòng.
- **Given** biến thể có hai bản ghi `SIM-Z02` trong `Z1`, **When** kiểm tra tính duy nhất, **Then** ghi `SAI_CAU_TRUC` và chưa lập bảng chênh lệch đầy đủ. Không chọn hay cộng bản ghi vì đề chưa chỉ định dữ kiện duy nhất.
- **Given** một bài giải đã có số liệu, **When** chấm nguồn và cách diễn giải, **Then** hai nguồn vẫn giữ nguyên và A/B/C vẫn là nhóm trung tính. Có phép trừ đúng không tạo quyền sửa nguồn hoặc xác định trách nhiệm thực tế.

Ở biến thể khóa lặp, kết luận ngoại lệ nêu rõ bộ `CASE-CLASS-Z`, cặp `Z0/Z1`, mã trùng `SIM-Z02`, cùng đơn vị nhưng không ghép được duy nhất. Không dùng kết quả số học của bộ không lỗi làm kết quả cho biến thể.

</details>

## Câu hỏi tự kiểm tra

1. Trong bài này, điều gì cung cấp giá trị điểm “sau”: nội dung thông báo hay ảnh chụp `S1`?
2. Vì sao tổng nhóm B bằng nhau không có nghĩa mọi dòng nhóm B đều không đổi?
3. Một ô bằng 0 khác gì với một ô chưa được cung cấp?
4. Vì sao một phiên bản kết quả mới không tự xác lập một phiên bản điểm mới?
5. Kết luận số học cân bằng có xác định được bên chịu chi phí thực tế không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Giá trị được đọc từ `S1` do giảng viên cấp. Thông báo chỉ dẫn chiếu bối cảnh và cặp nguồn.
2. Các chênh lệch khác dấu ở những dòng khác nhau có thể có tổng bằng 0, như `+40 - 20 - 20 = 0`.
3. Số 0 là một giá trị hiện hữu trong ảnh chụp; ô thiếu chưa có giá trị để trừ hoặc cộng theo bài.
4. Kết quả và bảng điểm là hai loại đối tượng khác nhau. Cần nguồn điểm riêng đã được giảng viên cung cấp.
5. Không. Đây chỉ là phép kiểm tra điểm lớp học theo bất biến của đề, không xác định quyền lợi hay nghĩa vụ thực tế.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đúng mã bộ, mã phản hồi, nguồn giảng viên và cặp phiên bản đã được chỉ định.
- [ ] Hiển thị đơn vị điểm lớp học không quy đổi cùng bảng, kể cả khi trích riêng bảng.
- [ ] Xác nhận có đủ hai ảnh chụp; không tạo bảng sau từ nội dung thông báo.
- [ ] Kiểm tra khóa dòng duy nhất và cùng tập dòng trước khi tính chênh lệch.
- [ ] Ghép theo mã, kiểm chứng kết quả không đổi chỉ vì đảo thứ tự hiển thị.
- [ ] Kiểm tra bất biến của riêng đề bài; ghi ngoại lệ thay vì tự bù điểm.
- [ ] Dùng thống nhất phép trừ sau trừ trước; kiểm tra được tổng theo dòng và nhóm.
- [ ] Nêu thay đổi cấp dòng khi tổng nhóm không đổi; bộ chính phải nhận diện 9/12 ô khác nhau.
- [ ] Phân biệt dữ liệu thiếu với giá trị 0; không kết luận đủ bộ khi còn dòng thiếu.
- [ ] Giữ nguyên nguồn `S0/S1` và tách rõ các nhánh biến thể độc lập.
- [ ] Chỉ dùng mã giả lập, không có định danh, dữ liệu y tế thật hoặc ánh xạ A/B/C thành bên chịu chi phí.
- [ ] Giới hạn nhận xét ở quan sát được; không có quyết định phân bổ, giao dịch, hồ sơ nộp hay hướng dẫn pháp lý, tài chính, lâm sàng.

## Kết luận

Trong phạm vi bài học này, “điều chỉnh phân bổ” được quan sát qua **sự khác nhau giữa hai ảnh chụp điểm đã được giảng viên cấp sẵn**. Người học không thực hiện điều chỉnh và không suy ra phân bổ từ phản hồi. Một bài giải đáng tin cậy giữ nguyên nguồn trước/sau, dùng đúng mã dòng, kiểm tra điều kiện của đề, trình bày cả chi tiết và tổng, đồng thời dừng khi thiếu dữ kiện.

Toàn bộ kết quả chỉ phục vụ đọc hiểu dữ liệu giả lập trong lớp học. Không dùng các điểm, bảng hay kết luận ở đây để xác định quyền lợi, nghĩa vụ, số tiền hoặc hành động trên hồ sơ y tế, bảo hiểm và thanh toán thực tế.

## Tài liệu tham khảo

Các nguồn dưới đây được cố định ở HL7 FHIR R4 (v4.0.1) để tra cứu khái niệm và ranh giới đối tượng dữ liệu. Chúng không định nghĩa các nhóm điểm, bất biến hay cách chia điểm trong bài; các dữ kiện đó chỉ do giảng viên cấp. Bài không hướng dẫn triển khai trao đổi hồ sơ thật hoặc sử dụng các trường tài chính của chuẩn.

1. [HL7 FHIR R4 — ClaimResponse, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/claimresponse.html). Tra cứu phạm vi đối tượng phản hồi và sự phân biệt với các loại tài nguyên liên quan; không ánh xạ thông báo lớp học thành quyết định quyền lợi.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu khái niệm nguồn gốc dữ liệu, tham chiếu đến phiên bản cụ thể và ranh giới giữa nguồn gốc với nhật ký sự kiện; hỗ trợ đọc dấu vết nguồn của cặp so sánh.
3. [HL7 FHIR R4 — Base Resource Definitions](https://hl7.org/fhir/R4/resource.html). Tra cứu sự phân biệt định danh tài nguyên, metadata và phiên bản; hỗ trợ giải thích vì sao mã đối tượng và mã phiên bản không thay thế cho nhau khi đọc hai ảnh chụp.
