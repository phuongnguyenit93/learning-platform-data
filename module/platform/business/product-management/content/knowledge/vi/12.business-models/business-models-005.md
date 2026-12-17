# Hiểu doanh thu, biên lợi nhuận, dòng tiền và tác động của tăng trưởng

> **Trọng tâm bài học:** Phân biệt doanh thu được ghi nhận, lợi nhuận sau từng nhóm chi phí và tiền thực thu để đánh giá một kế hoạch tăng trưởng. **Nguyên tắc cốt lõi:** Chỉ đề xuất mở rộng khi đã nối được giá trị người dùng với phần đóng góp, chất lượng khách hàng và lịch thu chi; một tỷ lệ biên đẹp không thay thế được phép kiểm tra khả năng chi trả.

## Mục tiêu học tập

- Phân biệt doanh thu, tiền thu, giá trị hợp đồng, GMV và doanh thu định kỳ theo đúng kỳ đo.
- Tính lợi nhuận gộp, lợi nhuận hoạt động, biên lợi nhuận và phần đóng góp từ bảng dữ kiện sản phẩm.
- Đối soát lợi nhuận với dòng tiền trong mô hình có khoản phải thu, nêu rõ những khoản được loại trừ.
- Tính lại điểm hòa vốn khi thay đổi giá, chi phí biến đổi hoặc nấc năng lực vận hành.
- Thiết kế bản ghi quyết định tăng trưởng có căn cứ, nhánh ngoại lệ và điều kiện kiểm chứng trước khi duyệt ngân sách.

Một sản phẩm có thể tăng doanh thu, có lãi trên báo cáo nhưng vẫn thiếu tiền để trả lương. Một sản phẩm khác có thể thu được rất nhiều tiền trong tháng ra mắt nhưng chưa tạo ra lợi nhuận tương ứng. Đối với Product Manager (PM), phân biệt những tình huống này giúp tránh ưu tiên tính năng chỉ vì chúng làm một chỉ số trông đẹp hơn.

Trong chương **Mô hình kinh doanh** của module **PRODUCT_MANAGEMENT**, bài học này nối giá trị người dùng với khả năng vận hành một sản phẩm bền vững. Khi xác định vấn đề, kiểm chứng giả thuyết, định vị sản phẩm, chọn tính năng, lập lộ trình hoặc tổ chức ra mắt, PM cần hỏi đồng thời: ai trả tiền, sản phẩm giữ lại bao nhiêu giá trị sau chi phí, và tiền thực sự về khi nào?

Các ví dụ dưới đây là tình huống giả định để học cách ra quyết định sản phẩm. Số tiền dùng **triệu đồng**, trừ khi ghi khác; không bao gồm VAT, thuế thu nhập, lãi vay hay những khoản khác nếu chưa được nêu. Cách ghi nhận và phân loại thực tế cần được thống nhất với bộ phận tài chính theo hợp đồng và chính sách kế toán của doanh nghiệp.

## 1. Ba câu hỏi khác nhau về sức khỏe kinh doanh

| Góc nhìn | Câu hỏi cần trả lời | Đại lượng điển hình | Điều không thể kết luận chỉ từ đại lượng đó |
|---|---|---|---|
| Doanh thu | Giá trị bán hàng hoặc dịch vụ nào đã được ghi nhận trong kỳ? | Doanh thu thuần, doanh thu định kỳ, doanh thu theo phân khúc | Tiền đã được thu đủ hay chưa |
| Lợi nhuận | Sau một nhóm chi phí xác định, doanh nghiệp còn lại bao nhiêu? | Lợi nhuận gộp, lợi nhuận hoạt động, lợi nhuận ròng | Có đủ tiền chi trả đúng hạn hay không |
| Dòng tiền | Trong kỳ, tiền thực sự vào và ra bao nhiêu? | Dòng tiền hoạt động, tiền cuối kỳ, dự báo tiền mặt | Sản phẩm có tạo lợi nhuận bền vững hay không |

Ví dụ, một khách hàng doanh nghiệp đã nhận dịch vụ trong tháng nhưng được thanh toán vào tháng sau. Doanh nghiệp có thể đã ghi nhận doanh thu của dịch vụ, trong khi tiền chưa về. Ngược lại, khách hàng trả trước một năm giúp tiền về sớm, nhưng doanh nghiệp vẫn còn nghĩa vụ cung cấp dịch vụ trong những tháng tiếp theo.

Ba góc nhìn bổ sung cho nhau. Báo cáo doanh thu giúp hiểu khả năng kiếm tiền; báo cáo lợi nhuận giúp hiểu cấu trúc kinh tế; dự báo tiền mặt giúp biết kế hoạch có thể được thực hiện đến đâu trước khi cần điều chỉnh nguồn lực.

## 2. Hiểu đúng doanh thu trước khi tìm cách tăng doanh thu

### 2.1. Từ người dùng đến doanh thu

Một công thức đơn giản cho sản phẩm thuê bao là:

```text
Doanh thu kỳ = Số đơn vị sử dụng có trả phí trong kỳ × Giá thuần mỗi đơn vị
```

“Đơn vị” có thể là tài khoản, ghế sử dụng, lượt xử lý hoặc một tháng dịch vụ. Hai vế phải dùng cùng đơn vị và cùng kỳ đo. Nếu mỗi tài khoản chỉ dùng nửa tháng thì không thể mặc nhiên nhân toàn bộ số tài khoản đó với giá của một tháng đầy đủ.

Với sản phẩm bán hàng theo đơn:

```text
Doanh thu thuần = Giá trị bán hàng thuộc doanh nghiệp
                 − Chiết khấu được phản ánh trong doanh thu
                 − Hàng trả lại và các khoản giảm trừ liên quan
```

Đây là mô hình tư duy giản lược. PM cần xác định chính xác khoản giảm giá, hoàn tiền và trợ giá nào làm giảm doanh thu, khoản nào là chi phí, thay vì tự thay đổi cách phân loại giữa các kỳ.

Một cây động lực giúp nhìn ra các đòn bẩy sản phẩm:

```mermaid
flowchart LR
    D["Chuyển đổi mới"] --> B["Quy mô khách hàng trả phí"]
    E["Khách hàng quay lại"] --> B
    F["Khách hàng rời bỏ"] -->|"Giảm quy mô"| B
    G["Mức giá thuần"] --> C["Doanh thu bình quân mỗi khách hàng"]
    H["Số ghế hoặc mức sử dụng"] --> C
    I["Nâng hoặc hạ gói"] --> C
    J["Cơ cấu gói và ưu đãi"] --> C
    B --> A["Doanh thu thuê bao của kỳ"]
    C --> A
```

Sơ đồ là cây động lực quản trị, không phải quy tắc ghi nhận kế toán. Quy mô và doanh thu bình quân phải dùng cùng quần thể, cùng kỳ; tác động của rời bỏ hoặc đổi gói giữa kỳ cần quy đổi theo thời gian dịch vụ thực tế.

Một thay đổi trong onboarding có thể tăng số người trả phí. Một thay đổi định giá có thể tăng doanh thu bình quân nhưng làm giảm chuyển đổi. Một tính năng đáng tin cậy hơn có thể không tạo đơn hàng ngay trong tuần ra mắt nhưng giúp giữ khách hàng lâu hơn. Vì vậy, không nên chỉ quy doanh thu tăng thêm cho màn hình thanh toán cuối cùng.

### 2.2. Phân biệt doanh thu với những số dễ bị nhầm

- **Lượt đăng ký, lượt tải và người dùng hoạt động:** thể hiện hành vi, chưa phải giá trị đã kiếm được từ khách hàng.
- **Bookings hoặc giá trị hợp đồng đã ký:** phản ánh cam kết theo định nghĩa nội bộ, không tự động là doanh thu của kỳ ký hợp đồng và chưa chắc đã thu tiền.
- **Hóa đơn đã phát hành:** liên quan đến yêu cầu thanh toán; thời điểm lập hóa đơn, cung cấp dịch vụ và thu tiền có thể khác nhau.
- **Tiền thu:** là dòng tiền vào. Khoản thu có thể liên quan đến doanh thu kỳ trước hoặc nghĩa vụ cung cấp dịch vụ trong tương lai.
- **MRR:** doanh thu định kỳ theo tháng được chuẩn hóa theo quy ước đo lường. MRR tại một thời điểm không đồng nhất với toàn bộ doanh thu đã ghi nhận trong tháng, nhất là khi có phí một lần, thay đổi giữa kỳ hoặc ưu đãi.
- **GMV:** tổng giá trị giao dịch qua nền tảng theo định nghĩa đã chọn. Không thể mặc nhiên coi toàn bộ GMV là doanh thu của nền tảng.

**Ví dụ nền tảng trung gian:** trong một mô hình giả định mà doanh nghiệp chỉ làm đại lý và doanh thu của doanh nghiệp là phí trung gian, giao dịch qua nền tảng đạt 1.000 triệu, mức phí 10% thì doanh thu phí là 100 triệu trước các điều chỉnh đã thỏa thuận. Phần còn lại thuộc người bán. Nếu tăng trợ giá để GMV tăng, phần kinh tế nền tảng giữ lại có thể giảm. Cách trình bày doanh thu gộp hay thuần ngoài thực tế phụ thuộc vai trò và điều khoản giao dịch, không chỉ phụ thuộc tên “marketplace”.

### 2.3. Tăng trưởng doanh thu cần được phân rã

Khi doanh thu tăng 30%, hãy kiểm tra phần nào đến từ:

1. Có thêm khách hàng trả phí.
2. Khách hàng hiện hữu mua nhiều hơn hoặc nâng gói.
3. Tăng giá, giảm chiết khấu hoặc đổi cơ cấu gói.
4. Ghi nhận một khoản không lặp lại.
5. Thay đổi phạm vi dữ liệu, thời điểm ghi nhận hoặc đơn vị tiền tệ.

Tăng trưởng từ khách hàng sử dụng lâu dài khác với tăng trưởng từ một hợp đồng triển khai lớn chỉ xuất hiện một lần. Cả hai đều có giá trị, nhưng đòi hỏi dự báo và quyết định nguồn lực khác nhau.

## 3. Các tầng lợi nhuận và ý nghĩa của biên lợi nhuận

### 3.1. Lợi nhuận là số tiền, biên lợi nhuận là tỷ lệ

```text
Lợi nhuận gộp = Doanh thu thuần − Giá vốn/chi phí cung cấp dịch vụ
Biên lợi nhuận gộp = Lợi nhuận gộp / Doanh thu thuần

Lợi nhuận hoạt động = Lợi nhuận gộp − Chi phí hoạt động
Biên lợi nhuận hoạt động = Lợi nhuận hoạt động / Doanh thu thuần

Biên lợi nhuận ròng = Lợi nhuận ròng / Doanh thu thuần
```

Nhân kết quả tỷ lệ với 100 để trình bày theo phần trăm. Khi doanh thu bằng 0, không tính biên lợi nhuận bằng phép chia này.

Giá vốn/chi phí cung cấp dịch vụ là nhóm chi phí gắn với việc tạo và cung cấp sản phẩm đã bán theo chính sách phân loại của doanh nghiệp. Với sản phẩm số, nhóm này có thể gồm hạ tầng phục vụ người dùng, chi phí API bên thứ ba, vận hành dịch vụ hoặc một phần hỗ trợ. Chi phí nghiên cứu và phát triển, tiếp thị, bán hàng, quản lý thường được theo dõi ở các nhóm khác. Không có một cách gán chi phí tùy ý phù hợp với mọi doanh nghiệp.

Lợi nhuận ròng còn chịu tác động của các khoản như chi phí tài chính, thuế và các khoản thu nhập/chi phí khác. Vì vậy, “biên lợi nhuận” trong báo cáo sản phẩm phải có nhãn rõ: gộp, hoạt động, ròng hay một định nghĩa quản trị riêng. Không lấy một chỉ số trước nhiều chi phí rồi gọi chung là lợi nhuận thực nhận.

### 3.2. Biên lợi nhuận không phải mức cộng thêm vào giá vốn

Nếu giá bán là 500.000 đồng và giá vốn là 150.000 đồng:

```text
Lợi nhuận gộp mỗi đơn vị = 500.000 − 150.000 = 350.000 đồng
Biên lợi nhuận gộp = 350.000 / 500.000 = 70%
Tỷ lệ cộng thêm trên giá vốn = 350.000 / 150.000 ≈ 233,3%
```

Hai tỷ lệ dùng hai mẫu số khác nhau. Nhầm lẫn này dễ dẫn đến định giá sai hoặc diễn giải sai tác động của khuyến mãi.

### 3.3. Không đánh giá sản phẩm chỉ bằng một tỷ lệ

Sản phẩm A có doanh thu 100 triệu và biên gộp 80%, tạo 80 triệu lợi nhuận gộp. Sản phẩm B có doanh thu 300 triệu và biên gộp 50%, tạo 150 triệu lợi nhuận gộp. A có tỷ lệ cao hơn, B tạo số tiền lợi nhuận gộp lớn hơn. Muốn ưu tiên đầu tư còn phải xem chi phí vận hành, rủi ro, nhu cầu vốn và cơ hội sử dụng nguồn lực.

Ở chiều ngược lại, doanh thu và lợi nhuận gộp có thể cùng tăng trong khi biên gộp giảm. Điều đó có thể hợp lý nếu sản phẩm phục vụ một phân khúc mới có giá trị tổng thể tốt hơn, hoặc có thể là dấu hiệu chi phí dịch vụ đang tăng quá nhanh. Cần tìm nguyên nhân chứ không kết luận bằng một màu xanh hoặc đỏ trên dashboard.

## 4. Chi phí cố định, chi phí biến đổi và phần đóng góp

Phân loại chi phí theo **tầng báo cáo** và phân loại theo **hành vi khi quy mô thay đổi** là hai việc khác nhau. Một khoản nằm trong giá vốn vẫn có thể tương đối cố định; một khoản nằm ngoài giá vốn vẫn có thể biến đổi theo số giao dịch.

| Nhóm hành vi | Ý nghĩa trong một khoảng quy mô và thời gian | Ví dụ sản phẩm |
|---|---|---|
| Biến đổi | Thay đổi theo đơn vị hoạt động | Phí xử lý mỗi giao dịch, phí API theo lượt |
| Cố định trong phạm vi đang xét | Chưa đổi khi thêm một lượng sử dụng nhỏ | Gói hạ tầng cơ sở, một nhóm vận hành hiện có |
| Tăng theo nấc | Vượt ngưỡng thì cần thêm một khối năng lực | Thêm ca hỗ trợ hoặc thêm cụm máy chủ |
| Hỗn hợp | Có phần nền và phần theo mức dùng | Hợp đồng có phí tối thiểu cộng phí vượt hạn mức |

“Cố định” không có nghĩa là không bao giờ đổi. Một nhóm hỗ trợ có thể phục vụ tốt đến một ngưỡng, sau đó cần tăng người. Chi phí cũng có thể giảm nhờ tối ưu kỹ thuật, nhưng không nên đưa khoản tiết kiệm chưa được kiểm chứng vào kịch bản cơ sở như một điều chắc chắn.

### 4.1. Phần đóng góp cho thấy một đơn vị tăng thêm có giúp ích không

```text
Phần đóng góp mỗi đơn vị = Giá thuần mỗi đơn vị − Chi phí biến đổi mỗi đơn vị
Biên đóng góp = Tổng phần đóng góp / Doanh thu thuần
```

Phải liệt kê khoản chi nào được đưa vào chi phí biến đổi. Nếu công thức chỉ trừ chi phí phục vụ nhưng bỏ qua phí thanh toán hoặc hoa hồng biến đổi, kết quả không đại diện cho toàn bộ đóng góp sau những khoản đó.

Một gói có giá 500.000 đồng, chi phí biến đổi phục vụ 100.000 đồng tạo 400.000 đồng đóng góp trước chi phí cố định và các khoản khác chưa đưa vào công thức. Con số này không phải lợi nhuận ròng. Nó cho biết mỗi đơn vị giúp bao nhiêu để trang trải phần chi phí còn lại.

Nếu giá thuần 100.000 đồng nhưng chi phí biến đổi đầy đủ là 120.000 đồng, mỗi đơn vị tăng thêm làm giảm phần đóng góp 20.000 đồng. Bán nhiều hơn không tự sửa được vấn đề. Cần thay đổi giá, giới hạn sử dụng, chi phí, cơ cấu gói hoặc cách phục vụ trước khi đẩy mạnh quy mô, trừ khi doanh nghiệp chủ động chấp nhận khoản lỗ có giới hạn để kiểm chứng một giả thuyết rõ ràng.

### 4.2. Điểm hòa vốn luôn đi cùng giả định

Với một sản phẩm đơn giản, cùng giá bán, cùng chi phí biến đổi đơn vị và một ngân sách chi phí cố định trong kỳ:

```text
Số đơn vị hòa vốn = Chi phí cố định trong kỳ / Phần đóng góp mỗi đơn vị
```

Nếu phần đóng góp không dương thì mô hình này không tạo được điểm hòa vốn hữu hạn bằng cách tăng sản lượng. Nếu có nhiều gói, phải dùng cơ cấu bán hàng phù hợp hoặc mô hình từng phân khúc; không lấy trung bình đơn giản các tỷ lệ biên.

Điểm hòa vốn không phải mục tiêu người dùng độc lập với năng lực vận hành. Nếu đạt số đơn vị đó đồng thời kích hoạt một nấc chi phí mới, phải tính lại. Nếu muốn đạt quy mô đó phải tăng mạnh tiền thu hút khách hàng, ngân sách không còn cố định như giả định ban đầu.

## 5. Dòng tiền: khả năng chi trả trong thời gian thực

### 5.1. Một cầu nối đơn giản từ lợi nhuận sang tiền

```text
Tiền cuối kỳ = Tiền đầu kỳ + Tiền thực thu − Tiền thực chi
```

Khi phân tích sâu hơn, cần tách dòng tiền từ hoạt động kinh doanh, đầu tư và tài trợ. Tiền vay hoặc tiền nhận từ nhà đầu tư làm số dư tiền tăng nhưng không phải doanh thu sản phẩm. Tiền mua tài sản có thể ra ngay, trong khi chi phí liên quan được phản ánh qua nhiều kỳ theo chính sách kế toán. Các khoản chi phí không bằng tiền cũng khiến lợi nhuận khác dòng tiền.

Trong một ví dụ giản lược chỉ có bán chịu, không có khoản trả trước, tồn kho, công nợ phải trả hay chi phí không bằng tiền:

```text
Dòng tiền hoạt động = Lợi nhuận hoạt động − Phần tăng của khoản phải thu
```

Công thức này phục vụ ví dụ, không thay thế báo cáo lưu chuyển tiền tệ đầy đủ. Nếu khách hàng nợ thêm 100 triệu, lợi nhuận có thể đã tính phần doanh thu đó nhưng doanh nghiệp chưa có thêm 100 triệu để chi.

### 5.2. Thu trước không có nghĩa đã kiếm xong

Một khách hàng trả trước 6 triệu cho 12 tháng dịch vụ đồng đều, bắt đầu ngay đầu tháng 1. Giả sử giá trị dịch vụ được ghi nhận đều theo tháng:

- Tháng 1 thu tiền 6 triệu.
- Doanh thu tháng 1 là 0,5 triệu.
- Cuối tháng 1 còn 5,5 triệu tương ứng nghĩa vụ cung cấp dịch vụ các tháng sau, nếu không có điều chỉnh khác.
- Các tháng sau không có khoản thu mới từ hợp đồng này, dù vẫn ghi nhận doanh thu và phát sinh chi phí phục vụ.

Trả trước có thể giúp tài trợ hoạt động. Đổi lại, doanh nghiệp có thể phải chiết khấu, duy trì dịch vụ lâu hơn và xử lý nghĩa vụ hoàn tiền theo hợp đồng. Không nên dùng toàn bộ tiền thu trước như thể không còn nghĩa vụ trong tương lai.

### 5.3. Vốn lưu động là nơi tăng trưởng có thể hút tiền

Trong một mô hình bán hàng có tồn kho, tiền có thể bị giữ trong hàng tồn và khoản phải thu trước khi quay về. Khoản phải trả nhà cung cấp có thể làm tiền ra muộn hơn. Một cách nhìn giản lược về nhu cầu vốn lưu động vận hành là:

```text
Nhu cầu vốn lưu động ≈ Khoản phải thu + Tồn kho − Khoản phải trả vận hành
```

Chỉ dùng các nhóm có liên quan và định nghĩa nhất quán; không áp dụng máy móc cho mọi mô hình. Sản phẩm số không có hàng tồn vật lý vẫn có thể bị thiếu tiền vì khách hàng trả chậm, chi phí triển khai trả trước hoặc chiến dịch thu hút khách hàng phải thanh toán ngay.

PM có thể tác động đến chu kỳ tiền bằng trải nghiệm thanh toán, kiểm soát gian lận, thu phí tự động, điều khoản gói, nhắc gia hạn hoặc tốc độ nghiệm thu. Mỗi thay đổi cần cân bằng với sự tin cậy và giá trị người dùng, tránh tăng tiền thu ngắn hạn bằng cách khiến việc hủy hoặc hoàn tiền khó hiểu.

## 6. Sản phẩm mẫu: TeamFlow tăng trưởng 50% nhưng tiền giảm nhanh

### 6.1. Dữ kiện và giả định

**TeamFlow** là sản phẩm SaaS giả định hỗ trợ nhóm làm việc. Mục tiêu của PM là giảm thời gian phối hợp công việc, kiểm chứng giá trị của gói trả phí và mở rộng khách hàng phù hợp.

- Giá thuần: **0,5 triệu đồng/tài khoản-tháng**.
- Chi phí biến đổi phục vụ, đã gồm các khoản theo mức dùng trong mô hình này: **0,1 triệu đồng/tài khoản-tháng**.
- “Tài khoản-tháng” là một đơn vị dịch vụ trọn tháng tương đương đã cung cấp. Đây không phải số tài khoản cuối tháng và không dùng để tự suy ra số khách hàng mới hoặc churn.
- Chi phí cung cấp dịch vụ còn có phần nền theo từng mức năng lực. Phần này tăng từ 50 lên 75 triệu khi mở rộng vận hành.
- Khoản thu hút khách hàng trong bảng là toàn bộ chi phí thu hút khách hàng mới theo phạm vi quy ước của bài. Khách hàng mới: 100 ở tháng 1, 500 ở tháng 2. Không suy số này từ mức tăng tài khoản-tháng.
- Mọi chi phí trong bảng đều trả bằng tiền ngay trong tháng; không có khấu hao, đầu tư tài sản, thuế, lãi vay hoặc các khoản thu/chi khác.
- Khách hàng thanh toán 80% doanh thu dịch vụ trong tháng, 20% còn lại trả đủ ở tháng tiếp theo. Đầu tháng 1 không có khoản phải thu.
- Tiền đầu tháng 1 là **600 triệu**. Không huy động thêm vốn hay vay nợ trong hai tháng.

### 6.2. Báo cáo kết quả giản lược

Đơn vị tiền trong bảng: **triệu đồng**.

| Khoản mục | Tháng 1 | Tháng 2 | Cách tính/giải thích |
|---|---:|---:|---|
| Số tài khoản-tháng | 1.000 | 1.500 | Sản lượng dịch vụ đã cung cấp |
| Doanh thu | 500 | 750 | Sản lượng × 0,5 |
| Chi phí biến đổi phục vụ | 100 | 150 | Sản lượng × 0,1 |
| Chi phí nền cung cấp dịch vụ | 50 | 75 | Nấc năng lực tương ứng |
| Tổng chi phí cung cấp dịch vụ | 150 | 225 | Hai dòng chi phí trên |
| Lợi nhuận gộp | 350 | 525 | Doanh thu trừ chi phí cung cấp |
| Biên lợi nhuận gộp | 70% | 70% | Lợi nhuận gộp / doanh thu |
| Chi phí thu hút khách hàng mới | 120 | 600 | 100 hoặc 500 khách mới × 1,2 |
| Chi phí phát triển sản phẩm | 150 | 170 | Chi phí hoạt động |
| Chi phí quản lý | 60 | 70 | Chi phí hoạt động |
| Tổng chi phí hoạt động | 330 | 840 | Tổng ba dòng chi phí trên |
| Lợi nhuận hoạt động | 20 | -315 | Lợi nhuận gộp trừ chi phí hoạt động |
| Biên lợi nhuận hoạt động | 4% | -42% | Lợi nhuận hoạt động / doanh thu |

Doanh thu tăng `(750 − 500) / 500 = 50%`. Lợi nhuận gộp cũng tăng 175 triệu và biên gộp giữ nguyên. Tuy nhiên, chi phí thu hút khách hàng tăng 480 triệu, cùng với các khoản chi khác, khiến lợi nhuận hoạt động chuyển từ 20 triệu sang lỗ 315 triệu.

Kết luận đúng không phải “tăng trưởng luôn có hại”. Dữ kiện cho thấy doanh nghiệp đang chi mạnh cho việc có thêm khách hàng, trong khi phần đóng góp từ nhóm khách đó còn trải ra nhiều tháng. Phải đánh giá khả năng giữ khách hàng, chất lượng thu hút, thời gian thu hồi và giới hạn tiền mặt trước khi quyết định tăng hoặc giảm ngân sách.

### 6.3. Theo dấu tiền, không chỉ theo dấu doanh thu

| Khoản mục tiền mặt | Tháng 1 | Tháng 2 |
|---|---:|---:|
| Tiền đầu tháng | 600 | 520 |
| Thu 80% doanh thu tháng hiện tại | 400 | 600 |
| Thu 20% doanh thu tháng trước | 0 | 100 |
| Tổng tiền thu | 400 | 700 |
| Tiền chi cung cấp dịch vụ | 150 | 225 |
| Tiền chi hoạt động | 330 | 840 |
| Tổng tiền chi | 480 | 1.065 |
| Dòng tiền hoạt động thuần | -80 | -365 |
| Tiền cuối tháng | 520 | 155 |
| Khoản phải thu cuối tháng | 100 | 150 |

Ở tháng 1, lợi nhuận hoạt động dương 20 triệu nhưng dòng tiền hoạt động âm 80 triệu vì khoản phải thu tăng 100 triệu. Ở tháng 2, khoản phải thu tăng thêm 50 triệu nên dòng tiền hoạt động là `-315 − 50 = -365 triệu`.

Kiểm tra chéo cả hai tháng:

```text
Tổng lợi nhuận hoạt động = 20 − 315 = -295 triệu
Khoản phải thu tăng từ 0 lên 150 triệu
Tổng dòng tiền hoạt động = -295 − 150 = -445 triệu
Tiền cuối tháng 2 = 600 − 445 = 155 triệu
```

Nếu chỉ nhìn doanh thu tăng 50% và biên gộp 70%, PM có thể đề nghị tiếp tục tăng ngân sách thu hút. Bảng tiền cho thấy cần xem lại khả năng tài trợ kế hoạch trước khi đưa ra cam kết tiếp theo. Số dư 155 triệu không phải ngân sách tự do cho tính năng mới, vì doanh nghiệp còn các nghĩa vụ chi trong tương lai.

### 6.4. Cùng một sản phẩm nhưng điểm hòa vốn thay đổi

Phần đóng góp trước chi phí nền và các chi phí hoạt động của TeamFlow là:

```text
0,5 − 0,1 = 0,4 triệu đồng/tài khoản-tháng
```

Với ngân sách tháng 1 đã cho, phần chi phí còn lại là `50 + 120 + 150 + 60 = 380 triệu`. Nếu giữ nguyên ngân sách đó và chi phí đơn vị:

```text
Sản lượng hòa vốn tháng 1 = 380 / 0,4 = 950 tài khoản-tháng
Lợi nhuận tại 1.000 tài khoản-tháng = 1.000 × 0,4 − 380 = 20 triệu
```

Với ngân sách tháng 2, phần chi phí còn lại là `75 + 600 + 170 + 70 = 915 triệu`. Điểm hòa vốn trong cùng mô hình là `915 / 0,4 = 2.287,5`, tương đương ít nhất **2.288 tài khoản-tháng nguyên**. Tại 1.500 tài khoản-tháng, kết quả là `1.500 × 0,4 − 915 = -315 triệu`.

Đây là các phép tính trong phạm vi ngân sách và năng lực đã giả định. Không thể dùng 950 như một ngưỡng cố định vĩnh viễn. Nếu tăng sản lượng phải tăng tiếp hạ tầng hoặc ngân sách bán hàng, cần dựng lại mô hình.

### 6.5. Sản phẩm đầu ra: bản ghi quyết định tăng trưởng

Dưới đây là bản ghi hoàn chỉnh PM có thể đưa vào buổi rà soát lộ trình của tình huống giả định, không phải phê duyệt chi thực tế. Đầu vào là toàn bộ bảng tháng 1 và tháng 2 ở trên; chưa có dự báo thu chi các kỳ tiếp theo hay bằng chứng giữ chân dài hạn.

| Trường quyết định | Nội dung đã điền |
|---|---|
| Yêu cầu | Tăng tiếp ngân sách thu hút sau tháng 2 vì doanh thu tăng 50% và biên gộp giữ ở 70% |
| Kết quả đối soát | Doanh thu tháng 2: 750; lợi nhuận gộp: 525; lợi nhuận hoạt động: -315; dòng tiền hoạt động: -365; tiền cuối tháng: 155; khoản phải thu: 150 triệu |
| Kinh tế phục vụ | Đóng góp phục vụ là 0,4 triệu/tài khoản-tháng, chưa trừ phần nền và các chi phí hoạt động; CAC theo phạm vi bài là 1,2 triệu/khách mới |
| Phần đã có bằng chứng | Khối lượng dịch vụ tăng; đóng góp phục vụ đơn vị dương; đối soát tiền hai tháng khớp 600 − 445 = 155 triệu |
| Phần chưa đủ bằng chứng | Giữ chân và đóng góp tích lũy cohort mới, hiệu quả chi phí thu hút tăng thêm, lịch nghĩa vụ chi và khả năng thu tiền kỳ tới |
| Quyết định hiện tại | **CHƯA DUYỆT MỞ RỘNG ngân sách thu hút.** Không dùng biên gộp 70% hoặc số dư 155 triệu để tự xác lập ngân sách khả dụng |
| Việc cần hoàn tất | PM cùng người phụ trách dữ liệu lập báo cáo cohort/kênh; tài chính đối soát công nợ và lập dự báo thu chi theo các hạn thanh toán, gồm các nghĩa vụ đã cam kết |
| Điều kiện trình lại | Có đủ các đầu vào trên, chênh lệch đối soát bằng 0 hoặc đã giải trình; người có thẩm quyền xác nhận ngân sách và mức tiền dự phòng trước khi mở rộng |
| Chỉ số bảo vệ | Hoàn tiền, tranh chấp, giữ chân, chất lượng dịch vụ và chi phí hỗ trợ; không tăng tiền thu bằng điều khoản hủy khó hiểu |

**Quy tắc nghiệm thu bản ghi:**

| Given: điều kiện đầu vào | When: thao tác kiểm tra | Then: kết quả bắt buộc |
|---|---|---|
| Bảng tháng 2 theo dữ kiện gốc | Tính dòng tiền và tiền cuối tháng | Thu 700, chi 1.065, dòng tiền -365, tiền cuối 155 triệu; không hiển thị 750 như tiền thu |
| Lợi nhuận hoạt động -315 và khoản phải thu tăng 50 | Đối soát gián tiếp với dòng tiền | Nhận -365 triệu, khớp phương pháp thu trừ chi; nếu lệch thì đánh dấu chưa đối soát |
| Đã đối soát hai tháng nhưng chưa có dự báo nghĩa vụ kỳ tới | Xét đề xuất tăng ngân sách | Trả kết quả CHƯA DUYỆT MỞ RỘNG cùng danh sách dữ liệu còn thiếu, không tự suy một hạn mức chi |
| Trong biến thể riêng, 100 triệu nợ tháng 1 chưa được trả ở tháng 2 | Cập nhật lịch thu và chạy lại báo cáo | Tiền cuối tháng 2 còn 55, phải thu cuối tháng 250 triệu; không đổi doanh thu dịch vụ hay gọi khoản chậm thu là chi phí mới |

**Ba lựa chọn thiết kế và lý do:**

1. **Dùng tài khoản-tháng cho sản lượng nhưng dùng khách mới cho CAC.** Hai đơn vị trả lời hai câu hỏi khác nhau; tách chúng tránh suy nhầm 500 đơn vị dịch vụ tăng thêm chính là 500 khách mới.
2. **Trình bày kết quả kinh doanh cạnh lịch tiền và cầu nối khoản phải thu.** Cách này phát hiện quyết định dựa trên doanh thu chưa thu, đồng thời không đánh đồng khoản đầu tư thu hút với lỗ ở mỗi lần phục vụ.
3. **Tách quyết định hiện tại khỏi điều kiện trình lại.** Dữ liệu lịch sử đủ để bác lý do duyệt chỉ bằng biên gộp, nhưng chưa đủ xác lập một ngân sách an toàn. Yêu cầu dự báo và thẩm quyền xác nhận giúp PM không tự biến giả định thành cam kết tài chính.

**Nhánh ngoại lệ và biên:** Dòng cuối bảng nghiệm thu là tình huống độc lập, chỉ thay đổi thời điểm thu 100 triệu; tiền đầu tháng 2 vẫn 520 và mọi chi phí giữ nguyên. Tiền thu còn 600 nên tiền cuối là 520 + 600 − 1.065 = 55 triệu; phải thu là 100 nợ cũ + 150 nợ mới = 250 triệu. Nhóm phải cập nhật dự báo, xác minh lịch thanh toán và trình lại quyết định, không tự xóa nợ hay tự thay đổi điều khoản của khách. Nếu doanh thu một kỳ bằng 0, hiển thị biên là **không xác định (N/A)** và giữ số chi phí/lỗ tuyệt đối để rà soát, không gán biên bằng 0%.

## 7. Khi nào tăng trưởng cải thiện kinh tế sản phẩm?

### 7.1. Hiệu ứng phân bổ chi phí cố định

Khi phần đóng góp mỗi đơn vị dương và chi phí nền chưa tăng, bán thêm có thể giúp lợi nhuận tăng nhanh hơn doanh thu. Đó là một dạng đòn bẩy vận hành.

Ví dụ giữ nguyên toàn bộ ngân sách tháng 1 của TeamFlow và có đủ năng lực phục vụ: thêm 100 tài khoản-tháng tạo 50 triệu doanh thu, tốn thêm 10 triệu chi phí biến đổi và tạo thêm 40 triệu lợi nhuận hoạt động. Kết luận này chỉ đúng vì ví dụ đã giữ nguyên các chi phí còn lại; nếu cần mua thêm khách hàng hoặc mở một nấc hạ tầng, lợi ích sẽ thấp hơn.

### 7.2. Tăng trưởng thay đổi cơ cấu khách hàng

Quy mô lớn hơn có thể kéo theo:

- Khách hàng mới ít phù hợp hơn, rời bỏ nhanh hơn.
- Gói giá thấp tăng tỷ trọng, khiến doanh thu bình quân giảm.
- Khách hàng lớn yêu cầu tích hợp, hỗ trợ và điều khoản thanh toán dài hơn.
- Người dùng sử dụng tác vụ tốn hạ tầng nhiều hơn dự tính.
- Hoàn tiền, gian lận hoặc chi phí xử lý sự cố tăng.

Vì vậy, cần xem biên theo phân khúc, gói, kênh thu hút và nhóm khách hàng bắt đầu cùng thời điểm (cohort). Biên trung bình có thể che việc một nhóm khách đang được nhóm khác bù lỗ.

### 7.3. Phân biệt đầu tư thu hút với thua lỗ trên mỗi lần phục vụ

Trong tình huống TeamFlow, một khách hàng mới có chi phí thu hút bình quân:

```text
CAC = Chi phí thu hút khách hàng mới / Số khách hàng mới tương ứng
CAC tháng 1 = 120 / 100 = 1,2 triệu đồng/khách
CAC tháng 2 = 600 / 500 = 1,2 triệu đồng/khách
```

Để minh họa thời gian hoàn vốn, giả sử một khách tương đương một tài khoản trả phí, trả đủ giá 0,5 triệu mỗi tháng, tốn 0,1 triệu chi phí biến đổi, không rời bỏ, không đổi gói và phục vụ trọn tháng:

```text
Thời gian hoàn vốn thu hút theo phần đóng góp phục vụ
= 1,2 / (0,5 − 0,1)
= 3 tháng dịch vụ đầy đủ
```

Ba tháng là ước tính trên cơ sở phần đóng góp trước chi phí nền, phát triển và quản lý, chưa xét thời điểm thu tiền. Đây không phải cam kết sẽ thu hồi tiền mặt đúng ba tháng hoặc đạt lợi nhuận ròng sau ba tháng. Nếu doanh nghiệp dùng lợi nhuận gộp thay cho phần đóng góp trong công thức hoàn vốn, cần ghi rõ và tính lại theo định nghĩa đó.

Cần đối chiếu CAC và phần đóng góp trên cùng nhóm khách. Chiến dịch tháng này có thể tạo khách hàng ở tháng sau; lấy tiền chi trong một tháng chia số đăng ký bất kỳ trong tháng đó có thể làm méo kết quả.

Khách hàng rời bỏ sớm có thể khiến khoản thu hút không bao giờ được bù lại. Các ước tính giá trị vòng đời khách hàng (LTV) chỉ đáng tin trong mức độ dữ liệu giữ chân, doanh thu và chi phí đủ ổn định. Với sản phẩm mới, ưu tiên quan sát phần đóng góp tích lũy của từng cohort và nêu rõ khoảng thời gian đã quan sát, thay vì ngoại suy một con số trọn đời quá chắc chắn.

### 7.4. Giảm giá để tăng trưởng có thể đòi hỏi sản lượng lớn hơn tưởng tượng

Nếu TeamFlow giảm giá 30%, giá còn `0,5 × 70% = 0,35 triệu`. Giữ chi phí biến đổi 0,1 triệu, phần đóng góp còn 0,25 triệu, giảm từ 0,4 triệu.

```text
Hệ số sản lượng để giữ tổng phần đóng góp = 0,4 / 0,25 = 1,6 lần
```

Sản lượng phải tăng **60%** chỉ để giữ tổng đóng góp trước các chi phí còn lại, nếu không có thêm chi phí thu hút hoặc nấc năng lực mới. Doanh thu tăng 20% sau một chương trình giảm giá không đủ để kết luận chương trình có lợi. Cũng phải xét việc khách cũ chuyển sang ưu đãi, chất lượng giữ chân và nhu cầu sau khi ưu đãi kết thúc.

## 8. Chuyển số liệu tài chính thành quyết định sản phẩm

### 8.1. Viết giả thuyết có cơ chế tác động

Một giả thuyết có thể kiểm chứng cần nối được bốn lớp:

```text
Vấn đề người dùng → Thay đổi hành vi → Tác động kinh tế → Điều kiện kiểm chứng
```

Ví dụ:

> Nhóm khách hàng phù hợp chưa mời được đồng đội trong tuần đầu nên chưa trải nghiệm đủ giá trị phối hợp. Nếu rút ngắn luồng mời và giúp họ hoàn thành tác vụ chung đầu tiên, tỷ lệ kích hoạt và giữ chân của khách mới sẽ tăng. Phần đóng góp tích lũy theo cohort có thể tăng, với điều kiện chi phí thông báo, hỗ trợ và ưu đãi không tăng vượt lợi ích. So sánh các cohort tương đương và chờ đủ chu kỳ thanh toán trước khi mở rộng.

Không đưa “doanh thu sẽ tăng” như một bước nhảy không có bằng chứng. Có thể hành vi tăng nhưng chủ yếu ở tài khoản miễn phí; có thể chuyển đổi tăng nhưng hoàn tiền cũng tăng. Mô hình động lực giúp tìm đúng phần còn thiếu.

### 8.2. So sánh các loại sáng kiến

| Sáng kiến | Giá trị người dùng cần bảo vệ | Tác động kinh tế kỳ vọng | Rủi ro phải kiểm tra |
|---|---|---|---|
| Cải thiện onboarding | Đạt kết quả đầu tiên nhanh hơn | Tăng chuyển đổi và giữ chân, giảm lãng phí thu hút | Tăng số tài khoản nhưng không tăng sử dụng có giá trị |
| Tối ưu tác vụ tốn hạ tầng | Độ tin cậy, thời gian phản hồi | Giảm chi phí biến đổi và tăng phần đóng góp | Hạ chất lượng hoặc đẩy chi phí sang bộ phận khác |
| Gói trả trước một năm | Giá và cam kết minh bạch | Thu tiền sớm hơn | Chiết khấu làm giảm biên; nghĩa vụ phục vụ kéo dài |
| Bán thêm cho khách hiện hữu | Chỉ trả cho giá trị thực cần | Tăng doanh thu bình quân với chi phí thu hút thấp hơn | Ép nâng gói, tăng rời bỏ hoặc chi phí hỗ trợ |
| Mở rộng kênh quảng cáo | Tiếp cận đúng nhu cầu | Có thêm khách hàng phù hợp | CAC tăng, hoàn vốn chậm, thiếu tiền trong giai đoạn đầu |
| Cải thiện thu phí và đối soát | Thanh toán rõ ràng, ít lỗi | Giảm khoản phải thu hoặc thất thoát | Thu nhầm, tranh chấp, suy giảm niềm tin |

Không xếp thứ tự chỉ bằng mức tăng doanh thu dự báo. Một dự án giảm chi phí có thể tạo ít doanh thu mới nhưng giúp mỗi khách hàng bền vững hơn. Một dự án tăng thu trước có thể giải quyết thời điểm tiền về mà không cải thiện lợi nhuận. Hai dự án này cần được mô tả đúng loại giá trị để so sánh công bằng.

### 8.3. Lập kịch bản trước khi cam kết lộ trình

Với một sáng kiến quan trọng, dựng ít nhất kịch bản cơ sở, thuận lợi và bất lợi. Không cần giả vờ chính xác đến từng đồng khi chưa có dữ liệu; cần nhìn rõ điều kiện làm quyết định thay đổi.

Các biến nên thử gồm:

- Giá thuần sau ưu đãi và hoàn tiền.
- Số khách trả phí, mức sử dụng, nâng/hạ gói và giữ chân.
- Chi phí biến đổi đơn vị và ngưỡng thêm năng lực.
- Chi phí thu hút, thời điểm trả tiền cho kênh và độ trễ chuyển đổi.
- Tỷ lệ thu đúng hạn, thời hạn hợp đồng và chu kỳ thanh toán.
- Chi phí triển khai, hỗ trợ, vận hành, phát triển và các cam kết khó đảo ngược.

Cần dự báo theo thời gian. Tổng lợi nhuận kỳ vọng dương sau 12 tháng không giải quyết được việc hết tiền ở tháng 3. Với TeamFlow, cần dựng tiếp lịch thu và chi trước khi duyệt chiến dịch tăng trưởng mới; không lấy số lỗ tháng 2 làm một tốc độ đốt tiền chắc chắn kéo dài mãi.

Một cách ước tính thô thời gian còn tiền là lấy số tiền có thể sử dụng chia cho mức chi tiền thuần bình quân tháng, khi mức chi tương đối ổn định và đang âm. Tuy nhiên, lịch thu chi thực tế đáng tin hơn nếu có thu trước, chi theo đợt hoặc tăng trưởng nhanh. Tiền có nghĩa vụ hoặc bị hạn chế sử dụng cũng không nên được tính như tiền sẵn sàng chi.

## 9. Thiết kế cách đo để không tối ưu sai

### 9.1. Thống nhất định nghĩa và nguồn dữ liệu

Trước khi đưa một chỉ số vào buổi đánh giá sản phẩm, ghi rõ:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Phạm vi | Sản phẩm, gói, quốc gia và kênh nào được tính? |
| Đơn vị | Khách hàng, tài khoản, ghế, đơn hàng hay lượt xử lý? |
| Thời gian | Theo tháng sử dụng, ngày ghi nhận, ngày hóa đơn hay ngày thu tiền? |
| Giá trị thuần | Đã trừ khoản giảm trừ nào, có hay không các loại thuế? |
| Chi phí | Khoản nào nằm trong giá vốn, chi phí biến đổi, CAC và chi phí chung? |
| Cohort | Khách hàng thuộc nhóm bắt đầu hoặc được thu hút vào thời điểm nào? |
| Nguồn đối soát | Sổ sách tài chính, hệ thống thanh toán, hóa đơn và sự kiện sản phẩm khớp nhau ra sao? |
| Độ chín dữ liệu | Đã đủ chu kỳ thu tiền, hoàn tiền và quan sát giữ chân chưa? |

Sự kiện thanh toán thành công có thể giúp theo dõi gần thời gian thực, nhưng không tự thay thế số liệu doanh thu đã được đối soát. Nếu dashboard sản phẩm và tài chính khác nhau, cần tìm chênh lệch do định nghĩa, thời điểm hoặc chất lượng dữ liệu, thay vì tự chọn nguồn có số đẹp hơn.

### 9.2. Ghép chỉ số kết quả với chỉ số bảo vệ

Ví dụ mục tiêu tăng chuyển đổi trả phí nên đi cùng:

- Doanh thu thuần và phần đóng góp tăng thêm, không chỉ số người bấm mua.
- Giữ chân, hoàn tiền, tranh chấp và mức hài lòng sau mua.
- Chi phí phục vụ và chi phí hỗ trợ trên khách hàng.
- Tốc độ thu tiền, lỗi thu phí và khoản phải thu quá hạn.

Với thử nghiệm giá, cần tính việc khách chuyển từ gói này sang gói khác, giảm doanh thu ở khách cũ và độ trễ hủy gói. Với thử nghiệm tăng trưởng, không suy tác động nhân quả chỉ từ việc doanh thu tăng sau ngày ra mắt, vì mùa vụ, chiến dịch đồng thời và cơ cấu khách có thể đã thay đổi. Chọn phương pháp so sánh phù hợp, nói rõ giới hạn và phối hợp với người phụ trách dữ liệu.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể / Sai → Đúng |
|---|---|---|---|
| 1 | Đồng nhất doanh thu với tiền trong tài khoản | Bỏ qua công nợ nên duyệt chi dựa trên khoản khách chưa trả | Ghép doanh thu với lịch thu và phải thu: tháng 1 ghi doanh thu 500, nhưng chỉ thu 400; không coi 500 là tiền sẵn dùng |
| 2 | Gọi lợi nhuận gộp là lợi nhuận cuối cùng | Bỏ qua bán hàng, phát triển, quản lý và các khoản khác | Gắn nhãn tầng lợi nhuận và phần chi phí chưa tính: tháng 2 gộp 525 nhưng hoạt động -315; không gọi 525 là tiền lãi cuối cùng |
| 3 | Coi biên cao luôn đồng nghĩa kinh doanh tốt hơn | Chỉ đọc tỷ lệ, bỏ quy mô lợi nhuận tuyệt đối, tiền và rủi ro | Báo cáo cả số tiền lẫn tỷ lệ: 80% của 100 tạo 80, còn 50% của 300 tạo 150; vẫn phải xét chi phí khác và nhu cầu vốn |
| 4 | Giả định chi phí đơn vị không đổi mãi | Bỏ qua ngưỡng hạ tầng, hỗ trợ và cơ cấu người dùng làm dự báo hòa vốn quá thấp | Mô hình hóa biến đổi và chi phí theo nấc: nếu nghiệm vượt ngưỡng năng lực, thêm chi phí của miền đó rồi giải và kiểm tra lại |
| 5 | Tăng quảng cáo vì CAC bình quân còn đẹp | Kênh mới có thể đắt hơn bình quân cũ, cohort mới giữ chân thấp hơn | Xem chi phí tăng thêm và hoàn vốn theo kênh/cohort: CAC hai tháng cùng 1,2 chưa đủ để duyệt đợt tăng ngân sách tiếp |
| 6 | Dùng tiền trả trước để chứng minh lợi nhuận tăng | Coi nghĩa vụ tương lai như khoản dư tự do | Tách tiền thu, doanh thu theo kỳ và chi phí phục vụ còn lại: hợp đồng 6 triệu/12 tháng thu 6 nhưng chỉ ghi 0,5 doanh thu tháng đầu theo giả định dịch vụ đều |
| 7 | Cắt chi phí mà không theo dõi giá trị người dùng | Tiết kiệm trước mắt nhưng tăng lỗi, hủy gói và rời bỏ | Đặt chỉ số bảo vệ chất lượng, độ tin cậy và giữ chân; không chấp nhận giảm phí API nếu tiết kiệm đi kèm tăng tác vụ thất bại |
| 8 | Đặt một ngưỡng biên hoặc hoàn vốn chung cho mọi mô hình | So sánh sai sản phẩm khác nhau về vòng đời, cấu trúc chi phí và nhu cầu vốn | Dùng mục tiêu của chính doanh nghiệp, ghi phạm vi: mốc 3 tháng trong TeamFlow là ước tính theo đóng góp phục vụ, không phải chuẩn áp cho mọi sản phẩm |

## Bài thực hành

Đơn vị tiền là triệu đồng. Năm bài dưới đây độc lập, không cộng dồn thay đổi; đi từ đối soát cơ bản, thay đổi đầu vào, xử lý nấc chi phí đến thiết kế quyết định. Các dữ kiện TeamFlow cần dùng được nhắc lại ngay trong từng bài.

1. **Đối soát cơ bản.** Tháng 1 ghi nhận doanh thu 500, thu tiền 400, tổng chi phí 480 và trả toàn bộ bằng tiền; đầu kỳ không có phải thu và không có khoản thu/chi khác. Vì sao lợi nhuận hoạt động 20 nhưng tiền giảm 80? Đầu ra: phép tính lợi nhuận, dòng tiền và cầu nối khoản phải thu.
2. **Đổi thời điểm thu.** Tháng 2 có doanh thu 750, tổng chi phí và tiền chi 1.065, tiền đầu tháng 520. Nếu thu toàn bộ 750 ngay trong tháng, đồng thời thu đủ 100 nợ tháng 1, tiền cuối tháng 2 là bao nhiêu? Đầu ra: bảng tiền đầu kỳ/thu/chi/cuối kỳ, số phải thu cuối kỳ và giải thích lợi nhuận hoạt động có đổi không.
3. **Tối ưu phục vụ.** Tháng 2 cung cấp 1.500 tài khoản-tháng với giá 0,5, chi phí biến đổi 0,1 và các chi phí còn lại 915; tiền thu 700, tiền đầu tháng 520. Chỉ giảm chi phí biến đổi xuống 0,08; mọi khoản chi trả ngay, không phát sinh chi phí tối ưu và không đổi chất lượng/doanh thu. Đầu ra: chi phí mới, lợi nhuận hoạt động, tiền cuối tháng và một chỉ số chất lượng phải bảo vệ.
4. **Giảm giá và biên năng lực.** Giá gốc 0,5, chi phí biến đổi 0,1, ngân sách chi phí còn lại 380. (a) Giảm giá 30% thì cần ít nhất bao nhiêu tài khoản-tháng nguyên để hòa vốn nếu chưa có nấc chi phí mới? (b) Trong biến thể chỉ dành cho bài này, vượt 1.500 tài khoản-tháng làm chi phí còn lại tăng một lần thêm 40; không có nấc khác. Đầu ra: hai điểm hòa vốn, kiểm tra chúng có nằm đúng miền năng lực và giải thích vì sao phải tính lại.
5. **Thiết kế nhận xét phê duyệt.** Tháng 2 doanh thu tăng 50%, biên gộp 70%, lợi nhuận hoạt động -315, dòng tiền -365 và tiền cuối kỳ 155. Chưa có dự báo nghĩa vụ chi hay giữ chân cohort mới. Một bên đề xuất tăng tiếp ngân sách thu hút chỉ vì biên gộp tốt. Đầu ra: nhận xét 4–6 câu nêu phần có cơ sở, phần chưa đủ, quyết định hiện tại và dữ liệu cần trước khi trình lại.

Tự ghi phép tính và giả định trước khi đọc phần đối chiếu.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Câu 1.** Doanh thu 500 triệu, tổng chi phí 480 triệu nên lợi nhuận hoạt động 20 triệu. Tiền thu chỉ 400 triệu vì 100 triệu chưa thu được. Dòng tiền là `400 − 480 = -80 triệu`; khoản phải thu tăng 100 triệu là cầu nối.

**Câu 2.** Tiền thu tháng 2 là `750 + 100 = 850 triệu`, tổng chi vẫn 1.065 triệu. Dòng tiền tháng 2 là `-215 triệu`, tiền cuối tháng là `520 − 215 = 305 triệu`. Lợi nhuận hoạt động vẫn `-315 triệu`, vì thay đổi ở đây là thời điểm thu tiền, không phải giá trị dịch vụ hay chi phí. Khoản phải thu cuối tháng 2 trong biến thể này bằng 0.

**Câu 3.** Chi phí biến đổi mới là `1.500 × 0,08 = 120 triệu`, tiết kiệm 30 triệu so với 150 triệu. Lợi nhuận hoạt động thành `-315 + 30 = -285 triệu`. Vì khoản chi đó trả ngay, tiền cuối tháng tăng từ 155 lên 185 triệu. Kết luận phụ thuộc giả định tối ưu không làm giảm chất lượng, doanh thu hoặc phát sinh chi phí khác. Có thể theo dõi tỷ lệ tác vụ thất bại hoặc thời gian phản hồi để phát hiện tiết kiệm chi phí bằng cách làm giảm chất lượng dịch vụ.

**Câu 4.** (a) Giá mới 0,35 triệu, phần đóng góp 0,25 triệu. Ngân sách còn lại là 380 triệu; điểm hòa vốn là `380 / 0,25 = 1.520 tài khoản-tháng`. Đây là kết quả trong giả định chưa có nấc mới, chưa chứng minh nhu cầu hay năng lực thực tế đủ. (b) Kết quả 1.520 vượt ngưỡng 1.500 nên phải tính cả 40 triệu tăng thêm: `(380 + 40) / 0,25 = 1.680 tài khoản-tháng`. Tại 1.500, kết quả còn `1.500 × 0,25 − 380 = -5 triệu`, nên không có điểm hòa vốn ở miền thấp. Tại 1.680, kết quả bằng 0 và nằm đúng miền trên 1.500; đây là điểm hòa vốn nhất quán với nấc chi phí đã cho.

**Câu 5.** Một nhận xét có cơ sở cần nêu: biên gộp 70% cho thấy khả năng giữ lại giá trị sau chi phí cung cấp theo phạm vi đã dùng, nhưng không phản ánh chi phí thu hút và thời điểm thu tiền. Tháng 2 vẫn lỗ hoạt động 315 triệu, dòng tiền âm 365 triệu và chỉ còn 155 triệu tiền cuối tháng. Cần xem giữ chân và đóng góp tích lũy của khách mới, CAC tăng thêm khi mở rộng kênh, lịch thu chi sắp tới cùng các cam kết phải trả. Hiện tại chưa duyệt mở rộng vì chưa có căn cứ về khả năng chi trả; sau khi bổ sung dữ liệu và được người có thẩm quyền phê duyệt, có thể trình phương án mở rộng từng đợt nhỏ với giới hạn ngân sách và điều kiện dừng cụ thể, thay vì duyệt toàn bộ chỉ dựa trên biên gộp.

</details>

## Câu hỏi tự kiểm tra

1. Biên lợi nhuận gộp và tỷ lệ cộng thêm trên giá vốn khác nhau ở mẫu số nào? Vì sao không thể dùng hai tỷ lệ thay thế nhau?
2. Khi doanh thu một kỳ bằng 0 nhưng vẫn có chi phí, nên hiển thị biên lợi nhuận thế nào và cần giữ thông tin gì để ra quyết định?
3. Vì sao GMV của nền tảng đại lý không tự động là doanh thu của nền tảng? Cần xác minh điều gì trước khi báo cáo gộp hay thuần?
4. Khách trả trước 12 tháng có đồng nghĩa với việc đã tạo đủ doanh thu và lợi nhuận của cả năm ngay khi nhận tiền không? Vì sao?
5. Thời gian hoàn vốn CAC tính theo phần đóng góp phục vụ có bảo đảm hoàn tiền mặt đúng thời hạn đó không? Điều gì xảy ra nếu khách rời bỏ sớm?
6. Vì sao cùng một mức CAC bình quân ở hai tháng chưa đủ chứng minh rằng có thể tiếp tục mở rộng kênh thu hút hiệu quả?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Biên gộp chia lợi nhuận gộp cho doanh thu, còn tỷ lệ cộng thêm chia cho giá vốn. Mẫu số khác nhau nên cùng một khoản lãi có thể tạo hai tỷ lệ rất khác; dùng nhầm sẽ làm sai giá bán hoặc tác động giảm giá.
2. Hiển thị **N/A/không xác định**, không chia cho 0 và không gán 0%. Vẫn hiển thị doanh thu bằng 0, chi phí và khoản lỗ tuyệt đối vì chi phí không biến mất khi không có doanh thu.
3. GMV đo giá trị giao dịch theo quy ước, trong khi ở mô hình đại lý phần thuộc người bán không phải doanh thu của nền tảng. Cần xác minh vai trò bên chính/đại lý, điều khoản hợp đồng và chính sách ghi nhận cùng tài chính, không chỉ lấy tổng tiền đi qua tài khoản.
4. Không. Tiền vào sớm hơn nhưng doanh thu gắn với nghĩa vụ cung cấp dịch vụ theo kỳ; doanh nghiệp còn phải phục vụ và có thể có nghĩa vụ hoàn tiền. Lợi nhuận còn phụ thuộc chi phí nên không thể suy từ số tiền thu trước.
5. Không bảo đảm vì phép tính đó chưa phản ánh thời điểm thu tiền hoặc các chi phí ngoài phạm vi đóng góp. Nếu khách rời bỏ trước khi phần đóng góp tích lũy bù được CAC thì chi phí thu hút có thể chưa hoàn vốn; phải kiểm tra theo cohort và kỳ quan sát.
6. Bình quân có thể che việc kênh tăng thêm đắt hơn hoặc khách mới giữ chân kém hơn, còn tác động có độ trễ. Cần xem chi phí tăng thêm, đóng góp tích lũy và thu tiền của đúng cohort/kênh thay vì suy quy mô tiếp theo giống bình quân lịch sử.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ phạm vi sản phẩm, kỳ đo, đơn vị tiền và đơn vị sản lượng trong từng bảng báo cáo.
- [ ] Tách doanh thu ghi nhận, tiền thu, bookings, MRR và GMV; giải thích được mọi khác biệt trọng yếu.
- [ ] Gắn nhãn tầng lợi nhuận và liệt kê các nhóm chi phí đã tính/chưa tính; không gọi phần đóng góp là lợi nhuận ròng.
- [ ] Kiểm tra mẫu số của mọi tỷ lệ; doanh thu bằng 0 trả về N/A thay vì 0% hoặc lỗi chia cho 0.
- [ ] Đối soát tiền đầu kỳ + thu − chi = tiền cuối kỳ và cầu nối khoản phải thu trong đúng giả định của mô hình.
- [ ] Tính lại hòa vốn cho từng miền năng lực, giá thuần và cơ cấu gói; xác nhận nghiệm nằm trong miền đang dùng.
- [ ] Ghép CAC với đúng khách mới/cohort và định nghĩa đóng góp; ghi rõ thời gian quan sát cùng rủi ro rời bỏ.
- [ ] Chạy ít nhất một nhánh chậm thu hoặc giảm giá; chỉ thay đổi đầu vào được nêu và không cộng dồn các ca độc lập.
- [ ] Đính kèm lịch thu chi tương lai, nghĩa vụ đã cam kết và điều kiện phê duyệt trước khi đề nghị tăng ngân sách.
- [ ] Đặt chỉ số bảo vệ về giữ chân, hoàn tiền, chất lượng và hỗ trợ; xác nhận kế hoạch không dựa vào điều khoản thanh toán gây hiểu lầm.

## Ghi nhớ để áp dụng

- **Doanh thu** đo giá trị kinh doanh đã ghi nhận theo kỳ; **lợi nhuận** trừ một phạm vi chi phí xác định; **dòng tiền** theo dõi tiền thực vào và ra.
- Luôn đọc lợi nhuận tuyệt đối cùng biên lợi nhuận. Ghi rõ mẫu số, kỳ đo và nhóm chi phí.
- Tăng trưởng có thể giúp phân bổ chi phí nền, nhưng cũng có thể làm lỗ đơn vị, chi phí thu hút và nhu cầu vốn lớn hơn.
- Phần đóng góp dương là tín hiệu hữu ích, chưa đủ để kết luận toàn bộ doanh nghiệp có lãi hoặc đủ tiền.
- Một quyết định sản phẩm tốt cần nối giá trị người dùng, hành vi, kinh tế đơn vị và lịch thu chi. Khi những mắt xích đó chưa rõ, hãy kiểm chứng giả thuyết và giới hạn mức đầu tư trước khi mở rộng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu nền tảng; bài học dùng mô hình quản trị giản lược, không khẳng định mọi doanh nghiệp đều áp dụng IFRS. Khi lập báo cáo thực tế, đối chiếu chuẩn và chính sách kế toán áp dụng tại doanh nghiệp.

1. [IFRS Foundation — IFRS 15: Revenue from Contracts with Customers](https://www.ifrs.org/issued-standards/list-of-standards/ifrs-15-revenue-from-contracts-with-customers/). Tra cứu nguyên tắc ghi nhận doanh thu từ hợp đồng và nghĩa vụ thực hiện để phân biệt doanh thu với thời điểm nhận tiền.
2. [IFRS Foundation — IAS 7: Statement of Cash Flows](https://www.ifrs.org/issued-standards/list-of-standards/ias-7-statement-of-cash-flows/). Tra cứu cách phân biệt dòng tiền hoạt động, đầu tư, tài trợ và cầu nối lợi nhuận với tiền.
3. [OpenStax, Rice University — Principles of Accounting, Volume 2, mục 3.2: Calculate a Break-Even Point in Units and Dollars](https://openstax.org/books/principles-managerial-accounting/pages/3-2-calculate-a-break-even-point-in-units-and-dollars). Tra cứu phân tích chi phí–sản lượng–lợi nhuận, phần đóng góp và công thức hòa vốn kèm giả định.
