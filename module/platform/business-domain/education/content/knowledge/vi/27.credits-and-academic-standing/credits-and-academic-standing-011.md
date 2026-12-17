# Nghiệm thu đổi quy tắc chọn điểm với hai khóa khác nhau

> **Trọng tâm bài học:** Chứng minh một thay đổi quy tắc chọn điểm được áp dụng đúng cho từng khóa tuyển sinh, từ phiên bản chính sách đến lần đăng ký được chọn và kết quả tích lũy. **Nguyên tắc cốt lõi:** Cố định dữ liệu đối chứng, chọn kết quả chính thức ở đúng tầng nghiệp vụ và bảo vệ các bản đã khóa; không dùng cùng lớp học phần hay cùng kỳ học để suy ra cùng quy chế.

## Mục tiêu học tập

- Phân biệt chọn kết quả giữa các lần đăng ký với xác lập điểm chính thức từ các lần thi.
- Xác định phiên bản chương trình và chính sách đúng cho từng sinh viên theo cơ sở đào tạo và khóa tuyển sinh.
- Tính độc lập tín chỉ đạt, tử số, mẫu số và điểm trung bình để đối chiếu hai quy tắc chọn điểm.
- Thiết kế ca nghiệm thu phát hiện áp dụng sai phạm vi, dùng điểm tạm, trùng thứ tự và sửa lịch sử đã khóa.
- Lập hồ sơ bằng chứng và quyết định chấp nhận hoặc chặn hồ sơ dựa trên sai khác nghiệp vụ.

## 1. Kết quả cần chứng minh

Một lần triển khai quy tắc chọn điểm có thể đúng với khóa tuyển sinh mới nhưng làm sai kết quả của khóa cũ. Nghiệm thu vì thế không chỉ kiểm tra phép lấy điểm cao nhất hay lần học mới nhất. Cần chứng minh đồng thời:

- Mỗi sinh viên được áp dụng đúng **quy chế của cơ sở đào tạo, chương trình, khóa tuyển sinh và phiên bản chính sách**.
- Hệ thống chọn đúng kết quả học tập trong các lần đăng ký hợp lệ, không chọn trực tiếp một điểm thi bất kỳ.
- Tín chỉ tích lũy và điểm trung bình được tính lại nhất quán từ kết quả đã chọn.
- Khóa không thuộc diện thay đổi, các kết quả đã chốt và lịch sử học tập không bị sửa ngoài phạm vi.
- Có đủ bằng chứng để giải thích tại sao hai sinh viên có lịch sử điểm giống nhau nhưng kết quả tích lũy khác nhau.

Bài này thuộc phạm vi nghiệp vụ quản lý đào tạo từ tuyển sinh đến tốt nghiệp, tập trung vào tích lũy và xếp loại. Không xem quy tắc của một trường là quy tắc chung của mọi trường.

## 2. Phân biệt những đối tượng dễ bị chọn nhầm

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Khóa tuyển sinh | Nhóm sinh viên nhập học theo đợt, ví dụ K2024, K2025 | Kỳ học hiện tại hoặc năm của lớp học phần |
| Học phần | Đơn vị trong chương trình, có mã, phiên bản và số tín chỉ | Một lớp mở để giảng dạy |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần, thuộc một kỳ | Toàn bộ lịch sử học phần của sinh viên |
| Kỳ học | Mốc tổ chức đào tạo và đối chiếu lịch sử | Phiên bản chính sách tự động áp dụng cho mọi sinh viên |
| Lần đăng ký | Một sinh viên đăng ký vào một lớp học phần; học lại tạo lần đăng ký khác | Một lần thi |
| Lần thi | Lần đánh giá trong một lần đăng ký, có thể có thi lại | Một lần học lại có tín chỉ độc lập |
| Kết quả chính thức của lần đăng ký | Điểm đã được xác lập theo quy tắc đánh giá và thi lại của cơ sở | Điểm cao nhất trong tất cả lần thi |
| Kết quả được chọn để tích lũy | Một kết quả đăng ký được chọn cho một học phần theo chính sách | Toàn bộ các lần đăng ký hoặc chỉ các lần đạt |

Một học phần có thể xuất hiện ở nhiều lớp học phần, trong nhiều kỳ. Sinh viên có thể có nhiều lần đăng ký học phần đó; mỗi lần đăng ký lại có nhiều lần thi.

Luồng nghiệp vụ phải đi theo thứ tự:

> Lần thi hợp lệ → kết quả chính thức của lần đăng ký → chọn kết quả giữa các lần đăng ký → tính tích lũy → đánh giá trạng thái học vụ theo quy định tương ứng.

Không được bỏ qua tầng kết quả đăng ký rồi tìm điểm thi lớn nhất trên toàn bộ lịch sử.

Sơ đồ dưới đây biểu diễn một lượt tính đối chứng, không phải quy trình sửa điểm gốc:

```mermaid
flowchart TD
    A["Khóa ảnh chụp D0 và phạm vi tính lại"] --> B["Tra cơ sở, chương trình theo khóa và chính sách"]
    B --> C{"Đủ ánh xạ và đúng phạm vi?"}
    C -->|Không| X["Chặn hoàn tất hồ sơ và ghi lý do"]
    C -->|Có| D["Lấy điểm chính thức của các lần đăng ký hợp lệ"]
    D --> E{"Thứ tự hoàn tất nhất quán?"}
    E -->|Không| X
    E -->|Có| F{"Phiên bản chọn điểm nào?"}
    F -->|DT-M-2024.1| G["Chọn điểm cao nhất, phá hòa bằng thứ tự"]
    F -->|DT-M-2026.2| H["Chọn lần hoàn tất mới nhất, kể cả không đạt"]
    G --> I["Tính tín chỉ đạt và trung bình từ cùng tập được chọn"]
    H --> I
    I --> J["Đối chiếu bằng chứng và bảo vệ bản đã khóa"]
    J --> K["Xác nhận kết quả nghiệm thu có thể tái lập"]
```

## 3. Sản phẩm mẫu: Hợp đồng nghiệm thu của tình huống

Sản phẩm mẫu được triển khai xuyên suốt mục 3–8: hợp đồng chính sách, bộ D0, kết quả mong đợi, ma trận nghiệm thu và hồ sơ giải trình. Đầu vào được cố định trước khi tính; đầu ra phải chứng minh cả trường hợp được hoàn tất lẫn hồ sơ bị chặn, không chỉ đưa ra một điểm trung bình.

### 3.1. Phạm vi và chính sách giả định

Toàn bộ mã, quy tắc và dữ liệu dưới đây là **tình huống học tập giả định**, không phải quy định pháp lý hoặc quy chế của một trường có thật.

Cơ sở đào tạo **CSĐT-M** thực hiện thay đổi cho chương trình **CT-CNTT-01** tại mốc **T0 = 01/09/2026**. Đợt nghiệm thu xét một bảng tích lũy hiện hành chưa khóa sổ, theo ảnh chụp dữ liệu D0 tại T0.

Chương trình áp dụng cho K2024 là **CT-CNTT-01/K2024.v1**, cho K2025 là **CT-CNTT-01/K2025.v1**. Trong D0, cả hai phiên bản đều quy định HP01-v1 có 3 tín chỉ, HP02-v1 có 2 tín chỉ và HP03-v1 có 4 tín chỉ. Đây là dữ kiện đã đối chiếu riêng cho mỗi khóa, không phải giả định mọi khóa luôn học cùng cấu trúc chương trình.

| Thuộc tính | DT-M-2024.1 | DT-M-2026.2 |
|---|---|---|
| Cơ sở và chương trình | CSĐT-M, CT-CNTT-01 | CSĐT-M, CT-CNTT-01 |
| Khóa tuyển sinh sau triển khai | K2024 | K2025 |
| Quy tắc giữa các lần đăng ký | Chọn điểm chính thức cao nhất | Chọn lần đăng ký hoàn tất mới nhất |
| Có xét kết quả không đạt? | Có, nếu đó là kết quả hợp lệ | Có, kể cả khi mới nhất thấp hơn và không đạt |
| Khi bằng điểm | Chọn lần hoàn tất mới nhất trong các lần đồng điểm | Không so điểm để chọn |
| Phạm vi tính lại tại T0 | Giữ quy tắc cũ | Áp dụng quy tắc mới cho toàn bộ lịch sử hợp lệ của bảng hiện hành |
| Bản kết quả đã khóa trước T0 | Giữ nguyên bản đã chốt | Giữ nguyên bản đã chốt |

Trước T0, cả hai khóa dùng DT-M-2024.1. Sau T0, K2024 tiếp tục dùng phiên bản này; K2025 chuyển sang DT-M-2026.2. Đây là **quyết định chuyển tiếp đã được giả định rõ cho tình huống**, không phải suy luận từ số năm của khóa.

Việc triển khai không được tự biến thành: “ai học trong kỳ mới đều dùng quy tắc mới”, “toàn trường dùng phiên bản mới nhất” hoặc “chỉ các lần học phát sinh sau T0 mới tham gia chọn điểm”.

Ngoài K2024 và K2025, không có ánh xạ chính sách nào được cung cấp. Hồ sơ không khớp phải được báo để xử lý, không âm thầm lấy chính sách của khóa gần nhất.

### 3.2. Quy ước tính toán chung

Để tách tác động của quy tắc chọn điểm, các thuộc tính sau giữ nguyên giữa hai phiên bản:

1. Điểm chính thức nằm trên thang 10; **đạt khi điểm từ 5,0 trở lên**.
2. Một học phần được tính tín chỉ đạt tối đa một lần, với số tín chỉ của phiên bản học phần trong chương trình đang xét.
3. Điểm trung bình trong tình huống là trung bình có trọng số tín chỉ của **tất cả học phần có kết quả được chọn**, gồm cả học phần không đạt.
4. Không có miễn học, chuyển đổi tương đương, học phần không tính điểm trung bình hoặc khác biệt số tín chỉ giữa hai khóa trong bộ dữ liệu này.
5. Lưu độ chính xác đầy đủ khi cộng và chia; chỉ làm tròn kết quả hiển thị đến hai chữ số thập phân, theo quy tắc làm tròn nửa lên.
6. Điểm chưa công bố chính thức, kết quả bị hủy và lần đăng ký đã hủy không đủ điều kiện tham gia chọn điểm.
7. Một lần đăng ký đang chờ hoàn tất không thay thế kết quả đã hoàn tất trước đó, dù đã có điểm tạm cao hơn.
8. Khi thay đổi quy tắc chọn điểm làm mất trạng thái đạt của một học phần, tín chỉ đạt hiện hành của học phần đó có thể giảm theo. Đây là chủ ý của DT-M-2026.2 trong ví dụ, không được “sửa” bằng cách giữ tín chỉ từ lần đạt cũ.

Bài không đặt ngưỡng cảnh báo học vụ, xếp loại học lực, điều kiện tốt nghiệp hoặc quy tắc quy đổi thang 4. Không được suy ra các kết luận đó chỉ từ điểm trung bình thang 10 ở đây. Nếu đợt nghiệm thu thực tế bao gồm chúng, phải bổ sung chính sách tương ứng rồi xác lập kết quả mong đợi riêng.

### 3.3. “Mới nhất” phải là một thứ tự nghiệp vụ

Trong tình huống này, thứ tự hoàn tất được phòng đào tạo xác nhận bằng **số thứ tự hoàn tất** của từng lần đăng ký trong lịch sử sinh viên và học phần. Số lớn hơn là lần hoàn tất sau.

- Số thứ tự không lấy từ ngày dữ liệu được nhập hoặc ngày chạy tính điểm.
- Nhập bù điểm của lần cũ không làm lần đó trở thành lần học mới.
- Sửa điểm của một lần đăng ký không tạo ra một lần đăng ký mới, cũng không đổi thứ tự hoàn tất của nó.
- Kỳ học và thời điểm hoàn tất là bằng chứng đối chiếu cho thứ tự này.
- Nếu hai lần đăng ký có cùng thứ tự hoàn tất mà không xác định được trước sau, phải báo mâu thuẫn dữ liệu; không tùy tiện lấy bản đầu tiên trong danh sách.

Với DT-M-2024.1, thứ tự này chỉ dùng để chọn giữa những kết quả có điểm cao nhất bằng nhau. Với DT-M-2026.2, nó là tiêu chí chọn chính.

## 4. Bộ dữ liệu đối chứng cho hai khóa

### 4.1. Sinh viên và học phần

| Sinh viên | Khóa tuyển sinh | Cơ sở | Chương trình áp dụng | Chính sách sau T0 |
|---|---|---|---|---|
| SV-A | K2024 | CSĐT-M | CT-CNTT-01/K2024.v1 | DT-M-2024.1 |
| SV-B | K2025 | CSĐT-M | CT-CNTT-01/K2025.v1 | DT-M-2026.2 |

Hai sinh viên có lịch sử điểm giống nhau để cô lập tác động của chính sách. Các mã R11, R12… trong bảng sau là **hậu tố**; định danh đầy đủ là A-R11 hoặc B-R11. Không dùng chung một bản ghi đăng ký cho hai sinh viên.

| Học phần, phiên bản | Số tín chỉ | Mục đích đối chứng |
|---|---:|---|
| HP01-v1 | 3 | Học lại có điểm thấp hơn, làm hai chính sách cho kết quả khác nhau |
| HP02-v1 | 2 | Từ không đạt lên đạt, hai chính sách phải cho cùng kết quả |
| HP03-v1 | 4 | Có hai lần thi trong cùng một lần đăng ký |

### 4.2. Lịch sử giống nhau của mỗi sinh viên

Các kỳ HK1-2025-2026, HK2-2025-2026 và HÈ-2025-2026 lần lượt là kỳ một, kỳ hai và kỳ hè của năm học đó.

| Hậu tố đăng ký | Học phần | Lớp học phần | Kỳ | Thứ tự hoàn tất của học phần | Trạng thái tại D0 | Điểm chính thức |
|---|---|---|---|---:|---|---:|
| R11 | HP01-v1 | L-HP01-01 | HK1-2025-2026 | 1 | Hoàn tất | 8,0 |
| R12 | HP01-v1 | L-HP01-02 | HK2-2025-2026 | 2 | Hoàn tất | 4,0 |
| R13 | HP01-v1 | L-HP01-03 | HÈ-2025-2026 | Chưa có | Chờ hoàn tất | Chưa có |
| R21 | HP02-v1 | L-HP02-01 | HK1-2025-2026 | 1 | Hoàn tất | 3,5 |
| R22 | HP02-v1 | L-HP02-02 | HK2-2025-2026 | 2 | Hoàn tất | 7,0 |
| R31 | HP03-v1 | L-HP03-01 | HK1-2025-2026 | 1 | Hoàn tất | 6,5 |

R13 có điểm tạm 9,0 nhưng chưa được công nhận chính thức. Vì vậy, nó không có điểm trong cột cuối và không có thứ tự hoàn tất. Không được dùng giá trị tạm này để chọn kết quả.

Đối với R31, mỗi sinh viên có hai lần thi:

| Hậu tố lần thi | Thuộc đăng ký | Trạng thái | Điểm |
|---|---|---|---:|
| E31-1 | R31 | Đã công bố, còn hiệu lực | 8,0 |
| E31-2 | R31 | Đã công bố, còn hiệu lực | 6,5 |

Quy tắc xử lý thi lại của CSĐT-M trong bộ dữ liệu này lấy lần thi hợp lệ sau cùng làm kết quả đăng ký. Điểm chính thức R31 vì vậy là 6,5. Quy tắc thi lại này **không thay đổi** trong đợt triển khai chọn điểm giữa các lần đăng ký.

Nếu lấy 8,0 cho R31 vì “chọn điểm cao nhất”, hệ thống đã trộn lẫn hai tầng nghiệp vụ. Đây vẫn là lỗi, kể cả với sinh viên dùng DT-M-2024.1.

## 5. Tính trước kết quả mong đợi

### 5.1. Bằng chứng chọn kết quả

| Sinh viên | Học phần | Đăng ký được chọn | Điểm | Đạt? | Tín chỉ đạt | Giải thích |
|---|---|---|---:|---|---:|---|
| SV-A | HP01-v1 | A-R11 | 8,0 | Có | 3 | Cao hơn A-R12; A-R13 chưa hợp lệ |
| SV-B | HP01-v1 | B-R12 | 4,0 | Không | 0 | Hoàn tất sau B-R11; không được lọc bỏ điểm không đạt |
| SV-A | HP02-v1 | A-R22 | 7,0 | Có | 2 | Điểm cao nhất |
| SV-B | HP02-v1 | B-R22 | 7,0 | Có | 2 | Lần hoàn tất mới nhất |
| SV-A | HP03-v1 | A-R31 | 6,5 | Có | 4 | Chỉ một đăng ký hợp lệ; lấy kết quả chính thức 6,5 |
| SV-B | HP03-v1 | B-R31 | 6,5 | Có | 4 | Chỉ một đăng ký hợp lệ; lấy kết quả chính thức 6,5 |

Không chỉ đối chiếu điểm số. Phải đối chiếu cả mã lần đăng ký được chọn, phiên bản chính sách và lý do chọn, bởi hai đường chọn sai có thể tình cờ tạo cùng một số điểm.

### 5.2. Tích lũy và điểm trung bình sau triển khai

Công thức của tình huống:

```text
Tín chỉ đạt =
  tổng tín chỉ của các học phần có kết quả được chọn >= 5,0

Điểm trung bình =
  tổng(điểm được chọn × tín chỉ học phần)
  / tổng(tín chỉ của các học phần có kết quả được chọn)
```

**SV-A, K2024:**

- Tín chỉ đạt: 3 + 2 + 4 = **9**.
- Tổng điểm có trọng số: 8 × 3 + 7 × 2 + 6,5 × 4 = **64**.
- Mẫu số điểm trung bình: 3 + 2 + 4 = **9**, không phải số lần đăng ký.
- Điểm trung bình: 64/9 = 7,111…; hiển thị **7,11**.

**SV-B, K2025:**

- Tín chỉ đạt: 0 + 2 + 4 = **6**.
- Tổng điểm có trọng số: 4 × 3 + 7 × 2 + 6,5 × 4 = **52**.
- Mẫu số điểm trung bình vẫn là **9**, vì HP01 không đạt vẫn tham gia công thức đã quy định.
- Điểm trung bình: 52/9 = 5,777…; hiển thị **5,78**.

Không lấy mẫu số 6 cho SV-B. Tín chỉ đã đạt và tín chỉ tham gia tính điểm trung bình là hai đại lượng khác nhau.

### 5.3. So sánh trước và sau

Bảng “trước” dưới đây là kết quả đối chứng tính trên **cùng D0**, cùng phạm vi học phần, nhưng dùng ánh xạ chính sách trước triển khai. Nó không thay thế một bảng điểm lịch sử đã khóa.

| Sinh viên | Tín chỉ đạt đối chứng trước | Tín chỉ đạt sau | Điểm trung bình đối chứng trước | Điểm trung bình sau | Chênh lệch cần giải trình |
|---|---:|---:|---:|---:|---|
| SV-A | 9 | 9 | 7,11 | 7,11 | Không đổi |
| SV-B | 9 | 6 | 7,11 | 5,78 | HP01 đổi từ B-R11 sang B-R12 |

Phải giữ cả phân số và tổng trọng số để kiểm tra số học. Chênh lệch điểm trung bình chính xác của SV-B là -12/9 = -1,333…; chênh lệch giữa hai số hiển thị là -1,33. Không dùng chênh lệch hiển thị để suy ngược ra điểm gốc.

## 6. Trình tự nghiệm thu có thể lặp lại

### Bước 1. Khóa phạm vi đối chiếu

Ghi nhận cơ sở, chương trình, khóa tuyển sinh, danh sách học phần, ảnh chụp D0, bảng tích lũy đang xét và thời điểm T0.

Lấy cùng một ảnh chụp cho hai lần chạy đối chứng. Nếu giữa hai lần chạy có thêm điểm được duyệt, chưa thể quy mọi chênh lệch cho thay đổi chính sách.

### Bước 2. Xác nhận ánh xạ chính sách

Với từng sinh viên, kiểm tra đầu vào nhận diện khóa từ hồ sơ tuyển sinh, không từ lớp học phần hay học kỳ hiện tại.

Kết quả cần nhìn thấy:

```text
SV-A -> CSĐT-M / CT-CNTT-01/K2024.v1 / K2024 -> DT-M-2024.1
SV-B -> CSĐT-M / CT-CNTT-01/K2025.v1 / K2025 -> DT-M-2026.2
```

Một sinh viên đang học cùng lớp với khóa khác vẫn phải theo chính sách được gán đúng cho hồ sơ của mình. Trường hợp chuyển chương trình, bảo lưu hoặc đổi nhóm áp dụng quy chế cần quyết định riêng; không tự đổi khóa tuyển sinh để làm khớp quy tắc.

### Bước 3. Đối chiếu danh sách ứng viên

Đối với từng cặp sinh viên và học phần, liệt kê:

- Những lần đăng ký đã hoàn tất và còn hiệu lực.
- Kết quả chính thức của từng lần đăng ký.
- Những bản ghi bị loại và lý do loại.
- Thứ tự hoàn tất đã được xác nhận.

R13 phải xuất hiện trong bằng chứng loại trừ với lý do “chưa hoàn tất/chưa có kết quả chính thức”, không biến mất một cách không giải thích được.

### Bước 4. Đối chiếu kết quả được chọn

So mã đăng ký được chọn với bảng mục 5.1. Đặc biệt kiểm tra B-R12 vẫn được chọn dù điểm thấp hơn ngưỡng đạt. Sai sót thường gặp là lọc “chỉ lấy lần đạt” trước khi áp dụng quy tắc mới nhất.

### Bước 5. Đối chiếu các kết quả dẫn xuất

Tính độc lập số tín chỉ đạt, tử số, mẫu số và điểm trung bình hiển thị. Cùng một lần tính phải dùng chung tập kết quả được chọn; không dùng tập cũ để tính tín chỉ rồi dùng tập mới để tính điểm trung bình.

Các màn hình hoặc bản xuất thể hiện cùng bảng tích lũy phải nhất quán. Nếu có một bước đánh giá học vụ hoặc xét tốt nghiệp phía sau, cần biết nó đang dùng bản tích lũy nào; chưa có quy định đầu vào thì chưa kết luận đủ điều kiện.

### Bước 6. Đối chiếu lịch sử và khả năng chạy lại

Kiểm tra các điểm thi, kết quả đăng ký và bản bảng điểm đã khóa trước T0 vẫn nguyên vẹn. Đợt tính lại chỉ tạo/cập nhật kết quả dẫn xuất trong phạm vi được phép.

Chạy lại trên D0 với cùng phiên bản chính sách phải cho cùng danh sách được chọn và cùng tổng điểm. Việc đảo thứ tự các dòng đầu vào không được làm thay đổi kết quả.

## 7. Ma trận ca nghiệm thu tối thiểu

Mỗi ca dưới đây chạy độc lập từ D0, trừ khi ghi rõ dữ liệu phụ. Không cộng dồn các thay đổi của ca trước sang ca sau.

| Mã | Dữ liệu hoặc thao tác kiểm tra | Kết quả phải đạt |
|---|---|---|
| NT01 | Chạy SV-A sau T0 | DT-M-2024.1; HP01 chọn A-R11; 9 tín chỉ; 7,11 |
| NT02 | Chạy SV-B sau T0 | DT-M-2026.2; HP01 chọn B-R12; 6 tín chỉ; 5,78 |
| NT03 | Hai sinh viên cùng học L-HP01-02 | Không suy chính sách từ lớp; kết quả vẫn khác nhau đúng như NT01/NT02 |
| NT04 | HP02 có lần không đạt 3,5 và lần sau đạt 7,0 | Cả hai chọn R22; chỉ cộng 2 tín chỉ, không cộng 4 |
| NT05 | R31 có hai lần thi 8,0 và 6,5 | Cả hai dùng điểm đăng ký 6,5; không lấy 8,0 |
| NT06 | R13 có điểm tạm 9,0 | R13 không được chọn ở cả hai khóa |
| NT07 | Thêm đăng ký đã hủy có điểm 10,0, không có kết quả hoàn tất hợp lệ | Loại bản ghi, kết quả D0 không đổi |
| NT08 | Thêm lần thi 10,0 đã bị hủy vào R31, không thay kết quả chính thức | Không dùng điểm thi bị hủy; R31 vẫn 6,5 |
| NT09 | Đổi điểm R12 thành 8,0 đã chính thức; thứ tự vẫn là 2 | Cả hai chọn R12; K2024 áp dụng quy tắc phá hòa, K2025 áp dụng thứ tự |
| NT10 | Nhập bù hoặc sửa ghi chú R11 sau R12, không đổi điểm hay thứ tự | Không làm R11 thành lần hoàn tất mới nhất |
| NT11 | Trộn thứ tự các dòng đăng ký | Kết quả không đổi |
| NT12 | Gán cả R11 và R12 cùng thứ tự 2 mà không có căn cứ phân định | Báo mâu thuẫn, không xuất kết quả hoàn tất như thể đã chọn đúng |
| NT13 | Hồ sơ khóa K2023 không có ánh xạ chính sách | Chặn hoàn tất hồ sơ đó và nêu thiếu chính sách; không lấy mặc định K2024 |
| NT14 | Hồ sơ thuộc CSĐT-N nhưng trùng mã chương trình và khóa | Không dùng quy chế CSĐT-M |
| NT15 | Học phần mới không có lần đăng ký hợp lệ, chỉ có điểm tạm | Ghi “chưa có kết quả”; không biến thành điểm 0 hay tín chỉ đã đạt |
| NT16 | Chạy cùng D0 hai lần | Không nhân đôi tín chỉ hoặc tạo ra hai kết quả hiệu lực cho cùng học phần |
| NT17 | Mở bản bảng điểm đã khóa trước T0 | Bản đó giữ phiên bản và số liệu cũ; không bị tính lại âm thầm |
| NT18 | So các nơi hiển thị cùng bản tích lũy SV-B | Cùng nguồn chọn B-R12, 6 tín chỉ đạt, 9 tín chỉ tính trung bình, 5,78 |
| NT19 | Có điểm mới được duyệt trong lúc chạy | Kết quả gắn với D0 hoặc một ảnh chụp mới xác định; không trộn dữ liệu của hai mốc |
| NT20 | Sinh viên dữ liệu phụ chỉ có một đăng ký chính thức điểm 4,0 cho HP01-v1 | Cả hai quy tắc chọn lần đó, ghi 0 tín chỉ đạt và điểm trung bình 4,00 trong phạm vi chỉ HP01 |

Với NT12–NT14, “chặn” nghĩa là không đánh dấu kết quả bị lỗi là kết quả chính thức đã hoàn tất. Tùy cơ chế vận hành, hệ thống có thể tách hồ sơ lỗi để tiếp tục các hồ sơ hợp lệ; phải báo đủ danh sách chưa hoàn tất, không báo cả đợt thành công trọn vẹn.

## 8. Hồ sơ bằng chứng và tiêu chí chấp nhận

### 8.1. Bằng chứng ở cấp học phần

Một dòng giải trình tối thiểu cần thể hiện:

```text
Sinh viên: SV-B
Cơ sở / chương trình / khóa: CSĐT-M / CT-CNTT-01 / K2025
Chương trình áp dụng: CT-CNTT-01/K2025.v1
Bảng tích lũy: hiện hành, chưa khóa
Ảnh chụp dữ liệu: D0 tại T0
Chính sách: DT-M-2026.2
Học phần: HP01-v1; 3 tín chỉ
Ứng viên: B-R11 = 8,0 (thứ tự 1); B-R12 = 4,0 (thứ tự 2)
Loại: B-R13, chưa hoàn tất và chưa có điểm chính thức
Được chọn: B-R12
Lý do: lần đăng ký hoàn tất mới nhất
Đạt: không
Tín chỉ đạt: 0
Đóng góp tính trung bình: 4,0 × 3 = 12; mẫu số đóng góp = 3
```

Bằng chứng cần liên kết được với các lần thi và quyết định công nhận kết quả đăng ký khi tra cứu sâu hơn, nhưng báo cáo chọn điểm không được tự thay lại kết quả thi đã được xác lập ở tầng trước.

### 8.2. Điều kiện chấp nhận đợt thay đổi

Đợt nghiệm thu đạt khi:

- Hai ánh xạ chính sách đúng và có căn cứ phiên bản, phạm vi, chuyển tiếp.
- Tất cả kết quả được chọn trong D0 khớp bảng đối chứng, kể cả các bản ghi bị loại.
- Số tín chỉ đạt và phép tính trung bình khớp cả tử số, mẫu số và quy tắc làm tròn.
- Chỉ K2025 thay đổi theo phạm vi đã duyệt; K2024 và các bản đã khóa được bảo vệ.
- Các ca thiếu quy chế, khác cơ sở và mâu thuẫn thứ tự không cho ra kết quả chính thức giả.
- Kết quả có thể tái lập từ D0; có thể giải trình đến lần đăng ký và phiên bản chính sách.
- Các sai khác đã được phân loại và xử lý; không còn lỗi làm sai điểm, tín chỉ, khóa áp dụng hoặc bản lịch sử.

Phòng đào tạo xác nhận quy tắc chọn và tính tích lũy; đơn vị quản lý quy chế xác nhận phạm vi phiên bản và chuyển tiếp; người phụ trách dữ liệu xác nhận lịch sử, trạng thái và thứ tự hoàn tất. Việc màn hình chạy không lỗi không thay thế các xác nhận nghiệp vụ này.

### 8.3. Khi phát hiện sai khác

Phân loại trước khi sửa:

| Dấu hiệu | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| Cả hai khóa cùng chọn R12 cho HP01 | Chính sách mới bị áp dụng quá rộng |
| Cả hai cùng chọn R11 cho HP01 | Ánh xạ K2025 chưa đổi hoặc vẫn lọc theo điểm cao |
| SV-B chọn R11 vì R12 không đạt | Lọc bỏ lần không đạt trái DT-M-2026.2 |
| HP03 được tính 8,0 | Trộn chọn lần thi với chọn lần đăng ký |
| SV-B có 9 tín chỉ nhưng trung bình 5,78 | Tín chỉ và trung bình dùng hai tập kết quả khác nhau |
| Kết quả thay đổi khi nhập bù hoặc đảo dòng | Dùng thứ tự kỹ thuật thay thứ tự hoàn tất |
| Bản bảng điểm đã khóa bị đổi | Vi phạm ranh giới tính lại và lưu lịch sử |

Không chữa một kết quả sai bằng cách sửa điểm gốc cho khớp con số mong muốn. Điểm gốc chỉ thay đổi khi có quy trình sửa điểm hợp lệ.

Nếu phải quay về quy tắc cũ, ghi nhận quyết định ngừng áp dụng phiên bản mới và tạo lần tính lại có dấu vết, trong phạm vi được phê duyệt. Giữ được thông tin lần chạy lỗi, lần chạy thay thế và bản đang hiệu lực; không xóa lịch sử để che khác biệt.

### 8.4. Sản phẩm bàn giao và lựa chọn thiết kế

Hồ sơ nghiệm thu hoàn chỉnh gồm bảng kết quả 5.1, phép tính 5.2, đối chứng 5.3, kết quả từng ca NT01–NT20 và dòng giải trình 8.1. Mỗi dòng kết quả phải chỉ ra ảnh chụp dữ liệu, chương trình theo khóa, chính sách, mã đăng ký được chọn và bản tích lũy chịu tác động. Ba tiêu chí nghiệm thu tiêu biểu được diễn đạt như sau:

| Mã | Given: tiền điều kiện | When: thao tác | Then: đầu ra chấp nhận |
|---|---|---|---|
| AC01 | D0; SV-A/K2024; CT-CNTT-01/K2024.v1; bản hiện hành chưa khóa | Tính lại sau T0 bằng DT-M-2024.1 | HP01 chọn A-R11; tích lũy 9 tín chỉ; tử số 64, mẫu số 9; hiển thị 7,11 |
| AC02 | D0; SV-B/K2025; CT-CNTT-01/K2025.v1; bản hiện hành chưa khóa | Tính lại bằng DT-M-2026.2 | HP01 chọn B-R12 dù 4,0 không đạt; tích lũy 6 tín chỉ; tử số 52, mẫu số 9; hiển thị 5,78 |
| AC03 | Ca độc lập từ D0, bổ sung hồ sơ CSĐT-M/CT-CNTT-01/K2023 chưa có ánh xạ chính sách được phê duyệt | Yêu cầu hoàn tất tính lại | Hồ sơ bị chặn và có lý do thiếu ánh xạ; không tạo kết quả chính thức bằng quy tắc mặc định |

Ba lựa chọn thiết kế cần giải thích trong buổi nghiệm thu:

1. **Tách tầng lần thi và lần đăng ký:** Giữ R31 = 6,5 làm đầu vào đã được xác lập để đợt đổi quy tắc chọn điểm không vô tình sửa quy tắc thi lại. Nhánh lỗi lấy 8,0 được NT05 phát hiện dù chính sách khóa cũ chọn điểm cao nhất.
2. **Dùng khóa phân giải đủ phạm vi:** Cơ sở + chương trình áp dụng theo khóa + khóa tuyển sinh + phiên bản chính sách ngăn sinh viên học chung lớp bị gán cùng quy chế. Thiếu ánh xạ phải trả hồ sơ cần xử lý như AC03, không chọn bản mới nhất toàn trường.
3. **Cố định D0, lưu cả kết quả được chọn và phép tính:** Cùng dữ liệu cho phép quy chênh lệch SV-B cho chính sách; lưu mã đăng ký giúp phát hiện chọn sai nhưng tình cờ bằng điểm. Bản đã khóa có định danh riêng nên không bị ghi đè bởi lần tính lại hiện hành.

Phúc khảo chỉ tác động đầu vào khi quyết định sửa điểm đã được duyệt và kết quả chính thức của lần đăng ký đã được cập nhật hợp lệ. Công nhận tín chỉ hoặc học phần tương đương chưa nằm trong D0; muốn bổ sung phải có quyết định ánh xạ theo chương trình từng khóa, quy tắc tính trung bình và phiên bản chính sách riêng trước khi đặt kết quả mong đợi. Không dùng điểm trung bình ở bài này để tự kết luận điều kiện tiên quyết, quyền đăng ký hoặc tốt nghiệp.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gán DT-M-2026.2 cho mọi người học L-HP01-02 | Nhầm lớp học phần với khóa tuyển sinh; SV-A mất 3 tín chỉ ngoài phạm vi thay đổi | Tra hồ sơ tuyển sinh và chương trình theo khóa. Sai: chính sách từ lớp → Đúng: SV-A/K2024 dùng DT-M-2024.1, SV-B/K2025 dùng DT-M-2026.2 |
| Dùng E31-1 = 8,0 để tính HP03 | Bỏ qua tầng điểm chính thức của lần đăng ký; sửa ngầm tác động quy tắc thi lại | Chỉ lấy kết quả R31 đã công nhận = 6,5; đối chiếu E31-1/E31-2 ở hồ sơ nguồn khi giải trình, không chọn lại điểm thi |
| Lọc bỏ B-R12 vì 4,0 không đạt | Hiểu sai “mới nhất” thành “lần đạt mới nhất”; tạo giả 9 tín chỉ cho SV-B | Lọc theo tính hợp lệ, không theo ngưỡng đạt. Chọn B-R12 rồi mới xác định HP01 có 0 tín chỉ đạt |
| Cộng tín chỉ cho cả R21 và R22 | Đếm lần đăng ký thay học phần; học lại làm phình khối lượng tích lũy | Chọn một kết quả cho HP02-v1 trước khi cộng; HP02 chỉ đóng góp 2 tín chỉ đạt, không phải 4 |
| Tính trung bình SV-B bằng 52/6 | Dùng tín chỉ đạt làm mẫu số; làm sai điểm trung bình khi có học phần không đạt | Xác định tập học phần tham gia trung bình theo hợp đồng. Trong D0 mẫu số là 3 + 2 + 4 = 9, nên kết quả là 5,78 |
| R11 thành mới nhất sau khi nhập bù hoặc sửa ghi chú | Dùng thời điểm cập nhật kỹ thuật; kết quả phụ thuộc cách nhập dữ liệu | Dùng thứ tự hoàn tất nghiệp vụ đã xác nhận. Sửa điểm R11 không đổi thứ tự 1; trùng thứ tự chưa phân định phải chặn hồ sơ |
| Bảng điểm đã khóa trước T0 đổi theo lần tính lại | Không tách kết quả dẫn xuất hiện hành khỏi bản lịch sử; mất căn cứ quyết định học vụ cũ | Giữ định danh và phiên bản bản đã khóa; tạo lần tính lại trong phạm vi hiện hành được duyệt, ghi liên kết thay thế thay vì ghi đè lịch sử |

## Bài thực hành

Các bài độc lập, không cộng dồn thay đổi. Chỉ dùng quy ước giả định của CSĐT-M trong bài, không áp dụng quy chế của trường khác.

### Bài 1. Đối chứng cơ bản với phạm vi một học phần

SV-C/K2024 và SV-D/K2025 thuộc CSĐT-M, lần lượt học CT-CNTT-01/K2024.v1 và CT-CNTT-01/K2025.v1, áp dụng hai chính sách sau T0 như bảng 3.1. Mỗi người chỉ có HP02-v1, 2 tín chỉ: đăng ký hậu tố R21 điểm chính thức 3,5, thứ tự 1; R22 điểm chính thức 7,0, thứ tự 2; cả hai hoàn tất và còn hiệu lực. Mã đầy đủ lần lượt có tiền tố C- và D-. Đầu ra: một dòng cho mỗi sinh viên gồm chính sách, mã đăng ký được chọn, tín chỉ đạt, tử số, mẫu số và điểm trung bình hai chữ số.

### Bài 2. Ca A: điểm được sửa hợp lệ sau phúc khảo

Khởi tạo lại D0 của SV-A và SV-B. Điểm chính thức R12 được sửa hợp lệ từ 4,0 thành 9,0 cho cả hai sinh viên sau quyết định phúc khảo đã duyệt; dùng ảnh chụp mới D-A có cả hai thay đổi. Thứ tự hoàn tất không đổi; R13 vẫn chỉ có điểm tạm 9,0. Đầu ra: đăng ký được chọn cho HP01, số tín chỉ đạt, tử số, mẫu số, điểm trung bình của từng sinh viên và danh sách bản ghi cần dấu vết sửa điểm.

### Bài 3. Ca B: thiếu dữ liệu phân giải chính sách

Khởi tạo lại D0, nhưng hồ sơ SV-B không còn thông tin khóa tuyển sinh và chưa tra được chương trình áp dụng theo khóa. Các lần đăng ký vẫn có đầy đủ lớp và kỳ học. Đầu ra: quyết định có được suy ra K2025 từ L-HP01-02 hay không; bước phải chặn; nội dung thông báo cần trả cho phòng đào tạo và cách phân biệt bản kết quả cũ với một kết quả tính mới chưa hoàn tất.

### Bài 4. Thiết kế nghiệm thu khi có kết quả mới giữa hai lần chạy

Với riêng SV-B, D0 giữ nguyên dữ liệu tại T0. Sau T0, B-R13 được công nhận chính thức 9,0, hoàn tất với thứ tự 3; ảnh chụp mới **D1** chứa sự kiện đó. Các học phần khác giữ nguyên; DT-M-2026.2 và CT-CNTT-01/K2025.v1 không đổi. Bản bảng điểm đã khóa trước T0 vẫn ngoài phạm vi tính lại. Đầu ra: bảng mong đợi riêng cho D0 và D1; ba tiêu chí Given–When–Then để ngăn trộn ảnh chụp, chứng minh tính lại D1 lặp lại không nhân đôi tín chỉ và bảo vệ bản đã khóa; ít nhất sáu trường bằng chứng cần lưu.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** SV-C dùng DT-M-2024.1, chọn C-R22 vì 7,0 cao hơn 3,5. SV-D dùng DT-M-2026.2, chọn D-R22 vì thứ tự 2 là mới nhất. Mỗi người có 2 tín chỉ đạt; tử số 7 × 2 = 14, mẫu số 2, trung bình **7,00**. Hai đường chọn khác nhau cùng cho một số điểm, nên bằng chứng vẫn phải ghi chính sách và lý do chọn.

**Bài 2 (Ca A).**

- K2024 chọn A-R12 vì 9,0 là điểm cao nhất; K2025 chọn B-R12 vì đó vẫn là lần hoàn tất mới nhất.
- R13 vẫn không hợp lệ, dù số điểm tạm bằng điểm chính thức mới.
- Cả hai tích lũy 9 tín chỉ.
- Tổng trọng số là 9 × 3 + 7 × 2 + 6,5 × 4 = **67**; mẫu số 9; điểm trung bình là 67/9 = 7,444…; hiển thị **7,44**.
- Cần dấu vết sửa điểm chính thức của A-R12, B-R12 và lần tính lại bị tác động, gồm điểm trước/sau, quyết định phúc khảo, ảnh chụp D-A và phiên bản kết quả. Không tạo đăng ký mới và không sửa thứ tự hoàn tất vì đây là sửa kết quả của lần đăng ký cũ.

**Bài 3 (Ca B).** Không được suy khóa tuyển sinh từ lớp hoặc kỳ. Chặn ở bước xác nhận ánh xạ chính sách, trước chọn điểm. Thông báo phải nêu SV-B thiếu khóa/chương trình theo khóa, chưa phân giải được phiên bản chính sách tại T0 và cần đối chiếu hồ sơ tuyển sinh. Có thể giữ bản kết quả cũ với định danh và trạng thái rõ ràng nếu quy trình cho phép, nhưng không gắn nhãn một kết quả tính mới là đã hoàn tất vì chưa xác định được quy chế.

**Bài 4.** Kết quả mong đợi:

| Ảnh chụp | Đăng ký HP01 được chọn | Tín chỉ đạt toàn phạm vi | Tử số / mẫu số | Trung bình |
|---|---|---:|---|---:|
| D0 | B-R12 = 4,0, thứ tự 2 | 6 | 52/9 | 5,78 |
| D1 | B-R13 = 9,0, thứ tự 3 | 9 | 67/9 | 7,44 |

Ba tiêu chí chấp nhận:

1. **Given** lượt chạy đã cố định D0 và việc công nhận B-R13 phát sinh sau T0; **When** hoàn tất lượt đó; **Then** vẫn chọn B-R12, có 6 tín chỉ và 5,78, vì điểm mới không thuộc D0.
2. **Given** D1 đã ghi nhận B-R13 chính thức; **When** chạy lại hai lần bằng cùng phiên bản chính sách; **Then** cả hai lần đều chọn B-R13, có 9 tín chỉ và 7,44, chỉ một kết quả đang hiệu lực cho mỗi học phần. Điều này kiểm tra đồng thời tính tái lập và không nhân đôi tín chỉ.
3. **Given** một bản bảng điểm đã khóa trước T0; **When** tính lại bảng hiện hành bằng D1; **Then** định danh, chính sách và số liệu của bản đã khóa không đổi, vì nó nằm ngoài phạm vi tính lại.

Bằng chứng tối thiểu: mã sinh viên; cơ sở; chương trình theo khóa; khóa tuyển sinh; phiên bản chính sách; định danh ảnh chụp; định danh bản tích lũy/trạng thái khóa; mã đăng ký được chọn và lý do; tử số, mẫu số và tín chỉ đạt. Phải tách thời điểm sự kiện được công nhận khỏi thời điểm chạy để giải thích vì sao D0 và D1 khác nhau hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Hai sinh viên học cùng lớp học phần có bắt buộc dùng cùng quy tắc chọn điểm không? Vì sao?
2. Vì sao không được loại lần đăng ký không đạt trước khi áp dụng quy tắc “hoàn tất mới nhất”?
3. Khi hai đăng ký hoàn tất có điểm cao nhất bằng nhau, bằng chứng nào quyết định lựa chọn theo DT-M-2024.1? Nếu thứ tự cũng mâu thuẫn thì sao?
4. Vì sao ngày nhập bù điểm không đủ để xác định lần học mới nhất?
5. Tính lại bảng tích lũy hiện hành khác với sửa bản bảng điểm đã khóa ở điểm nào?
6. Có thể suy ra quyền đăng ký học phần tiên quyết hoặc đủ điều kiện tốt nghiệp chỉ từ trung bình thang 10 của bài không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. **Không.** Lớp là đơn vị tổ chức giảng dạy trong kỳ; chính sách phụ thuộc hồ sơ sinh viên, cơ sở và chương trình theo khóa. Ánh xạ K2024/K2025 sau T0 của CSĐT-M cố ý khác nhau dù học chung lớp.
2. Vì trạng thái đạt là đầu ra sau lựa chọn, không phải điều kiện hợp lệ của ứng viên trong DT-M-2026.2. Lọc trước sẽ biến chính sách thành “lần đạt mới nhất” và che mất trường hợp tín chỉ hiện hành giảm.
3. Dùng thứ tự hoàn tất nghiệp vụ để chọn lần mới nhất trong nhóm đồng điểm. Nếu không phân định được thứ tự, phải báo mâu thuẫn và chặn hoàn tất hồ sơ; số dòng hay mã đăng ký không phải căn cứ phá hòa đã được phê duyệt.
4. Nhập bù là thao tác ghi nhận có thể diễn ra muộn hơn thực tế học. Quy tắc chọn dùng thứ tự hoàn tất được xác nhận bằng lịch sử nghiệp vụ, nên nhập bù không biến lần học cũ thành lần mới.
5. Tính lại tạo/cập nhật kết quả dẫn xuất trong phạm vi được duyệt, có ảnh chụp và chính sách xác định. Bản đã khóa chứng minh một quyết định lịch sử nên phải giữ nguyên; muốn điều chỉnh bản đó cần quy trình và thẩm quyền riêng, không được ghi đè ngầm trong đợt triển khai.
6. **Không.** Bài chưa cung cấp quy tắc tiên quyết, xếp loại hoặc tốt nghiệp. Cần đối chiếu chương trình áp dụng cho khóa và phiên bản quy định tương ứng; tín chỉ được công nhận, điểm đạt học phần và ngưỡng đáp ứng tiên quyết có thể là những điều kiện khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Xác định được cơ sở, chương trình áp dụng theo khóa, khóa tuyển sinh và phiên bản chính sách cho từng hồ sơ.
- [ ] Ghi rõ T0, ảnh chụp dữ liệu và phạm vi tính lại; hai lượt đối chứng không trộn kết quả công nhận ở mốc khác nhau.
- [ ] Xác nhận số tín chỉ HP01-v1/HP02-v1/HP03-v1 theo cả hai phiên bản chương trình, không suy từ lớp đang học.
- [ ] Chỉ dùng điểm chính thức của đăng ký hợp lệ; giữ bằng chứng loại R13 có điểm tạm và bản ghi bị hủy.
- [ ] Đối chiếu được mã đăng ký, lý do chọn và thứ tự hoàn tất, gồm phá hòa, nhập bù và thứ tự bị trùng.
- [ ] HP03 dùng R31 = 6,5; không chọn lại 8,0 từ lần thi để thay kết quả đăng ký.
- [ ] D0 cho SV-A 9 tín chỉ, 64/9 và 7,11; cho SV-B 6 tín chỉ, 52/9 và 5,78.
- [ ] Tín chỉ đạt và trung bình dùng cùng tập được chọn; mẫu số D0 của SV-B là 9, chỉ làm tròn ở bước hiển thị.
- [ ] Hồ sơ thiếu ánh xạ hoặc khác cơ sở được báo chưa hoàn tất; chạy lại cùng ảnh chụp không nhân đôi kết quả hiệu lực.
- [ ] Bản đã khóa giữ nguyên; sửa điểm/phúc khảo có căn cứ, dấu vết trước/sau và lần tính lại được phép.
- [ ] Ma trận NT01–NT20 có kết quả thực tế, bằng chứng và người xác nhận; mọi sai khác ảnh hưởng điểm, tín chỉ hoặc phạm vi đã được xử lý trước chấp nhận.

## Điểm chốt

Nghiệm thu đổi quy tắc chọn điểm phải trả lời được bốn câu hỏi: **đúng sinh viên thuộc phạm vi nào, đúng phiên bản quy chế nào, chọn đúng lần đăng ký nào, và các kết quả tích lũy nào thay đổi vì lựa chọn đó**.

Hai khóa có cùng lịch sử điểm nhưng kết quả khác nhau không tự động là lỗi. Điều quyết định là sự khác biệt ấy có đúng chính sách của cơ sở đào tạo, đúng điều khoản chuyển tiếp và giải trình được đến dữ liệu gốc hay không.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách đặc tả quy chế thực tế. Chúng không phải căn cứ suy ra DT-M-2024.1 hay DT-M-2026.2; hai chính sách đó và toàn bộ phép tính thang 10 trong bài là giả định học tập. Khi nghiệm thu tại một cơ sở cụ thể, phải lưu văn bản, bản đính chính/sửa đổi, quyết định áp dụng và phiên bản chương trình đúng phạm vi khóa.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học.** Tra văn bản gốc và bản đính chính để xác định quy định đánh giá kết quả, học lại và phạm vi áp dụng theo khóa, trước khi đối chiếu với quy chế chi tiết của cơ sở. [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **Mount Allison University, Academic Calendar 2022–2023, mục 10.9.6–10.9.9.** Tra cách quy định điểm trung bình, học lại, giữ lịch sử các lần học và thay đổi/phúc tra điểm trong một phiên bản niên lịch xác định; không đem quy tắc của trường này áp vào CSĐT-M. [Academic Regulations 2022–2023](https://mta.ca/academic_calendar/22-23/_10.html).
3. **University of Toronto Mississauga, Office of the Registrar, Repeating a Passed Course / Second Attempt for Credit.** Tra sự tách biệt giữa lưu lịch sử lần học, lựa chọn lần tham gia tính điểm và tác động đến kết quả học vụ trước đó. Khi dùng thực tế, cần đối chiếu phiên bản Academic Calendar và quyết định SAC áp dụng cho sinh viên. [Hướng dẫn chính thức của Registrar](https://www.utm.utoronto.ca/registrar/enrolment/manage/sac).

