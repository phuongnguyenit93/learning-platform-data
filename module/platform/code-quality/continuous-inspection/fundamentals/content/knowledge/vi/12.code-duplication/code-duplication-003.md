# Tỷ lệ trùng lặp và phạm vi mẫu số

Tỷ lệ trùng lặp (duplication percentage hoặc duplication density) cho biết phần mã bị công cụ nhận diện là trùng lặp chiếm bao nhiêu trong tổng số dòng mã được đưa vào phép đo. Con số này chỉ có ý nghĩa khi biết rõ **tử số đang đếm những dòng nào, mẫu số gồm những dòng nào và phép đo áp dụng cho phạm vi nào**.

Ví dụ, báo cáo ghi duplication 4% chưa đủ để kết luận chất lượng mã tốt hay xấu. Cần biết 4% được tính trên mã mới của pull request, kỳ mã mới của nhánh hay toàn bộ dự án; các file sinh tự động có được loại trừ không; và công cụ đếm một khối lặp theo quy tắc nào.

Trong Continuous Inspection, hiểu đúng mẫu số giúp nhóm so sánh kết quả công bằng, đặt Quality Gate phù hợp và tránh kết luận sai khi cấu hình phạm vi phân tích thay đổi.

## 1. Tỷ lệ trùng lặp được tính như thế nào?

Một mô hình khái quát thường dùng là:

`Duplication percentage = Duplicated lines / Eligible lines × 100%`

Trong đó:

- **Duplicated lines (tử số):** số dòng được công cụ xác định là thuộc các đoạn mã trùng lặp theo quy tắc phát hiện của nó.
- **Eligible lines (mẫu số):** tổng số dòng mã đủ điều kiện được đưa vào phép đo trong phạm vi đã chọn.
- **Phạm vi (scope):** tập mã mà metric được tính, chẳng hạn mã mới, pull request, một module hoặc toàn bộ dự án.

Đây là mô hình để hiểu tỷ lệ. Cách đếm chính xác, cách làm tròn và quy tắc loại trừ dòng phụ thuộc công cụ phân tích. Một số công cụ có metric riêng cho số dòng trùng lặp, số khối trùng lặp và tỷ lệ trùng lặp; không nên giả định mọi nền tảng đều dùng cùng thuật toán hoặc mẫu số.

### Ví dụ tính đơn giản

Giả sử một module có 500 dòng mã đủ điều kiện. Công cụ báo 20 dòng thuộc các đoạn trùng lặp:

`20 / 500 × 100% = 4%`

Tỷ lệ trùng lặp của phạm vi đó là 4%.

Nếu nhóm loại trừ 100 dòng mã sinh tự động và sau khi phân tích lại còn 18 dòng trùng lặp trên 400 dòng đủ điều kiện, tỷ lệ mới là:

`18 / 400 × 100% = 4,5%`

Tỷ lệ tăng từ 4% lên 4,5% dù số dòng trùng lặp giảm từ 20 xuống 18. Nguyên nhân là mẫu số đã giảm nhiều hơn tử số. Đây là lý do phải xem cả tử số, mẫu số và cấu hình phạm vi, thay vì chỉ nhìn phần trăm.

## 2. Tử số: công cụ đếm những dòng nào là trùng lặp?

Tử số thường dựa trên các đoạn mã (duplicate blocks) mà công cụ xác định có cấu trúc hoặc nội dung tương tự. Khi một đoạn mã đủ điều kiện được tìm thấy ở nhiều vị trí, công cụ ghi nhận các dòng liên quan theo quy tắc của nó.

Cần phân biệt ba đại lượng:

- **Duplicated blocks:** số khối hoặc nhóm đoạn mã bị nhận diện là lặp.
- **Duplicated lines:** số dòng mã được tính là thuộc các khối lặp.
- **Duplication percentage:** tỷ lệ duplicated lines trên mẫu số đủ điều kiện.

Ba đại lượng có liên quan nhưng không thể thay thế nhau. Một khối lặp có thể dài vài dòng hoặc nhiều dòng; hai dự án có cùng số khối lặp vẫn có thể có số dòng trùng lặp và tỷ lệ rất khác nhau.

### Cách nhận diện đoạn mã trùng lặp

Công cụ có thể chuẩn hóa hoặc bỏ qua một số khác biệt trước khi so sánh, ví dụ khoảng trắng, định dạng, chú thích hoặc tên định danh. Một số công cụ dùng token, cấu trúc cú pháp hoặc ngưỡng số dòng/token liên tiếp để quyết định một đoạn có đủ điều kiện được coi là duplicate hay không.

Vì vậy, hai đoạn mã có thể:

- Giống hệt nhau về nội dung.
- Giống cấu trúc nhưng khác tên biến hoặc literal.
- Có phần logic tương tự nhưng khác một số câu lệnh.
- Không được nhận diện là trùng lặp vì đoạn giống nhau quá ngắn hoặc không đạt ngưỡng công cụ.

Các công cụ có thể dùng những quy tắc khác nhau cho từng ngôn ngữ. Khi đọc báo cáo, hãy xem tài liệu về cách phát hiện duplicate blocks, ngưỡng tối thiểu và cách tính duplicated lines.

### Ví dụ hai đoạn mã tương tự

```java
public BigDecimal calculateMemberDiscount(BigDecimal total) {
    if (total.compareTo(new BigDecimal("500000")) >= 0) {
        return total.multiply(new BigDecimal("0.10"));
    }
    return BigDecimal.ZERO;
}
```

```java
public BigDecimal calculatePartnerDiscount(BigDecimal total) {
    if (total.compareTo(new BigDecimal("500000")) >= 0) {
        return total.multiply(new BigDecimal("0.10"));
    }
    return BigDecimal.ZERO;
}
```

Hai phương thức có cấu trúc gần như giống nhau. Nếu cả hai biểu diễn cùng một quy tắc chiết khấu, việc sao chép có thể khiến nhóm phải sửa nhiều nơi khi quy tắc thay đổi. Nếu chúng thuộc hai chính sách nghiệp vụ khác nhau, việc gộp thành một abstraction cần được cân nhắc để tránh liên kết sai trách nhiệm.

Công cụ phát hiện sự giống nhau; quyết định có nên tái cấu trúc hay không vẫn cần review ngữ cảnh nghiệp vụ.

## 3. Mẫu số: những dòng nào đủ điều kiện được tính?

Mẫu số thường là tổng số dòng mã thuộc phạm vi phân tích và đáp ứng quy tắc tính của công cụ. Không phải mọi dòng trong repository đều nhất thiết được đưa vào.

Các dòng hoặc file có thể bị loại trừ vì:

- Là file sinh tự động (generated code).
- Thuộc thư viện bên thứ ba hoặc thư mục vendor.
- Là mã build output, file minified hoặc artifact.
- Nằm trong thư mục hoặc file được cấu hình exclusion.
- Không thuộc loại ngôn ngữ hoặc loại file mà công cụ hỗ trợ.
- Không đáp ứng quy tắc tính dòng của công cụ, chẳng hạn dòng trống hoặc chú thích trong một số cách đo.

Cách loại trừ cụ thể khác nhau giữa công cụ. Không nên mặc định rằng dòng trống, comment hay mọi file test đều bị loại. Hãy kiểm tra cấu hình và báo cáo file-level để biết chính xác mẫu số được tạo từ đâu.

### Ví dụ mẫu số thay đổi

Giả sử repository có:

| Nhóm file | Số dòng | Được tính? |
|---|---:|---|
| Mã ứng dụng | 700 | Có |
| Mã sinh tự động | 200 | Bị loại trừ theo cấu hình |
| Thư viện vendor | 100 | Bị loại trừ theo cấu hình |
| Tổng số dòng vật lý | 1.000 | Không phải mẫu số cuối cùng |

Nếu chỉ 700 dòng mã ứng dụng đủ điều kiện được đo, mẫu số là 700 chứ không phải 1.000. Nếu công cụ báo 35 dòng trùng lặp trong phạm vi đó, tỷ lệ là 5%.

`35 / 700 × 100% = 5%`

Khi so sánh hai lần phân tích, nếu một lần tính cả mã sinh tự động còn lần kia loại trừ nó, tỷ lệ không còn cùng cơ sở. Kết quả thay đổi có thể đến từ cấu hình chứ không phải thay đổi trong chất lượng mã ứng dụng.

## 4. Phạm vi đo: mã mới, pull request hay toàn bộ dự án?

Cùng một repository có thể có nhiều tỷ lệ duplication vì mỗi báo cáo đo một tập mã khác nhau.

| Phạm vi | Mẫu số đại diện cho | Mục đích |
|---|---|---|
| Pull request | Dòng mã đủ điều kiện trong phần thay đổi của PR | Đánh giá phần mã đang chờ merge |
| New Code Period | Dòng mã đủ điều kiện được xem là mới kể từ baseline hoặc trong kỳ đã cấu hình | Theo dõi chất lượng thay đổi tích lũy trên nhánh |
| Module / project component | Dòng mã đủ điều kiện trong module hoặc thành phần được chọn | Xác định khu vực có duplication cao |
| Overall project | Dòng mã đủ điều kiện trong toàn dự án hoặc nhánh | Theo dõi hiện trạng và xu hướng chung |

Phạm vi đo phải khớp với câu hỏi cần trả lời. Nếu nhóm muốn ngăn PR mới tạo thêm mã trùng lặp, hãy xem metric trên mã mới hoặc phần thay đổi theo khả năng công cụ. Nếu muốn hiểu nợ kỹ thuật đang tồn tại, hãy xem toàn bộ dự án.

### Phạm vi đo khác với phạm vi tìm đoạn tương tự

Một điểm quan trọng là **tập dòng dùng làm mẫu số** và **tập mã mà công cụ tìm kiếm đoạn tương tự** không nhất thiết giống nhau.

Ví dụ, một PR thêm đoạn mã mới giống một đoạn đã tồn tại trong file cũ:

- Phạm vi đo của PR có thể chỉ tính dòng mới trong PR.
- Công cụ có thể so sánh đoạn mới với cả repository để tìm đoạn tương tự.
- Phần được tính vào duplicated lines của PR phụ thuộc quy tắc gán phát hiện của công cụ.

Điều này giúp phát hiện việc sao chép logic cũ vào mã mới mà không nhất thiết tính toàn bộ dòng mã cũ vào mẫu số PR. Tuy nhiên, cách xử lý cụ thể phải được xác minh trong công cụ đang dùng; không nên suy ra chỉ từ tên metric.

## 5. So sánh tỷ lệ duplication giữa các phạm vi

Giả sử một dự án có 10.000 dòng đủ điều kiện, trong đó 600 dòng được tính là trùng lặp:

`600 / 10.000 × 100% = 6%`

Một PR mới có 200 dòng đủ điều kiện, trong đó 20 dòng bị nhận diện trùng lặp theo phép đo của PR:

`20 / 200 × 100% = 10%`

Hai tỷ lệ trả lời hai câu hỏi khác nhau:

- 6% mô tả mức trùng lặp của toàn dự án.
- 10% mô tả mức trùng lặp trong phạm vi PR theo cách công cụ tính.

PR có tỷ lệ cao hơn dự án nhưng chỉ thêm 20 dòng trùng lặp. Điều đó không có nghĩa PR tạo ra 10% duplication của toàn dự án. Nếu hợp nhất PR, tỷ lệ toàn dự án mới cần được tính lại trên tập mã và quy tắc đếm sau merge.

### Ví dụ mã mới và mã cũ

Một dự án có 8.000 dòng mã cũ đủ điều kiện và 2.000 dòng mã mới trong kỳ:

| Phạm vi | Eligible lines | Duplicated lines | Duplication |
|---|---:|---:|---:|
| Mã cũ | 8.000 | 560 | 7% |
| Mã mới | 2.000 | 80 | 4% |
| Toàn dự án | 10.000 | 640 | 6,4% |

Nhóm có thể nhận thấy mã mới đang có tỷ lệ thấp hơn mã cũ. Đây là dấu hiệu tích cực, nhưng vẫn cần xem các đoạn trùng lặp cụ thể và liệu chúng có tạo rủi ro bảo trì hay không.

Không thể lấy trung bình đơn giản 7% và 4% để ra tỷ lệ toàn dự án. Tỷ lệ tổng hợp phải dùng tổng duplicated lines chia cho tổng eligible lines:

`(560 + 80) / (8.000 + 2.000) × 100% = 6,4%`

## 6. Các yếu tố làm thay đổi tỷ lệ mà không nhất thiết có thay đổi logic

Duplication percentage có thể tăng hoặc giảm do nhiều yếu tố:

| Yếu tố | Tác động có thể xảy ra |
|---|---|
| Thêm file mã mới không trùng lặp | Mẫu số tăng; tỷ lệ có thể giảm dù số dòng duplicate giữ nguyên |
| Xóa file có nhiều đoạn lặp | Tử số và mẫu số giảm; tỷ lệ có thể tăng hoặc giảm |
| Thay đổi exclusion | Mẫu số và cả tử số có thể thay đổi |
| Đổi ngưỡng block/token | Công cụ nhận diện nhiều hoặc ít đoạn hơn |
| Thay đổi phiên bản scanner hoặc thuật toán | Kết quả nhận diện có thể khác |
| Chuyển mã sang module khác | Tỷ lệ ở từng module thay đổi theo scope |
| Thêm mã sinh tự động hoặc vendor | Có thể làm thay đổi mẫu số nếu các file này được tính |
| Thay đổi baseline New Code Period | Tập mã mới được đo thay đổi |

Vì vậy, khi tỷ lệ biến động bất thường, hãy kiểm tra cả số dòng trùng lặp, số dòng đủ điều kiện, danh sách file, exclusion, phiên bản scanner và baseline.

## 7. Những cách diễn giải sai thường gặp

- **Chỉ nhìn phần trăm:** 5% trên 100 dòng và 5% trên 100.000 dòng có quy mô vấn đề khác nhau. Cần xem cả tử số và mẫu số.
- **Cho rằng tỷ lệ giảm luôn là tốt:** Mẫu số tăng do thêm nhiều mã không lặp có thể làm tỷ lệ giảm trong khi các đoạn lặp cũ vẫn còn nguyên.
- **So sánh hai báo cáo khác scope:** PR, mã mới và toàn dự án không dùng cùng tập dòng.
- **Coi mọi đoạn giống nhau đều là thiết kế xấu:** Một số đoạn lặp là có chủ ý hoặc giúp tách biệt chính sách nghiệp vụ.
- **Loại trừ file để làm đẹp số liệu:** Exclusion rộng có thể che giấu vấn đề và làm mất khả năng so sánh.
- **Giả định mọi công cụ đếm giống nhau:** Thuật toán, ngưỡng block và cách tính dòng có thể khác.
- **Dùng số block thay cho số dòng:** Một vài block dài có thể ảnh hưởng nhiều dòng hơn nhiều block ngắn.

Một báo cáo tốt nên cho phép truy ngược từ tỷ lệ tới file, block, số dòng được tính và cấu hình phân tích. Nếu chỉ có một con số tổng hợp, nhóm chưa có đủ bằng chứng để quyết định refactor ở đâu.

## 8. Dùng duplication trong Quality Gate

Quality Gate có thể đặt điều kiện cho duplication trên mã mới để ngăn thay đổi tiếp tục đưa thêm đoạn lặp vào hệ thống.

Ví dụ minh họa:

| Thành phần | Điều kiện |
|---|---|
| Metric | New code duplication percentage |
| Toán tử thất bại | Lớn hơn |
| Ngưỡng | 3% |
| Phạm vi | Mã mới của PR hoặc kỳ mã mới của nhánh |
| Ý nghĩa | Gate thất bại khi tỷ lệ dòng trùng lặp vượt 3% |

Ngưỡng 3% chỉ là ví dụ. Nhóm cần hiệu chỉnh theo đặc thù ngôn ngữ, loại dự án và cách công cụ tính duplication.

Trước khi áp dụng gate, hãy xác minh:

- Tử số đếm dòng thuộc block theo quy tắc nào.
- Mẫu số gồm những file và loại dòng nào.
- Scope là PR, New Code Period hay overall code.
- Công cụ có so sánh mã mới với mã cũ hay chỉ trong phần mã mới.
- Exclusion có nhất quán giữa các lần chạy không.
- Dữ liệu thiếu hoặc phạm vi không đủ có trạng thái riêng hay bị coi là 0.

Một gate trên mã mới giúp ngăn nợ kỹ thuật mới tích lũy. Báo cáo overall vẫn cần thiết để xác định các vùng mã cũ có duplication cao và lên kế hoạch cải thiện.

## 9. Xử lý khi tỷ lệ thay đổi bất thường

Khi duplication tăng hoặc giảm đột ngột, không nên lập tức kết luận nhóm vừa viết mã tốt hơn hoặc kém hơn. Hãy điều tra theo thứ tự:

1. Xác nhận hai báo cáo dùng cùng phạm vi: PR, New Code Period, module hay overall.
2. So sánh duplicated lines và eligible lines, không chỉ phần trăm.
3. Kiểm tra danh sách file được tính và file bị loại trừ.
4. Xác nhận baseline, nhánh tham chiếu và commit SHA.
5. Kiểm tra phiên bản scanner, cấu hình và ngưỡng phát hiện block.
6. Mở các duplicate blocks để xác định chúng có cùng ý nghĩa nghiệp vụ hay không.
7. Sau khi thay đổi mã hoặc cấu hình, chạy lại phân tích trên cùng cơ sở và lưu lý do thay đổi.

Ví dụ, duplication giảm từ 6% xuống 4% sau khi thêm 5.000 dòng mã mới không trùng lặp. Nếu số duplicated lines vẫn là 600, tỷ lệ giảm chỉ do mẫu số tăng. Nhóm chưa thực sự loại bỏ đoạn mã trùng lặp nào.

Ngược lại, nếu tỷ lệ tăng sau khi loại trừ mã sinh tự động, có thể phép đo đã tập trung hơn vào mã do nhóm trực tiếp bảo trì. Cần đọc số liệu và cấu hình trước khi đánh giá xu hướng.

## 10. Cải thiện duplication theo bằng chứng

Khi đã xác định các đoạn trùng lặp, nhóm nên đánh giá ý nghĩa của chúng trước khi refactor.

Có thể đặt các câu hỏi:

- Hai đoạn có thực hiện cùng một quy tắc nghiệp vụ không?
- Chúng có thường thay đổi cùng nhau không?
- Nếu một đoạn được sửa, đoạn còn lại có cần sửa tương ứng không?
- Có thể tạo hàm hoặc module dùng chung mà không trộn hai chính sách độc lập không?
- Việc trích xuất có làm tăng coupling hoặc tạo abstraction quá tổng quát không?
- Có test đủ để bảo vệ hành vi trước và sau refactor không?

Các hướng xử lý thường gặp:

- Trích xuất logic chung thành hàm hoặc module khi trách nhiệm thực sự giống nhau.
- Dùng cấu hình hoặc bảng dữ liệu thay cho các đoạn điều kiện lặp nếu cách đó làm quy tắc rõ hơn.
- Tách phần biến đổi chung khỏi phần chính sách riêng.
- Giữ lại duplication có chủ ý khi hai luồng cần độc lập vì lý do nghiệp vụ hoặc vận hành, nhưng ghi nhận lý do khi cần.
- Ưu tiên các block lặp trong mã mới và khu vực thường xuyên thay đổi.

Sau refactor, chạy test và phân tích lại. Xác nhận cả duplicated lines, eligible lines và tỷ lệ trong cùng scope. Một tỷ lệ đẹp hơn nhưng mã khó hiểu hơn không phải là cải thiện chất lượng.

## 11. Checklist đọc tỷ lệ trùng lặp

- [ ] Đã biết metric đang xem là duplicated lines, duplicated blocks hay duplication percentage.
- [ ] Đã xác định tử số và quy tắc đếm block của công cụ.
- [ ] Đã biết mẫu số gồm những dòng và file nào.
- [ ] Đã xác định scope là PR, New Code Period, module hay toàn dự án.
- [ ] Đã phân biệt scope đo với phạm vi tìm kiếm đoạn mã tương tự.
- [ ] Các file generated, vendor, build output và exclusion được quản lý rõ ràng.
- [ ] Khi so sánh hai báo cáo, cấu hình và baseline có cùng cơ sở.
- [ ] Đã xem số dòng tuyệt đối cùng tỷ lệ phần trăm.
- [ ] Các duplicate blocks được review theo ngữ cảnh nghiệp vụ trước khi refactor.
- [ ] Quality Gate dùng đúng metric, ngưỡng và phạm vi.
- [ ] Sau khi sửa hoặc đổi cấu hình, phân tích lại và lưu dấu vết thay đổi.

## Kết luận

Tỷ lệ trùng lặp là tỷ lệ giữa số dòng được công cụ xác định thuộc các đoạn mã trùng lặp và tổng số dòng đủ điều kiện trong phạm vi đo. Tử số phụ thuộc cách nhận diện và đếm duplicate blocks; mẫu số phụ thuộc loại file, dòng được tính, exclusion và scope như pull request, New Code Period hoặc toàn dự án.

Để đọc đúng duplication, nhóm cần xem cả duplicated lines, eligible lines, phần trăm, baseline và cấu hình phân tích. Khi các lần đo có cùng cơ sở, tỷ lệ mới giúp theo dõi xu hướng đáng tin cậy và hỗ trợ quyết định refactor. Kết hợp metric với review các đoạn mã cụ thể giúp giảm lặp mà vẫn giữ thiết kế dễ hiểu, đúng trách nhiệm nghiệp vụ và dễ bảo trì.

