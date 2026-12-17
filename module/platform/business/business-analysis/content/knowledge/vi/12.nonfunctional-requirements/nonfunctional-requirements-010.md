# Phân tích đánh đổi giữa chi phí và các thuộc tính chất lượng

Một phương án có chi phí đầu tư thấp có thể cần nhiều công sức vận hành. Phương án phản hồi nhanh hơn có thể đòi hỏi nguồn lực cao hơn nhưng chưa tạo thêm giá trị nếu điểm chờ nằm ở việc bổ sung hồ sơ. BA cần so sánh **kết quả chất lượng có ý nghĩa, toàn bộ phạm vi chi phí liên quan và các điều kiện không được đánh đổi**.

Trong module BUSINESS_ANALYSIS, công việc này nối nhu cầu với đặc tả, lựa chọn phương án, nghiệm thu và đánh giá giá trị sau thay đổi. BPMN giúp xác định nơi phát sinh công việc; quy tắc DMN và ví dụ giữ đúng kết quả; dữ liệu và SQL hỗ trợ kiểm chứng hiện trạng. Bài dùng hai phương án vận hành phiếu chi giả lập, độc lập với bài Fit-Gap CRM và bài lựa chọn nhà cung cấp.

Sau bài học, bạn có thể:

- Tách điều kiện bắt buộc khỏi phần chất lượng có thể lựa chọn mức đáp ứng.
- Xác định chi phí đầu tư, chuyển đổi và vận hành trên cùng phạm vi/kỳ.
- So sánh phương án bằng bằng chứng thay vì cộng điểm tùy ý.
- Tính chi phí cùng kỳ, mốc bằng chi phí và kiểm tra độ nhạy.
- Viết khuyến nghị có điều kiện cùng rủi ro và bằng chứng cần bổ sung.

## 1. Xác định điều gì đang được đánh đổi

Đánh đổi xuất hiện khi các lựa chọn đáp ứng khác nhau về chi phí, thời gian, khả năng hoặc mức chất lượng. Không nên mặc định mọi thuộc tính luôn xung đột: một thay đổi có thể vừa giảm thao tác vừa giảm sai, hoặc một thiết kế khác có thể cải thiện nhiều mặt.

| Câu hỏi | Nội dung cần làm rõ |
|---|---|
| Mục tiêu | Ai cần kết quả gì, trong tác vụ và bối cảnh nào? |
| Thuộc tính | Hiệu năng, khả dụng, độ tin cậy, khả năng sử dụng, thay đổi hay đối soát nào liên quan? |
| Mức bắt buộc | Có điều kiện tối thiểu hoặc quy tắc nào phải giữ? |
| Phạm vi lựa chọn | Cách làm nào đã được quyết định, phần nào còn có thể so sánh? |
| Chi phí | Tính khoản nào, do ai chịu và trong kỳ nào? |
| Bằng chứng | Số đo, phép thử, ước lượng và giả định có nguồn gì? |
| Quyết định | Ai có quyền chấp nhận lựa chọn và phần rủi ro còn lại? |

“Phương án nào tốt nhất?” chưa đủ cụ thể. Cần biết tốt cho mục tiêu nào, với giới hạn nào và trong thời gian sử dụng dự kiến bao lâu.

## 2. Đặt điều kiện bắt buộc trước khi so phần có thể lựa chọn

Điều kiện bắt buộc có thể là quy tắc nghiệp vụ, điều kiện sử dụng, mức chất lượng tối thiểu hoặc giới hạn chi phí đã được người có thẩm quyền xác nhận. Phải có nguồn và phạm vi, tránh biến sở thích thành bắt buộc.

| Nhóm | Cách xử lý |
|---|---|
| Quy tắc/kết quả không được vi phạm | Phương án phải đáp ứng trước khi được coi là lựa chọn triển khai hợp lệ trong phạm vi |
| Mức chất lượng tối thiểu đã xác nhận | Kiểm tra theo điều kiện đo; thiếu bằng chứng thì chưa kết luận đã đạt |
| Mức cao hơn tối thiểu | Xem lợi ích tăng thêm có ý nghĩa và tương xứng chi phí không |
| Mong muốn chưa có mức đo | Làm rõ nhu cầu, bối cảnh và cách kiểm chứng trước khi chấm điểm |
| Giới hạn nguồn lực đã xác nhận | Kiểm tra tính khả thi hoặc trình đề nghị thay đổi có tác động cụ thể |

Một phương án rẻ nhưng trả sai cấp duyệt không được bù bằng giao diện đẹp. Một phương án có cảnh báo sau khi đã hoàn tiền trùng chưa đáp ứng khả năng ngăn ghi tiền hai lần. Điểm tổng cao không thay việc đạt điều kiện bắt buộc.

### Chưa chứng minh đạt khác với đã chứng minh không đạt

Nếu chưa thử một điều kiện quan trọng, ghi “chưa đủ bằng chứng”. Nếu ca thử cho kết quả sai, ghi “không đạt trong ca/điều kiện thử”. Cả hai đều chưa cho phép coi điều kiện đã đáp ứng, nhưng việc cần làm tiếp khác nhau.

Có thể đánh giá chi phí sửa hoặc bổ sung kiểm chứng cho phương án chưa đạt, rồi so lại phiên bản đã xử lý khoảng thiếu. Không lấy chi phí của bản chưa đủ điều kiện để so như thể đã có cùng phạm vi chất lượng.

## 3. Định nghĩa chất lượng theo tình huống

### 3.1. Mức cao hơn chỉ đáng giá khi phục vụ công việc

| Thuộc tính | Câu hỏi về giá trị tăng thêm |
|---|---|
| Hiệu năng | Giảm một giây ở tác vụ nào có giảm chờ hoặc công việc đáng kể không? |
| Khả dụng | Khoảng không đáp ứng ảnh hưởng vai trò và cửa sổ sử dụng nào? |
| Độ tin cậy | Tình huống gửi lại, gián đoạn hoặc dữ liệu đổi có giữ kết quả đúng không? |
| Khả năng sử dụng | Người dùng có hiểu và làm đúng hơn; nhóm nào còn chưa được thử? |
| Khả năng thay đổi | Quy tắc đổi với tần suất nào; giảm công sửa/kiểm tra ở đâu? |
| Khả năng đối soát | Có thể xác nhận kết quả và xử lý sai lệch bằng nguồn nào? |

Một tỷ lệ cao hơn không tự là lợi ích kinh doanh lớn hơn. Cần hiểu phạm vi, điều kiện và hậu quả. Không áp cùng trọng số cho mọi thuộc tính chỉ vì bảng có từng ấy hàng.

### 3.2. Giữ cùng cách đo khi so phương án

Cần cùng tác vụ, dữ liệu, tải, cửa sổ, nhóm người dùng và định nghĩa kết quả, hoặc giải thích khác biệt. Nếu một phương án thử với 100 hồ sơ nhỏ và phương án kia với tập lớn có nhiều ngoại lệ, không nên so trực tiếp chỉ từ số trung bình.

Một phản hồi nhanh nhưng sai quy tắc vẫn là sai. Nếu báo thời gian phản hồi, cần báo riêng tính đúng và điều kiện thiếu/lỗi, tránh âm thầm loại các ca khó để làm chỉ số tốt hơn.

## 4. Xác định chi phí theo cùng phạm vi và kỳ

### 4.1. Các nhóm chi phí cần khảo sát

| Nhóm | Nội dung có thể liên quan |
|---|---|
| Khám phá/đặc tả | Khảo sát, làm rõ quy tắc, dữ liệu và phương án |
| Xây dựng/cấu hình | Phần thực hiện khả năng và giao tiếp đã chọn |
| Kiểm chứng | Ca chức năng, phẩm chất, tích hợp và sửa phần không đạt |
| Chuyển đổi | Dữ liệu, hướng dẫn, sẵn sàng con người và bàn giao |
| Vận hành định kỳ | Nguồn lực, dịch vụ, công việc duy trì và hỗ trợ |
| Công sức làm lại | Đối soát hoặc sửa sai lệch đã có căn cứ |
| Thay đổi về sau | Cập nhật quy tắc, dữ liệu, giao tiếp hoặc phạm vi |
| Kết thúc/chuyển khỏi phương án | Xuất/chuyển dữ liệu, thay thế hoặc kết thúc sử dụng nếu thuộc kỳ xét |

Không phải mọi khoản áp dụng cho mọi phương án. Cần nêu khoản có trong ước lượng, khoản dùng chung và khoản còn thiếu. Một giá chào chỉ nói chi phí ban đầu chưa là toàn bộ chi phí sử dụng.

### 4.2. Phân biệt loại con số

- **Chi phí được báo/đã xác nhận:** có nguồn và điều kiện cụ thể.
- **Ước lượng:** có cách tính, phạm vi và mức chưa chắc chắn.
- **Giả định kịch bản:** dùng để xem quyết định thay đổi ra sao, chưa phải dự báo chắc chắn.
- **Chi phí công quy đổi:** thời gian làm việc nhân đơn giá phù hợp, chưa tự là tiền mặt tiết kiệm được.

Thời gian trôi qua không tự là giờ công. Giá trị một phiếu bị giao sai không tự là tổn thất bằng số tiền phiếu. Không cộng những đại lượng khác nghĩa rồi gọi là tổng thiệt hại.

### 4.3. Chọn kỳ và cách tính minh bạch

Để so, cần cùng đơn vị tiền, số tháng/năm, thời điểm bắt đầu tính và phạm vi khoản. Nếu dùng giá trị theo thời gian hoặc phương pháp tài chính khác, tham số và căn cứ phải được xác nhận.

Bài thực hành bên dưới dùng tổng tiền đơn giản trong kỳ, **không chiết khấu, không tính thuế hoặc biến động giá**, theo giả định đã nêu. Không gọi kết quả là lợi nhuận, giá trị hiện tại hoặc tỷ suất hoàn vốn khi chưa có mô hình tương ứng.

## 5. Cấu trúc so sánh có thể kiểm tra

Có thể làm theo thứ tự:

1. Làm rõ mục tiêu, phạm vi và kỳ quyết định.
2. Xác định điều kiện bắt buộc cùng cách chứng minh.
3. Kiểm tra các phương án đã có cùng phạm vi cần so chưa.
4. Lập chi phí, kết quả chất lượng, giả định và khoảng thiếu.
5. Kiểm tra lợi ích tăng thêm và các phụ thuộc.
6. Phân tích kịch bản làm quyết định có thể đổi.
7. Trình khuyến nghị có điều kiện, người quyết định và cách kiểm chứng tiếp.

### Ma trận làm việc

| Nội dung | Phương án A | Phương án B | Căn cứ/giới hạn |
|---|---|---|---|
| Điều kiện bắt buộc | Đạt/không đạt/chưa đủ bằng chứng | Tương tự | Ca, nguồn, phiên bản và phạm vi |
| Chất lượng cần xem | Kết quả cùng định nghĩa | Kết quả cùng định nghĩa | Điều kiện thử và mức đại diện |
| Chi phí ban đầu | Khoản và phạm vi | Khoản và phạm vi | Nguồn hoặc giả định |
| Chi phí định kỳ | Đơn vị/kỳ | Đơn vị/kỳ | Khối lượng và điều kiện |
| Khoảng chưa biết | Nội dung và tác động | Nội dung và tác động | Bằng chứng cần bổ sung |
| Rủi ro còn lại | Kịch bản cụ thể | Kịch bản cụ thể | Cách kiểm tra hoặc quản lý được xác nhận |

Nếu dùng điểm/trọng số, định nghĩa tiêu chí, thang và căn cứ trước; kiểm tra độ nhạy của kết quả. Không chấm 5/5 cho một thuộc tính chỉ vì người giới thiệu nói “tốt”. Một ma trận có số chưa chắc khách quan hơn một so sánh có giải thích rõ.

## 6. Bối cảnh phiếu đề nghị chi

### 6.1. Quy tắc bắt buộc của bài

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ phải trả lại, chưa chọn cấp. Không làm tròn ngầm giá trị không nguyên để chuyển tiếp.

Bài chưa có danh mục chứng từ, nguồn người giữ vai trò, ủy quyền hoặc mức mục tiêu thời gian nghiệp vụ. Các phần đó cần làm rõ trong phạm vi thực hiện, không được đổi để giảm chi phí hoặc làm phản hồi nhanh hơn.

### 6.2. Hai loại thời gian không được gộp

**Thời gian phản hồi hệ thống** phải có tác vụ, mốc nhận/phản hồi và điều kiện tải/dữ liệu. **Thời gian chờ nghiệp vụ lượt giao đầu tiên** trong bài là từ giao đến khi người được giao bắt đầu xử lý, theo thời gian trôi qua; lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.

Một phương án phản hồi nhanh hơn chưa tự giảm chờ người duyệt. Cần dữ liệu chuỗi công việc và cơ chế tác động để kết luận.

**Tỷ lệ sai cấp khi giao lần đầu** là số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; giao lại hoặc bản ghi trùng không tạo phiếu mới.

Hai chỉ số nghiệp vụ giúp đánh giá kết quả sau thay đổi. Chúng không tự thay ca nghiệm thu đúng quy tắc hoặc phép thử phản hồi hệ thống.

## 7. Thực hành: so sánh chi phí và chất lượng hai phương án

### Đề bài và giả định

Đây là **hai phương án vận hành phiếu chi giả lập**, không phải hai phương án CRM của bài Fit-Gap và không phải ba hồ sơ của bài lựa chọn nhà cung cấp.

Mục tiêu là chọn hướng đáp ứng cùng phạm vi tiếp nhận, kiểm tra, trả lại, giao cấp và dữ liệu đo đã thống nhất. Trong bài, hai phiên bản được so đều đã vượt qua các ca quy tắc bắt buộc nêu ở phần 6, gồm 0 đồng, số không nguyên, đúng ngưỡng và thiếu chứng từ trên ngưỡng. Kết quả này áp dụng bộ ca và phiên bản đã thử, không bảo đảm mọi tình huống chưa thử.

Các mức tối thiểu giả lập đã được xác nhận để luyện quyết định:

- Ít nhất **95%** yêu cầu phản hồi trong **2 giây** theo cùng tải, dữ liệu, mốc nhận/phản hồi và cách đếm đã chốt của phép thử.
- Tỷ lệ sẵn sàng theo thời gian ít nhất **99%** trong cùng cửa sổ và cùng định nghĩa khả năng sử dụng được đã chốt. Cả thời gian phụ thuộc lỗi và bảo trì trong cửa sổ đều được tính theo thỏa thuận bài.
- Chi phí ban đầu không quá **75 triệu đồng**; tổng chi phí đơn giản trong **36 tháng** không quá **115 triệu đồng** cho các khoản đã xác nhận trong mô hình bài.

Dữ liệu:

| Đại lượng | Phương án A | Phương án B |
|---|---:|---:|
| Chi phí ban đầu, triệu đồng | 40 | 70 |
| Chi phí định kỳ mỗi tháng, triệu đồng | 2 | 1 |
| Tỷ lệ yêu cầu không quá 2 giây trong phép thử | 97% | 99% |
| Tỷ lệ sẵn sàng theo định nghĩa của kỳ thử | 99,2% | 99,7% |

Chi phí ban đầu đã bao gồm phần xây/cấu hình, kiểm chứng và chuyển đổi theo phạm vi bài; định kỳ đã bao gồm vận hành/hỗ trợ của phạm vi đó. Các khoản chung không khác giữa hai phương án được bỏ khỏi so sánh. Đơn giá giữ nguyên, không chiết khấu, không thuế hoặc giá trị thu hồi; không có khoản phát sinh khác trong **mô hình cơ sở giả lập**. Trong công việc thật phải xác nhận các giả định này, không suy ra mọi giá chào đều đầy đủ.

Chưa có số liệu chứng minh phần chất lượng cao hơn tối thiểu của B tạo thêm lợi ích tiền hoặc làm giảm chờ người duyệt. Các điều kiện thử được coi là đủ để so trực tiếp trong bài; chưa có bằng chứng đại diện mọi tải/kênh tương lai.

Hãy thực hiện:

1. Kiểm tra hai phương án theo điều kiện bắt buộc, chi phí ban đầu và chất lượng tối thiểu.
2. Tính tổng chi phí ở 24 tháng và 36 tháng; xác định mốc số tháng hai chi phí bằng nhau.
3. Giải thích phương án nào rẻ hơn theo từng kỳ và vì sao không chỉ nhìn chi phí ban đầu.
4. Đánh giá giới hạn về 36 tháng và đưa khuyến nghị có điều kiện, không gán lợi ích tiền chưa có bằng chứng.
5. Kiểm tra kịch bản B phát sinh thêm **12 triệu đồng chi phí một lần** trước sử dụng, các khoản khác giữ nguyên. Tính lại 36 tháng và mốc bằng chi phí; kiểm tra giới hạn 115 triệu.
6. Giải thích cách xử lý một ý tưởng rút ngắn kiểm tra bằng cách chọn giám đốc trước rồi bổ sung chứng từ sau.
7. Nêu bằng chứng cần thêm nếu muốn dùng kết quả thử để cam kết điều kiện vận hành rộng hơn.

### Tự đối chiếu: kiểm tra điều kiện

Trong mô hình cơ sở, cả A và B đã đạt bộ ca quy tắc được cho, đạt ít nhất 95% trong 2 giây và ít nhất 99% sẵn sàng theo cùng điều kiện. Chi phí ban đầu 40 và 70 đều không quá 75 triệu.

B có kết quả chất lượng cao hơn trong các phép thử. Đó là bằng chứng về phép thử, không tự thành lợi ích kinh doanh tăng thêm. Không coi A kém đến mức không dùng được khi nó vẫn đạt mức đã chốt; cũng không coi mức cao hơn của B là vô ích nếu chưa khảo sát tác động.

### Tự đối chiếu: chi phí cơ sở

Gọi m là số tháng tính phí định kỳ, đơn vị tiền là triệu đồng:

```text
Tổng A(m) = 40 + 2m
Tổng B(m) = 70 + m

Ở 24 tháng:
  A = 40 + 2 × 24 = 88
  B = 70 + 24 = 94

Ở 36 tháng:
  A = 40 + 2 × 36 = 112
  B = 70 + 36 = 106

Bằng chi phí:
  40 + 2m = 70 + m
  m = 30 tháng
  Mỗi phương án có tổng 100 triệu đồng tại mốc này
```

Trước 30 tháng, A thấp hơn; sau 30 tháng, B thấp hơn theo mô hình đã nêu. Tại 24 tháng A thấp hơn 6 triệu; tại 36 tháng B thấp hơn 6 triệu. Mốc này là điểm bằng **tổng chi phí**, không phải thời gian hoàn vốn từ lợi ích kinh doanh vì bài chưa có dòng lợi ích.

Cả A 112 và B 106 đều trong giới hạn 115 triệu ở 36 tháng. B cần thêm 30 triệu ban đầu nhưng ít hơn 1 triệu mỗi tháng theo mô hình. Khả năng bố trí tiền ban đầu vẫn cần được xem đúng thời điểm, không chỉ nhìn tổng kỳ.

### Tự đối chiếu: khuyến nghị có điều kiện

Nếu phạm vi và điều kiện giữ như cơ sở, sử dụng đủ 36 tháng, mức đầu tư ban đầu B được chấp nhận và các giả định đã được xác minh, B có tổng chi phí thấp hơn cùng kết quả chất lượng cao hơn trong phép thử. Có thể đề nghị B trên các căn cứ đó, không cần bịa thêm khoản tiết kiệm từ chờ.

Nếu chỉ dùng 24 tháng hoặc khả năng đầu tư ban đầu không phù hợp, A có căn cứ khác về chi phí. Phải xác nhận lại giới hạn và kỳ quyết định; không gọi một phương án tối ưu cho mọi hoàn cảnh.

Khuyến nghị cần ghi các giả định nhạy như thời gian sử dụng, chi phí định kỳ, khoản chuyển đổi, điều kiện nguồn phụ thuộc và khả năng mở rộng. Người có thẩm quyền chọn dựa trên phạm vi thực, không chỉ một phép tính mẫu.

### Tự đối chiếu: kịch bản phát sinh

Kịch bản độ nhạy cộng 12 triệu vào B, không thay số cơ sở:

```text
B mới(m) = 70 + 12 + m = 82 + m
B mới(36) = 82 + 36 = 118 triệu đồng

Bằng chi phí với A:
  40 + 2m = 82 + m
  m = 42 tháng
```

B mới vượt cả giới hạn ban đầu 75 triệu với mức 82 triệu và giới hạn 36 tháng 115 triệu với tổng 118 triệu. A vẫn 40 ban đầu, 112 ở 36 tháng trong kịch bản này. Không được bỏ khoản 12 triệu khỏi bảng để B trông như vẫn đạt.

Nếu khoản phát sinh được xác minh là cần thiết, B không còn là lựa chọn đáp ứng giới hạn đã cho nếu không có quyết định thay đổi giới hạn hoặc phạm vi hợp lệ. Có thể xem lại ước lượng, cách đáp ứng hoặc đề nghị điều chỉnh có căn cứ; không tự nới ngân sách.

Mốc 42 tháng chưa có nghĩa nên kéo kỳ sử dụng cho đủ để chọn B. Kỳ quyết định phải gắn với nhu cầu và điều kiện thực, không sửa chỉ để làm kết luận mong muốn đúng.

## 8. Tự đối chiếu: điều không được đánh đổi

Ý tưởng chọn giám đốc trước rồi bổ sung chứng từ sau vi phạm thứ tự bắt buộc. Với tiền hợp lệ nhưng thiếu hồ sơ, phải trả lại trước chọn cấp. Với số tiền sai, phải dừng ở kiểm tra nguyên dương. Với phiếu đủ điều kiện dưới 20 triệu, cấp là trưởng bộ phận, không mặc định giám đốc.

Không coi việc phản hồi nhanh hơn hoặc giảm công xây dựng là lý do đủ để chấp nhận vi phạm. Có thể giữ nhu cầu giảm thao tác/chờ, rồi tìm hướng như làm rõ danh mục, phản hồi cụ thể hoặc nguồn vai trò phù hợp, với bằng chứng kiểm chứng.

Trong tình huống hoàn tiền độc lập, đơn 900.000 đồng có hai khoản 300.000 và 200.000 đồng, yêu cầu thứ hai gửi lại. Nếu sổ đã đối soát đầy đủ xác nhận đúng hai giao dịch thành công và không có khoản/điều chỉnh khác, tổng hoàn là 500.000 đồng; phần giá trị đơn chưa hoàn là 400.000 đồng theo phép trừ. Cách giảm chi phí bằng bỏ nhận diện gửi lại không được làm ghi tiền thêm lần nữa. Một cảnh báo hoặc báo cáo sau sự cố không thay khả năng ngăn kết quả sai.

Các bộ dữ liệu độc lập không được cộng vào cùng chỉ số. Căn cứ của ví dụ là giữ kết quả nghiệp vụ bắt buộc trước khi so phần chất lượng và chi phí có thể lựa chọn.

## 9. Bằng chứng cần thêm và quản lý phần chưa chắc chắn

Trước khi dùng so sánh cho nhiệm vụ thực tế, cần xác nhận:

| Phần chưa chắc | Bằng chứng/câu hỏi có ích |
|---|---|
| Chi phí có đầy đủ không? | Phạm vi, khoản đã gồm/chưa gồm, khối lượng, chuyển đổi, duy trì và kết thúc |
| Thời gian dùng có phù hợp không? | Kế hoạch, phụ thuộc, khả năng đổi nền tảng và lý do chọn kỳ |
| Kết quả thử đại diện đến đâu? | Tác vụ, tải, dữ liệu, môi trường, kênh, nhóm sử dụng và nguồn phụ thuộc |
| Chất lượng tăng thêm có giá trị gì? | Tác động lên công việc, sự cố, hỗ trợ hoặc quyết định, với cách đo rõ |
| Độ tin cậy khi gián đoạn/gửi lại | Ca có phản hồi thất lạc, dữ liệu trễ, xử lý gần nhau và nguồn đối soát |
| Khả năng sửa/đổi quy tắc | Nguồn chính, phạm vi tác động, công sức và ca cần chạy lại |
| Phần hỗ trợ vận hành | Vai trò, cửa sổ, quyền xử lý, dữ liệu và điều kiện bàn giao |

Không cần thu thập mọi thông tin có thể có trước mọi quyết định. Ưu tiên phần có khả năng làm đổi lựa chọn, hoặc chặn điều kiện bắt buộc. Nếu một giả định còn quan trọng, khuyến nghị phải giữ điều kiện và kế hoạch xác minh, tránh trình bày tổng chi phí như chắc chắn tuyệt đối.

### Kịch bản tốt hơn một con số che giả định

Có thể trình cơ sở, kịch bản chi phí tăng, kỳ ngắn hơn hoặc khối lượng khác khi có căn cứ. Mỗi kịch bản phải ghi yếu tố đổi và yếu tố giữ. Không gán xác suất hoặc chi phí sự cố tùy ý rồi gọi là chi phí kỳ vọng đáng tin.

Nếu có dữ liệu đủ để tính theo xác suất, phương pháp, tham số và giới hạn cần được nêu rõ. Bài này chỉ dùng các kịch bản xác định, không suy ra xác suất xảy ra khoản phát sinh.

## 10. Viết bản khuyến nghị có thể đánh giá

Một bản ghi ngắn nên có:

- Quyết định, mục tiêu và phạm vi được so.
- Điều kiện bắt buộc cùng trạng thái bằng chứng của từng phương án.
- Chi phí theo cùng kỳ, khoản gồm/không gồm và kết quả chất lượng cùng định nghĩa.
- Phương án được đề nghị và lý do cụ thể.
- Kịch bản làm kết luận thay đổi, cùng phần chưa kiểm chứng.
- Rủi ro, trách nhiệm và bước kiểm chứng trước khi cam kết/mở sử dụng.
- Người có thẩm quyền xác nhận lựa chọn và điều kiện xem lại.

Không chỉ ghi “B tổng điểm cao nhất” nếu không thấy điểm đến từ đâu. Không chỉ ghi “A rẻ nhất” khi mới nhìn khoản ban đầu. Không hứa mức cải thiện chờ hoặc lợi ích tiền chưa có bằng chứng.

Khi có thay đổi, cập nhật quy tắc, phạm vi, chi phí, thuộc tính và ca nghiệm thu liên quan. Một bảng so cũ không tự còn hiệu lực khi bổ sung kênh, tải, nguồn hoặc điều kiện chất lượng.

## 11. Tự kiểm tra trước khi dùng kết quả đánh đổi

- Mục tiêu, tác vụ, kỳ và người quyết định có rõ không?
- Điều kiện bắt buộc có được kiểm tra trước phần bù trừ không?
- Các phương án có cùng phạm vi đáp ứng và phiên bản đủ điều kiện để so không?
- Chất lượng được đo trong điều kiện tương thích, có giới hạn rõ không?
- Chi phí ban đầu, định kỳ, chuyển đổi và phần còn thiếu có cùng cách tính không?
- Có nhầm thời gian chờ với giờ công, giá trị phiếu với thiệt hại hoặc chi phí với lợi ích không?
- Kỳ sử dụng, khoản phát sinh và các giả định nhạy có được kiểm tra không?
- Khuyến nghị có nói điều gì khiến phải đổi lựa chọn không?
- Các ca sai bắt buộc có được sửa và chạy lại, thay vì che bằng điểm tổng không?

Phân tích đánh đổi dùng được giúp người quyết định nhìn rõ thứ được thêm, phần phải trả và điều phải giữ. BA cần giữ cùng phạm vi, bằng chứng và giả định để lựa chọn có thể được kiểm tra lại khi điều kiện thay đổi.