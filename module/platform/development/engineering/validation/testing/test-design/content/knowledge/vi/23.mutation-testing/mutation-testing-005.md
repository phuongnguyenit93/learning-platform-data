# Mutation score và phạm vi dữ liệu được tính

Kiểm thử đột biến (Mutation Testing) đánh giá khả năng phát hiện lỗi của bộ test bằng cách tạo các phiên bản chương trình đã bị sửa có chủ đích. Mỗi phiên bản sửa được gọi là một **mutant**. Nếu test phát hiện được khác biệt hành vi do mutant gây ra, mutant bị “kill”. Nếu test vẫn pass dù mutant còn tồn tại, mutant “survive” và có thể chỉ ra một khoảng trống trong assertion hoặc dữ liệu kiểm thử.

Mutation score tổng hợp tỷ lệ mutant bị kill trong một tập mutant được xác định. Con số này chỉ có ý nghĩa khi nhóm nói rõ mutant nào được tạo, mutant nào được tính, mutant nào bị loại và phạm vi mã nào đã được phân tích. Hai báo cáo cùng ghi 80% có thể phản ánh chất lượng rất khác nếu một báo cáo chỉ xét mã nghiệp vụ quan trọng còn báo cáo kia bao gồm cả mã sinh tự động, hoặc nếu cách xử lý mutant không được bao phủ khác nhau.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết. Mutation score bổ sung một góc nhìn về sức mạnh của các test đó: liệu chúng có phát hiện những thay đổi nhỏ nhưng có ý nghĩa trong logic hay không. Bài viết này giải thích cách xác định tử số, mẫu số, phạm vi mã và test, phân loại kết quả mutant và diễn giải score một cách minh bạch.

## 1. Mutation testing đo điều gì?

Mutation testing tạo các thay đổi nhỏ trong mã nguồn để mô phỏng những lỗi lập trình thường gặp. Ví dụ:

- Đổi toán tử `>` thành `>=`.
- Đổi `+` thành `-` hoặc `*`.
- Đảo điều kiện Boolean.
- Thay một giá trị hằng hoặc giới hạn.
- Xóa lời gọi hàm hoặc câu lệnh.
- Thay giá trị trả về.
- Bỏ qua một nhánh xử lý hoặc một cập nhật trạng thái.

Giả sử yêu cầu quy định thành viên được giảm giá khi tổng tiền đạt từ 500.000 đồng trở lên. Mã ban đầu có điều kiện `total >= 500000`. Một mutant thay thành `total > 500000` làm thay đổi hành vi đúng tại ngưỡng. Nếu bộ test có trường hợp 500.000 đồng và xác minh số tiền giảm, test sẽ phát hiện mutant.

Mutant không phải một lỗi thật đã được tìm thấy trong sản phẩm. Nó là một biến thể giả lập để kiểm tra xem bộ test có thể phát hiện một lớp sai lệch tương ứng hay không.

### 1.1. Test kill một mutant khi nào?

Một mutant được xem là killed khi một hoặc nhiều test chạy trên phiên bản mutant và phát hiện kết quả khác với kỳ vọng, theo quy tắc của công cụ và dự án. Sự khác biệt có thể thể hiện qua:

- Assertion thất bại.
- Giá trị trả về hoặc response sai.
- Trạng thái sau thao tác không đúng.
- Dữ liệu lưu hoặc side effect không đúng.
- Exception, crash hoặc timeout mà test xác định là kết quả không được phép.

Chỉ việc test chạy qua dòng có mutant chưa đủ để kill. Test phải quan sát được hậu quả của thay đổi. Nếu test không kiểm tra kết quả, mutant có thể sống sót dù dòng mã đã được thực thi.

## 2. Các trạng thái của mutant

Trước khi tính score, cần phân loại kết quả của từng mutant. Tên trạng thái có thể khác nhau giữa các công cụ, vì vậy nhóm cần lập bảng ánh xạ từ trạng thái công cụ sang quy ước báo cáo của dự án.

| Trạng thái | Ý nghĩa | Cách xử lý khi tính score |
|---|---|---|
| Killed | Test phát hiện khác biệt do mutant gây ra | Tính vào tử số và mẫu số đủ điều kiện |
| Survived | Mutant được thực thi nhưng các test liên quan vẫn pass | Tính vào mẫu số, không tính vào tử số |
| No coverage / Not reached | Không test nào đi tới vị trí mutant | Theo score cổ điển, vẫn là mutant chưa bị kill trong mẫu số đủ điều kiện; báo cáo riêng để thấy thiếu đường tiếp cận |
| Equivalent | Mutant không làm thay đổi hành vi quan sát được trong miền đang xét | Loại khỏi mẫu số sau khi có bằng chứng hoặc review có căn cứ |
| Non-viable / Invalid | Mutant tạo chương trình không biên dịch được hoặc không thể thực thi theo định nghĩa của công cụ | Thường loại khỏi mẫu số, nhưng phải thống kê riêng |
| Timeout / Error | Quá trình chạy mutant kết thúc do timeout hoặc lỗi | Phân tích nguyên nhân; chỉ coi là killed khi test xác định được hành vi mutant vi phạm hợp đồng một cách ổn định |
| Flaky / Inconclusive | Kết quả không ổn định hoặc bị nhiễu môi trường | Chưa kết luận; chạy lại và điều tra trước khi tính |

### 2.1. Killed và survived

Mutant bị kill khi bộ test có bằng chứng phát hiện sai lệch. Ví dụ, mutant đổi `>=` thành `>` bị kill bởi test tại đúng ngưỡng 500.000 đồng.

Mutant survived khi nó vẫn tạo ra kết quả mà bộ test chấp nhận. Đây là tín hiệu để xem xét:

- Thiếu test cho nhánh hoặc giá trị biên.
- Expected result chưa chính xác hoặc assertion quá yếu.
- Test chỉ kiểm tra mã phản hồi mà không kiểm tra dữ liệu hoặc side effect.
- Mutant nằm ngoài phạm vi yêu cầu mà bộ test đang xác minh.
- Mutant tương đương về hành vi nhưng chưa được nhận diện.

Survived không tự động có nghĩa là test sai. Cần phân tích mutant, miền đầu vào và yêu cầu liên quan trước khi bổ sung test.

### 2.2. No coverage không giống equivalent

No coverage nghĩa là test hiện tại không đi tới vị trí mutant. Không có bằng chứng rằng mutant tương đương; chỉ biết rằng bộ test chưa tiếp cận được nó. Equivalent nghĩa là thay đổi không thể tạo ra khác biệt quan sát được trong miền và điều kiện đã xác định, kể cả khi có test phù hợp.

Không được đánh dấu mutant là equivalent chỉ vì không tìm được test để kill. Nếu mutant hợp lệ và không có bằng chứng tương đương, giữ nó trong nhóm chưa bị kill theo quy tắc score cổ điển và ghi nhận thiếu coverage.

### 2.3. Mutant không biên dịch được

Một mutation operator có thể tạo ra mã không hợp lệ trong một ngữ cảnh cụ thể. Ví dụ thay kiểu dữ liệu hoặc xóa biểu thức khiến chương trình không biên dịch. Đây là mutant non-viable, không phải bằng chứng bộ test phát hiện lỗi runtime. Hãy thống kê riêng để đánh giá chất lượng tập mutant và khả năng áp dụng của operator.

## 3. Công thức mutation score

Một công thức phổ biến là:

\[
\text{Mutation Score} = \frac{K}{M - E} \times 100\%
\]

Trong đó:

- `K`: số mutant bị kill.
- `M`: tổng số mutant khả thi (viable) được tạo trong phạm vi đã chọn; mutant không biên dịch được hoặc không thể thực thi (non-viable/invalid) đã được tách ra khỏi số này.
- `E`: số mutant được xác nhận là equivalent và được loại khỏi mẫu số.

Với quy ước này, mutant hợp lệ nhưng survived hoặc no coverage vẫn nằm trong mẫu số và không nằm trong tử số. Mutant non-viable được thống kê riêng và không thuộc `M`; cần nêu rõ công cụ đã loại chúng trước khi báo cáo hay dự án phải loại riêng.

Có thể biểu diễn mẫu số đủ điều kiện là `N = K + S + U`, trong đó `S` là survived và `U` là các mutant hợp lệ chưa bị kill do không được bao phủ hoặc chưa kết luận. Khi đó:

\[
\text{Mutation Score} = \frac{K}{K + S + U} \times 100\%
\]

Đây là cách thể hiện minh bạch khi muốn tính cả mutant chưa được tiếp cận vào phần chưa được kill. Một số công cụ hoặc dashboard dùng biến thể chỉ tính trên mutant đã được test tiếp cận, chẳng hạn `K / (K + S)`. Nếu dùng biến thể đó, phải đặt tên và báo cáo riêng; không so sánh trực tiếp với score có no-coverage mutant trong mẫu số.

### 3.1. Ví dụ tính score

Giả sử một lần chạy tạo ra 120 mutant:

| Phân loại | Số lượng | Xử lý |
|---|---:|---|
| Killed | 72 | Tính tử số và mẫu số |
| Survived | 18 | Tính mẫu số |
| No coverage | 10 | Tính mẫu số theo quy ước cổ điển, báo riêng |
| Equivalent đã xác nhận | 12 | Loại khỏi mẫu số |
| Non-viable | 8 | Loại khỏi mẫu số, báo riêng |
| **Tổng** | **120** | |

Trong 120 mutant thô, có 8 mutant non-viable nên `M = 112` mutant khả thi. Sau khi loại 12 mutant equivalent, mẫu số đủ điều kiện là `112 - 12 = 100`. Mutation score theo quy ước đã nêu là:

\[
\frac{72}{100} \times 100\% = 72\%
\]

Nếu dashboard chỉ tính trên mutant đã được tiếp cận, score sẽ là `72 / (72 + 18) = 80%`. Cả hai phép tính có thể hữu ích, nhưng trả lời hai câu hỏi khác nhau. Báo cáo phải nêu rõ công thức, không chỉ ghi “80% mutation score”.

### 3.2. Báo cáo cả số lượng và tỷ lệ

Không nên chỉ ghi phần trăm. Luôn kèm:

- Tổng mutant được tạo.
- Mutant non-viable hoặc không áp dụng.
- Mutant equivalent bị loại và lý do.
- Mutant killed.
- Mutant survived.
- Mutant no coverage.
- Mutant timeout hoặc inconclusive.
- Công thức và quy tắc mẫu số.

Tỷ lệ 90% trên 10 mutant không có cùng ý nghĩa với 90% trên 10.000 mutant. Số lượng và phạm vi giúp người đọc đánh giá mức tin cậy của con số.

## 4. Xác định phạm vi mutant được tính

Mutation score luôn phụ thuộc phạm vi phân tích. Trước khi chạy, hãy chốt các yếu tố sau.

### 4.1. Phạm vi mã nguồn

Ghi rõ:

- Module, package, thư mục hoặc component được phân tích.
- Phiên bản source, commit hoặc build.
- Ngôn ngữ và loại tệp được công cụ hỗ trợ.
- Các phần bị loại khỏi phân tích, chẳng hạn mã sinh tự động, thư viện bên thứ ba hoặc adapter không thuộc trách nhiệm nhóm.
- Quy tắc loại trừ và người phê duyệt.

Không loại một vùng mã chỉ vì score ở đó thấp hoặc khó kiểm thử. Mọi exclusion cần có lý do kỹ thuật hoặc phạm vi sở hữu rõ ràng, được ghi lại và duy trì nhất quán giữa các lần đo.

### 4.2. Phạm vi mutation operator

Mutation operator quyết định những loại thay đổi nào được tạo. Ví dụ:

| Nhóm operator | Thay đổi minh họa | Lỗi có thể mô phỏng |
|---|---|---|
| Điều kiện | Đảo true/false hoặc bỏ điều kiện | Nhánh phân quyền hoặc điều kiện nghiệp vụ sai |
| Toán tử quan hệ | `>=` thành `>` hoặc `<=` thành `<` | Lỗi tại giá trị biên |
| Toán tử số học | `+` thành `-`, `*` hoặc `/` | Sai công thức hoặc tính tiền |
| Giá trị hằng | Thay ngưỡng, hằng số hoặc mã trạng thái | Sai hạn mức hoặc cấu hình mặc định |
| Giá trị trả về | Thay true thành false hoặc trả về giá trị mặc định | Hàm báo kết quả sai |
| Lời gọi / câu lệnh | Xóa lời gọi hoặc bỏ cập nhật | Thiếu side effect hoặc cập nhật trạng thái |

Một operator có thể tạo nhiều mutant ở các vị trí khác nhau. Ghi lại tập operator và phiên bản công cụ để có thể so sánh các lần chạy.

### 4.3. Phạm vi test suite

Mutation score được tính trên một bộ test cụ thể. Ghi rõ bộ test gồm:

- Unit test, integration test, API test hoặc acceptance test nào.
- Các nhóm test có được chạy đồng thời hay không.
- Cấu hình, fixture, dữ liệu và môi trường thực thi.
- Test nào bị loại khỏi chiến dịch và lý do.
- Quy tắc dừng sớm khi một mutant đã bị kill.

Nếu chỉ chạy unit test của một module, không diễn giải kết quả như sức mạnh của toàn bộ test suite hệ thống. Nếu một test chỉ chạy trong pipeline riêng, hãy nêu rõ nó có nằm trong phạm vi score hay không.

### 4.4. Phạm vi dữ liệu đầu vào

Mutant được tạo trong mã, nhưng khả năng kill phụ thuộc dữ liệu mà test cung cấp. Vì vậy, báo cáo cần ghi phạm vi dữ liệu có thể tiếp cận:

- Các lớp tương đương và giá trị biên đã có test.
- Tổ hợp tham số hợp lệ và constraint áp dụng.
- Trạng thái ban đầu và chuỗi sự kiện.
- Actor, quyền và cấu hình tính năng.
- Dữ liệu fixture, seed hoặc corpus được sử dụng.
- Các nhánh dữ liệu không thể tạo trong môi trường hiện tại.

Không nên tuyên bố mutant đã được kiểm tra chỉ vì bộ test có nhiều dữ liệu. Cần xác định dữ liệu đó có thực sự đi tới vị trí mutant và quan sát được kết quả bị thay đổi hay không.

## 5. Phạm vi nào nên được đưa vào score?

Một chính sách phạm vi tốt cân bằng giữa khả năng so sánh và ý nghĩa nghiệp vụ. Có thể chia thành:

| Phạm vi | Ví dụ | Cách báo cáo |
|---|---|---|
| Core business logic | Tính phí, quyền, trạng thái đơn, thanh toán | Score chính của module hoặc release |
| Validation / boundary logic | Kiểm tra schema, hạn mức, giá trị biên | Score riêng nếu cần phân tích chất lượng validation |
| Adapter / integration code | Chuyển đổi request, gọi dịch vụ ngoài | Báo riêng nếu test phụ thuộc môi trường hoặc stub |
| Generated code | Mã sinh từ schema hoặc compiler | Thường loại nếu không thuộc logic do nhóm duy trì; ghi rõ exclusion |
| Third-party code | Thư viện bên ngoài | Thường không tính trong phạm vi sở hữu của module |
| Test utilities / scaffolding | Helper chỉ phục vụ test | Xác định theo chính sách; tránh làm sai ý nghĩa score của production code |

Không có một danh sách loại trừ đúng cho mọi dự án. Điều quan trọng là chính sách phải được xác định trước, có thể giải thích và giữ nhất quán. Nếu thay đổi phạm vi giữa hai lần đo, hãy báo cáo đây là thay đổi baseline; không trình bày chênh lệch score như cải thiện hoặc suy giảm chất lượng thuần túy.

## 6. Equivalent mutant và quyết định loại khỏi mẫu số

Equivalent mutant là mutant không làm thay đổi hành vi quan sát được trong miền đầu vào và môi trường được xem xét. Nó không thể bị kill bởi test hợp lệ vì chương trình gốc và mutant tương đương theo định nghĩa đó.

Ví dụ minh họa: một biểu thức được thay đổi nhưng điều kiện phía trước luôn khiến nhánh chứa biểu thức không thể được thực thi trong mọi trạng thái hợp lệ. Nếu điều này được chứng minh từ mô hình và hợp đồng, mutant có thể là equivalent trong phạm vi đó.

Tuy nhiên, việc chứng minh tương đương thường khó. Một mutant survived không tự động là equivalent. Trước khi loại, cần:

1. Xem vị trí và nội dung thay đổi.
2. Xác định miền đầu vào và trạng thái có thể tới.
3. Kiểm tra có test hoặc dữ liệu hợp lệ nào tạo khác biệt không.
4. Xem xét bất biến, constraint và luồng phụ thuộc.
5. Ghi bằng chứng, người review và lý do phân loại.

Nếu chưa chứng minh được, giữ mutant trong nhóm survived hoặc unresolved theo quy ước dự án. Không dùng nhãn equivalent để làm score tăng lên.

### 6.1. Phân biệt equivalent và không thể tới

Một mutant ở mã không được thực thi có thể là do test thiếu đường đi, do điều kiện setup sai hoặc do mã thực sự không thể tới. Đây là các nguyên nhân khác nhau. Hãy báo no coverage trước; chỉ phân loại equivalent khi có phân tích chứng minh hành vi không thể khác trong miền hợp lệ.

### 6.2. Ghi sổ mutant bị loại

Mỗi mutant bị loại khỏi mẫu số nên có:

- Mutant ID và vị trí mã.
- Operator và thay đổi được tạo.
- Phạm vi đầu vào và trạng thái đã xét.
- Lý do loại: equivalent, non-viable hoặc ngoài phạm vi.
- Bằng chứng hoặc liên kết review.
- Người xác nhận và ngày quyết định.

Sổ này giúp tránh việc loại cùng một mutant theo những lý do khác nhau giữa các lần chạy.

## 7. Survived mutant: phân tích và chuyển thành test

Survived mutant là nguồn thông tin quan trọng nhất để cải thiện test suite. Không nên thêm assertion tùy tiện chỉ để kill mutant; cần xác định quy tắc hoặc hành vi mà mutant làm thay đổi.

Quy trình phân tích:

1. Đọc diff của mutant để biết chính xác điều gì đã bị thay đổi.
2. Xác định requirement hoặc business rule liên quan.
3. Kiểm tra test hiện có có đi tới vị trí mutant không.
4. Nếu chưa đi tới, tìm dữ liệu, actor hoặc trạng thái cần thiết.
5. Nếu đã đi tới nhưng vẫn sống sót, xem assertion có kiểm tra hậu quả hay không.
6. Thiết kế test có đầu vào phân biệt chương trình gốc và mutant.
7. Chạy test trên cả baseline và mutant; xác nhận baseline pass và mutant fail vì đúng lý do.
8. Lưu test mới cùng requirement ID và bằng chứng.

### 7.1. Ví dụ mutant tại giá trị biên

Yêu cầu: thành viên được giảm giá khi tổng tiền từ 500.000 đồng trở lên.

Mã gốc:

```text
if (isMember && total >= 500000) {
    discount = 10%
} else {
    discount = 0%
}
```

Mutant:

```text
if (isMember && total > 500000) {
    discount = 10%
} else {
    discount = 0%
}
```

Nếu test chỉ dùng tổng tiền 600.000 đồng, cả mã gốc và mutant đều giảm giá nên mutant survived. Cần bổ sung test tại đúng ngưỡng:

| Test ID | isMember | total | Expected result theo yêu cầu | Khả năng phân biệt |
|---|---|---:|---|---|
| MUT-BOUND-01 | true | 499.999 | Không giảm | Không phân biệt mutant này |
| MUT-BOUND-02 | true | 500.000 | Giảm 10% | Kill mutant `>` |
| MUT-BOUND-03 | true | 500.001 | Giảm 10% | Không phân biệt mutant này |
| MUT-BOUND-04 | false | 500.000 | Không giảm | Kiểm tra điều kiện thành viên |

Test MUT-BOUND-02 phải kiểm tra số tiền giảm hoặc kết quả tính phí, không chỉ xác nhận API trả HTTP 200.

## 8. No coverage và cách xử lý

No coverage cho biết không có test nào tiếp cận vị trí mutant. Đây là tín hiệu về phạm vi test hoặc khả năng tiếp cận của mã.

Hãy kiểm tra:

- Có test cho chức năng chứa vị trí đó không?
- Tiền điều kiện, actor và trạng thái đã được chuẩn bị chưa?
- Dữ liệu có thuộc lớp tương đương hoặc nhánh điều kiện cần thiết không?
- Mã có bị che bởi feature flag, cấu hình hoặc môi trường không?
- Vị trí đó có thuộc mã chết hoặc mã không được dùng trong phạm vi release không?

Nếu chức năng nằm trong phạm vi và có thể được gọi, hãy bổ sung test hộp đen hoặc test phù hợp để đi tới nó. Nếu mã thực sự không thể tới, điều tra thiết kế hoặc loại bỏ mã theo quy trình thay đổi; không đánh dấu equivalent chỉ để bỏ qua no coverage.

Trong score cổ điển, mutant no coverage vẫn không bị kill và tiếp tục làm giảm score. Nếu dashboard dùng một chỉ số khác chỉ trên mutant đã được tiếp cận, phải báo riêng chỉ số đó cùng tỷ lệ no coverage để người đọc không hiểu nhầm.

## 9. Timeout, lỗi hạ tầng và test không ổn định

Một mutant có thể làm chương trình chạy vô hạn hoặc chậm hơn. Nếu test có timeout được xác định rõ và mutant gây timeout trong khi baseline hoàn thành, đó có thể là một kill hợp lệ. Nhưng nếu chính máy chạy mutation bị quá tải, dịch vụ test bị gián đoạn hoặc baseline cũng timeout, không đủ bằng chứng để kết luận mutant bị kill.

Phân biệt:

- **Behavioral timeout:** mutant làm target vi phạm giới hạn thời gian đã quy định, baseline không vi phạm; có thể tính killed nếu test ổn định phát hiện.
- **Runner/infrastructure timeout:** công cụ không hoàn thành phân tích do tài nguyên hoặc môi trường; đánh dấu inconclusive và chạy lại.
- **Flaky failure:** test lúc pass lúc fail trên cùng baseline; điều tra tính không ổn định trước khi tin kết quả kill.
- **Expected exception:** exception được hợp đồng cho phép không nên tự động coi là kill; test phải xác minh đúng loại và ngữ cảnh lỗi.

Luôn chạy baseline test suite trước hoặc trong cùng chiến dịch để xác nhận bộ test ổn định. Mutant không được xem là killed chỉ vì một test vốn đã fail trên chương trình gốc.

## 10. Đọc mutation score cùng các chỉ số khác

Mutation score không thay thế các phép đo khác. Nên đọc cùng:

- Statement, branch hoặc condition coverage để biết mã có được tiếp cận không.
- Requirement coverage để biết quy tắc nghiệp vụ có test hay chưa.
- Boundary và equivalence-class coverage để đánh giá dữ liệu đầu vào.
- State/transition coverage nếu hành vi phụ thuộc trạng thái.
- Số lượng survived và no-coverage mutant theo module hoặc operator.
- Số mutant equivalent, non-viable và ngoài phạm vi.

Line/branch coverage cao nhưng mutation score thấp thường gợi ý test có chạy mã nhưng assertion chưa đủ mạnh hoặc thiếu dữ liệu phân biệt. Mutation score cao nhưng requirement coverage thấp có thể cho thấy nhóm đang kiểm tra tốt phần mã đã chọn nhưng còn yêu cầu chưa được mô hình hóa hoặc chưa triển khai.

### 10.1. Phân tích theo operator

Nhóm mutant theo loại operator để nhận ra điểm yếu:

| Operator | Nếu thường xuyên survived, hãy xem xét |
|---|---|
| Boundary/relational | Thiếu test tại đúng ngưỡng hoặc hai phía ngưỡng |
| Boolean/condition | Thiếu tổ hợp điều kiện hoặc assertion cho nhánh từ chối |
| Arithmetic | Thiếu kiểm tra giá trị tính toán, làm tròn hoặc quan hệ số học |
| Return value | Test không xác minh kết quả trả về hoặc trạng thái tiếp theo |
| Void call/removal | Thiếu kiểm tra side effect, sự kiện hoặc tương tác phụ thuộc |
| Constant replacement | Thiếu test cho hạn mức, cấu hình hoặc giá trị mặc định |

Đây là gợi ý điều tra, không phải kết luận tự động. Cần xem từng mutant và yêu cầu cụ thể.

## 11. Ngưỡng mutation score và cách đặt mục tiêu

Không có một ngưỡng score duy nhất phù hợp với mọi module. Mục tiêu phụ thuộc vào:

- Mức độ quan trọng và hậu quả khi lỗi xảy ra.
- Độ trưởng thành của test suite và codebase.
- Chất lượng, phạm vi và độ phù hợp của mutation operator.
- Tỷ lệ equivalent hoặc non-viable mutant.
- Chi phí chạy và phân tích mutant.
- Khả năng kiểm thử các thành phần phụ thuộc bên ngoài.

Không nên đặt mục tiêu phần trăm rồi loại bỏ mutant khó xử lý để đạt ngưỡng. Có thể đặt mục tiêu theo nhiều lớp:

- Module nghiệp vụ trọng yếu có ngưỡng riêng và review survived mutant bắt buộc.
- Module ít rủi ro theo dõi xu hướng qua các release.
- Các operator quan trọng như boundary, condition và side effect có mục tiêu riêng.
- No coverage ở mã quan trọng cần có kế hoạch xử lý hoặc chấp thuận rủi ro.

Nếu dự án dùng ngưỡng, ghi rõ công thức, scope, phiên bản công cụ và chính sách loại trừ đi kèm. Một score chỉ có thể so sánh khi các điều kiện đo đủ tương đồng.

## 12. Ví dụ báo cáo mutation score có phạm vi rõ

Một báo cáo tốt có thể trình bày:

| Trường | Giá trị minh họa |
|---|---|
| Module | Order Pricing |
| Source baseline | Commit `a31c9f2` |
| Test suite | Unit + service-level tests, suite `pricing-regression-04` |
| Mutation tool | `mutation-tool` phiên bản `x.y` |
| Operator set | Boundary, condition, arithmetic, return value |
| Source scope | `pricing/discount` và `pricing/total`; loại trừ mã sinh tự động theo chính sách |
| Input data scope | Guest/member, dưới/tại/trên ngưỡng, coupon hợp lệ/hết hạn |
| Generated mutants (raw) | 120 |
| Viable mutants (`M`) | 112 |
| Killed | 72 |
| Survived | 18 |
| No coverage | 10 |
| Equivalent | 12, có review |
| Non-viable | 8 |
| Score formula | `72 / (112 - 12) = 72%` |

Kèm theo bảng tổng hợp, báo cáo nên liệt kê các survived mutant quan trọng, no-coverage ở mã nghiệp vụ, equivalent mutant đã loại và hành động tiếp theo. Không cần đưa toàn bộ log dài vào phần tóm tắt, nhưng phải lưu artifact chi tiết để truy vết.

## 13. Truy vết mutant tới yêu cầu và test case

Mỗi mutant có thể liên kết với một phần tử mã, operator, yêu cầu và test liên quan. Khi mutant survived, nhóm cần xác định test nào nên phát hiện sai lệch.

| Trường truy vết | Nội dung |
|---|---|
| Mutant ID | Định danh duy nhất từ công cụ hoặc hệ thống quản lý |
| Source location | File, hàm, dòng hoặc định danh phần tử mã |
| Mutation operator | Loại thay đổi được tạo |
| Original / mutated expression | Biểu thức trước và sau mutation |
| Requirement ID | Quy tắc hoặc tiêu chí chấp nhận liên quan |
| Test IDs | Test đã chạy, kill hoặc cần bổ sung |
| Input class / boundary | Lớp dữ liệu hoặc ngưỡng có thể phân biệt mutant |
| Mutant status | Killed, survived, no coverage, equivalent, non-viable hoặc inconclusive |
| Exclusion rationale | Lý do và bằng chứng nếu bị loại khỏi mẫu số |
| Follow-up | Test mới, sửa assertion, điều tra mã hoặc chấp thuận rủi ro |

Chuỗi truy vết này giúp chuyển mutation testing từ một tỷ lệ tổng hợp thành hành động thiết kế test cụ thể. Ví dụ, mutant đổi `>=` thành `>` liên kết tới yêu cầu ngưỡng, test giá trị đúng ngưỡng và expected result giảm giá.

## 14. Quy trình chạy và đánh giá mutation testing

1. **Chốt baseline:** xác định commit, build, test suite, cấu hình và dữ liệu.
2. **Xác nhận test baseline:** chạy test trên chương trình gốc và xử lý test fail hoặc flaky trước.
3. **Chốt phạm vi:** chọn module, package, operator, test suite và exclusions.
4. **Tạo mutant:** chạy công cụ với phiên bản và cấu hình được ghi nhận.
5. **Chạy test trên mutant:** lưu trạng thái, test nào phát hiện và bằng chứng.
6. **Phân loại:** killed, survived, no coverage, equivalent, non-viable hoặc inconclusive.
7. **Review mutant bị loại:** lưu lý do và bằng chứng, không loại chỉ vì khó kill.
8. **Tính score:** dùng công thức đã công bố và kèm raw counts.
9. **Phân tích survived/no coverage:** truy vết tới yêu cầu, dữ liệu và assertion cần bổ sung.
10. **Cập nhật regression suite:** thêm test có expected result rõ và chạy lại baseline.
11. **Lưu báo cáo:** giữ source hash, tool version, operator set, test suite, dữ liệu và manifest.

### 14.1. Checklist trước khi công bố score

- Đã xác định commit và phạm vi mã được mutation chưa?
- Đã ghi tập mutation operator và phiên bản công cụ chưa?
- Test baseline có pass và ổn định không?
- Đã xác định test suite và dữ liệu thực sự được chạy chưa?
- Killed, survived và no coverage có được phân loại riêng không?
- Equivalent mutant có bằng chứng và review không?
- Non-viable, timeout và inconclusive có được xử lý minh bạch không?
- Công thức tử số/mẫu số có được ghi rõ không?
- Có công bố raw counts cùng phần trăm không?
- Exclusions có lý do và được áp dụng nhất quán không?
- Survived mutant quan trọng có kế hoạch xử lý không?
- Score có được đọc cùng requirement coverage và các chỉ số khác không?

## 15. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ công bố phần trăm | Không biết số mutant và mẫu số | Báo raw counts, công thức và scope |
| Loại mọi mutant survived khó kill | Score tăng giả tạo | Chỉ loại equivalent/non-viable/ngoài scope theo chính sách và bằng chứng |
| Coi no coverage là equivalent | Che giấu thiếu đường test | Báo no coverage riêng và phân tích khả năng tiếp cận |
| Coi test đi qua dòng là đã kill | Đánh giá quá cao assertion | Yêu cầu test phát hiện khác biệt quan sát được |
| So sánh score khác công thức | Kết luận sai về chất lượng | Dùng cùng quy ước hoặc ghi rõ khác biệt |
| Thay scope giữa các lần đo mà không ghi | Xu hướng score không còn ý nghĩa | Version hóa scope và exclusions |
| Bỏ qua test flaky | Mutant có thể bị kill giả | Xác nhận baseline và chạy lại kết quả không ổn định |
| Tạo test chỉ để kill mutant | Test không phản ánh yêu cầu | Truy vết mutant tới quy tắc và expected result |
| Dùng score thay cho requirement coverage | Bỏ sót yêu cầu chưa được kiểm tra | Theo dõi đồng thời các chỉ số chất lượng test |

## 16. Kết luận

Mutation score đo tỷ lệ mutant hợp lệ bị bộ test phát hiện trong một phạm vi đã xác định. Để score có ý nghĩa, nhóm phải công bố tử số, mẫu số, cách xử lý equivalent và non-viable mutant, tình trạng no coverage, phạm vi mã, operator, test suite và dữ liệu được sử dụng.

Survived mutant và no-coverage mutant là đầu mối để cải thiện test: một nhóm cho thấy test chưa phân biệt được hành vi, nhóm kia cho thấy test chưa tiếp cận được vị trí cần kiểm tra. Equivalent mutant chỉ nên được loại khi có bằng chứng; thay đổi phạm vi phải được ghi nhận; và phần trăm luôn cần đi cùng số lượng cũng như phân tích theo rủi ro. Khi mỗi mutant được truy vết tới yêu cầu, dữ liệu và test case, mutation testing trở thành công cụ cụ thể để tăng sức mạnh phát hiện lỗi của bộ test.
