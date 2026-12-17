# Nghiệm thu hai sinh viên cùng học phần nhưng khác điều kiện tốt nghiệp

> **Trọng tâm bài học:** Chứng minh bằng kết quả chi tiết rằng hai sinh viên cùng đạt DB301 vẫn có thể khác kết luận xét tốt nghiệp do chương trình áp dụng cho từng hồ sơ. **Nguyên tắc cốt lõi:** Mọi yêu cầu phải được xét theo đúng cơ sở đào tạo, bản gán chương trình và phiên bản chính sách có hiệu lực; không dùng điểm học phần chung hoặc tổng tín chỉ để thay thế toàn bộ điều kiện tốt nghiệp.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và lần xét trong bộ dữ kiện Lan – Minh.
- Tính và đối chiếu tổng tín chỉ, khối bắt buộc, tự chọn và nhóm chuyên sâu mà không cộng trùng.
- Lập kết quả xét có lý do chưa đạt, chứng cứ và căn cứ chương trình cho từng hồ sơ.
- Thiết kế phép thử phát hiện áp nhầm chính sách giữa hai khóa, kể cả xét theo lô và chạy lại.
- Kiểm chứng ảnh hưởng của học lại, phúc khảo và công nhận tín chỉ mà vẫn giữ lịch sử và tính nhất quán của lần xét.

## 1. Vấn đề cần chứng minh

Hai sinh viên ngồi trong cùng lớp học phần, học cùng nội dung và có cùng điểm học phần chưa chắc có cùng kết quả xét tốt nghiệp. Điểm trả lời câu hỏi “sinh viên đã hoàn thành học phần này chưa”; chương trình áp dụng và chính sách học vụ trả lời câu hỏi “kết quả đó đáp ứng nghĩa vụ nào của sinh viên”.

Trong nghiệp vụ giáo dục, nghiệm thu đúng không dừng ở việc màn hình hiển thị hai nhãn khác nhau. Cần chứng minh được:

- Mỗi sinh viên được xét theo đúng chương trình của mình, không theo chương trình mới nhất trong danh mục.
- Kết quả học phần giống nhau được ghi nhận nhất quán, nhưng không làm mất các yêu cầu tốt nghiệp khác nhau.
- Mỗi kết luận có số liệu, điều kiện chưa đạt và nguồn quy định để giải thích.
- Học lại, phúc khảo, công nhận tín chỉ hoặc chuyển chương trình không làm cộng trùng hay ghi đè lịch sử.
- Khi dữ liệu thay đổi, lần xét mới không âm thầm biến đổi căn cứ của lần xét cũ.

Bài này tập trung vào một hồ sơ nghiệm thu đầu cuối: từ đăng ký chung một lớp học phần đến xét điều kiện tốt nghiệp theo hai chương trình áp dụng cho hai khóa.

> Toàn bộ cơ sở đào tạo, mã chính sách, ngưỡng điểm và số tín chỉ dưới đây là dữ liệu giả định để học và kiểm thử. Không dùng chúng như quy định chung của các trường hoặc làm căn cứ xét một hồ sơ thật.

## 2. Tách đúng các đối tượng nghiệp vụ

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Học phần | DB301, Cơ sở dữ liệu nâng cao, 3 tín chỉ; dùng phiên bản danh mục DB301-v1 | Một lớp được mở trong một kỳ |
| Lớp học phần | DB301-HK1-2627-A, nơi tổ chức giảng dạy học phần DB301-v1 | Toàn bộ học phần ở mọi kỳ |
| Kỳ học | HK1-2627, khung thời gian học của lớp trên | Khóa tuyển sinh K2024 hoặc K2025 |
| Lần đăng ký | Quan hệ một sinh viên đăng ký một lớp học phần, có trạng thái và lịch sử xử lý riêng | Một học phần chỉ có đúng một lần đăng ký suốt đời |
| Lần thi | Một lần dự thi hoặc đánh giá theo đợt của sinh viên | Điểm học phần cuối cùng hoặc lần đăng ký học lại |
| Kết quả học phần | Kết quả tổng hợp được cơ sở đào tạo xác nhận cho một lần học | Riêng điểm của một lần thi |
| Phiên bản chương trình | Bộ yêu cầu đào tạo có phiên bản, như CNTT-2024-v1 | Danh mục học phần hoặc thời khóa biểu |
| Chương trình áp dụng | Việc gán một phiên bản chương trình cho hồ sơ đào tạo cụ thể của sinh viên | Quy tắc “nhìn năm nhập học rồi tự đoán” |
| Lần xét tốt nghiệp | Một kết luận dựa trên bộ dữ liệu và chính sách tại thời điểm xác định | Quyết định công nhận tốt nghiệp |

Một sinh viên có thể có nhiều hồ sơ đào tạo. Trong bài, mỗi người chỉ có một hồ sơ CNTT đang được xét; nếu có thêm văn bằng hoặc chương trình thứ hai, kết quả xét phải gắn với đúng hồ sơ đó.

Điểm thi lần 1 bằng 6,0 không tự tạo ra kết quả học phần bằng 6,0. Trong dữ liệu gốc của bài, cơ sở đào tạo đã tổng hợp các thành phần và xác nhận điểm học phần là 6,0. Hai dữ kiện được lưu riêng, dù tình cờ bằng nhau.

## 3. Bộ dữ kiện nghiệm thu cố định

### 3.1. Cơ sở đào tạo và chương trình áp dụng

Cơ sở giả định có mã **DT-MINHHOA**, chương trình đào tạo cử nhân CNTT có mã **CNTT-BS**.

| Dữ kiện | Sinh viên Lan | Sinh viên Minh |
|---|---|---|
| Mã sinh viên | SV-LAN | SV-MINH |
| Hồ sơ đào tạo | HS-LAN-CNTT | HS-MINH-CNTT |
| Khóa tuyển sinh | K2024 | K2025 |
| Bản ghi gán chương trình | ASSIGN-LAN-01 | ASSIGN-MINH-01 |
| Phiên bản chương trình áp dụng | CNTT-2024-v1 | CNTT-2025-v2 |
| Bộ chính sách học vụ áp dụng | QDHV-2024.1 | QDHV-2025.2 |
| Trạng thái gán | Đang hiệu lực, đã phê duyệt | Đang hiệu lực, đã phê duyệt |

Cả hai bộ chính sách cùng thuộc DT-MINHHOA. QDHV-2025.2 được áp dụng cho hồ sơ K2025 trong tình huống này; việc bộ đó mới hơn không làm ASSIGN-LAN-01 mất hiệu lực. Không có quyết định chuyển chương trình cho Lan.

Bản ghi gán cần có tối thiểu: cơ sở đào tạo, hồ sơ đào tạo, phiên bản chương trình, căn cứ phê duyệt, ngày bắt đầu áp dụng và lịch sử kết thúc hoặc thay thế nếu có. Mã khóa là dữ liệu hỗ trợ đối chiếu, không thay thế bản ghi gán.

### 3.2. Ma trận yêu cầu tốt nghiệp

Các mã yêu cầu dưới đây chỉ có nghĩa đầy đủ khi đi kèm phiên bản chương trình.

| Nhóm yêu cầu | CNTT-2024-v1 và QDHV-2024.1 | CNTT-2025-v2 và QDHV-2025.2 |
|---|---|---|
| R-TOTAL: tổng tín chỉ được công nhận cho chương trình | Tối thiểu 120 | Tối thiểu 124 |
| R-CORE: khối bắt buộc | Hoàn thành đủ danh sách bắt buộc, tối thiểu 70 tín chỉ | Hoàn thành đủ danh sách bắt buộc, tối thiểu 72 tín chỉ |
| R-ELECT: khối tự chọn | Tối thiểu 35 tín chỉ | Tối thiểu 35 tín chỉ |
| R-ADV: tự chọn chuyên sâu | Ít nhất 6 tín chỉ, nằm trong R-ELECT | Ít nhất 9 tín chỉ, nằm trong R-ELECT |
| R-CAPSTONE: đồ án hoặc khóa luận theo phương án đã duyệt | 10 tín chỉ, đã hoàn thành đúng phương án | 12 tín chỉ, đã hoàn thành đúng phương án |
| R-EXP: trải nghiệm nghề nghiệp | 5 tín chỉ | 5 tín chỉ |
| R-ENG: chuẩn ngoại ngữ | B1 còn giá trị tại ngày chốt | B2 còn giá trị tại ngày chốt |
| R-GPA: điểm trung bình tích lũy | Ít nhất 2,00/4 theo cách tính của bộ chính sách | Ít nhất 2,00/4 theo cách tính của bộ chính sách |
| Điều kiện hành chính trong ca này | Không có lệnh chặn xét tốt nghiệp còn hiệu lực | Không có lệnh chặn xét tốt nghiệp còn hiệu lực |

Các khối R-CORE, R-ELECT, R-CAPSTONE và R-EXP trong bộ dữ liệu này không giao nhau khi cộng tổng. R-ADV là tập con của R-ELECT, không phải khối cộng thêm: 35 tín chỉ tự chọn đã bao gồm số tín chỉ chuyên sâu.

“Đủ danh sách bắt buộc” và “đủ số tín chỉ bắt buộc” là hai kiểm tra khác nhau. Có thêm một học phần tự chọn 3 tín chỉ không thể bù cho DB301 còn thiếu trong danh sách bắt buộc.

Các quy tắc ghi nhận kết quả được DT-MINHHOA xác định như sau cho cả hai bộ chính sách trong bài:

1. Điểm học phần đã xác nhận từ 5,0/10 được coi là đạt.
2. Một học phần hoặc nhóm học phần tương đương chỉ đóng góp tín chỉ một lần cho tổng chương trình.
3. Nếu có nhiều kết quả học hợp lệ của cùng học phần, chọn điểm học phần đã xác nhận cao nhất cho mục đích xét trong tình huống này. Vẫn giữ các lần học và lần thi còn lại.
4. Tín chỉ được công nhận qua quyết định tương đương có hiệu lực được tính vào yêu cầu được chỉ rõ; không đưa điểm bên ngoài vào GPA trong ca này.
5. Kết quả chưa xác nhận, đề nghị công nhận chưa duyệt và đăng ký trong danh sách chờ không tạo tín chỉ đạt.

Đây là quy tắc riêng của bộ dữ kiện, không phải mặc định cho mọi cơ sở đào tạo.

### 3.3. Chung một lớp, riêng từng lần đăng ký

Lớp DB301-HK1-2627-A mở cho cả K2024 và K2025, cùng dạy DB301-v1 với 3 tín chỉ. DB301 thuộc danh sách bắt buộc của cả hai chương trình.

| Dữ kiện | Lan | Minh |
|---|---|---|
| Lần đăng ký | REG-LAN-DB301-01 | REG-MINH-DB301-01 |
| Trạng thái hiện tại | Đã hoàn thành | Đã hoàn thành |
| Lần thi đầu tiên | EXAM-LAN-DB301-01 | EXAM-MINH-DB301-01 |
| Điểm thi lần đầu | 6,0/10 | 6,0/10 |
| Kết quả học phần | RES-LAN-DB301-01 | RES-MINH-DB301-01 |
| Điểm học phần tổng hợp | 6,0/10 | 6,0/10 |
| Trạng thái kết quả | Đã xác nhận | Đã xác nhận |

Đầu vào đăng ký trước đó đã hợp lệ:

- Lan phải đạt DB201 theo CNTT-2024-v1; hồ sơ có DB201 = 6,0 đã xác nhận.
- Minh phải đạt DB201 và MATH210 theo CNTT-2025-v2; hồ sơ có lần lượt 6,0 và 5,5 đã xác nhận.
- Kết quả tiên quyết đều được xác nhận trước thời điểm đăng ký. Không có xung đột lịch với các đăng ký đang có hiệu lực của từng người.
- Hai lần đăng ký đều đã được phân suất chính thức, không còn ở danh sách chờ.

Như vậy, việc học chung không chứng minh hai người có cùng điều kiện đăng ký; hệ thống đã kiểm tra các điều kiện khác nhau và cả hai cùng vượt qua.

### 3.4. Hồ sơ ngay trước khi DB301 được ghi nhận

| Dữ kiện đã xác nhận | Lan | Minh |
|---|---:|---:|
| Tín chỉ khối bắt buộc, chưa gồm DB301 | 67 | 69 |
| Tín chỉ tự chọn | 35 | 35 |
| Trong đó là tự chọn chuyên sâu | 6 | 6 |
| Tín chỉ đồ án hoặc khóa luận | 10 | 12 |
| Tín chỉ trải nghiệm nghề nghiệp | 5 | 5 |
| Tổng tín chỉ, chưa gồm DB301 | 117 | 121 |
| Ngoại ngữ tại ngày chốt | B1 hợp lệ | B1 hợp lệ |

Trong hai danh sách bắt buộc, chỉ DB301 còn chưa hoàn thành. Đồ án hoặc khóa luận đều đúng phương án đã phê duyệt. Không có học phần hoặc nhóm tương đương nào bị cộng trùng.

Sau khi ghi nhận DB301, dữ liệu GPA chính thức của từng người đều là 2,80/4. Đây là giá trị tổng hợp đã xác nhận, không suy ra từ điểm thi 6,0 riêng lẻ. Không ai có lệnh chặn hành chính tại thời điểm xét.

Lần xét mẫu sử dụng mốc chốt **30/06/2027 lúc 17:00, UTC+07:00**. Tất cả chứng cứ và quyết định nêu ở ca gốc đều có hiệu lực trước mốc này.

## 4. Kết quả chuẩn để đối chiếu

### 4.1. Tính toán trước khi kết luận

Sau DB301:

- Lan: bắt buộc = 67 + 3 = 70; tổng = 70 + 35 + 10 + 5 = **120**.
- Minh: bắt buộc = 69 + 3 = 72; tổng = 72 + 35 + 12 + 5 = **124**.
- Số tín chỉ chuyên sâu của cả hai vẫn là **6**. DB301 là bắt buộc, không tự biến thành tự chọn chuyên sâu.
- Chuẩn ngoại ngữ không thay đổi chỉ vì một kết quả học phần được xác nhận.

| Điều kiện | Lan | Minh |
|---|---|---|
| Tổng tín chỉ | Đạt: 120/120 | Đạt: 124/124 |
| Danh sách và số tín chỉ bắt buộc | Đạt: đầy đủ, 70/70 | Đạt: đầy đủ, 72/72 |
| Tự chọn | Đạt: 35/35 | Đạt: 35/35 |
| Tự chọn chuyên sâu | Đạt: 6/6 | **Chưa đạt: 6/9, thiếu 3** |
| Đồ án hoặc khóa luận | Đạt: 10/10 | Đạt: 12/12 |
| Trải nghiệm nghề nghiệp | Đạt: 5/5 | Đạt: 5/5 |
| Ngoại ngữ | Đạt: B1 đáp ứng B1 | **Chưa đạt: B1 không đáp ứng B2** |
| GPA | Đạt: 2,80 ≥ 2,00 | Đạt: 2,80 ≥ 2,00 |
| Chặn hành chính | Không có | Không có |
| Kết luận lần xét | **Đủ điều kiện theo dữ liệu chốt** | **Chưa đủ điều kiện** |

Kết quả đúng không phải “Minh thiếu tín chỉ tốt nghiệp” một cách chung chung. Minh đã đủ tổng 124 tín chỉ nhưng thiếu 3 tín chỉ thuộc nhóm chuyên sâu và chưa đáp ứng B2.

Nếu Minh học thêm 3 tín chỉ chuyên sâu hợp lệ, tổng tín chỉ thực tế được tính sẽ là 127, khối tự chọn thành 38 và chuyên sâu thành 9. Các ngưỡng trong ca này là mức tối thiểu, không phải trần 124 hoặc 35. Minh vẫn chưa đủ điều kiện nếu chưa có B2 hợp lệ. Chỉ khi cả hai thiếu hụt được giải quyết, không phát sinh chặn khác và dữ liệu đã xác nhận, lần xét mới mới kết luận đủ điều kiện.

### 4.2. Diễn giải mà sinh viên có thể hiểu

**Lan:**

> Hồ sơ của bạn được xét theo CNTT-2024-v1, chính sách QDHV-2024.1 của DT-MINHHOA. DB301 được ghi nhận 3 tín chỉ vào khối bắt buộc. Bạn đạt 120/120 tín chỉ và đáp ứng các yêu cầu của lần xét ngày 30/06/2027. Đây là kết quả kiểm tra điều kiện, chưa phải quyết định công nhận tốt nghiệp.

**Minh:**

> Hồ sơ của bạn được xét theo CNTT-2025-v2, chính sách QDHV-2025.2 của DT-MINHHOA. DB301 đã đạt và tổng tín chỉ là 124/124. Bạn còn thiếu 3 tín chỉ tự chọn chuyên sâu và chuẩn ngoại ngữ B2 hợp lệ tại ngày chốt. B1 hiện có chưa đáp ứng yêu cầu này.

Không hiển thị “không được tốt nghiệp vì khác khóa” hoặc “chưa học DB301” cho Minh. Khóa giúp xác định căn cứ áp dụng, nhưng lý do chưa đạt phải là yêu cầu cụ thể.

## 5. Sản phẩm mẫu: bộ nghiệm thu đầu cuối cho Lan và Minh

Đầu vào là hai bản gán, ma trận yêu cầu và lịch sử học tập ở mục 3; đầu ra chuẩn là toàn bộ bảng điều kiện cùng thông báo cho từng sinh viên ở mục 4. Ca gốc đi từ hai lần đăng ký chính thức trong DB301-HK1-2627-A, qua xác nhận kết quả, đến lưu hai lần xét riêng tại mốc chốt 30/06/2027 lúc 17:00, UTC+07:00. Không có bước nào tự ban hành quyết định tốt nghiệp.

### Sơ đồ luồng kiểm chứng

```mermaid
flowchart TD
    A["Hai hồ sơ và mốc chốt"] --> B["Tra bản gán tại DT-MINHHOA"]
    B --> C{"Căn cứ duy nhất và có hiệu lực?"}
    C -->|Không| X["Chưa thể đánh giá và báo lỗi căn cứ"]
    C -->|Có| D["Chốt phiên bản chứng cứ đã xác nhận"]
    D --> E["Chọn kết quả và loại trùng quyền tín chỉ"]
    E --> F["Ánh xạ DB301 theo từng chương trình"]
    F --> G["Đánh giá mọi yêu cầu và nguồn chặn"]
    G --> H["Lan: đủ điều kiện với 120 tín chỉ"]
    G --> I["Minh: đủ tổng 124 nhưng thiếu R-ADV và R-ENG"]
    H --> J["Lưu lần xét và bằng chứng riêng từng hồ sơ"]
    I --> J
    J --> K["Chuyển bước phê duyệt riêng khi được phép"]
```

Hai nhánh Lan và Minh là kết quả của bộ dữ kiện gốc, không phải quy tắc mặc định theo tên sinh viên. Luồng phải được chạy riêng theo bản gán của mỗi hồ sơ ngay cả khi dùng chung một tác vụ xét theo lô.

### Bước 1: Xác định hồ sơ và căn cứ áp dụng

Từ HS-LAN-CNTT hoặc HS-MINH-CNTT, lấy bản ghi gán còn hiệu lực tại mốc xét. Kiểm tra bộ chính sách và phiên bản chương trình thuộc đúng DT-MINHHOA, CNTT-BS.

Nếu không có bản ghi gán hợp lệ hoặc có hai bản ghi chồng lấn chưa được giải quyết, trả trạng thái **chưa thể đánh giá**, kèm lỗi dữ liệu. Không tự chọn bản mới nhất rồi trả kết quả có vẻ chắc chắn.

### Bước 2: Tập hợp chứng cứ đã được xác nhận

Lấy kết quả học phần, quyết định công nhận tín chỉ, chuẩn đầu ra và trạng thái chặn có liên quan. Mỗi chứng cứ phải có mã, phiên bản hoặc lần cập nhật, trạng thái phê duyệt và hiệu lực tại mốc xét.

Dữ liệu đến sau mốc chốt không tự sửa lần xét đã lưu. Có thể tạo lần xét mới hoặc bản tái xét có liên kết và căn cứ rõ ràng.

### Bước 3: Chuẩn hóa kết quả mà không mất lịch sử

Gom các lần học và kết quả tương đương của DB301 về cùng một quyền ghi nhận tín chỉ. Chọn kết quả theo đúng quy tắc của bộ chính sách áp dụng, nhưng không xóa các lần đăng ký hoặc lần thi cũ.

Tách rõ:

- Kết quả học thuật: DB301 đạt hay chưa, điểm được chọn là gì.
- Quyền ghi nhận tín chỉ: được tính bao nhiêu tín chỉ và có trùng nguồn khác không.
- Ánh xạ yêu cầu: DB301 đáp ứng yêu cầu bắt buộc nào trong chương trình của hồ sơ.

Một kết quả có thể được kiểm tra ở nhiều nơi, chẳng hạn vừa chứng minh hoàn thành DB301 vừa đóng góp vào tổng, nhưng không vì vậy được cộng tín chỉ hai lần.

### Bước 4: Đánh giá từng yêu cầu và toàn bộ điều kiện

Đánh giá đủ các yêu cầu độc lập. Không dừng ở điều kiện thất bại đầu tiên nếu còn có thể xác định các điều kiện khác.

Với Minh, báo đồng thời R-ADV và R-ENG chưa đạt. Nếu thiếu dữ liệu để xác định ngoại ngữ, phân biệt “chưa có chứng cứ đủ để đánh giá” với “đã xác minh chỉ có B1”. Ca gốc đã có B1 hợp lệ nên kết luận thiếu chuẩn B2 là có căn cứ.

### Bước 5: Lưu kết quả có thể truy nguyên

Lưu kết luận cùng ảnh chụp logic của dữ liệu đầu vào: mã hồ sơ, bản gán, chương trình, bộ chính sách, mốc chốt, các chứng cứ được chọn và kết quả từng yêu cầu.

Không nhất thiết sao chép mọi tài liệu nhạy cảm vào báo cáo xét. Có thể lưu mã chứng cứ và phiên bản đủ để người có quyền truy nguyên.

### Bước 6: Tách xét điều kiện khỏi quyết định tốt nghiệp

Lan đủ điều kiện không có nghĩa hệ thống tự phát bằng hoặc tự ban hành quyết định. Nghiệp vụ phê duyệt quyết định, danh sách được duyệt và ngày công nhận là bước riêng của DT-MINHHOA.

Nếu bước phê duyệt diễn ra sau khi có phúc khảo hoặc thay đổi tình trạng hồ sơ, phải kiểm tra lần xét còn hiệu lực theo quy trình đã định. Không dùng một kết luận đã bị thay thế mà không cảnh báo.

### Bộ tiêu chí chấp nhận bàn giao

| Mã | Given – Dữ kiện | When – Thao tác | Then – Đầu ra nghiệm thu |
|---|---|---|---|
| AC-01 | Hai hồ sơ đúng bộ dữ kiện gốc, DB301 đã xác nhận 6,0 | Xét cả hai tại mốc chốt đã định | Lưu kết quả Lan đủ điều kiện, tổng 120; Minh chưa đủ, tổng 124, thiếu chuyên sâu 3 tín chỉ và B2; mỗi kết quả gắn bản gán riêng và bảng yêu cầu ở mục 4.1 |
| AC-02 | Vẫn cùng dữ liệu và phiên bản, đổi thứ tự thành Minh trước Lan | Chạy tác vụ xét theo lô rồi chạy lại cùng đầu vào | Bảng yêu cầu và thông báo không đổi; Lan không nhận ngưỡng 124/B2; DB301 chỉ đóng góp 3 tín chỉ mỗi hồ sơ |
| AC-03 | Nhánh độc lập: ASSIGN-MINH-01 bị thiếu hoặc chồng lấn với bản gán khác | Yêu cầu xét Minh | Trả chưa thể đánh giá kèm bản gán gây lỗi; không tự lấy chương trình mới nhất, không tạo kết luận đủ điều kiện; kết quả của Lan không đổi |

Các đầu ra trên, bảng đối chiếu ở mục 4 và ma trận NT ở mục 7 tạo thành sản phẩm nghiệm thu có thể giao cho giáo vụ và người kiểm thử. Báo cáo phải chứa mã lần xét, hồ sơ, cơ sở, bản gán, phiên bản chính sách, mốc chốt, kết quả từng yêu cầu và tham chiếu chứng cứ; phần hợp đồng ở mục 6 minh họa các trường cần thiết.

### Vì sao chọn thiết kế này?

| Điểm phân tích | Quyết định thiết kế và lý do |
|---|---|
| Căn cứ theo hồ sơ, không theo lớp học phần | Tra ASSIGN-LAN-01 và ASSIGN-MINH-01 riêng vì lớp DB301 dùng chung không mang toàn bộ nghĩa vụ tốt nghiệp của hai khóa |
| Tách tổng tín chỉ khỏi từng yêu cầu | Giữ R-ADV là tập con của R-ELECT và kiểm R-ENG độc lập; nếu chỉ so tổng sẽ kết luận sai Minh đã đạt hoặc cộng chuyên sâu hai lần |
| Tách chứng cứ và quyền ghi nhận | Nhiều lần học hoặc một quyết định tương đương cùng DB301 không sinh nhiều quyền tín chỉ; vẫn giữ từng lần đăng ký và lần thi để giải trình |
| Chốt căn cứ và kiểm tra trước phê duyệt | Lưu phiên bản đầu vào để tái hiện kết luận, đồng thời không dùng lần xét bị thay thế khi có phúc khảo hoặc chuyển chương trình |

## 6. Hợp đồng dữ liệu của kết quả xét

Một đầu ra có thể trình bày như sau; đây là mô hình thông tin, không bắt buộc một thiết kế API hay cơ sở dữ liệu cụ thể:

```yaml
evaluationId: EVAL-MINH-20270630-01
institutionId: DT-MINHHOA
trainingRecordId: HS-MINH-CNTT
curriculumAssignmentId: ASSIGN-MINH-01
curriculumVersion: CNTT-2025-v2
academicPolicyVersion: QDHV-2025.2
cutoffAt: "2027-06-30T17:00:00+07:00"
conclusion: NOT_ELIGIBLE
credits:
  total: 124
  requiredMinimum: 124
unmetRequirements:
  - id: R-ADV
    achieved: 6
    required: 9
    missing: 3
    unit: credit
    source: "CNTT-2025-v2/R-ADV"
  - id: R-ENG
    achieved: B1
    required: B2
    source: "QDHV-2025.2/R-ENG"
selectedEvidence:
  - "RES-MINH-DB301-01@confirmed-v1"
  - "ENG-MINH-B1-01@approved-v1"
supersedes: null
```

Trong hồ sơ đầy đủ còn có chứng cứ của các điều kiện đạt. Đoạn trên chỉ rút gọn để thấy hai điều kiện chưa đạt; không được hiểu rằng chỉ cần hai chứng cứ là đủ để tính toàn bộ chương trình.

Các trạng thái nghiệp vụ nên phân biệt:

| Trạng thái | Khi sử dụng |
|---|---|
| Đủ điều kiện | Đủ tất cả yêu cầu theo dữ liệu và phạm vi lần xét |
| Chưa đủ điều kiện | Có ít nhất một yêu cầu được xác định là chưa đạt |
| Chưa thể đánh giá | Thiếu hoặc xung đột căn cứ bắt buộc, chưa đủ để đưa ra kết luận đáng tin cậy |
| Đã bị thay thế | Lần xét lịch sử còn được giữ nhưng không còn là kết quả hiện hành |
| Đã công nhận tốt nghiệp | Thuộc quyết định phê duyệt riêng, không thay thế bằng nhãn “đủ điều kiện” |

Nếu một hồ sơ vừa có thiếu hụt đã biết vừa có dữ liệu chưa xác minh, có thể báo “chưa đủ điều kiện, còn mục chưa thể đánh giá”, đồng thời liệt kê hai loại vấn đề. Không suy diễn rằng xử lý hết các thiếu hụt đã biết chắc chắn sẽ đủ điều kiện.

## 7. Ma trận ca nghiệm thu trọng tâm

Mỗi ca dưới đây là một nhánh độc lập xuất phát từ bộ dữ kiện gốc, trừ khi ghi rõ chuỗi thay đổi. Không cộng dồn các biến thể.

| Mã | Thiết lập hoặc thao tác | Kết quả phải chứng minh |
|---|---|---|
| NT-01 | Xét đồng thời hai hồ sơ gốc | Lan đủ điều kiện; Minh chưa đủ vì R-ADV và R-ENG; cả hai được ghi nhận DB301 |
| NT-02 | Đảo thứ tự xét, xét Minh trước rồi Lan | Kết quả không đổi; không rò ngưỡng 124 hoặc B2 từ hồ sơ Minh sang Lan |
| NT-03 | Chạy lại cùng dữ liệu và mốc chốt | Cùng kết quả nghiệp vụ, không cộng lại 3 tín chỉ DB301; yêu cầu lặp có thể trả bản cũ theo quy ước lưu lần xét |
| NT-04 | Chỉ thêm cho Minh 3 tín chỉ chuyên sâu đã xác nhận | Tổng 127, chuyên sâu 9; R-ADV đạt nhưng R-ENG vẫn chưa đạt |
| NT-05 | Chỉ thay chứng cứ của Minh bằng B2 hợp lệ tại mốc chốt | R-ENG đạt; R-ADV vẫn thiếu 3 tín chỉ |
| NT-06 | Minh có cả 3 tín chỉ chuyên sâu bổ sung và B2 hợp lệ | Đủ điều kiện nếu các dữ kiện còn lại giữ nguyên; lưu lần xét mới |
| NT-07 | Thay chứng cứ B2 trong NT-06 bằng chứng cứ hết hạn trước mốc chốt | Không cho R-ENG đạt chỉ vì tên mức là B2; chỉ rõ lý do hết hiệu lực |
| NT-08 | Tạm bỏ DB301 khỏi kết quả đã xác nhận của cả hai | Lan còn 117, Minh còn 121; DB301 bắt buộc chưa hoàn thành; Minh vẫn còn hai thiếu hụt gốc |
| NT-09 | Khôi phục DB301 nhưng cho kết quả ở trạng thái dự thảo | Không dùng như kết quả đã đạt; điểm thi 6,0 riêng lẻ không thay thế được xác nhận học phần |
| NT-10 | Tăng tổng tín chỉ của Minh bằng 3 tín chỉ tự chọn không chuyên sâu | Không chữa R-ADV; kiểm tra phân loại học phần thay vì chỉ so tổng |
| NT-11 | Công bố chương trình mới CNTT-2027-v1 nhưng không chuyển hồ sơ | Lan và Minh vẫn theo các bản gán gốc; kết quả không đổi vì mục danh mục mới |
| NT-12 | Yêu cầu xét Lan gửi kèm mã CNTT-2025-v2 từ phía màn hình | Không cho dữ liệu nhập tùy ý ghi đè bản gán; từ chối hoặc giải quyết theo bản gán đã phê duyệt |
| NT-13 | Thiếu bản gán đang hiệu lực của Minh hoặc có hai bản gán chồng lấn | Báo chưa thể đánh giá căn cứ; không mặc định lấy chương trình K2025 mới nhất |
| NT-14 | Tạo lệnh chặn xét tốt nghiệp có hiệu lực cho Lan | Lan không còn được kết luận đủ điều kiện trong lần xét mới dù học thuật vẫn đạt; nêu nguồn chặn |
| NT-15 | Hai cơ sở có cùng mã rút gọn R-ENG hoặc DB301 | Không lấy chính sách, ánh xạ hay chứng cứ của cơ sở khác vào DT-MINHHOA |
| NT-16 | Tạo quyết định công nhận tốt nghiệp dựa trên lần xét đã bị thay thế | Chặn hoặc yêu cầu tái xác minh theo quy trình; không coi lần xét lịch sử là kết quả hiện hành |

NT-02 đặc biệt quan trọng với xử lý theo lô. Một lỗi hay gặp là nạp bộ quy tắc của hồ sơ trước rồi tái sử dụng cho cả danh sách. Nghiệm thu theo từng người có thể bỏ sót lỗi đó.

Đối với NT-08, không chỉ đối chiếu tổng giảm 3. Báo cáo còn phải chỉ đúng DB301 trong danh sách bắt buộc chưa hoàn thành. Nếu hệ thống chỉ thấy thiếu tổng, nó có thể đề xuất học một học phần bất kỳ để bù sai nghĩa vụ.

## 8. Các biến thể liên quan đến vòng đời học tập

### 8.1. Tiên quyết và lịch học không phải điều kiện tốt nghiệp thay thế

Ca đăng ký độc lập:

1. Giữ đủ tiên quyết của Lan như ca gốc.
2. Bỏ kết quả MATH210 của Minh trước lúc đăng ký.
3. Cả hai cùng yêu cầu DB301-HK1-2627-A.

Kỳ vọng: Lan có thể qua bước tiên quyết; Minh bị từ chối với căn cứ CNTT-2025-v2, không phải vì DB301 chỉ dành cho K2024. Việc còn suất hay không là kiểm tra tiếp theo, không chữa được thiếu tiên quyết.

Một nhánh khác giữ đủ tiên quyết nhưng làm lịch DB301 trùng với một lớp đang đăng ký chính thức của Minh. Theo quy tắc đăng ký giả định **DKHP-2026.1 của DT-MINHHOA**, Minh không được xác nhận đăng ký nếu chưa giải quyết xung đột hoặc có ngoại lệ được duyệt; Lan không bị ảnh hưởng nếu lịch riêng không trùng.

Nếu phát hiện sau này một lần đăng ký cũ có sai sót kiểm tra tiên quyết, không tự xóa kết quả học phần đã xác nhận. Cần chuyển xử lý ngoại lệ cho người có thẩm quyền và ghi nhận quyết định. Nghiệm thu xét tốt nghiệp không được tự bịa một hình phạt hồi tố.

### 8.2. Tranh suất cuối và danh sách chờ

Vẫn theo DKHP-2026.1, đặt lớp chỉ còn một suất trước khi Lan và Minh cùng gửi đăng ký; cả hai đều đủ tiên quyết và không trùng lịch.

- Chỉ một lần đăng ký được xác nhận chính thức.
- Yêu cầu còn lại vào danh sách chờ theo thứ tự do hệ thống tiếp nhận có kiểm soát đồng thời.
- Không giả định Lan được ưu tiên vì K2024 hoặc Minh được ưu tiên vì chương trình nhiều tín chỉ hơn. Ca này không có chính sách ưu tiên theo khóa.
- Yêu cầu gửi lặp không chiếm thêm suất hoặc tạo thêm vị trí chờ.
- Khi có suất được giải phóng, người đầu hàng chờ phải được kiểm tra lại điều kiện và xác nhận theo quy trình DKHP-2026.1.

Danh sách chờ là trạng thái của nhu cầu đăng ký, không phải lần thi, kết quả chưa đạt hay tín chỉ đang tích lũy. Chỉ sau khi có đăng ký chính thức, học tập, đánh giá và kết quả hợp lệ mới có chứng cứ để xét DB301.

Biến thể này không đồng thời áp vào ca gốc đang có hai kết quả hoàn thành. Nó kiểm chứng rằng đầu vào học tập không bị tạo sai trước khi đến bước xét tốt nghiệp.

### 8.3. Học lại và học cải thiện

Thay lịch sử Lan bằng chuỗi:

- Lần đăng ký trước ở kỳ khác: điểm học phần 4,0 đã xác nhận, chưa đạt.
- Lần đăng ký hiện tại: điểm học phần 6,0 đã xác nhận, đạt.
- Mỗi lần đăng ký có các lần thi riêng, không dùng lại mã lần thi cũ.

Theo QDHV-2024.1 giả định, chọn kết quả 6,0 cho lần xét, ghi nhận DB301 đúng 3 tín chỉ. Không tính 4,0 là tín chỉ đạt, cũng không tính 6 tín chỉ vì đã đăng ký hai lần.

Nếu Lan được duyệt học cải thiện và có thêm kết quả 7,0, quy tắc của ca chọn 7,0 nhưng tín chỉ vẫn là 3. GPA phải lấy từ kết quả tổng hợp đã được tính lại theo chính sách, không giữ cứng 2,80 của ca gốc khi đầu vào đã đổi.

Nếu Minh cũng học cải thiện DB301, điều đó không tự đáp ứng R-ADV hoặc B2. Điểm cao hơn ở học phần bắt buộc không biến thành chứng cứ hoàn thành một yêu cầu khác.

### 8.4. Phúc khảo

Nhánh độc lập cho Lan:

1. Điểm học phần được xác nhận ban đầu của DB301 là 4,5, không phải 6,0.
2. Lan nộp đơn phúc khảo nhưng chưa có kết luận.
3. Sau đó có kết quả phúc khảo được duyệt làm điểm học phần thành 6,0.

Trước bước 3, không tính 3 tín chỉ DB301 chỉ vì có đơn phúc khảo. Lần xét khi đó nêu DB301 chưa đạt và tổng 117.

Sau bước 3, dùng phiên bản kết quả mới cho lần tái xét; Lan đạt 120 và có thể đủ điều kiện nếu mọi điều kiện khác giữ nguyên. Lưu liên kết tới kết quả đã bị thay thế và quyết định phúc khảo.

Nếu chỉ điểm một lần thi đổi mà quá trình tổng hợp, xác nhận điểm học phần chưa hoàn tất, chưa được coi như điểm học phần đã đổi. Nếu kết quả mới được phê duyệt sau mốc chốt, quy trình phải quyết định mở lần xét mới hoặc tái xét được phép; không âm thầm chèn vào bản đã chốt.

### 8.5. Công nhận tín chỉ và học phần tương đương

Nhánh độc lập: Minh chưa học DB301 tại DT-MINHHOA nhưng có đề nghị công nhận một học phần ngoài trường.

Đề nghị chưa duyệt không tạo tín chỉ. Chỉ khi có quyết định hiệu lực, chỉ rõ tương đương DB301 3 tín chỉ và được áp dụng cho HS-MINH-CNTT theo CNTT-2025-v2, mới ghi nhận quyền đáp ứng DB301.

Cần kiểm chứng:

- Quyết định thuộc đúng cơ sở, hồ sơ và phiên bản hoặc phạm vi chương trình được cho phép.
- Số tín chỉ được ghi nhận là số được duyệt, không tự lấy số tín chỉ của nơi học cũ.
- Nếu sau đó Minh còn có kết quả DB301 tại trường, hai nguồn không tạo ra 6 tín chỉ cho cùng nghĩa vụ.
- Trong bộ chính sách giả định của bài, điểm bên ngoài không vào GPA; GPA cần tính từ các nguồn được phép còn lại.
- Quyết định tương đương DB301 không tự đáp ứng 3 tín chỉ R-ADV, vì ánh xạ đã duyệt của ca chỉ vào học phần bắt buộc DB301.

Nếu quyết định chỉ có hiệu lực với CNTT-2024-v1, không tự suy ra có hiệu lực cho Minh. Cần căn cứ mở rộng hoặc quyết định phù hợp, không sửa tên chương trình trên chứng cứ để cho qua.

## 9. Kiểm soát thay đổi chương trình và tính nhất quán

### 9.1. Chuyển chương trình là một nghiệp vụ có quyết định

Giả sử DT-MINHHOA cho phép Lan chuyển sang chương trình khác. Đây không phải thao tác thay một chuỗi mã trên màn hình.

Cần có quyết định được duyệt, ngày áp dụng, cách chuyển kết quả cũ sang yêu cầu mới và các ngoại lệ chuyển tiếp. Bản gán mới có quan hệ thay thế với ASSIGN-LAN-01; lần xét trước vẫn trỏ về bản gán cũ.

Không thể lấy ngay tổng 120 của Lan so với 124 rồi kết luận chỉ thiếu 4. Danh sách bắt buộc, nhóm tự chọn, đồ án và chuẩn đầu ra có thể thay đổi. Phải ánh xạ lại chứng cứ sang từng yêu cầu theo quy tắc chuyển tiếp cụ thể.

Nếu chưa có dữ liệu chuyển tiếp đầy đủ, trạng thái đúng là chưa thể đánh giá chương trình mới, không phải coi mọi học phần đã đạt đều được mang sang nguyên vẹn.

### 9.2. Đừng trộn hai ảnh chụp dữ liệu trong một lần xét

Trong khi xét, điểm có thể được cập nhật do phúc khảo hoặc một quyết định công nhận tín chỉ vừa được thu hồi. Kết quả không được lấy tổng tín chỉ từ dữ liệu cũ nhưng danh sách thiếu học phần từ dữ liệu mới.

Có hai cách nghiệp vụ có thể chấp nhận nếu được xác định rõ:

- Chốt cùng một bộ phiên bản đầu vào cho toàn bộ lần xét.
- Phát hiện đầu vào thay đổi, hủy kết quả đang tính và thực hiện lại.

Cần có phép thử đổi dữ liệu giữa quá trình tính để chứng minh không xuất hiện trạng thái mâu thuẫn, chẳng hạn “DB301 đã đạt” nhưng tổng vẫn thiếu đúng 3 tín chỉ của DB301.

Một thay đổi xuất hiện sau khi lần xét đã lưu sẽ tạo nhu cầu xét lại. Không tự công nhận hoặc hủy tốt nghiệp chỉ vì kết quả tính điều kiện thay đổi; các hành động đó thuộc quy trình được phân quyền riêng.

### 9.3. Một thay đổi không được tác động sai phạm vi

- Cập nhật hồ sơ Minh không làm thay đổi kết quả Lan.
- Sửa yêu cầu CNTT-2025-v2 bằng một phiên bản mới không được ghi đè bản quy định đã dùng để xét trước đây.
- Một ngoại lệ đã phê duyệt cho Lan không thành ngoại lệ toàn khóa.
- Thu hồi một quyết định công nhận tín chỉ phải chỉ ra các lần xét bị ảnh hưởng, không xóa dấu vết để khiến báo cáo cũ trở nên không giải thích được.

## 10. Bằng chứng cần lưu khi ký nghiệm thu

Một bộ bằng chứng đủ dùng không chỉ có ảnh chụp nhãn cuối cùng. Với NT-01, cần đối chiếu tối thiểu:

| Bằng chứng | Nội dung đối chiếu |
|---|---|
| Bản gán của hai hồ sơ | Lan dùng CNTT-2024-v1; Minh dùng CNTT-2025-v2; đúng cơ sở và thời điểm |
| Kết quả DB301 | Cùng học phần, cùng lớp, khác lần đăng ký và lần thi; điểm học phần đều 6,0 đã xác nhận |
| Bảng phân bổ tín chỉ | Lan 120; Minh 124; R-ADV là tập con, không cộng thêm vào tổng |
| Bảng điều kiện chi tiết | Lan đạt toàn bộ; Minh thiếu chuyên sâu 3 tín chỉ và B2 |
| Nguồn quy định | Mỗi ngưỡng truy được về chương trình hoặc bộ chính sách có phiên bản |
| Dấu vết lần xét | Mốc chốt, các chứng cứ và phiên bản được dùng, người hoặc tác vụ thực hiện |
| Kiểm tra chạy lại và theo lô | Không cộng trùng, không ảnh hưởng thứ tự, không áp cùng bộ quy tắc cho mọi người |
| Phân quyền | Sinh viên chỉ xem hồ sơ được phép; người sửa điểm, chuyển chương trình hoặc phê duyệt có đúng quyền |

Đối chiếu cả màn hình sinh viên, màn hình giáo vụ và bản xuất danh sách xét. Cùng một lần xét phải dùng cùng kết luận và lý do; không để màn hình chi tiết báo Minh thiếu B2 nhưng bản xuất lại ghi “thiếu DB301”.

Báo cáo cho người học không nên chứa chứng cứ riêng tư của người còn lại. Khi kiểm thử đối chiếu hai hồ sơ, dùng dữ liệu giả định hoặc bộ dữ liệu đã được phép sử dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cả hai đủ điều kiện vì cùng đạt DB301 | Dùng một kết quả học phần thay toàn bộ yêu cầu; bỏ sót R-ADV và R-ENG của Minh | Đánh giá đủ ma trận theo từng bản gán; đối chiếu Lan đạt toàn bộ, Minh còn đúng hai thiếu hụt |
| Cả hai phải đạt B2 vì đang xét trong năm 2027 | Lấy chính sách mới nhất thay phạm vi áp dụng; Lan bị chặn sai | Dùng QDHV-2024.1 theo ASSIGN-LAN-01 cho Lan; chỉ chuyển khi có quyết định hợp lệ và lưu lịch sử |
| Minh bị báo thiếu 3 tín chỉ tổng | Mất ngữ nghĩa nhóm chuyên sâu; sinh viên có thể học bù sai nhóm | Ghi tổng 124/124 đạt, R-ADV 6/9 thiếu 3; đề xuất chứng cứ thuộc nhóm chuyên sâu được chương trình chấp nhận |
| Minh được cộng DB301 vào R-ADV | Phân loại theo chữ “nâng cao” trong tên; đủ chuyên sâu giả | Dùng ánh xạ đã phê duyệt: DB301 vào R-CORE, không vào R-ADV; chạy NT-10 để phát hiện chỉ so tổng |
| Tổng của Lan thành 123 sau hai lần học DB301 đạt | Cộng 117 + 3 + 3 thay quyền tín chỉ duy nhất; học lại làm phình tổng | Gom cùng học phần hoặc nhóm tương đương, chọn điểm theo QDHV-2024.1; cộng DB301 đúng 3 tín chỉ để tổng là 120, giữ mọi lần học |
| Phúc khảo vừa nộp đã làm Lan đủ điều kiện | Nhầm đề nghị với kết quả có hiệu lực; dùng điểm chưa được xác nhận | Giữ điểm học phần hiện hành cho đến khi kết quả mới được xác nhận; tái xét có liên kết thay thế, không sửa âm thầm lần xét cũ |
| Người trong danh sách chờ bị ghi thiếu điểm thi | Nhầm nhu cầu đăng ký với lần học chính thức; tạo nghĩa vụ đánh giá sai | Loại trạng thái chờ khỏi chứng cứ đã học; chỉ tạo các đối tượng học/thi theo đăng ký chính thức và quy trình của DKHP-2026.1 |
| Kết quả Lan đổi sau khi xét Minh | Bộ quy tắc hoặc bộ nhớ tạm không cô lập hồ sơ và phiên bản; rò ngưỡng giữa hai khóa | Khóa phạm vi xử lý theo cơ sở, hồ sơ, bản gán và phiên bản; chạy NT-02 theo cả hai thứ tự rồi so từng yêu cầu |
| Báo đủ điều kiện nhưng không chỉ được căn cứ | Không lưu mốc chốt và chứng cứ; khó giải trình khiếu nại hoặc tái hiện kết luận | Bổ sung báo cáo yêu cầu – kết quả – nguồn quy định – chứng cứ; đối chiếu mã phiên bản khi ký nghiệm thu |
| Dùng một quyết định tương đương cho mọi khóa | Bỏ qua hồ sơ và phạm vi chương trình được duyệt; công nhận nhầm tín chỉ | Kiểm hiệu lực và phạm vi CNTT-2025-v2 cho Minh; nếu chỉ duyệt CNTT-2024-v1 thì không dùng khi chưa có căn cứ mở rộng |

Không nghiệm thu bằng cách sửa dữ liệu để hai người cùng đạt rồi chỉ chạy trường hợp thuận lợi. Sự khác biệt có chủ đích giữa hai hồ sơ chính là tín hiệu phát hiện hệ thống làm phẳng chính sách theo khóa.

## Bài thực hành

Sáu bài độc lập, tăng dần từ đối chiếu số liệu đến thiết kế nghiệm thu. Mỗi bài quay về bộ dữ kiện gốc ở mục 3, chỉ thay dữ kiện được nêu; không cộng dồn kết quả giữa các bài.

1. **Đối chiếu ca gốc.** Lan có 117 tín chỉ trước DB301, Minh có 121; DB301 thêm 3 tín chỉ bắt buộc đã xác nhận cho mỗi người. Dùng đủ ngưỡng và chứng cứ ở mục 3.2–3.4, lập bảng tất cả yêu cầu đạt/chưa đạt, nguồn quy định và kết luận cho từng hồ sơ.
2. **Bổ sung đúng nhóm nhưng còn chuẩn đầu ra.** Minh có tổng 124, tự chọn 35, chuyên sâu 6 và B1 hợp lệ. Thêm đúng một học phần tự chọn chuyên sâu 3 tín chỉ đã xác nhận, không trùng quyền tín chỉ cũ, thuộc danh mục CNTT-2025-v2. Các điều kiện còn lại và GPA chính thức giữ nguyên như giả định đầu vào. Xuất tổng, tự chọn, chuyên sâu và danh sách điều kiện còn thiếu.
3. **Điểm thi khác kết quả đủ điều kiện dùng.** Đưa riêng kết quả DB301 của Lan về trạng thái chưa xác nhận dù điểm thi vẫn 6,0. Các kết quả khác giữ nguyên. Xuất số tín chỉ được tính, các yêu cầu chắc chắn chưa đạt và chứng cứ cần xác nhận lại trước khi kết luận GPA; không tự tính GPA mới từ một điểm thi.
4. **Hai nguồn cho một quyền tín chỉ.** Minh có quyết định tương đương DB301 3 tín chỉ đã duyệt, có hiệu lực tại mốc chốt, đúng HS-MINH-CNTT và CNTT-2025-v2; đồng thời có kết quả DB301 tại trường như ca gốc. Lập bảng nguồn được giữ, tín chỉ DB301 thực đếm, yêu cầu được đáp ứng và cách xử lý GPA theo chính sách giả định. Nêu thêm cách xử lý nếu quyết định chỉ áp dụng CNTT-2024-v1.
5. **Phát hiện áp nhầm chính sách theo lô.** Hai hồ sơ đúng ca gốc, nhưng bản xuất của Lan ghi thiếu 4 tín chỉ tổng và thiếu B2 sau khi xét Minh trước. Viết một ca Given–When–Then để tái hiện, ít nhất bốn bằng chứng xác định căn cứ sai và tiêu chí so sánh sau sửa. Không sửa dữ liệu của Lan để đáp ứng chương trình của Minh.
6. **Tổng hợp phúc khảo và mốc chốt.** Nhánh độc lập: DB301 của Lan ban đầu 4,5 đã xác nhận nên tổng đang là 117. Điểm phúc khảo được tổng hợp và xác nhận thành 6,0 lúc 18:00 ngày 30/06/2027, sau mốc chốt 17:00. Để bài không thiếu căn cứ, giả định quy trình của DT-MINHHOA cho phép một lần tái xét lúc 19:00, các chứng cứ còn lại vẫn hợp lệ và GPA chính thức tại lần tái xét đã được xác nhận là 2,80. Thiết kế hai bản ghi kết quả tối thiểu, quan hệ thay thế và ba tiêu chí nghiệm thu bảo đảm không sửa lịch sử, không trộn phiên bản, không tự công nhận tốt nghiệp.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Lan: tổng 120/120, bắt buộc đủ danh sách và 70/70, tự chọn 35/35, chuyên sâu 6/6, đồ án 10/10, trải nghiệm 5/5, B1 đáp ứng B1, GPA 2,80 ≥ 2,00, không bị chặn nên đủ điều kiện. Minh: tổng 124/124, bắt buộc đủ danh sách và 72/72, tự chọn 35/35, chuyên sâu 6/9 chưa đạt, đồ án 12/12, trải nghiệm 5/5, B1 không đáp ứng B2, GPA đạt, không bị chặn nên chưa đủ điều kiện. Mỗi dòng truy về CNTT-2024-v1/QDHV-2024.1 hoặc CNTT-2025-v2/QDHV-2025.2 theo bản gán, vì lớp học chung không thay căn cứ riêng.
2. Minh có tổng 127, tự chọn 38, chuyên sâu 9. R-ADV đã đạt, R-ENG còn thiếu B2; kết luận vẫn chưa đủ điều kiện. Không cộng chuyên sâu 9 thêm vào tổng vì nó đã nằm trong tự chọn 38; các ngưỡng là mức tối thiểu, không phải trần.
3. Không tính 3 tín chỉ DB301: Lan còn tổng 117, bắt buộc 67 và thiếu DB301 trong danh sách bắt buộc. Ngoại ngữ và chuyên sâu không tự đổi. GPA phải lấy lại kết quả tổng hợp được xác nhận theo bộ đầu vào mới; không coi 2,80 ở ca gốc là chắc chắn vẫn đúng và không suy GPA từ điểm thi 6,0. Chỉ ba kiểm tra tín chỉ/danh sách trên đã đủ xác định chưa đủ điều kiện, đồng thời cần nêu mục GPA chờ xác minh nếu chưa có dữ liệu mới.
4. Giữ cả quyết định công nhận và kết quả học tại trường để truy nguyên, nhưng chỉ đếm DB301 một lần, 3 tín chỉ vào bắt buộc, không phải 6 và không bù R-ADV. Tổng vẫn 124. Điểm ngoài trường không vào GPA theo chính sách giả định; điểm học tại trường được xử lý theo quy tắc chọn kết quả hợp lệ, không suy từ tổng tín chỉ. Quyết định chỉ áp dụng CNTT-2024-v1 không dùng để xét Minh khi chưa có căn cứ mở rộng; kết quả tại trường hợp lệ của Minh vẫn là nguồn độc lập cho DB301.
5. Given hai hồ sơ có bản gán gốc; When xét Minh rồi Lan và đối chiếu với thứ tự ngược; Then Lan phải có tổng 120/120 và B1 đạt chuẩn, Minh 124/124 nhưng thiếu R-ADV và B2, hai thứ tự cho cùng kết quả. Bằng chứng gồm ASSIGN-LAN-01, ngưỡng R-TOTAL 120 trong CNTT-2024-v1, yêu cầu B1 và QDHV-2024.1 trong lần xét, cùng dấu vết thứ tự xử lý và phiên bản quy tắc được nạp. Sai sót là áp căn cứ Minh sang Lan, không phải Lan thiếu tín chỉ thật; sau sửa phải so từng yêu cầu và nguồn, không chỉ nhãn cuối.
6. Có thể đặt mã kết quả lần lượt EVAL-LAN-17 và EVAL-LAN-19. Cả hai lưu HS-LAN-CNTT, DT-MINHHOA, ASSIGN-LAN-01, CNTT-2024-v1 và QDHV-2024.1. EVAL-LAN-17 chốt 17:00, tham chiếu phiên bản điểm học phần 4,5 đã xác nhận, DB301 chưa đạt, tổng 117, kết luận chưa đủ điều kiện và không thay thế bản nào. EVAL-LAN-19 chốt 19:00, tham chiếu phiên bản điểm học phần 6,0 được xác nhận lúc 18:00 cùng quyết định phúc khảo, tổng 120, GPA chính thức 2,80 và đủ các điều kiện còn lại nên đủ điều kiện; trường supersedes trỏ EVAL-LAN-17. Ba tiêu chí: bản 17:00 vẫn tái hiện được bằng phiên bản điểm cũ; bản 19:00 dùng cùng bộ chứng cứ mới cho tổng và danh sách bắt buộc; không bản nào tự tạo quyết định tốt nghiệp. Được tái xét là nhờ quy trình đã giả định cho phép, không phải quyền sửa hồi tố dữ liệu chốt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng tín chỉ đủ vẫn không bảo đảm đủ điều kiện tốt nghiệp?
2. Một lớp học phần có thể dùng chung cho hai chương trình áp dụng khác nhau không? Điều gì phải được kiểm tra riêng trước đăng ký?
3. Điểm thi 6,0 và kết quả học phần đã xác nhận 6,0 khác nhau thế nào khi chọn chứng cứ xét?
4. Vì sao công bố CNTT-2027-v1 không tự thay căn cứ của Lan?
5. Điều gì xảy ra nếu bản gán chương trình bị thiếu hoặc chồng lấn, dù bảng điểm có đủ tín chỉ?
6. Vì sao chưa được tính tín chỉ cho người ở danh sách chờ, và cần làm gì khi người đó được mời vào suất trống?
7. Kết luận đủ điều kiện khác quyết định công nhận tốt nghiệp ở trách nhiệm xử lý nào?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Tổng chỉ là ngưỡng số lượng; danh sách bắt buộc, cơ cấu khối, nhóm con, chuẩn đầu ra và điều kiện hành chính vẫn độc lập. Minh đủ tổng nhưng còn thiếu R-ADV và B2 là phản ví dụ trong bài.
2. Có. Phải kiểm tiên quyết theo từng chương trình, lịch riêng và phân suất theo DKHP-2026.1 của DT-MINHHOA; đủ điều kiện của Lan không chứng minh Minh cũng đủ vì Minh còn có tiên quyết MATH210.
3. Điểm thi thuộc một lần đánh giá, còn điểm học phần là kết quả tổng hợp đã được cơ sở xác nhận. Chỉ trùng con số không bảo đảm cùng trạng thái pháp lý nghiệp vụ; phải dùng kết quả học phần hợp lệ theo chính sách chứ không lấy riêng điểm thi thay thế.
4. Công bố là thay đổi danh mục, không phải quyết định chuyển hồ sơ. ASSIGN-LAN-01 vẫn gán CNTT-2024-v1 cho đến khi có quyết định hợp lệ với hiệu lực và quy tắc chuyển tiếp rõ ràng.
5. Trả chưa thể đánh giá và nêu lỗi căn cứ, vì chưa xác định được nghĩa vụ nào phải so với bảng điểm. Chọn tùy ý phiên bản mới nhất sẽ tạo kết luận không thể giải trình.
6. Trạng thái chờ chỉ là nhu cầu đăng ký, chưa phải hoàn thành học tập. Khi có suất trống phải kiểm lại tiên quyết, xung đột lịch và điều kiện còn hiệu lực trước khi xác nhận theo DKHP-2026.1; được vào lớp vẫn chưa tạo tín chỉ đạt.
7. Xét điều kiện tạo kết luận có căn cứ tại mốc dữ liệu, còn công nhận tốt nghiệp là quyết định phê duyệt của chủ thể được phân quyền. Trước khi phê duyệt cần kiểm lần xét còn hiệu lực, nhất là sau phúc khảo hoặc thay đổi hồ sơ.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu ca gốc: Lan đủ điều kiện; Minh đủ tổng 124 nhưng thiếu đúng R-ADV 3 tín chỉ và B2.
- [ ] Truy được cơ sở DT-MINHHOA, hồ sơ, bản gán và phiên bản chính sách cho từng dòng kết quả; không tự chọn chương trình mới nhất.
- [ ] Kiểm riêng tổng, danh sách bắt buộc, cơ cấu khối và nhóm chuyên sâu; R-ADV không bị cộng thêm vào R-ELECT hoặc tổng.
- [ ] Chứng minh DB301 chỉ được ghi nhận 3 tín chỉ mỗi hồ sơ dù có học lại hoặc nguồn công nhận tương đương; giữ các lần đăng ký và lần thi riêng.
- [ ] Đối chiếu trạng thái xác nhận điểm học phần; điểm thi và đơn phúc khảo chưa có kết luận không được thay chứng cứ hợp lệ.
- [ ] Kiểm thiếu/chồng lấn bản gán trả chưa thể đánh giá, có lý do; không ghi đủ điều kiện bằng căn cứ suy đoán.
- [ ] Kiểm lại tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ theo chương trình cùng DKHP-2026.1; không tạo tín chỉ từ trạng thái chờ.
- [ ] Đổi thứ tự xét theo lô và chạy lại cùng đầu vào cho kết quả không đổi, không cộng trùng, không rò quy tắc giữa hai hồ sơ.
- [ ] Dùng một bộ phiên bản đầu vào nhất quán cho mỗi lần xét; dữ liệu thay đổi sau mốc chốt tạo tái xét được phép, không sửa lịch sử.
- [ ] Kiểm hiệu lực, hồ sơ và phạm vi chương trình của quyết định công nhận tín chỉ; xác định đúng nguồn vào GPA.
- [ ] Đối chiếu màn hình sinh viên, giáo vụ và bản xuất: cùng mã lần xét có cùng kết luận, lý do và nguồn chứng cứ; không lộ hồ sơ của người khác.
- [ ] Tách kết quả điều kiện khỏi quyết định công nhận tốt nghiệp; chặn hoặc tái xác minh khi bước phê duyệt dùng lần xét đã bị thay thế.

## Ghi nhớ

Nguyên tắc cốt lõi: **cùng một kết quả học phần là một chứng cứ chung về học tập, không phải một bộ điều kiện tốt nghiệp chung cho mọi sinh viên.** Chỉ ký nghiệm thu khi kết quả khác nhau được giải thích bằng yêu cầu cụ thể, có thể tái hiện theo bản gán và chính sách đúng phiên bản.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khung nghiệp vụ, không thay thế quy chế có phiên bản của cơ sở đang triển khai. DT-MINHHOA, các mã chính sách và mọi ngưỡng trong bài vẫn là dữ liệu giả định; khi áp dụng thực tế cần tra văn bản còn hiệu lực và quy định chuyển tiếp cho đúng hồ sơ.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học.** Tra các nội dung về tổ chức đào tạo, đánh giá kết quả học tập, công nhận kết quả/chuyển đổi tín chỉ và công nhận tốt nghiệp để xác định những nhóm nghĩa vụ cần nghiệm thu. Cổng tra cứu chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo – Thông tư 17/2021/TT-BGDĐT, quy định về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra chuẩn đầu ra và cấu trúc chương trình khi xây ma trận yêu cầu theo phiên bản, thay vì suy điều kiện từ tên học phần. Cổng tra cứu chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
3. **European Commission – ECTS Users' Guide 2015.** Tra mối quan hệ giữa tín chỉ, kết quả học tập, tích lũy và công nhận để kiểm chứng nguyên tắc chứng cứ đáp ứng yêu cầu; không dùng số tín chỉ ECTS làm ngưỡng thay cho hai chương trình giả định. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).

