# Kiểm thử phần mềm là gì và vì sao phần mềm cần được kiểm chứng

> **Bức tranh kiểm thử** — Bài học mở đầu của module **VALIDATION_TESTING_FUNDAMENTALS**. Từ một tình huống sản phẩm thực tế, chúng ta tìm hiểu kiểm thử phần mềm là gì, kiểm thử cung cấp bằng chứng gì, vì sao cần kiểm chứng phần mềm và cách bắt đầu kiểm thử có hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích kiểm thử phần mềm bằng cả ngôn ngữ kỹ thuật và ví dụ gần gũi.
2. Phân biệt **error (sai sót của con người)**, **defect/bug (khiếm khuyết trong sản phẩm)** và **failure (biểu hiện sai khi vận hành)**.
3. Phân biệt **verification** với **validation**, cũng như kiểm thử với gỡ lỗi.
4. Nêu các lý do kinh doanh, kỹ thuật và an toàn khiến phần mềm cần được kiểm chứng trước và sau phát hành.
5. Viết một test case cơ bản, so sánh kết quả mong đợi với kết quả thực tế, ghi nhận một lỗi có thể tái hiện và hiểu giới hạn của kết quả kiểm thử.
6. Nhận diện cách mức độ rủi ro ảnh hưởng đến việc ưu tiên kiểm thử.

## 1. Bắt đầu bằng một tình huống thực tế

Một ứng dụng bán hàng quy định: **đơn hàng từ 1.000.000 đồng trở lên được miễn phí vận chuyển**. Lập trình viên hoàn thành tính năng, thử đơn 1.200.000 đồng và thấy phí vận chuyển bằng 0. Màn hình chạy mượt, nút thanh toán hoạt động, nên đội dự án nghĩ tính năng đã sẵn sàng.

Ngày phát hành, khách đặt hàng đúng **1.000.000 đồng** lại bị thu **30.000 đồng** phí vận chuyển. Tính năng có vẻ đúng với nhiều đơn hàng, nhưng sai ngay tại ngưỡng quan trọng mà chương trình khuyến mại công bố.

Hãy nhìn tình huống này theo ba góc độ:

- **Người dùng:** “Ứng dụng tính tiền không đúng cam kết.”
- **Nhóm phát triển:** “Đường điều kiện có thể đã dùng toán tử sai tại điểm biên.”
- **Người kiểm thử:** “Yêu cầu nói ‘từ 1.000.000 đồng trở lên’; cần kiểm tra giá trị dưới ngưỡng, bằng ngưỡng và trên ngưỡng, đồng thời lưu bằng chứng khi kết quả thực tế khác mong đợi.”

Đây chính là giá trị của kiểm thử: **đặt câu hỏi có căn cứ về hành vi của sản phẩm, thu thập bằng chứng và phát hiện rủi ro trước khi rủi ro gây thiệt hại**. Ví dụ này sẽ được dùng xuyên suốt bài học.

## 2. Kiểm thử phần mềm là gì?

**Kiểm thử phần mềm (software testing)** là tập hợp các hoạt động nhằm **đánh giá phần mềm và các sản phẩm công việc liên quan**, tìm khiếm khuyết, xác minh mức độ đáp ứng yêu cầu, kiểm tra mức độ phù hợp với nhu cầu sử dụng và cung cấp thông tin về chất lượng, rủi ro cho người ra quyết định.

Một cách diễn đạt thực hành:

> Kiểm thử là đặt một câu hỏi có thể kiểm chứng về sản phẩm, xác định bằng chứng cần quan sát và đánh giá kết quả so với một căn cứ đáng tin cậy.

Kiểm thử **không chỉ là chạy ứng dụng và bấm thử**. Nó có thể bao gồm:

- Đọc yêu cầu, trao đổi với người dùng để phát hiện cách hiểu mâu thuẫn.
- Xem xét thiết kế, mã nguồn hoặc quy tắc nghiệp vụ khi chưa chạy phần mềm (**kiểm thử tĩnh**).
- Chuẩn bị dữ liệu, môi trường và thao tác để quan sát phần mềm khi chạy (**kiểm thử động**).
- So sánh kết quả thực tế với kết quả mong đợi, ghi nhận sự khác biệt.
- Đánh giá mức độ ảnh hưởng, kiểm tra bản sửa lỗi và báo cáo rủi ro còn lại.

### 2.1. Từ yêu cầu đến bằng chứng

Với quy tắc miễn phí vận chuyển, ta có một chuỗi suy luận đơn giản:

| Thành phần | Trong ví dụ |
| --- | --- |
| **Căn cứ kiểm thử (test basis)** | Quy tắc đã được xác nhận: “Tổng tiền hàng từ 1.000.000 đồng trở lên được miễn phí vận chuyển.” |
| **Điều kiện kiểm thử (test condition)** | Cách hệ thống xác định phí vận chuyển tại ngưỡng 1.000.000 đồng. |
| **Dữ liệu đầu vào** | Tổng tiền hàng = 1.000.000 đồng. |
| **Kết quả mong đợi (expected result)** | Phí vận chuyển = 0 đồng. |
| **Kết quả thực tế (actual result)** | Giao diện hiển thị phí vận chuyển = 30.000 đồng. |
| **Đánh giá** | **Fail**: kết quả khác điều được quy định; cần điều tra nguyên nhân. |

Kết quả mong đợi phải bắt nguồn từ **yêu cầu, đặc tả, quy tắc nghiệp vụ, hợp đồng API hoặc hành vi đã được bên liên quan xác nhận**. Khi yêu cầu chưa rõ, người kiểm thử cần đặt câu hỏi để làm rõ. Không nên coi cảm giác “có vẻ hợp lý” là một tiêu chuẩn kiểm thử đáng tin cậy.

### 2.2. Kiểm thử có nhất thiết phải chạy chương trình?

Không. Ví dụ, ngay lúc đọc một đặc tả có câu “đơn hàng lớn hơn 1.000.000 đồng được miễn phí vận chuyển”, người kiểm thử có thể nhận ra câu này **khác** với chương trình khuyến mại “từ 1.000.000 đồng trở lên”. Phát hiện và xử lý điểm không nhất quán trước khi viết mã cũng là một hoạt động kiểm thử tĩnh hữu ích.

Khi chạy chương trình với dữ liệu 1.000.000 đồng và quan sát phí vận chuyển, chúng ta đang thực hiện kiểm thử động. Cả hai đều giúp giảm rủi ro, nhưng bằng các loại bằng chứng khác nhau.

## 3. Error, defect và failure khác nhau thế nào?

Ba thuật ngữ này liên quan với nhau nhưng **không đồng nghĩa**:

| Thuật ngữ | Bản chất | Ví dụ miễn phí vận chuyển |
| --- | --- | --- |
| **Error (human error/mistake)** | Một sai sót do con người khi hiểu, thiết kế, lập trình hoặc cấu hình. | Lập trình viên hiểu nhầm “từ 1.000.000 đồng” thành “lớn hơn 1.000.000 đồng”. |
| **Defect (bug/fault)** | Khiếm khuyết nằm trong một sản phẩm công việc như yêu cầu, thiết kế, mã nguồn hoặc cấu hình. | Mã dùng dấu `>` thay cho dấu `>=`. |
| **Failure** | Hành vi quan sát được của hệ thống không đáp ứng chức năng hoặc kết quả đã được yêu cầu trong điều kiện cụ thể. | Đơn đúng 1.000.000 đồng bị tính thêm 30.000 đồng phí vận chuyển. |

Một đoạn mã minh họa khiếm khuyết:

~~~javascript
function tinhPhiVanChuyen(tongTienHang) {
  // Lỗi: trường hợp đúng 1.000.000 bị tính phí.
  return tongTienHang > 1_000_000 ? 0 : 30_000;
}
~~~

Quy tắc đã xác nhận yêu cầu dùng `>=`:

~~~javascript
function tinhPhiVanChuyen(tongTienHang) {
  return tongTienHang >= 1_000_000 ? 0 : 30_000;
}
~~~

Chuỗi nguyên nhân thường có dạng:

~~~mermaid
flowchart LR
    A["Con người hiểu/thiết kế sai<br/>(error)"] --> B["Quy tắc hoặc mã bị sai<br/>(defect)"]
    B --> C["Đúng dữ liệu và điều kiện kích hoạt"]
    C --> D["Hệ thống xử lý sai<br/>(failure)"]
    D --> E["Hậu quả với người dùng / doanh nghiệp"]
~~~

Cần ghi nhớ một vài sắc thái:

- **Không phải mọi defect đều gây failure trong mỗi lần chạy.** Ví dụ mã sai ở ngưỡng 1.000.000 đồng vẫn cho kết quả đúng khi nhập 1.200.000 đồng. Điều kiện kích hoạt chưa xuất hiện thì khiếm khuyết có thể vẫn bị che giấu.
- **Defect không chỉ nằm trong mã nguồn.** Một yêu cầu sai, thiết kế thiếu, cấu hình nhầm hoặc bộ dữ liệu chuẩn bị không đúng đều có thể là khiếm khuyết của sản phẩm công việc.
- **Quan sát thấy failure chưa đủ để kết luận chính xác nguyên nhân.** Biểu hiện lỗi có thể liên quan mã, cấu hình, dữ liệu, môi trường hoặc sự kết hợp của nhiều yếu tố. Cần điều tra trước khi quy trách nhiệm.
- Trong trao đổi hằng ngày, mọi người thường dùng từ “lỗi” cho cả ba. Khi viết báo cáo kỹ thuật, phân biệt chúng giúp mô tả vấn đề rõ hơn.

### Kiểm thử và gỡ lỗi có vai trò khác nhau

**Kiểm thử (testing)** thiết kế phép kiểm tra, thực thi hoặc xem xét, rồi tìm và báo cáo bằng chứng về vấn đề. **Gỡ lỗi (debugging)** điều tra nguyên nhân, xác định chỗ sai và sửa chữa. Sau khi sửa, cần **retest** để xác nhận lỗi cụ thể đã được xử lý; sau đó có thể cần **regression testing** để kiểm tra thay đổi không làm hỏng hành vi đã hoạt động trước đây.

Các hoạt động này liên kết với nhau, nhưng không nên coi việc phát hiện failure là đã tìm được nguyên nhân hoặc đã sửa xong defect.

## 4. Vì sao phần mềm cần được kiểm chứng?

Phần mềm tác động đến hoạt động kinh doanh và đời sống thông qua những quy tắc nhỏ: tính phí, chuyển tiền, phân quyền, lưu hồ sơ, gửi thông báo hay điều khiển thiết bị. Sai lệch nhỏ có thể tạo hậu quả lớn khi xảy ra thường xuyên hoặc ở chức năng quan trọng.

### 4.1. Giảm nguy cơ gây thiệt hại

Hệ thống có thể tạo ra thiệt hại về:

- **Tài chính:** tính sai giá, hoàn tiền hai lần, trừ tiền không đúng.
- **Dữ liệu và quyền riêng tư:** lộ thông tin, mất bản ghi, tài khoản xem được dữ liệu không thuộc quyền.
- **Vận hành:** lỗi đăng nhập khiến nhân viên không thể làm việc, lỗi tích hợp làm đơn hàng mắc kẹt.
- **An toàn:** phần mềm trong thiết bị y tế, giao thông hoặc hệ thống điều khiển phản ứng sai trong tình huống nguy hiểm.
- **Uy tín và tuân thủ:** khách hàng mất niềm tin, quy trình có thể không đáp ứng nghĩa vụ pháp lý hoặc hợp đồng.

Không phải mọi lỗi đều có mức độ nghiêm trọng như nhau. Lỗi sai màu một biểu tượng thường khác xa lỗi tính sai tổng thanh toán. Vì vậy, kiểm thử có giá trị nhất khi tập trung vào **tác động có thể xảy ra và khả năng xảy ra**.

### 4.2. Phát hiện sai lệch giữa cách hiểu và nhu cầu thật

Một chương trình có thể chạy **đúng như mã đã viết** nhưng vẫn giải quyết **sai nhu cầu**. Ví dụ hệ thống miễn phí vận chuyển cho đơn trên 1.000.000 đồng hoàn toàn nhất quán với một đặc tả ghi “lớn hơn 1.000.000 đồng”; tuy nhiên chiến dịch kinh doanh thực sự muốn tính cả đơn bằng ngưỡng.

Nếu chỉ so đầu ra với đặc tả sai, nhóm dự án có thể bỏ sót vấn đề. Người kiểm thử cần kiểm tra cả **tính đúng theo tài liệu** và **tính phù hợp với nhu cầu sử dụng**.

### 4.3. Giảm chi phí sửa chữa và làm lại

Khi phát hiện yêu cầu mơ hồ ngay ở buổi phân tích, nhóm có thể chỉnh một câu. Nếu phát hiện sau khi viết mã, kết nối hệ thống, phát hành ứng dụng và nhận phản ánh từ khách hàng, việc xử lý thường cần thêm phân tích, sửa mã, kiểm tra lại, triển khai và truyền thông.

Chi phí thực tế phụ thuộc dự án; không có một tỷ lệ cố định áp dụng cho mọi phần mềm. Dù vậy, **phát hiện sai sót sớm giúp tránh để chúng lan sang nhiều hiện vật và thành phần khác**.

### 4.4. Cung cấp thông tin đáng tin cho quyết định phát hành

Kết quả kiểm thử giúp nhóm trả lời:

- Các chức năng thiết yếu đã được kiểm tra ở những tình huống nào?
- Có lỗi nghiêm trọng nào chưa được giải quyết không?
- Môi trường và dữ liệu kiểm thử có đại diện cho thực tế không?
- Những rủi ro nào còn tồn tại, ai chấp nhận chúng và vì sao?

Kiểm thử **không tự quyết định có phát hành hay không**; người có trách nhiệm sản phẩm, kỹ thuật và vận hành dùng bằng chứng kiểm thử cùng những yếu tố khác để đưa ra quyết định.

### 4.5. Kiểm soát rủi ro khi sản phẩm thay đổi

Sau mỗi lần sửa lỗi, cập nhật thư viện, thay quy tắc tính phí hoặc tích hợp đối tác, hành vi cũ có thể bị ảnh hưởng. Kiểm thử vì thế diễn ra **xuyên suốt vòng đời phần mềm**, không chỉ ngay trước ngày phát hành. Một bộ kiểm thử hồi quy phù hợp giúp nhận biết những ảnh hưởng không mong muốn của thay đổi.

## 5. Verification và validation: hai câu hỏi bổ sung cho nhau

Hai khái niệm này đặc biệt quan trọng khi đánh giá “phần mềm đúng”:

| Khía cạnh | Verification — Xác minh | Validation — Thẩm định tính phù hợp |
| --- | --- | --- |
| Câu hỏi trọng tâm | **Sản phẩm có đáp ứng yêu cầu/đặc tả đã quy định không?** | **Sản phẩm có đáp ứng nhu cầu và mục đích sử dụng thực tế không?** |
| Đối chiếu với | Yêu cầu, thiết kế, hợp đồng giao diện, tiêu chí đã đặc tả. | Nhu cầu người dùng, bối cảnh nghiệp vụ, tình huống sử dụng dự kiến. |
| Ví dụ | Kiểm tra phí vận chuyển bằng 0 khi tổng tiền bằng 1.000.000 đồng theo quy tắc đã phê duyệt. | Xác nhận chính sách miễn phí vận chuyển và cách hiển thị tại thanh toán thực sự rõ ràng, đúng mong muốn của khách hàng và kinh doanh. |
| Hoạt động minh họa | Review yêu cầu và thiết kế; kiểm tra logic tính phí; kiểm thử theo đặc tả. | Trao đổi với người dùng; thử nghiệm kịch bản mua hàng thực; kiểm thử chấp nhận theo nhu cầu. |

Cách nhớ quen thuộc là **“Are we building the product right?”** (verification) và **“Are we building the right product?”** (validation). Đây là cách nhớ ngắn gọn, không phải định nghĩa đầy đủ cho mọi tiêu chuẩn hoặc tổ chức.

**Ví dụ sự lệch nhau:** Nếu văn bản yêu cầu sai thành “chỉ đơn > 1.000.000 đồng”, chương trình có thể *pass verification* so với văn bản đó nhưng *fail validation* so với nhu cầu khuyến mại thật. Do vậy phải bảo đảm căn cứ kiểm thử đúng và được thống nhất.

Verification và validation không phải hai giai đoạn cứng nhắc tách biệt; dự án có thể thực hiện các hoạt động này nhiều lần, tại nhiều thời điểm.

## 6. Kiểm thử nằm ở đâu trong hoạt động bảo đảm chất lượng?

Một số thuật ngữ dễ bị dùng lẫn:

- **Quality Assurance (QA — bảo đảm chất lượng):** chú trọng tạo và cải thiện quá trình làm việc để ngăn ngừa vấn đề chất lượng, ví dụ chuẩn hóa yêu cầu, quy trình review, điều kiện hoàn thành.
- **Quality Control (QC — kiểm soát chất lượng):** đánh giá kết quả tạo ra để xác định mức độ đáp ứng tiêu chuẩn hoặc yêu cầu, ví dụ kiểm tra sản phẩm và ghi nhận khiếm khuyết.
- **Testing — kiểm thử:** hoạt động cụ thể nhằm đánh giá sản phẩm công việc hoặc hệ thống và phát hiện vấn đề; thường là một phần quan trọng của QC, đồng thời cung cấp thông tin để cải thiện QA.
- **Debugging — gỡ lỗi:** tìm nguyên nhân và sửa khiếm khuyết đã được nhận biết.

Tổ chức khác nhau có thể đặt tên nhóm, phạm vi trách nhiệm QA/QC và người kiểm thử khác nhau. Điều quan trọng là **chức năng kiểm tra chất lượng cần được phối hợp**, không phải chỉ thuộc về một chức danh: người phân tích nghiệp vụ làm rõ yêu cầu; lập trình viên viết và kiểm tra mã; người kiểm thử thiết kế, thực thi và báo cáo; người phụ trách sản phẩm xác nhận giá trị sử dụng.

## 7. Các góc nhìn cơ bản khi chọn cách kiểm thử

Một hệ thống có thể được kiểm thử từ nhiều góc nhìn. Các cách phân loại sau **giao nhau** và có thể kết hợp, không phải những phương án loại trừ nhau.

### Theo cách tiếp cận

| Cách tiếp cận | Mô tả | Ví dụ |
| --- | --- | --- |
| **Kiểm thử tĩnh (static testing)** | Xem xét tài liệu, thiết kế, mã mà không cần thực thi phần mềm đang xét. | Review quy tắc ngưỡng miễn phí vận chuyển, phát hiện “>” và “>=” được mô tả không nhất quán. |
| **Kiểm thử động (dynamic testing)** | Thực thi một thành phần/hệ thống và quan sát kết quả. | Chạy tính phí với đơn đúng 1.000.000 đồng. |

### Theo cấp độ

| Cấp độ phổ biến | Đối tượng chính | Câu hỏi ví dụ |
| --- | --- | --- |
| **Component/Unit** | Hàm, lớp hoặc đơn vị nhỏ. | Hàm tính phí trả về 0 ở đúng ngưỡng không? |
| **Integration** | Tương tác giữa những thành phần hoặc dịch vụ. | API giỏ hàng và dịch vụ tính phí có dùng cùng quy tắc không? |
| **System** | Hệ thống hoàn chỉnh trong một luồng nghiệp vụ. | Khách đặt hàng, nhìn thấy phí và thanh toán đúng tổng số tiền không? |
| **Acceptance** | Mức độ đáp ứng tiêu chí chấp nhận và nhu cầu sử dụng. | Đại diện kinh doanh chấp nhận hành vi khuyến mại ở mọi tình huống đã thống nhất không? |

### Theo mục tiêu

- **Kiểm thử chức năng:** phần mềm *làm gì* — tính phí, đăng nhập, áp mã giảm giá, phân quyền.
- **Kiểm thử phi chức năng:** phần mềm *hoạt động tốt đến đâu* — hiệu năng, khả dụng, bảo mật, độ tin cậy, khả năng truy cập.
- **Kiểm thử thủ công:** con người thực hiện thao tác hoặc đánh giá trực tiếp; phù hợp khi khám phá trải nghiệm, đánh giá nội dung, tình huống thay đổi nhiều.
- **Kiểm thử tự động:** công cụ chạy các kiểm tra lặp lại và so kết quả theo tiêu chí đã lập trình; thường hữu ích cho logic ổn định, hồi quy thường xuyên.

Một test case có thể đồng thời là **kiểm thử chức năng, ở cấp hệ thống và được tự động hóa**. Tự động hóa tiết kiệm công lặp lại nhưng vẫn cần thiết kế điều kiện kiểm thử, dữ liệu và kết quả mong đợi chính xác.

## 8. Thực hiện một phép kiểm thử cơ bản

Thay vì thử ngẫu nhiên, hãy đi qua chuỗi công việc có mục đích.

### Bước 1. Xác định điều cần kiểm chứng

Đọc yêu cầu và hỏi rõ các điểm chưa thống nhất:

- Tổng tiền nào được dùng để so ngưỡng: trước hay sau giảm giá?
- Phí vận chuyển mặc định được lấy từ bảng giá nào?
- Đơn vị tiền tệ và cách làm tròn ra sao?
- Quy tắc áp dụng với đơn hủy, đơn hoàn tiền hoặc một số khu vực đặc biệt không?

**Giả định cho ví dụ học tập:** tổng tiền hàng là số nguyên đồng Việt Nam, đã được hệ thống tính hợp lệ; chưa xét giảm giá, khu vực hay phí tùy đối tác. Phí mặc định là 30.000 đồng. Khi dùng trong dự án thật, mọi giả định này cần được xác nhận.

### Bước 2. Chọn điều kiện và dữ liệu kiểm thử

Một phép kiểm thử tốt không chỉ dùng dữ liệu “đẹp”. Đặc biệt với ngưỡng số, hãy thử **dưới, bằng và trên biên**:

| Mã | Tổng tiền hàng (VND) | Phí vận chuyển mong đợi | Lý do chọn |
| --- | ---: | ---: | --- |
| TC-SHIP-001 | 999.999 | 30.000 | Ngay dưới ngưỡng |
| TC-SHIP-002 | 1.000.000 | 0 | Đúng ngưỡng — trường hợp dễ lộ khiếm khuyết |
| TC-SHIP-003 | 1.000.001 | 0 | Ngay trên ngưỡng |
| TC-SHIP-004 | 1.200.000 | 0 | Trường hợp bình thường trên ngưỡng |
| TC-SHIP-005 | 500.000 | 30.000 | Trường hợp bình thường dưới ngưỡng |

Dữ liệu âm, dữ liệu thiếu hoặc chuỗi ký tự là những tình huống cần xem xét thêm khi kiểm tra **lớp nhận đầu vào**. Tuy nhiên, không tự áp đặt phí vận chuyển cho đầu vào không hợp lệ khi yêu cầu chưa nêu; trước tiên phải thống nhất hệ thống nên từ chối, chuẩn hóa hay báo lỗi như thế nào.

### Bước 3. Viết test case đủ để người khác thực hiện lại

Ví dụ cho trường hợp quan trọng:

| Trường thông tin | Nội dung |
| --- | --- |
| **ID** | TC-SHIP-002 |
| **Mục tiêu** | Kiểm tra đơn đúng ngưỡng được miễn phí vận chuyển. |
| **Căn cứ** | Quy tắc đã thống nhất: “Đơn từ 1.000.000 đồng trở lên miễn phí vận chuyển.” |
| **Tiền điều kiện** | Ứng dụng hoạt động; giỏ hàng có sản phẩm hợp lệ; khu vực áp dụng quy tắc trong bài. |
| **Dữ liệu** | Tổng tiền hàng = 1.000.000 đồng. |
| **Bước thực hiện** | 1. Mở giỏ hàng. 2. Đặt tổng tiền hàng đúng 1.000.000 đồng. 3. Chuyển đến màn hình thanh toán. 4. Quan sát dòng phí vận chuyển và tổng tiền. |
| **Kết quả mong đợi** | Phí vận chuyển = 0 đồng; tổng thanh toán không cộng thêm 30.000 đồng phí vận chuyển. |
| **Kết quả thực tế** | *Được điền sau khi thực thi.* |
| **Trạng thái** | *Pass/Fail/Blocked/Not run tùy kết quả và quy ước của nhóm.* |

Một test case hữu ích phải **rõ điều kiện, có căn cứ, tái thực hiện được và có kết quả kiểm tra được**. Tránh mô tả mơ hồ như “kiểm tra miễn phí vận chuyển hoạt động ổn”.

### Bước 4. Chuẩn bị môi trường và dữ liệu

Đảm bảo phiên bản ứng dụng, cấu hình khuyến mại, dữ liệu sản phẩm và dịch vụ tính phí khớp với mục đích của bài test. Nếu hai môi trường dùng cấu hình khác nhau, kết quả có thể không so sánh được.

Ưu tiên **tài khoản thử nghiệm và dữ liệu giả lập/an toàn**. Hạn chế dùng thông tin cá nhân thật hoặc giao dịch tài chính thật khi không cần thiết. Ghi lại phiên bản, thời điểm và dữ liệu chủ chốt để hỗ trợ tái hiện failure.

### Bước 5. Thực thi, so sánh và ghi nhận

Giả sử khi thực thi TC-SHIP-002, ứng dụng hiển thị:

- Mong đợi: **0 đồng** phí vận chuyển.
- Thực tế: **30.000 đồng** phí vận chuyển.
- Đánh giá: **Fail** vì sai với quy tắc đã thống nhất.

Một báo cáo khiếm khuyết có thể viết:

> **Tiêu đề:** Đơn hàng đúng 1.000.000 đồng vẫn bị tính 30.000 đồng phí vận chuyển.  
> **Môi trường:** Bản build thử nghiệm và cấu hình khuyến mại đang dùng (đính kèm mã phiên bản thực tế khi chạy).  
> **Tiền điều kiện:** Quy tắc miễn phí vận chuyển đang bật; giỏ hàng hợp lệ.  
> **Các bước tái hiện:** 1. Tạo giỏ hàng tổng tiền 1.000.000 đồng. 2. Mở thanh toán. 3. Quan sát phí vận chuyển.  
> **Mong đợi:** 0 đồng. **Thực tế:** 30.000 đồng.  
> **Bằng chứng:** Ảnh chụp màn hình, log hoặc phản hồi API nếu có; loại bỏ dữ liệu nhạy cảm.  
> **Ảnh hưởng:** Khách hàng ở đúng ngưỡng có thể bị thu phí trái chính sách.  
> **Mức độ nghiêm trọng/ưu tiên:** Đề xuất theo tác động nghiệp vụ; cần nhóm dự án thống nhất.

Không gán ngay nguyên nhân “lập trình viên dùng sai toán tử” trong báo cáo nếu chưa có bằng chứng. Test report mô tả **điều đã quan sát**; phân tích nguyên nhân là bước điều tra tiếp theo.

### Bước 6. Kiểm tra bản sửa và ảnh hưởng liên quan

Sau khi đội phát triển sửa logic:

1. Chạy lại **TC-SHIP-002** để xác nhận lỗi ở ngưỡng đã hết (**retest**).
2. Chạy lại các trường hợp dưới và trên ngưỡng, cũng như các luồng tính tổng đơn hàng liên quan (**regression testing**).
3. Cập nhật trạng thái lỗi, kết quả và bằng chứng. Một test case chỉ *Pass* trên môi trường, phiên bản và dữ liệu đã chạy; không phải bằng chứng mọi phiên bản đều đúng.

## 9. Có cần kiểm thử tất cả các trường hợp?

Trong phần lớn hệ thống thực tế, số tổ hợp đầu vào, trạng thái, thiết bị, quyền truy cập, tải và tương tác quá lớn để thử hết. Do đó, **kiểm thử toàn diện tuyệt đối thường không khả thi**. Kiểm thử giúp tăng độ tin cậy và phát hiện khiếm khuyết, **không chứng minh rằng phần mềm hoàn toàn không có lỗi**.

Ví dụ với hệ thống thanh toán có 5 loại tài khoản, 6 phương thức thanh toán, 4 trạng thái mã giảm giá và 3 mức kết nối mạng, chỉ riêng các chiều này đã tạo ra:

~~~text
5 × 6 × 4 × 3 = 360 tổ hợp
~~~

Chưa tính số tiền, thời điểm, trạng thái đơn, hệ điều hành, số lần thử lại và tình huống cạnh tranh đồng thời. Cần lựa chọn thông minh dựa trên rủi ro và kỹ thuật thiết kế test, thay vì chọn ngẫu nhiên vài trường hợp cho đủ số lượng.

### 9.1. Ưu tiên theo rủi ro

Rủi ro có thể xem xét qua hai chiều: **khả năng xảy ra** và **mức độ tác động**. Đây là một công cụ ưu tiên, không phải công thức bảo đảm độ an toàn.

| Tình huống | Tác động điển hình | Hướng ưu tiên |
| --- | --- | --- |
| Khách bị trừ tiền hai lần khi nhấn thanh toán lại | Rất lớn | Kiểm tra kỹ các trường hợp retry, mất kết nối, xử lý giao dịch trùng. |
| Khách đúng ngưỡng miễn phí vận chuyển bị tính phí | Đáng kể | Kiểm tra biên giá, quy tắc áp dụng và tích hợp giỏ hàng/thanh toán. |
| Biểu tượng trên trang thông tin bị lệch nhẹ | Thường thấp hơn | Vẫn ghi nhận, nhưng có thể kiểm tra sau các luồng trọng yếu. |

Nhận định trên mang tính minh họa. Một vấn đề hiển thị cũng có thể rất nghiêm trọng nếu che nút cấp cứu hoặc thông tin bắt buộc. **Bối cảnh quyết định rủi ro**, không phải tên loại lỗi.

### 9.2. “Đã kiểm thử” không đồng nghĩa “đã bao phủ đủ”

Đếm số test case đã chạy chỉ phản ánh khối lượng hoạt động. Ví dụ, 100 bài kiểm tra giao diện đều đạt nhưng chưa thử hoàn tiền hoặc phân quyền thì chưa thể khẳng định hệ thống an toàn.

Một số câu hỏi đánh giá mức bao phủ thiết thực:

- Các **yêu cầu quan trọng** đã có test case và đã thực thi chưa?
- Các **luồng nghiệp vụ có rủi ro cao** đã được thử trong tình huống bình thường và bất thường chưa?
- Các **giá trị biên**, quyền truy cập, tích hợp, lỗi mạng và dữ liệu không hợp lệ đã được cân nhắc chưa?
- Những kiểm thử nào chưa thực hiện, vì lý do gì và rủi ro còn lại là gì?

Tùy mục tiêu có thể theo dõi độ bao phủ yêu cầu, luồng, điều kiện, nhánh mã hoặc rủi ro. Các chỉ số đó không thay thế đánh giá chất lượng của phép kiểm thử. **Tỷ lệ test pass cao vẫn có thể che giấu một failure nghiêm trọng trong luồng cốt lõi.**

## 10. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng hơn |
| --- | --- |
| “Chương trình chạy được là đã được kiểm thử.” | Khởi động thành công không chứng minh chức năng, dữ liệu, bảo mật hoặc các tình huống biên hoạt động đúng. |
| “Không tìm thấy bug nghĩa là không có bug.” | Không quan sát thấy failure trong phạm vi thử nghiệm chỉ là bằng chứng giới hạn trong phạm vi đó. |
| “Tester phải tìm ra toàn bộ lỗi.” | Phạm vi kiểm thử là hữu hạn; công việc cần tập trung vào rủi ro, chất lượng bằng chứng và thông tin hỗ trợ quyết định. |
| “Kiểm thử chỉ diễn ra sau khi lập trình xong.” | Có thể review yêu cầu, thiết kế và điều kiện chấp nhận từ rất sớm; tiếp tục kiểm thử khi thay đổi và vận hành. |
| “Test tự động luôn tốt hơn test thủ công.” | Tự động phù hợp kiểm tra lặp lại có tiêu chí rõ; con người vẫn cần khám phá, đánh giá trải nghiệm và phân tích tình huống mới. |
| “100% test pass đồng nghĩa sẵn sàng phát hành.” | Cần xem test có đại diện rủi ro không, lỗi còn tồn tại, điều kiện môi trường và rủi ro chưa kiểm chứng. |

## 11. Bài thực hành ngắn: chức năng đặt lại mật khẩu

**Yêu cầu giả định:** Người dùng yêu cầu đặt lại mật khẩu. Hệ thống gửi mã xác nhận **6 chữ số**, mã có hiệu lực **10 phút**, và chỉ mã hợp lệ mới cho phép đặt mật khẩu mới. Giả sử thời hạn được tính từ khi hệ thống phát hành mã; chưa có đặc tả về số lần nhập sai hoặc tái sử dụng mã.

Hãy thử tự trả lời trước khi đọc gợi ý:

1. Hành vi nào cần **verification** theo yêu cầu và câu hỏi nào giúp **validation** theo nhu cầu người dùng?
2. Đề xuất ít nhất năm điều kiện kiểm thử, bao gồm trường hợp bình thường, biên và bất thường.
3. Nếu hệ thống chấp nhận mã sau 11 phút, đâu là failure quan sát được? Cần thông tin gì trước khi khẳng định nguyên nhân defect?
4. Nếu chỉ có thời gian kiểm thử hạn chế, điều kiện nào nên ưu tiên và vì sao?

**Gợi ý đối chiếu:**

- Verification: mã gồm sáu chữ số, chấp nhận mã hợp lệ trước khi hết hạn, từ chối mã quá hạn. Validation: người dùng có nhận được mã, hiểu thông báo hết hạn và hoàn tất đặt lại mật khẩu thuận lợi, an toàn không?
- Các phép thử có thể gồm mã đúng khi còn hạn; mã sai; mã thiếu một chữ số; mã không phải chữ số; mã đã hết hạn; thử tại hoặc sát thời điểm hết hạn (cần thống nhất chính xác quy tắc thời điểm **bằng 10 phút**); mã của tài khoản A dùng cho tài khoản B; yêu cầu mã mới sau khi mã trước còn hiệu lực.
- Nếu mã được chấp nhận sau 11 phút thì **failure** là chấp nhận mã đã hết hiệu lực, trái yêu cầu. Nguyên nhân có thể nằm ở cách so thời gian, múi giờ/đồng hồ, cấu hình TTL hoặc kiểm tra phía máy chủ; cần điều tra bằng log, thời điểm phát hành và thời điểm kiểm tra.
- Ưu tiên cao cho việc **từ chối mã sai/quá hạn**, ngăn dùng mã của tài khoản khác và bảo vệ việc đổi mật khẩu, bởi failure ở đây có thể ảnh hưởng trực tiếp đến quyền truy cập. Những hành vi chưa có yêu cầu, như hạn mức nhập sai hay việc vô hiệu mã cũ, cần hỏi rõ thay vì tự gán kết quả mong đợi.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Khi kiểm tra đơn 1.200.000 đồng, phí vận chuyển bằng 0. Có thể kết luận tính năng miễn phí vận chuyển không có bug không?

**Đáp án:** Không. Chỉ biết trường hợp đó cho kết quả phù hợp; lỗi tại ngưỡng 1.000.000 đồng vẫn có thể tồn tại.

**Câu 2.** Một lập trình viên hiểu sai yêu cầu, viết `>` thay vì `>=`, rồi khách bị tính thêm phí. Hãy gọi tên ba mắt xích.

**Đáp án:** Hiểu nhầm là **error**; toán tử sai trong mã là **defect**; thu phí sai khi chạy đúng ngưỡng là **failure**.

**Câu 3.** Vì sao test case cần có kết quả mong đợi, không chỉ có thao tác?

**Đáp án:** Vì nếu không có tiêu chí kiểm chứng, người thực hiện khó xác định hành vi quan sát được là đúng hay sai, khó tái hiện và khó báo cáo nhất quán.

**Câu 4.** Đội dự án có 98% test case pass nhưng luồng thanh toán đôi khi trừ tiền hai lần. Tỷ lệ pass có đủ để quyết định phát hành không?

**Đáp án:** Không. Cần cân nhắc tác động của failure nghiêm trọng, mức bao phủ các luồng quan trọng và rủi ro còn lại; không dùng một tỷ lệ tổng hợp thay cho đánh giá rủi ro.

## 13. Tổng kết và liên hệ những bài tiếp theo

- **Kiểm thử** là hoạt động có mục đích nhằm đánh giá chất lượng, phát hiện vấn đề và cung cấp bằng chứng về rủi ro; có thể thực hiện bằng cả review tĩnh và chạy phần mềm.
- **Error → defect → failure** giúp phân biệt sai sót của con người, khiếm khuyết trong sản phẩm công việc và hành vi sai được quan sát.
- **Verification** kiểm tra việc đáp ứng yêu cầu đã xác định; **validation** xem sản phẩm có phù hợp với nhu cầu sử dụng thật hay không.
- Phần mềm cần được kiểm chứng vì sai sót có thể ảnh hưởng trực tiếp đến tiền bạc, dữ liệu, an toàn, vận hành và lòng tin; kiểm thử còn hỗ trợ quyết định phát hành và kiểm soát thay đổi.
- Một **test case** tốt gắn với yêu cầu, điều kiện và dữ liệu rõ ràng, có kết quả mong đợi, kết quả thực tế và bằng chứng có thể tái hiện.
- Kiểm thử không thể chứng minh hết lỗi; cần ưu tiên các điều kiện có **rủi ro lớn**, quan sát mức bao phủ có ý nghĩa và công khai những gì chưa được kiểm chứng.

Từ nền tảng này, các phần tiếp theo của module sẽ đi sâu hơn vào **cấp độ và loại kiểm thử; thiết kế test case; chuẩn bị dữ liệu, môi trường; chọn kiểm thử thủ công hay tự động; ghi nhận và theo dõi lỗi; đánh giá mức bao phủ dựa trên rủi ro**. Mỗi kỹ thuật đều phục vụ cùng một câu hỏi: **chúng ta có đủ bằng chứng để tin phần mềm phù hợp với yêu cầu và mục đích sử dụng trong bối cảnh đang xét hay chưa?**
