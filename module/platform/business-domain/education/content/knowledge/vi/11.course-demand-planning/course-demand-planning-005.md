# Ước lượng số lớp từ nhu cầu và quy mô phù hợp

> **Trọng tâm bài học:** Chuyển nhu cầu đã khử trùng lặp thành phương án số lớp học phần, nhóm thực hành và phân bổ khung giờ có thể kiểm chứng. **Nguyên tắc cốt lõi:** Chọn quy mô phù hợp trong giới hạn hiệu lực của từng cấu phần, đồng thời kiểm tra chương trình áp dụng cho từng khóa, chính sách của cơ sở và nguồn lực trước khi duyệt mở lớp.

## Mục tiêu học tập

- Phân biệt nhu cầu của người học với số lần đăng ký, lần thi và lượt chờ trong cùng học phần, kỳ học.
- Tính nhu cầu thấp, cơ sở và cao từ các tập người không cộng trùng, có xét học lại, phúc khảo và công nhận tín chỉ.
- Tính sức chứa hiệu lực, cận số lớp và phân bổ cụ thể cho lý thuyết, thực hành, khung giờ.
- So sánh phương án theo quy mô phù hợp, khối lượng giảng dạy và nguồn lực đã xác nhận.
- Thiết kế ngưỡng điều chỉnh và tiêu chí nghiệm thu khi thiếu chỗ theo khung giờ hoặc có tranh suất cuối.

## 1. Bài toán cần quyết định

Ước lượng số lớp không chỉ là lấy số người muốn học chia cho một sĩ số chuẩn. Phòng đào tạo cần quyết định mở bao nhiêu **lớp học phần của một học phần trong một kỳ học**, với quy mô nào, để những người học thực sự có thể đăng ký và hoàn thành việc học trong giới hạn giảng viên, phòng học, phòng thực hành và lịch học.

Trong phạm vi BUSINESS_DOMAIN_EDUCATION, đầu ra này nối chương trình đào tạo với kế hoạch mở lớp, đăng ký học phần và xếp lịch. Nó còn ảnh hưởng đến khối lượng giảng dạy, dự toán học phí và khả năng hoàn thành chương trình đúng tiến độ. Đây là một quyết định nghiệp vụ đào tạo, không phải bài tập dự báo tổng số tài khoản hay phân tích BA tổng quát.

Một phương án đủ dùng phải trả lời được:

- Nhu cầu nào thuộc đúng học phần, kỳ học, chương trình và cơ sở đào tạo đang xét?
- Bao nhiêu người đủ điều kiện, bao nhiêu người còn phụ thuộc kết quả học tập hoặc quyết định học vụ?
- Sĩ số nào phù hợp với cách dạy và đánh giá của học phần?
- Các nhóm người học có thực sự dùng chung lớp được không?
- Số lớp ước lượng có triển khai được bằng lịch, giảng viên và phòng hiện có không?
- Khi nhu cầu tăng, giảm hoặc chuyển từ khảo sát sang đăng ký thật, điều kiện nào làm thay đổi phương án?

**Kết quả cần có là một phương án có căn cứ và ngưỡng điều chỉnh, không phải một con số không kèm điều kiện.**

## 2. Xác định đúng đơn vị trước khi đếm

| Khái niệm | Ý nghĩa trong bài toán | Không được nhầm với |
|---|---|---|
| Học phần | Đơn vị nội dung đào tạo, có mã, phiên bản, tín chỉ và cấu phần học tập | Một lớp đang mở hoặc một lượt đăng ký |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học, có lịch, giảng viên và sức chứa | Lớp hành chính của một khóa |
| Kỳ học | Khoảng tổ chức đào tạo có lịch và mốc học vụ cụ thể | Năm tuyển sinh hoặc khóa đào tạo |
| Nhóm thực hành | Nhóm học một cấu phần của lớp học phần, có thể nhỏ hơn nhóm lý thuyết | Một lớp học phần độc lập, nếu cơ sở không tổ chức như vậy |
| Lần đăng ký | Một bản ghi/lần thực hiện đăng ký có trạng thái và lịch sử | Một người học duy nhất có nhu cầu |
| Lần thi | Một cơ hội dự thi hoặc đánh giá, gắn với quy định của học phần và cơ sở | Một lần học lại bắt buộc |
| Chương trình áp dụng | Phiên bản chương trình gắn với từng người học hoặc từng khóa theo quyết định có hiệu lực | Phiên bản chương trình mới nhất cho mọi khóa |

Ví dụ, một sinh viên đăng ký, hủy rồi đăng ký lại cùng một học phần không tạo thành hai người có nhu cầu. Hai lần thi của một sinh viên cũng không tự động tạo ra hai chỗ học. Nếu chính sách cho phép chỉ thi lại mà không học lại, nhu cầu đó thuộc kế hoạch thi, không thuộc số chỗ giảng dạy.

Ngược lại, một sinh viên học đồng thời hai học phần khác nhau cần một chỗ ở mỗi học phần. Chỉ khử trùng lặp trong đúng phạm vi đang đếm, không loại mất nhu cầu hợp lệ của học phần khác.

Đơn vị đếm tối thiểu thường là:

    Một người học × một học phần cần hoàn thành × một kỳ học dự kiến

Nếu hai mã học phần được xem là tương đương, chỉ gộp khi có quy tắc tương đương được áp dụng cho đúng chương trình và đúng người học. Cùng tên hoặc cùng số tín chỉ không đủ để kết luận có thể học chung.

## 3. Chuẩn hóa nhu cầu thành những nhóm có thể sử dụng

### 3.1. Từ quy mô khóa đến nhu cầu học phần

Số sinh viên của một khóa là đầu vào xa, chưa phải nhu cầu mở một học phần. Cần đi qua các bước nghiệp vụ:

1. Xác định học phần nằm trong chương trình áp dụng cho khóa nào.
2. Xác định kỳ dự kiến học và vai trò của học phần: bắt buộc, tự chọn hoặc học phần thay thế được phê duyệt.
3. Loại người đã hoàn thành hoặc đã được công nhận tín chỉ tương ứng.
4. Kiểm tra điều kiện tiên quyết, song hành và các hạn chế đăng ký theo chính sách có hiệu lực.
5. Phân biệt nhu cầu học lần đầu, học lại, cải thiện điểm và chỉ thi lại.
6. Phân nhóm theo cơ sở, ngôn ngữ giảng dạy, hình thức học và khung giờ có thể tham gia.
7. Ghi rõ người đủ điều kiện ngay và người còn chờ kết quả hoặc quyết định.

Ví dụ, 200 sinh viên thuộc khóa K25 không có nghĩa cần 200 chỗ cho học phần X: một số không thuộc nhánh chương trình này, một số đã được công nhận tín chỉ, một số chưa đạt học phần tiên quyết và một số đã được bố trí học ở kỳ khác.

Nhu cầu từ tuyển sinh hoặc nhập học chưa hoàn tất cũng phải có nhãn riêng. Không trộn chỉ tiêu tuyển sinh với số người đã nhập học và đủ điều kiện tham gia học phần.

### 3.2. Nguồn nhu cầu và mức độ chắc chắn

| Nhóm | Cách đưa vào dự toán | Điểm cần kiểm chứng |
|---|---|---|
| Học lần đầu theo tiến độ | Dựa trên danh sách người học và chương trình áp dụng | Có thực sự đến kỳ học học phần này không? |
| Học chậm tiến độ | Đếm nhu cầu còn thiếu theo từng người | Có trùng nhóm học lại hay không? |
| Học lại | Dựa trên kết quả đã được xác nhận và lựa chọn học lại | Chính sách yêu cầu học lại hay chỉ cho thi lại? |
| Học cải thiện | Đưa vào nhóm nhu cầu riêng nếu được phép | Có giới hạn lượt học hoặc điều kiện điểm không? |
| Tự chọn | Dùng lựa chọn ưu tiên và mức chuyển đổi phù hợp với dữ liệu | Người học chọn một hay được chọn nhiều phương án? |
| Chờ điểm, phúc khảo hoặc thi bổ sung | Để ở nhóm có điều kiện | Mốc có kết quả có trước hạn đăng ký không? |
| Chờ công nhận tín chỉ | Giữ dấu vết và mô hình hóa khả năng giảm nhu cầu | Quyết định đã có hiệu lực hay mới là hồ sơ đề nghị? |
| Danh sách chờ | Xác minh nhu cầu chưa được đáp ứng | Người đó đã có chỗ ở lớp khác hoặc không học được lịch này chưa? |

Một khảo sát cho phép chọn ba học phần tự chọn trong khi chương trình chỉ yêu cầu học một học phần sẽ làm tổng lượt quan tâm lớn hơn số chỗ thực sự cần. Phải biết thứ tự ưu tiên hoặc cách phân bổ lựa chọn; không cộng tất cả ô được đánh dấu như các đăng ký chắc chắn.

### 3.3. Gắn quy tắc với cơ sở và phiên bản

Hồ sơ dự toán cần ghi ít nhất cơ sở đào tạo, kỳ học, ngày chốt dữ liệu, phiên bản chương trình của từng khóa và phiên bản chính sách học vụ được áp dụng.

Một học phần tiên quyết có thể thay đổi giữa CT2024.2 và CT2025.1. Một quyết định công nhận tín chỉ có thể chỉ áp dụng cho người học được nêu trong quyết định. Một quy định học cải thiện có thể thay đổi từ kỳ sau. Không áp dụng mặc định chính sách mới nhất ngược cho mọi khóa.

Nếu chính sách thay đổi trong quá trình lập kế hoạch, cần xác định phạm vi ảnh hưởng, ngày hiệu lực và phương án phải tính lại. Không âm thầm đổi điều kiện trong cùng một bản dự toán.

## 4. Quy mô phù hợp khác với sức chứa tối đa

Nên tách ít nhất bốn khái niệm:

| Mức quy mô | Mục đích |
|---|---|
| Sĩ số tối thiểu để mở | Điều kiện vận hành theo chính sách nội bộ; có thể có ngoại lệ được duyệt |
| Khoảng sĩ số phù hợp | Khoảng hỗ trợ tốt cách giảng dạy, tương tác và đánh giá |
| Sĩ số mục tiêu | Điểm tham chiếu để so sánh, không nhất thiết là một ràng buộc bắt buộc |
| Sức chứa tối đa hiệu lực | Giới hạn thực tế không được vượt trong phương án đã duyệt |

Sức chứa tối đa hiệu lực phải xét cấu phần yếu nhất. Một phòng lý thuyết có 60 ghế không làm lớp có thể nhận 60 người nếu phòng máy chỉ có 24 chỗ và phương án mới bố trí hai nhóm thực hành.

Với một lớp có đúng g nhóm thực hành, mỗi sinh viên phải được bố trí một nhóm, có thể dùng:

    U_hiệu_lực = min(U_lý_thuyết, g × U_thực_hành, các giới hạn bắt buộc khác)

Công thức này chỉ phù hợp với cấu trúc tổ chức đã nêu. Nếu các nhóm thực hành được dùng chung giữa nhiều lớp, hoặc sinh viên phải đăng ký một tổ hợp nhiều cấu phần, cần tính trên toàn bộ tổ hợp và lịch tương ứng. Không tự động lấy số ghế cộng lại.

Ngoài chỗ ngồi, giới hạn có thể đến từ:

- Số bộ thiết bị và khả năng sử dụng đồng thời.
- Khối lượng hướng dẫn, chấm bài hoặc giám sát của giảng viên.
- Yêu cầu an toàn hoặc hỗ trợ người học.
- Ngôn ngữ, hình thức học hoặc địa điểm tổ chức.
- Mức phù hợp của hoạt động thảo luận, thực hành, đồ án.
- Những buổi học bắt buộc chỉ có một số khung giờ khả dụng.

Tăng sĩ số để giảm số lớp có thể tiết kiệm khối lượng lý thuyết nhưng làm tăng số nhóm thực hành hoặc khối lượng chấm bài. Cần so sánh toàn bộ cấu trúc lớp, không chỉ đếm buổi giảng chung.

## 5. Tính khoảng số lớp và kiểm tra khả thi

### 5.1. Cận số học ban đầu

Nếu D người có thể phân bổ tự do vào các lớp có cùng giới hạn tối thiểu L và tối đa U:

    Số lớp ít nhất = làm tròn lên(D / U)
    Số lớp nhiều nhất còn giữ đủ sĩ số tối thiểu = làm tròn xuống(D / L)

Một ứng viên n lớp phải thỏa:

    n × L ≤ D ≤ n × U

Đây là điều kiện số học cần thiết trong mô hình đơn giản, không phải chứng minh đã có lịch khả thi.

Ví dụ, D = 132, L = 25, U = 48 cho khoảng số học từ 3 đến 5 lớp. Nhưng một phương án 5 lớp chưa chắc phù hợp về sư phạm hoặc có đủ giảng viên, còn phương án 3 lớp chưa chắc đáp ứng được mọi khung giờ.

Nếu D = 0 thì không có nhu cầu mở lớp từ tập đang xét. Nếu 0 < D < L, không được dùng phép làm tròn để mặc nhiên bỏ nhu cầu: cần xem xét ghép lớp, chuyển kỳ, dùng lớp tương đương hợp lệ hoặc xin ngoại lệ. Trường hợp liên quan tiến độ tốt nghiệp phải được nêu rõ để người có thẩm quyền quyết định.

### 5.2. Số lớp theo mục tiêu là một phương án, không phải đáp án duy nhất

Có thể tính:

    Số lớp tham chiếu = làm tròn lên(D / sĩ số mục tiêu)

Tuy nhiên, sĩ số mục tiêu 40 không có nghĩa mọi lớp 41 người đều bị cấm. Nếu khoảng phù hợp là 35–45, ba lớp 44 người có thể tốt hơn bốn lớp 33 người. Ngược lại, không được vin vào mức tối đa 50 để luôn xếp lớp sát 50 khi cấu phần thực hành hoặc thiết kế đánh giá không phù hợp.

Trình tự hợp lý:

1. Tìm số lớp tối thiểu theo giới hạn cứng.
2. Lập một vài phương án quanh quy mô phù hợp.
3. Phân bổ số người cụ thể vào từng lớp và nhóm thực hành.
4. Kiểm tra nguồn lực, lịch và tiến độ của từng nhóm người học.
5. Chọn phương án có thể vận hành, nêu ngoại lệ và phương án dự phòng.

### 5.3. Khi nào không được chia tổng nhu cầu?

Nếu hai nhóm người học có khung giờ không giao nhau và không thể dùng chung lớp, phải tính từng nhóm:

    Số lớp ít nhất = tổng theo từng nhóm không thể ghép của làm tròn lên(D_nhóm / U_nhóm)

Ví dụ độc lập: 132 người gồm 78 người chỉ học được buổi sáng và 54 người chỉ học được buổi tối. Nếu U = 48, nhóm sáng cần ít nhất 2 lớp, nhóm tối cũng cần ít nhất 2 lớp. Tổng là 4 lớp, dù chia 132 cho 48 chỉ cho kết quả 3.

Với các nhóm có khung giờ chồng lấn một phần, không cộng các cận như thể chúng độc lập. Cần thử phân bổ từng người vào lớp mà họ có thể học đủ tất cả buổi bắt buộc. Một người sẵn sàng học cả sáng lẫn tối không phải hai nhu cầu.

Các giới hạn theo khóa, cơ sở, ngôn ngữ hoặc chương trình cũng chỉ tách thành nhóm riêng nếu thực sự không thể ghép. Tách quá mức làm tăng số lớp không cần thiết.

### 5.4. Luồng kiểm chứng phương án

```mermaid
flowchart TD
    A["Chốt cơ sở, học phần, kỳ và phiên bản chính sách"] --> B["Khử trùng lặp và kiểm tra chương trình từng khóa"]
    B --> C["Tách nhu cầu đủ điều kiện và nhu cầu có điều kiện"]
    C --> D["Lập kịch bản thấp, cơ sở và cao"]
    D --> E["Tính giới hạn hiệu lực của các cấu phần"]
    E --> F["Phân bổ lớp và nhóm theo khung giờ"]
    F --> G{"Lịch và nguồn lực khả thi?"}
    G -->|Chưa| H["Ghi nhu cầu chưa đáp ứng và xin điều chỉnh"]
    H --> F
    G -->|Có| I["Phê duyệt phương án với ngưỡng xem xét lại"]
    I --> J["Đối chiếu đăng ký thật và danh sách chờ"]
    J -->|Vượt ngưỡng hoặc đổi điều kiện| C
```

Luồng có vòng quay lại vì quyết định phúc khảo, công nhận tín chỉ hoặc thay đổi khung giờ có thể làm sai phương án dù phép chia ban đầu đúng. Chỉ bước phê duyệt sau kiểm tra khả thi mới cho phép chuyển sang quy trình mở lớp theo thẩm quyền của cơ sở.

## 6. Sản phẩm mẫu: dự toán học phần Cơ sở dữ liệu

### 6.1. Bối cảnh và chính sách của tình huống

Toàn bộ tên cơ sở, mã phiên bản và số liệu dưới đây là **giả định học tập**, không phải quy định chung của các trường.

Cơ sở đào tạo Hòa Minh lập kế hoạch cho kỳ S7-2026, học phần CS201 – Cơ sở dữ liệu, 3 tín chỉ. Khóa K24 áp dụng CT2024.2, khóa K25 áp dụng CT2025.1. Bộ phận đào tạo đã kiểm tra điều kiện tiên quyết theo từng chương trình và chỉ cho ghép học khi nội dung, chuẩn đầu ra và cách tổ chức học phần đã được xác nhận tương thích.

Phiên bản kế hoạch giảng dạy CS201-OFFER-2026.1 và chính sách nội bộ HV2026.1 áp dụng cho tình huống quy định:

| Hạng mục | Giả định áp dụng |
|---|---|
| Sĩ số tối thiểu lớp học phần | 25; ngoại lệ phải được phê duyệt |
| Sĩ số lý thuyết phù hợp | 35–45; mục tiêu tham chiếu 40 |
| Sĩ số lý thuyết tối đa | 50 |
| Nhóm thực hành phù hợp | 18–22; mục tiêu tham chiếu 20 |
| Nhóm thực hành tối đa | 24 |
| Cấu trúc phương án hiện tại | Mỗi lớp có 1 nhóm lý thuyết và đúng 2 nhóm thực hành |
| Khối lượng kế hoạch | 30 tiết lý thuyết/lớp và 30 tiết thực hành/nhóm trong kỳ |
| Nguồn lực đã bố trí | Tối đa 3 lớp lý thuyết và 6 nhóm thực hành |
| Nguồn lực dự phòng | Lớp thứ 4 và 2 nhóm thực hành bổ sung chưa được phê duyệt |

Các số tiết trên lấy từ giả định kế hoạch giảng dạy của tình huống, không suy ra thành quy tắc chuyển đổi tín chỉ chung.

Vì mỗi lớp chỉ có hai nhóm thực hành:

    U_hiệu_lực = min(50, 2 × 24) = 48 người/lớp

Nếu muốn duy trì cả khoảng phù hợp lý thuyết và thực hành với cấu trúc này, có thể chọn lớp từ 36 đến 44 người: hai nhóm 18–22 người vừa đáp ứng thực hành, vừa nằm trong khoảng lý thuyết 35–45.

### 6.2. Chốt tập nhu cầu, không cộng trùng

Sau khi khử trùng lặp theo người học và học phần, có các tập sau:

| Tập | Số người | Quan hệ và trạng thái |
|---|---:|---|
| A: nhu cầu đã đủ điều kiện hiện tại | 120 | Gồm 94 người theo tiến độ, 18 người học lại và 8 người học chậm; ba nhóm loại trừ nhau |
| B: quan tâm tự chọn | 20 | Đủ điều kiện nhưng chưa chốt chọn CS201; không thuộc A |
| C: chờ hoàn tất điều kiện tiên quyết | 16 | Chờ kết quả/điều chỉnh kết quả hợp lệ; không thuộc A hoặc B |
| R: chờ công nhận tín chỉ CS201 | 8 | Là tập con của A, không phải 8 người bổ sung |

Trong C, các trường hợp có thể thay đổi do kết quả thi hoặc phúc khảo đã được bao gồm. Không cộng thêm một dòng “nhu cầu sau phúc khảo” cho cùng người.

A là tập đủ điều kiện theo dữ liệu đang có, trước khi các quyết định công nhận tín chỉ đang chờ được ban hành. Nếu quyết định R được chấp nhận, những người tương ứng không cần chỗ học CS201 nữa.

Ba kịch bản được lập từ các giả định rõ ràng:

| Thành phần | Thấp | Cơ sở | Cao |
|---|---:|---:|---:|
| Nhu cầu A trước điều chỉnh | 120 | 120 | 120 |
| B thực sự chọn CS201 | +6 | +12 | +18 |
| C được xác nhận đủ điều kiện đúng hạn | +0 | +8 | +16 |
| R được công nhận tín chỉ, không cần học | −8 | −8 | −0 |
| **Tổng nhu cầu D** | **118** | **132** | **154** |

Công thức đối chiếu:

    D = 120 + số B chọn thực sự + số C đủ điều kiện − số R được công nhận

Kịch bản cao biểu diễn trường hợp nhu cầu tăng cùng lúc với việc không có hồ sơ R được công nhận. Đây là kịch bản kiểm tra sức chịu tải, không phải kết luận rằng kết quả các hồ sơ độc lập hoặc có xác suất bằng nhau.

Không gọi trung bình của 118, 132 và 154 là “nhu cầu kỳ vọng” khi chưa có xác suất và căn cứ. Kịch bản cơ sở 132 là giả định kế hoạch có người chịu trách nhiệm xác nhận, không phải số đăng ký đã thành công.

### 6.3. So sánh phương án tại nhu cầu cơ sở

Với D = 132:

    Cận tối thiểu theo sức chứa hiệu lực = làm tròn lên(132 / 48) = 3
    Tham chiếu theo mục tiêu lý thuyết = làm tròn lên(132 / 40) = 4

So sánh hai phương án:

| Tiêu chí | 3 lớp học phần | 4 lớp học phần |
|---|---|---|
| Phân bổ lý thuyết | 44 + 44 + 44 | 33 + 33 + 33 + 33 |
| Phân bổ thực hành | Mỗi lớp 22 + 22, tổng 6 nhóm | Mỗi lớp 17 + 16, tổng 8 nhóm |
| Sĩ số tối thiểu lớp 25 | Đạt | Đạt |
| Khoảng phù hợp lý thuyết 35–45 | Đạt | Thấp hơn khoảng |
| Khoảng phù hợp thực hành 18–22 | Đạt | Thấp hơn khoảng |
| Nguồn lực đã bố trí | Đủ ở mức số lượng | Cần phê duyệt bổ sung |
| Khối lượng lý thuyết | 3 × 30 = 90 tiết | 4 × 30 = 120 tiết |
| Khối lượng thực hành | 6 × 30 = 180 tiết | 8 × 30 = 240 tiết |
| Tổng khối lượng giảng dạy theo nhóm | 270 tiết | 360 tiết |

Đây là khối lượng giảng dạy cộng theo lớp/nhóm, không phải số tiết mà mỗi sinh viên phải học.

Trong giả định hiện tại, **3 lớp là phương án phù hợp hơn ở kịch bản cơ sở**: quy mô hợp lý cho cả hai cấu phần, dùng đúng nguồn lực đã bố trí và không cần mở thêm lớp chỉ để bám cứng vào mục tiêu 40.

Tuy vậy, kết luận này mới đạt ở mức số lượng. Cần kiểm tra lịch và phân bổ thật trước khi duyệt mở.

### 6.4. Kiểm tra khung giờ của cùng tình huống

Giả định người học được xác nhận theo các nhóm khung giờ không thể ghép:

| Kịch bản | Chỉ học được nhóm khung giờ sáng | Chỉ học được nhóm khung giờ tối | Tổng |
|---|---:|---:|---:|
| Thấp | 80 | 38 | 118 |
| Cơ sở | 88 | 44 | 132 |
| Cao | 110 | 44 | 154 |

Đây là ba ảnh chụp dự báo thay thế nhau, không phải các tập cần cộng dồn.

Phương án phân bổ:

- Thấp: 2 lớp sáng, mỗi lớp 40 người; 1 lớp tối 38 người. Các nhóm thực hành lần lượt là 20 + 20, 20 + 20 và 19 + 19.
- Cơ sở: 2 lớp sáng, mỗi lớp 44 người; 1 lớp tối 44 người. Mỗi lớp có 2 nhóm thực hành 22 người.
- Cao: 3 lớp sáng với 37, 37 và 36 người; 1 lớp tối 44 người. Các nhóm thực hành lần lượt là 19 + 18, 19 + 18, 18 + 18 và 22 + 22.

Như vậy, 3 lớp đáp ứng được hai kịch bản đầu ở mức phân nhóm. Kịch bản cao cần 4 lớp và 8 nhóm thực hành, chưa được nguồn lực hiện tại bảo đảm.

Bước kiểm tra lịch tiếp theo phải xác minh:

1. Lịch lý thuyết và nhóm thực hành tạo được tổ hợp không trùng cho từng người.
2. Người học không bị trùng với học phần bắt buộc khác của chương trình áp dụng cho khóa mình.
3. Giảng viên và phòng không bị đặt đồng thời ở hai lớp/nhóm.
4. Khung giờ còn đủ thời lượng theo kế hoạch giảng dạy.
5. Địa điểm và thời gian di chuyển giữa các buổi học khả thi.

Có tổng cộng 6 nhóm thực hành không đồng nghĩa luôn xếp được 6 nhóm đó vào những khung giờ người học có thể tham gia.

### 6.5. Phiếu đề xuất hoàn chỉnh và tiêu chí chuyển bước

Phiếu dưới đây là đầu ra của tình huống, dùng cùng dữ kiện tại các mục 6.1–6.4. Trạng thái cuối của công việc **lập dự toán** là đề xuất có điều kiện; không giả định rằng công việc xếp lịch và phê duyệt nguồn lực đã hoàn tất.

| Trường của phiếu | Giá trị bàn giao |
|---|---|
| Phạm vi và căn cứ | Hòa Minh; CS201; S7-2026; K24/CT2024.2 và K25/CT2025.1; HV2026.1; CS201-OFFER-2026.1 |
| Tập nhu cầu đầu vào | A = 120; B = 20; C = 16; R = 8 là tập con A; các thay đổi phúc khảo đã nằm trong C |
| Kịch bản | Thấp 118, cơ sở 132, cao 154; không cộng ba kịch bản với nhau |
| Phương án cơ sở | 3 lớp: Sáng-1 = 44, Sáng-2 = 44, Tối-1 = 44; mỗi lớp 2 nhóm thực hành 22 người |
| Giới hạn sử dụng | 48 người/lớp, 24 người/nhóm thực hành; mức phù hợp trên 44 người/lớp; không dùng 50 làm sức chứa hiệu lực |
| Khối lượng cần bố trí | 90 tiết lý thuyết + 180 tiết thực hành = 270 tiết giảng dạy cộng theo lớp/nhóm |
| Nguồn lực và kiểm tra còn thiếu | Đủ số lượng 3 lớp/6 nhóm; còn phải xác nhận tổ hợp lịch từng người, phòng và phân công giảng viên |
| Dự phòng | Kịch bản 154: 3 lớp sáng 37/37/36 và 1 lớp tối 44; cần 4 lớp/8 nhóm, bổ sung nguồn lực chưa được duyệt |
| Ngưỡng xem xét lại | Trên 88 người sáng hoặc 44 người tối: rà soát mức phù hợp; trên 96 người sáng hoặc 48 người tối: phương án hiện tại không đủ sức chứa cứng |
| Trách nhiệm chuyển bước | Phòng đào tạo kiểm chứng nhu cầu và lịch; bộ phận chuyên môn xác nhận giảng dạy; cấp có thẩm quyền của Hòa Minh quyết định mở hoặc điều chỉnh |
| Trạng thái đầu ra | Đề xuất có điều kiện, chưa mở đăng ký; chưa ghi nhận người dự báo là người đã nộp học phí |

Bốn điểm lựa chọn thiết kế:

1. **Giữ cả nguồn và quan hệ tập:** R là tập con A nên phải trừ khi được công nhận, không cộng thêm; C giữ nhãn có điều kiện để không cấp chỗ dựa trên kết quả phúc khảo chưa có hiệu lực.
2. **Chọn 3 lớp theo cả hai cấu phần:** 44 người/lớp tạo nhóm 22/22 phù hợp; 4 lớp chỉ để bám mục tiêu 40 vừa tăng khối lượng lên 360 tiết vừa làm nhóm thực hành nhỏ hơn khoảng phù hợp.
3. **Duyệt theo khung giờ, không chỉ theo tổng:** Các ngưỡng sáng/tối phát hiện thiếu chỗ cục bộ. 129 người gồm 80 sáng và 49 tối không được đánh dấu đã đáp ứng, dù nhỏ hơn 132 và 144.
4. **Tách hoàn tất dự toán khỏi hoàn tất mở lớp:** Phiếu nêu rõ việc cần xác nhận và người quyết định, tránh biến nguồn lực dự kiến thành cam kết với người học.

Tiêu chí nghiệm thu để nối dự toán với triển khai:

| Mã | Điều kiện ban đầu (Given) | Sự kiện kiểm tra (When) | Kết quả bắt buộc (Then) |
|---|---|---|---|
| AC1 | Dùng bộ dữ liệu và phiên bản trong phiếu | Tính lại kịch bản cơ sở | Ra 132 = 120 + 12 + 8 − 8; R và các lượt chờ không bị cộng lần hai |
| AC2 | 88 người sáng, 44 người tối, mỗi lớp 2 nhóm | Thử phân bổ cơ sở | Ra 44/44/44 và 6 nhóm 22; chưa gắn nhãn khả thi lịch nếu chưa đối chiếu lịch từng người, phòng và giảng viên |
| AC3 | Có tổng 129 nhưng 49 người chỉ học tối | Đánh giá phương án 2 lớp sáng và 1 lớp tối | Ghi thiếu ít nhất 1 chỗ tối; không dùng ghế sáng để tuyên bố đã phục vụ đủ |
| AC4 | C tăng sau quyết định học vụ có hiệu lực hoặc R giảm nhu cầu sau công nhận | Cập nhật dữ liệu | Tính lại đúng người, đúng khung giờ và phiên bản dự toán; lưu lý do, không sửa ngầm số của bản đã duyệt |
| AC5 | Sau khi lớp được phép mở, lớp 48 chỗ đang có 47 đăng ký còn hiệu lực và tổ hợp thực hành còn đúng 1 chỗ | Hai người đủ điều kiện cùng yêu cầu suất cuối | Chỉ thêm 1 đăng ký có hiệu lực; người còn lại nhận hết chỗ hoặc chờ theo chính sách, không tạo người thứ 49 |

AC5 là yêu cầu về kết quả nghiệp vụ, không tự đặt thứ tự ưu tiên danh sách chờ cho Hòa Minh. Nếu cần chọn người được chỗ trước, phải dùng quy tắc đã được cơ sở phê duyệt và công bố.

## 7. Chuyển dự toán thành ngưỡng điều chỉnh

### 7.1. Tách sức chứa phù hợp và sức chứa cứng

Với 3 lớp, mỗi lớp có 2 nhóm thực hành:

- Quy mô phù hợp trên của phương án là 3 × 44 = 132 người.
- Sức chứa cứng là 3 × 48 = 144 người.
- Không được lấy 3 × 50 = 150 làm số chỗ có thể cấp theo cấu trúc này.

Từ người thứ 133 đến 144, phương án vẫn có thể hợp lệ về giới hạn cứng, nhưng một số nhóm thực hành sẽ vượt mức phù hợp 22. Cần đánh giá chất lượng tổ chức và có quyết định điều chỉnh, không tự coi 12 chỗ còn lại là “dự phòng miễn phí”.

Từ người thứ 145, ba lớp không đủ theo cấu trúc đã chốt, kể cả lý thuyết còn dưới tổng 150 ghế.

Các ngưỡng tổng còn phải đi cùng ngưỡng theo khung giờ:

| Nhóm khung giờ trong phương án cơ sở | Mức phù hợp trên | Sức chứa cứng |
|---|---:|---:|
| Sáng: 2 lớp | 88 | 96 |
| Tối: 1 lớp | 44 | 48 |
| Tổng | 132 | 144 |

Nếu nhu cầu tối là 49 nhưng nhu cầu sáng chỉ 80, tổng 129 vẫn không đủ chỗ cho nhóm tối. Chỗ trống buổi sáng không thay thế được một chỗ buổi tối khi người học không thể chuyển lịch.

### 7.2. Mốc xem xét lại

Một cơ sở có thể dùng các mốc sau nếu phù hợp với lịch học vụ của mình:

| Mốc | Dữ liệu cập nhật | Quyết định có thể cần |
|---|---|---|
| Trước đăng ký | Kết quả học tập, điều kiện tiên quyết, hồ sơ công nhận tín chỉ | Chốt số lớp dự kiến và nguồn lực dự phòng |
| Đăng ký đợt đầu | Nhu cầu thật, phân bố khung giờ, danh sách chờ | Điều chỉnh sĩ số trong giới hạn hoặc xin mở thêm |
| Trước hạn thêm/hủy | Đăng ký còn hiệu lực, chỗ giữ hợp lệ, người bỏ nhu cầu | Ghép, hủy hoặc giữ lớp có lý do |
| Sau khi ổn định lớp | Nhu cầu chưa được đáp ứng và tiến độ người học | Chốt phương án hỗ trợ và ghi dữ liệu cho kỳ sau |

Mỗi thay đổi cần có chủ thể quyết định, thời điểm hiệu lực, phương án xử lý người đã đăng ký và hạn cuối có thể triển khai. Không hủy một lớp đang có người học mà chỉ thông báo “tổng nhu cầu thấp” rồi để họ tự tìm chỗ khác.

## 8. Danh sách chờ và tranh suất cuối: tín hiệu cho kế hoạch, không phải lý do vượt chỗ

Danh sách chờ hữu ích khi nó phản ánh **nhu cầu còn thiếu chỗ**. Trước khi dùng số người chờ để xin mở thêm lớp, cần loại:

- Người đã có chỗ hợp lệ trong cùng học phần, cùng kỳ và không còn cần chuyển lớp.
- Nhiều yêu cầu chờ của cùng một người cho các lớp thay thế nhau.
- Người không đủ điều kiện đăng ký.
- Người không thể học lịch của lớp dự kiến mở.
- Yêu cầu đã hết hiệu lực theo quy trình của cơ sở.

Nếu một người đang có chỗ nhưng muốn đổi lịch, nên ghi là nhu cầu chuyển lớp. Người đó có thể làm thiếu chỗ ở một khung giờ nhưng không làm tổng số người cần học tăng thêm một.

Đối với suất cuối, kế hoạch phải nêu rõ **một chỗ chỉ được cấp cho một đăng ký còn hiệu lực**. Ví dụ lớp có giới hạn hiệu lực 48 và chỉ còn 1 chỗ, hai yêu cầu đồng thời không được làm lớp thành 49 người. Một yêu cầu nhận chỗ, yêu cầu còn lại phải nhận kết quả hết chỗ hoặc vào danh sách chờ theo chính sách đã công bố.

Chỗ đăng ký còn phải gắn với tổ hợp cấu phần khả thi. Có chỗ lý thuyết nhưng không có nhóm thực hành phù hợp không được xem là đã đáp ứng nhu cầu.

Nếu cơ sở có giữ chỗ tạm hoặc điều kiện xác nhận học phí, cần xác định trạng thái nào tiêu thụ sức chứa và khi nào chỗ được trả lại. Không tự áp dụng quy tắc hủy do chưa thanh toán khi chính sách của cơ sở chưa quy định hoặc chưa có hiệu lực.

## 9. Hồ sơ đầu ra để chuyển sang mở lớp và xếp lịch

Một bản đề xuất có thể bàn giao được nên có:

| Nhóm thông tin | Nội dung cần thể hiện |
|---|---|
| Phạm vi | Cơ sở, học phần/phiên bản, kỳ học, hình thức, địa điểm |
| Căn cứ học vụ | Chương trình từng khóa, chính sách và ngày hiệu lực |
| Dữ liệu nhu cầu | Thời điểm chốt, nguồn, tập người đã khử trùng lặp, trạng thái điều kiện |
| Kịch bản | Nhu cầu thấp/cơ sở/cao và giả định làm thay đổi nhu cầu |
| Phương án lớp | Số lớp, sĩ số từng lớp, số nhóm cấu phần và phân bổ theo khung giờ |
| Nguồn lực | Giảng viên đủ điều kiện, phòng, thiết bị, khối lượng và điểm chưa xác nhận |
| Nhu cầu chưa đáp ứng | Nhóm nào thiếu chỗ, nguyên nhân, ảnh hưởng tiến độ |
| Ngưỡng điều chỉnh | Ngưỡng theo lớp, cấu phần, khung giờ; ngày quyết định và người phê duyệt |
| Trạng thái | Dự kiến, có điều kiện, đã duyệt hay đã mở đăng ký |

Ví dụ kết luận bàn giao của tình huống:

> Đề xuất kỳ S7-2026 mở 3 lớp CS201 tại Hòa Minh theo CS201-OFFER-2026.1 và HV2026.1: 2 lớp sáng và 1 lớp tối, dự kiến 44 người/lớp, mỗi lớp 2 nhóm thực hành 22 người. Nhu cầu cơ sở là 132; phương án mới được xác nhận về số lượng, còn phải hoàn tất kiểm tra lịch và phân công giảng viên. Chuẩn bị phương án lớp thứ 4 cùng 2 nhóm thực hành cho kịch bản 154 người; chưa coi nguồn lực này là đã được duyệt. Xem xét lại khi nhu cầu vượt mức phù hợp của từng khung giờ, có kết quả học vụ mới hoặc xuất hiện nhu cầu hợp lệ chưa được bố trí.

Dự toán học phí phải dùng đúng số người và trạng thái mà quy trình tài chính của cơ sở cho phép. Không lấy 132 người dự báo làm số người đã đóng học phí, và không lấy học phí của kịch bản cao làm khoản thu đã chắc chắn.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hậu quả | Cách sửa trong nghiệp vụ |
|---|---|---|
| Lấy tổng sinh viên khóa chia sĩ số | Mở dư hoặc thiếu do sai tập nhu cầu | Lọc theo chương trình, tiến độ và kết quả từng người |
| Cộng lượt đăng ký hoặc lượt chờ | Đếm trùng người | Đếm một lần theo người học × CS201 × S7-2026; giữ lịch sử đăng ký/chờ riêng |
| Gộp lần thi vào nhu cầu học lại | Tăng giả số chỗ giảng dạy | Áp dụng đúng chính sách thi lại/học lại |
| Dùng chương trình mới cho mọi khóa | Sai điều kiện và quyền lợi | Kiểm tra K24 theo CT2024.2, K25 theo CT2025.1; không thay điều kiện K24 bằng bản K25 |
| Bỏ qua phúc khảo, công nhận tín chỉ | Dự toán lệch sau khi có quyết định | Giữ C có điều kiện, trừ người thuộc R khi công nhận có hiệu lực; cập nhật đúng người và khung giờ |
| Chỉ xét ghế lý thuyết | Không đủ chỗ thực hành | Thay giới hạn 50 bằng min(50, 2 × 24) = 48 và kiểm tra tổ hợp lịch từng người |
| Chia tổng mà bỏ qua khung giờ | Có ghế nhưng người cần không học được | Với 80 sáng/49 tối, ghi thiếu ít nhất 1 chỗ tối; không lấy ghế sáng bù khi không thể chuyển giờ |
| Luôn làm tròn theo sĩ số mục tiêu | Mở thêm lớp không cần thiết | So sánh 3 lớp 44 người với 4 lớp 33 người tại D = 132 theo cả hai cấu phần và nguồn lực |
| Mặc định mọi người sẽ đăng ký | Phương án dư lớp sau khảo sát | Theo dõi chuyển đổi và lập kịch bản có căn cứ |
| Chấp nhận vượt chỗ vì dự đoán sẽ hủy | Vi phạm giới hạn khi không ai hủy | Dùng giới hạn cứng, danh sách chờ và phương án bổ sung |
| Chốt số lớp nhưng không chốt nguồn lực | Không thể triển khai | Phân biệt đề xuất với nguồn lực đã xác nhận |

## Bài thực hành

Bốn bài độc lập dưới đây đều dùng giới hạn và cấu trúc lớp của Hòa Minh tại mục 6.1, nhưng mỗi bài có tập nhu cầu riêng. Không cộng số liệu giữa các bài; khi chưa có bằng chứng lịch, chỉ kết luận khả thi về số lượng.

### Bài 1. Chuẩn hóa tập nhu cầu

Tại một ảnh chụp dữ liệu CS201/S7-2026, có 88 người đủ điều kiện cần học, trong đó đã gồm 12 người học lại; thêm 10 người học chậm không thuộc 88 người và 8 người tự chọn đã chốt, không thuộc hai tập trên. Trong 88 người, 6 người vừa được công nhận tín chỉ CS201 có hiệu lực và không cần học nữa. Có 5 người trong nhóm học lại xuất hiện ở hai danh sách chờ mỗi người; 7 người khác chỉ cần thi lại theo quyết định học vụ, không cần học lại. Tất cả điều kiện đã được kiểm tra theo chương trình từng khóa.

**Đầu ra:** Lập bảng cộng/trừ/không cộng cho từng tập, tính số người cần chỗ giảng dạy và nêu khóa khử trùng lặp phù hợp.

### Bài 2. Chọn quy mô cho nhu cầu ổn định

Một tập độc lập có 120 người đủ điều kiện, gồm 80 người chỉ học sáng và 40 người chỉ học tối. Nguồn lực sẵn có đúng 3 lớp/6 nhóm thực hành; chưa kiểm tra tổ hợp lịch chi tiết.

**Đầu ra:** Tính cận số lớp theo sức chứa, lập phân bổ từng lớp/nhóm trong khoảng phù hợp, tính tổng tiết giảng dạy và viết kết luận bàn giao 2 câu nêu rõ phần nào chưa được xác nhận.

### Bài 3. Thiếu chỗ ở khung giờ khi tổng vẫn đủ

Một tập khác có 138 người, gồm 88 người chỉ học sáng và 50 người chỉ học tối, không thể đổi khung giờ. Hiện chỉ bố trí 2 lớp sáng và 1 lớp tối, mỗi lớp 2 nhóm thực hành. Giới hạn tối thiểu 25 vẫn bắt buộc; chưa có ngoại lệ hay nguồn lực bổ sung được duyệt.

**Đầu ra:** Chỉ ra thiếu bao nhiêu chỗ ở cấu trúc hiện tại; lập một phương án số lượng dùng 4 lớp để không vượt giới hạn cứng; đánh giá sĩ số tối thiểu, khoảng phù hợp, khối lượng và phần cần xin duyệt. Không tự kết luận đã có lịch triển khai.

### Bài 4. Điều chỉnh có điều kiện và suất cuối

Bản dự toán riêng đang có 126 người: 84 sáng và 42 tối. Có thêm 6 người tối được xác nhận đủ tiên quyết sau phúc khảo có hiệu lực trước hạn đăng ký; đồng thời 3 người sáng được công nhận tín chỉ và không cần học. Các người thay đổi không trùng nhau, không có biến động khác. Vẫn giữ cấu trúc 2 lớp sáng/1 lớp tối. Sau đó, trong giai đoạn đăng ký, lớp tối đang có 47 đăng ký còn hiệu lực, tổ hợp thực hành còn 1 chỗ và hai người hợp lệ cùng yêu cầu chỗ cuối.

**Đầu ra:** Tính lại nhu cầu và phân bổ lớp/nhóm; chỉ ra ngưỡng phù hợp và giới hạn cứng nào chạm tới; viết 2 tiêu chí Given–When–Then cho cập nhật dự toán và tranh suất cuối. Không suy ra số đăng ký thành công từ số dự báo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Cộng 88 + 10 + 8, trừ 6 được công nhận = **100 người**. Không cộng thêm 12 học lại vì đã trong 88; không cộng 10 lượt chờ của 5 người vì họ đã được đếm; không cộng 7 người chỉ thi lại vì không cần chỗ giảng dạy. Khóa đếm là người học × học phần cần hoàn thành × kỳ dự kiến, trong phạm vi cơ sở và tổ chức đang xét; lịch sử đăng ký/chờ vẫn giữ riêng để truy vết.
2. **Bài 2:** U = min(50, 2 × 24) = 48; cận tổng là làm tròn lên(120/48) = 3. Theo khung giờ cũng cần 2 lớp sáng + 1 lớp tối. Phân bổ 40/40/40, mỗi lớp 20/20 thực hành đạt cả hai khoảng phù hợp. Khối lượng 3 × 30 + 6 × 30 = **270 tiết**. Kết luận mẫu: “Đề xuất 3 lớp, mỗi lớp 40 người, gồm 2 lớp sáng và 1 lớp tối, tương ứng 6 nhóm thực hành 20 người. Số lượng nằm trong nguồn lực đã bố trí; cần hoàn tất kiểm tra lịch từng người, phòng và giảng viên trước phê duyệt mở.”
3. **Bài 3:** Hai lớp sáng chứa tối đa 96 nên 88 người sáng đủ; lớp tối chứa 48 nên **thiếu ít nhất 2 chỗ tối**, dù tổng 138 < 144. Ứng viên 4 lớp: sáng 44/44 (nhóm 22/22 mỗi lớp), tối 25/25 (nhóm 13/12 mỗi lớp). Không vượt giới hạn cứng và đạt tối thiểu 25, nhưng lớp tối thấp hơn khoảng phù hợp lý thuyết 35–45 và nhóm thực hành 18–22. Tổng 4 × 30 + 8 × 30 = **360 tiết**; phải xin nguồn lực bổ sung và đánh giá chấp thuận phương án quy mô này, rồi kiểm tra lịch. Đủ số chỗ không đồng nghĩa phương án đã được duyệt.
4. **Bài 4:** Nhu cầu mới = 126 + 6 − 3 = **129**, gồm 81 sáng và 48 tối. Có thể chia sáng 41/40, thực hành 21/20 và 20/20; tối 48, thực hành 24/24. Sáng trong khoảng phù hợp; tối vượt mức phù hợp 44 và chạm sức chứa cứng 48 nên cần xem xét điều chỉnh chất lượng dù tổng dưới 132. Tiêu chí 1: **Given** bản 126 và các quyết định có hiệu lực nêu trong đề, **When** cập nhật, **Then** ghi bản mới 129 với 81 sáng/48 tối, truy vết 9 người thay đổi và đánh dấu vượt ngưỡng phù hợp tối. Tiêu chí 2: **Given** lớp tối có 47/48 chỗ đang dùng và một chỗ thực hành tương ứng, **When** hai yêu cầu hợp lệ cùng đến, **Then** tổng đăng ký có hiệu lực chỉ tăng lên 48; yêu cầu còn lại hết chỗ hoặc vào chờ theo chính sách. Quy tắc này bảo vệ giới hạn tại thời điểm đăng ký, không xác nhận rằng cả 48 người dự báo đã đăng ký.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện của tình huống Hòa Minh. Không đổi chính sách hoặc cấu trúc hai nhóm thực hành mỗi lớp nếu đề không nói.

### Đề bài

1. Vì sao không tính nhu cầu cơ sở bằng 120 + 20 + 16 + 8? Hãy tính lại tổng đúng.
2. Tại nhu cầu cơ sở, vì sao kết quả tham chiếu 4 lớp không bắt buộc phải chọn 4?
3. Có 140 người, gồm 94 người chỉ học sáng và 46 người chỉ học tối. Phương án 2 lớp sáng và 1 lớp tối có đủ sức chứa không? Có còn nằm hoàn toàn trong khoảng phù hợp không?
4. Có 140 người, gồm 91 người chỉ học sáng và 49 người chỉ học tối. Có thể kết luận “còn dưới 144 nên đủ chỗ” không?
5. Sau khi chốt nhu cầu cơ sở 132, có thêm 4 người trong tập C được xác nhận đủ điều kiện và 3 người trong B rút nhu cầu. Các người này không trùng nhau và không có thay đổi khác. Nhu cầu mới là bao nhiêu? Cần kiểm tra thêm gì trước khi giữ nguyên phương án?
6. Một sinh viên đã nằm trong nhóm 18 người học lại, đồng thời có tên ở hai danh sách chờ. Kế hoạch nên tính người này như thế nào?
7. Giảng viên lý thuyết đồng ý nhận 50 người/lớp, nhưng vẫn chỉ có hai nhóm thực hành 24 người. Ba lớp có phục vụ được 145 người không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. B và C là các tập có điều kiện, không phải toàn bộ đều chắc chắn cần chỗ; R là tập con của A và làm giảm nhu cầu khi được công nhận. Kịch bản cơ sở: 120 + 12 + 8 − 8 = 132.
2. Bốn lớp xuất phát từ mục tiêu tham chiếu 40; ba lớp 44 người vẫn nằm trong quy mô phù hợp của cả lý thuyết và thực hành, đồng thời dùng nguồn lực đã bố trí.
3. Đủ về sức chứa cứng: có thể chia sáng 47 + 47, tối 46; thực hành là 24 + 23, 24 + 23 và 23 + 23. Tuy nhiên cả quy mô lý thuyết và một số nhóm thực hành vượt khoảng phù hợp của tình huống. Cần đánh giá/duyệt điều chỉnh và kiểm tra lịch, không gọi là phương án phù hợp hoàn toàn.
4. Không. Một lớp tối chỉ nhận tối đa 48, nên nhóm tối thiếu ít nhất 1 chỗ dù tổng toàn phương án dưới 144. Cần thêm năng lực tối, xác nhận khả năng chuyển khung giờ hoặc phương án khác được phép.
5. Nhu cầu mới là 133. Phải biết 4 người thêm và 3 người rút thuộc khung giờ nào, kiểm tra điều kiện, tổ hợp học và mức phù hợp của từng lớp/nhóm. Chỉ biết tổng chưa đủ để giữ nguyên phân bổ.
6. Một nhu cầu chưa được đáp ứng nếu chưa có chỗ hợp lệ; không cộng thành ba. Nếu đã có chỗ và chỉ muốn đổi lịch, phản ánh nhu cầu chuyển lớp, không thêm người vào tổng nhu cầu học phần.
7. Không. Sức chứa hiệu lực vẫn là 48 mỗi lớp, tổng 144. Sự đồng ý về lý thuyết không tạo thêm chỗ thực hành.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng cơ sở, học phần/phiên bản, kỳ học và thời điểm chốt dữ liệu trong bản dự toán.
- [ ] Gắn CT2024.2 với K24 và CT2025.1 với K25 của Hòa Minh; chỉ ghép khi tương thích đã được xác nhận.
- [ ] Kiểm tra tiên quyết, học lại và chỉ thi lại theo HV2026.1; không tính lần thi thành chỗ học.
- [ ] Khử trùng lặp đúng người/học phần/kỳ; đánh dấu R là tập con A và tách nhu cầu chuyển lớp khỏi người cần chỗ mới.
- [ ] Tách quyết định phúc khảo/công nhận tín chỉ đã có hiệu lực khỏi hồ sơ đang chờ; cập nhật đúng tập và đúng khung giờ.
- [ ] Đối chiếu nhu cầu thấp/cơ sở/cao 118/132/154 với giả định, không cộng ba kịch bản hoặc gọi trung bình là kỳ vọng chưa có căn cứ.
- [ ] Dùng U hiệu lực 48 khi mỗi lớp có hai nhóm tối đa 24; kiểm tra tối thiểu, khoảng phù hợp và giới hạn cứng từng lớp/nhóm.
- [ ] Phân bổ số người sáng/tối, kiểm tra tổ hợp lý thuyết–thực hành và trùng lịch với học phần bắt buộc của từng khóa.
- [ ] Xác nhận phòng, thiết bị, giảng viên và tổng tiết; đánh dấu lớp thứ 4/nhóm bổ sung là chưa duyệt nếu chưa có quyết định.
- [ ] Ghi ngưỡng 88/44 phù hợp và 96/48 sức chứa sáng/tối; có chủ thể xử lý khi phát sinh nhu cầu chưa đáp ứng.
- [ ] Kiểm chứng hai yêu cầu tranh suất cuối chỉ tạo một đăng ký có hiệu lực và một kết quả hết chỗ/chờ; không vượt giới hạn cấu phần.
- [ ] Tách dự báo, đề xuất có điều kiện, đã duyệt mở, đăng ký thật và học phí; lưu lý do, người quyết định và thời điểm hiệu lực mỗi thay đổi.

## Điểm cần nhớ

- Đếm người cần học đúng học phần trong đúng kỳ, không đếm lượt đăng ký, lượt thi hay mọi lượt quan tâm.
- Nhu cầu phải được kiểm chứng theo chương trình của từng khóa và chính sách cụ thể của cơ sở đào tạo.
- Sĩ số mục tiêu giúp so sánh; khoảng phù hợp giúp lựa chọn; giới hạn cứng không được vượt.
- Ước lượng số lớp phải đi cùng số nhóm cấu phần, phân bổ khung giờ và nguồn lực có thể xếp lịch.
- Một phương án tốt nêu được giả định, nhu cầu chưa đáp ứng, ngưỡng điều chỉnh và người quyết định, thay vì chỉ đưa một phép chia làm tròn.

## Tài liệu tham khảo

1. **Oracle PeopleSoft Campus Solutions 9.2.039, Student Records: Scheduling New Classes.** Tra cứu cách tách lớp/cấu phần, thiết lập lịch, sức chứa, nhóm liên kết và nguồn lực khi biến dự toán thành kế hoạch mở lớp. Đây là mô hình tham khảo của một hệ thống, không phải chính sách áp dụng mặc định cho Hòa Minh. [Tài liệu Oracle](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/scheduling-new-classes.html).
2. **Oracle Fusion Cloud Student Management: How do I add details to course sections?** Tra cứu sức chứa đăng ký, sức chứa danh sách chờ và kỳ tổ chức lớp để đối chiếu nhu cầu chưa được đáp ứng với số chỗ có thể cấp; không đồng nhất hai loại sức chứa. [Tài liệu Oracle](https://docs.oracle.com/en/cloud/saas/student-management/smqna/how-do-i-add-details-for-course-sections.html).
3. **European Commission, ECTS Users’ Guide 2015, mục 3.4–3.6 về cấu trúc chương trình, tổ chức dạy học và giám sát phân bổ tín chỉ.** Tra cứu quan hệ chuẩn đầu ra, hoạt động học và khối lượng học tập khi cân nhắc quy mô phù hợp; tài liệu không cung cấp một sĩ số chuẩn dùng chung và không dùng để thay thế chính sách học vụ của cơ sở. [Tài liệu European Commission](https://education.ec.europa.eu/document/ects-users-guide-2015).

