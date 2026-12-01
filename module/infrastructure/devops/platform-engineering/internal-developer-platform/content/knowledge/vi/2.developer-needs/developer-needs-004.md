# Phân biệt nhu cầu thực tế với yêu cầu thêm một công cụ

## 1. Vì sao cần phân biệt?

Khi lập trình viên gặp trở ngại trong quá trình phát triển và vận hành phần mềm, họ thường đề xuất một giải pháp quen thuộc: “Cần thêm một dashboard”, “Hãy cấp cho chúng tôi một Kubernetes cluster”, “Đưa thêm một bước phê duyệt vào pipeline” hoặc “Tạo một portal mới”. Những đề xuất này có thể hữu ích, nhưng chúng mô tả một cách giải quyết đã được hình dung trước. Chúng chưa chắc nói rõ vấn đề đang xảy ra, ai bị ảnh hưởng và kết quả nào cần được cải thiện.

Đối với Internal Developer Platform (IDP), phân biệt **nhu cầu thực tế** với **yêu cầu thêm một công cụ** giúp đội nền tảng đầu tư đúng chỗ. IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Nếu đội nền tảng chỉ tiếp nhận danh sách công cụ được yêu cầu, nền tảng dễ trở thành tập hợp các giao diện và tích hợp rời rạc. Nếu bắt đầu từ công việc và khó khăn thực tế, đội nền tảng có thể chọn capability, workflow hoặc thay đổi quy trình phù hợp hơn.

Điều này không có nghĩa là yêu cầu công cụ luôn sai. Công cụ có thể là giải pháp đúng, nhưng cần hiểu rõ vấn đề và kiểm chứng giả định trước khi cam kết xây dựng hoặc mua nó.

## 2. Nhu cầu thực tế và yêu cầu giải pháp khác nhau thế nào?

**Nhu cầu thực tế** mô tả công việc người dùng cần hoàn thành, kết quả họ muốn đạt được và những trở ngại đang ngăn cản họ. **Yêu cầu giải pháp** mô tả một cách làm hoặc thành phần cụ thể mà người dùng cho rằng sẽ giải quyết trở ngại đó.

| Cách diễn đạt | Điều đang được mô tả | Câu hỏi cần tìm hiểu |
|---|---|---|
| “Tôi cần một dashboard triển khai” | Yêu cầu công cụ | Người dùng đang thiếu thông tin nào khi theo dõi phát hành? |
| “Tôi không biết lần triển khai đang dừng ở bước nào và ai cần xử lý” | Nhu cầu và vấn đề | Cần hiển thị trạng thái, owner, lỗi và bước tiếp theo ở đâu? |
| “Hãy cấp một cluster riêng cho nhóm tôi” | Yêu cầu hạ tầng | Workload cần mức cô lập, quyền kiểm soát hoặc đặc tính tài nguyên nào? |
| “Mỗi lần thử nghiệm môi trường, nhóm phải chờ nhiều ngày và không biết giới hạn tài nguyên” | Nhu cầu và vấn đề | Có thể tự phục vụ môi trường theo mẫu và hạn mức được duyệt không? |
| “Thêm công cụ quét bảo mật vào pipeline” | Yêu cầu công cụ | Rủi ro nào đang bị bỏ sót, ở giai đoạn nào cần phát hiện và ai xử lý kết quả? |
| “Chúng tôi chỉ phát hiện dependency có lỗ hổng sau khi chuẩn bị phát hành” | Nhu cầu và vấn đề | Nên kiểm tra dependency ở thời điểm nào và cung cấp hướng khắc phục ra sao? |

Một yêu cầu công cụ thường chứa thông tin có giá trị: người dùng đã trải nghiệm vấn đề và có thể biết một số giải pháp trên thị trường. Hãy ghi nhận đề xuất đó như một giả thuyết, sau đó tìm hiểu bối cảnh, tần suất, tác động và kết quả mong muốn.

## 3. Bắt đầu từ công việc và kết quả người dùng muốn đạt được

Để hiểu nhu cầu, hãy tìm hiểu người dùng đang cố hoàn thành công việc gì trong bối cảnh cụ thể. Có thể dùng cấu trúc sau để mô tả:

> Khi **[bối cảnh hoặc tình huống]**, **[vai trò người dùng]** cần **[công việc cần hoàn thành]**, để đạt **[kết quả mong muốn]**. Hiện tại họ gặp **[trở ngại]**, dẫn đến **[tác động]**.

Ví dụ:

> Khi cần đưa một API mới lên môi trường thử nghiệm, lập trình viên cần tự tạo môi trường có cấu hình phù hợp để kiểm tra tích hợp. Hiện tại họ phải gửi nhiều yêu cầu cho các nhóm khác nhau, chờ cấp quyền và tự ghép cấu hình. Việc này kéo dài thời gian phản hồi và khiến môi trường giữa các nhóm không nhất quán.

Mô tả này cho biết người dùng, thời điểm, công việc, kết quả, trở ngại và tác động. Nó mở ra nhiều hướng giải quyết: mẫu môi trường dùng chung, self-service API, workflow provisioning, tài liệu rõ hơn hoặc cải tiến quy trình phê duyệt. Chưa cần quyết định ngay rằng phải mua một công cụ quản lý môi trường.

Trong IDP, các kết quả người dùng thường quan tâm gồm:

- Bắt đầu dự án hoặc dịch vụ mới nhanh hơn.
- Tự yêu cầu và nhận tài nguyên với trạng thái minh bạch.
- Triển khai phần mềm theo quy trình dễ hiểu và lặp lại được.
- Biết ai sở hữu dịch vụ, dịch vụ phụ thuộc vào đâu và đang chạy ở môi trường nào.
- Phát hiện sớm lỗi build, cấu hình hoặc rủi ro bảo mật.
- Tìm được thông tin cần thiết để chẩn đoán và xử lý sự cố.
- Cập nhật hoặc mở rộng dịch vụ mà không phải học lại toàn bộ nền tảng.

Đây là các kết quả, không phải danh sách sản phẩm cần mua. Một kết quả có thể cần nhiều capability phối hợp; một capability cũng có thể hỗ trợ nhiều kết quả.

## 4. Khám phá nhu cầu bằng bằng chứng

### 4.1. Quan sát hành trình hiện tại

Hãy yêu cầu người dùng mô tả hoặc thực hiện một công việc gần đây, chẳng hạn tạo repository, xin database, triển khai lên staging hoặc xử lý một lần phát hành thất bại. Ghi lại các bước thực tế, công cụ đang dùng, điểm chờ, thao tác lặp, quyết định thủ công và nơi người dùng phải nhờ hỗ trợ.

Quan sát một hành trình cụ thể thường hữu ích hơn câu hỏi chung như “Bạn muốn IDP có tính năng gì?”. Người dùng có thể quên những bước nhỏ nhưng tốn thời gian, hoặc xem một bất tiện kéo dài là chuyện bình thường. Hãy tìm cả những cách làm vòng mà họ tự xây dựng để tránh quy trình chính thức.

### 4.2. Phỏng vấn về sự kiện cụ thể

Ưu tiên câu hỏi mở, trung lập và yêu cầu ví dụ gần đây:

- “Lần gần nhất bạn tạo một dịch vụ mới diễn ra như thế nào?”
- “Bước nào mất nhiều thời gian nhất? Bạn đã phải chờ ai hoặc hệ thống nào?”
- “Bạn biết yêu cầu đã hoàn tất bằng cách nào?”
- “Khi có lỗi, bạn tìm nguyên nhân và người chịu trách nhiệm ở đâu?”
- “Bạn đã thử cách nào để giải quyết? Điều gì hiệu quả hoặc chưa hiệu quả?”
- “Nếu quy trình được cải thiện, kết quả nào sẽ thay đổi trong công việc hằng ngày?”

Tránh dẫn dắt người được phỏng vấn bằng cách hỏi “Bạn có muốn chúng tôi mua công cụ X không?”. Câu trả lời có thể chỉ phản ánh mức độ quen thuộc với công cụ đó. Hãy hỏi về hành vi, bằng chứng và tác động trước.

### 4.3. Kết hợp nhiều nguồn dữ liệu

Phỏng vấn cho biết lý do và bối cảnh; dữ liệu vận hành giúp kiểm tra tần suất và mức độ ảnh hưởng. Có thể kết hợp:

| Nguồn | Có thể phát hiện | Giới hạn cần lưu ý |
|---|---|---|
| Phỏng vấn lập trình viên | Mục tiêu, khó khăn, cách làm vòng, cảm nhận | Ký ức và ý kiến có thể khác hành vi thực tế |
| Quan sát công việc | Các bước, điểm chờ, thao tác lặp và ngữ cảnh | Một vài trường hợp chưa đại diện cho mọi nhóm |
| Ticket hỗ trợ và yêu cầu cấp quyền | Vấn đề lặp lại, loại yêu cầu và thời gian chờ | Chỉ phản ánh vấn đề được ghi nhận qua kênh đó |
| Log workflow và pipeline | Tỷ lệ lỗi, thời gian từng bước, điểm nghẽn | Log thiếu ngữ cảnh có thể gây hiểu sai nguyên nhân |
| Service catalog và metadata | Owner, dependency, mức độ sử dụng, độ đầy đủ thông tin | Metadata có thể cũ hoặc không đồng nhất |
| Khảo sát và phản hồi | Mức hài lòng và xu hướng cảm nhận | Điểm số không tự giải thích nguyên nhân |

Không nên kết luận từ một nguồn duy nhất. Ví dụ, nhiều ticket xin cấp database có thể chỉ ra quy trình provisioning khó dùng, nhưng cũng có thể do một đợt ra mắt sản phẩm tạo ra nhu cầu tăng đột biến. Cần đối chiếu ticket với thời gian chờ, số lần yêu cầu lặp và phỏng vấn các nhóm liên quan.

## 5. Tách vấn đề khỏi giải pháp bằng các câu hỏi đào sâu

Khi người dùng đề xuất một công cụ, hãy đi qua một số lớp câu hỏi:

1. **Tình huống:** Điều gì xảy ra ngay trước khi người dùng cần công cụ?
2. **Công việc:** Họ đang cố hoàn thành nhiệm vụ nào?
3. **Trở ngại:** Điều gì khiến nhiệm vụ khó, chậm, không an toàn hoặc khó dự đoán?
4. **Tác động:** Trở ngại gây mất thời gian, tăng lỗi, tăng chi phí hay tạo rủi ro nào?
5. **Tần suất và phạm vi:** Vấn đề xảy ra thường xuyên đến đâu, ảnh hưởng nhóm nào và loại workload nào?
6. **Cách xử lý hiện tại:** Người dùng đang làm gì để vượt qua? Vì sao cách đó chưa đủ?
7. **Kết quả mong muốn:** Làm sao biết vấn đề đã được giải quyết?
8. **Ràng buộc:** Có yêu cầu về bảo mật, dữ liệu, quyền, chi phí, công nghệ hoặc thời hạn nào?

Ví dụ, một nhóm yêu cầu “cấp Kubernetes cluster riêng”. Hãy tìm hiểu xem họ cần cô lập workload, quyền quản trị cluster, khả năng thử nghiệm phiên bản Kubernetes, hay chỉ cần môi trường triển khai độc lập. Nếu nhu cầu thực tế là cô lập và triển khai nhanh, namespace có policy, quota và workflow tự phục vụ có thể đáp ứng. Nếu workload cần kernel, network hoặc control plane riêng, cluster riêng có thể là lựa chọn hợp lý. Quyết định cần dựa trên yêu cầu kỹ thuật và rủi ro đã xác minh.

## 6. Chuyển nhu cầu thành yêu cầu có thể thiết kế

Sau khi hiểu vấn đề, hãy chuyển mô tả thành kết quả, tiêu chí và capability cần thiết. Phân biệt ít nhất bốn loại thông tin:

| Loại | Nội dung | Ví dụ trong IDP |
|---|---|---|
| Outcome | Thay đổi có ý nghĩa đối với người dùng hoặc tổ chức | Nhóm có thể tạo môi trường kiểm thử trong vài phút thay vì chờ nhiều ngày |
| Functional requirement | Hành vi hệ thống cần cung cấp | Người dùng chọn mẫu môi trường, nhập owner và quota, rồi gửi yêu cầu qua API |
| Quality attribute | Chất lượng hoặc giới hạn cần đạt | Yêu cầu có trạng thái, có thể theo dõi; thao tác lặp không tạo tài nguyên trùng |
| Constraint | Điều kiện bắt buộc phải tuân thủ | Chỉ nhóm được cấp quyền mới tạo môi trường; có quota và thời hạn tự dọn dẹp |

Một yêu cầu tốt nên có tiêu chí chấp nhận quan sát được. Ví dụ:

- Người dùng thuộc nhóm được phép có thể tạo môi trường development từ catalog.
- Form hoặc API kiểm tra tên, owner, loại môi trường và quota trước khi cấp phát.
- Người dùng nhìn thấy trạng thái yêu cầu và bước đang thực hiện.
- Nếu provisioning thất bại, hệ thống hiển thị bước lỗi, mã tham chiếu và hướng xử lý.
- Gửi lại cùng một yêu cầu không tạo thêm môi trường trùng lặp.
- Môi trường có owner, quota, thời hạn và cơ chế thu hồi đã được ghi nhận.

Tiêu chí như “giao diện phải hiện đại” hoặc “dễ sử dụng” có thể phản ánh kỳ vọng, nhưng chưa đủ để kiểm chứng. Hãy cụ thể hóa chúng thành hành vi quan sát được và kiểm tra với người dùng.

## 7. Ví dụ: từ yêu cầu thêm dashboard đến nhu cầu minh bạch khi triển khai

Giả sử một nhóm phát triển đề nghị: “Hãy thêm dashboard theo dõi toàn bộ pipeline vào portal IDP”.

**Tìm hiểu tình huống:** qua phỏng vấn và quan sát, đội nền tảng phát hiện nhóm phải mở nhiều công cụ để biết một lần phát hành đang chạy ở đâu. Khi pipeline dừng, log lỗi nằm ở hệ thống CI; trạng thái phê duyệt nằm trong công cụ khác; thông tin owner và môi trường lại nằm trong catalog.

**Xác định nhu cầu:** người dùng cần biết trạng thái phát hành hiện tại, bước đang chờ, người cần hành động, nguyên nhân thất bại và liên kết đến nơi xử lý. Nhu cầu là khả năng theo dõi và tiếp tục công việc, còn dashboard là một giải pháp có thể xem xét.

**Khám phá giải pháp:** có thể tích hợp trạng thái pipeline vào trang chi tiết dịch vụ, hiển thị các lần triển khai theo môi trường, liên kết trực tiếp đến log của bước lỗi và ghi rõ owner hoặc người phê duyệt đang được chờ. Với một số nhóm, thông báo qua kênh làm việc có thể quan trọng hơn biểu đồ tổng hợp.

**Đặt tiêu chí thành công:** người dùng có thể xác định trạng thái lần phát hành và bước tiếp theo từ trang dịch vụ; thời gian tìm nguyên nhân giảm; số câu hỏi hỗ trợ kiểu “deploy đang ở đâu?” giảm. Các chỉ số cần được đo trước và sau khi thay đổi.

| Yêu cầu ban đầu | Nhu cầu đã làm rõ | Khả năng có thể thiết kế |
|---|---|---|
| Thêm dashboard pipeline | Theo dõi tiến trình phát hành ở một nơi | Tích hợp trạng thái CI/CD vào service catalog hoặc trang dịch vụ |
| Hiển thị biểu đồ tổng quan | Nhận biết lần triển khai nào đang lỗi và cần ai xử lý | Danh sách deployment theo môi trường, trạng thái, owner và liên kết log |
| Có thông báo khi lỗi | Biết sớm khi cần hành động | Notification theo owner, mức độ và trạng thái workflow |

Kết quả có thể vẫn bao gồm dashboard. Điểm khác biệt là đội nền tảng biết rõ dashboard phải hỗ trợ quyết định nào và những tích hợp nào thực sự cần thiết.

## 8. Ưu tiên nhu cầu theo giá trị và mức độ cấp thiết

Không phải mọi vấn đề đều cần giải quyết ngay. Có thể đánh giá từng nhu cầu theo các yếu tố:

- **Mức độ ảnh hưởng:** số nhóm và người dùng gặp vấn đề, tầm quan trọng của công việc.
- **Tần suất:** vấn đề xảy ra hằng ngày, mỗi lần phát hành hay chỉ trong trường hợp hiếm.
- **Tác động:** thời gian bị mất, lỗi phát sinh, chi phí, rủi ro bảo mật hoặc ảnh hưởng độ tin cậy.
- **Mức độ phù hợp chiến lược:** nhu cầu có hỗ trợ mục tiêu tự phục vụ và chuẩn hóa của IDP không.
- **Độ tin cậy của bằng chứng:** đã có quan sát, số liệu và ví dụ lặp lại hay mới chỉ là một ý kiến.
- **Chi phí và phụ thuộc:** năng lực cần xây dựng, tích hợp, mua hoặc vận hành có tương xứng giá trị không.

Một cách đơn giản là phân loại nhu cầu thành ba nhóm:

| Nhóm | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Cần giải quyết sớm | Ảnh hưởng rộng, tác động lớn hoặc tạo rủi ro đáng kể | Ưu tiên điều tra và thiết kế giải pháp có kiểm soát |
| Có giá trị nhưng chưa cấp thiết | Vấn đề rõ nhưng phạm vi hoặc tần suất hạn chế | Đưa vào backlog, thử nghiệm với nhóm đại diện |
| Chưa đủ bằng chứng hoặc ít giá trị | Mới là đề xuất công cụ, tác động chưa rõ | Tiếp tục khám phá hoặc theo dõi trước khi đầu tư |

Nếu dùng điểm số để xếp hạng, hãy công khai tiêu chí và giả định. Điểm số chỉ hỗ trợ thảo luận; nó không thay thế đánh giá rủi ro, nghĩa vụ bảo mật hoặc quyết định của người chịu trách nhiệm.

## 9. Kiểm chứng giải pháp trước khi mở rộng

Sau khi chọn hướng giải quyết, hãy thử với một nhóm người dùng và một hành trình cụ thể. Bản thử nghiệm có thể là workflow mẫu, API nhỏ, cải tiến catalog hoặc tích hợp một trạng thái vào portal. Mục tiêu là kiểm tra giả thuyết với chi phí thấp và thu thập bằng chứng.

Một vòng kiểm chứng có thể gồm:

1. Ghi lại cách làm hiện tại và số liệu nền, chẳng hạn thời gian hoàn tất, tỷ lệ lỗi hoặc số lần cần trợ giúp.
2. Xác định giả thuyết: nếu cung cấp capability hoặc thay đổi quy trình X, kết quả Y sẽ cải thiện cho nhóm Z.
3. Chọn một nhóm đại diện và phạm vi thử nghiệm đủ nhỏ để quan sát.
4. Đo hành vi thực tế, kết quả và phản hồi sau khi dùng.
5. Kiểm tra tác động phụ như tăng chi phí, tạo tài nguyên không dùng, tăng bước phê duyệt hoặc phát sinh gánh nặng vận hành.
6. Quyết định tiếp tục, điều chỉnh, mở rộng hoặc dừng dựa trên bằng chứng.

Đối với IDP, cần đo cả trải nghiệm và chất lượng nền tảng. Ví dụ, self-service API có thể giảm thời gian cấp tài nguyên nhưng nếu tạo nhiều tài nguyên không được dọn dẹp, tổng chi phí vận hành sẽ tăng. Một dashboard có thể giảm số câu hỏi hỗ trợ nhưng nếu trạng thái cập nhật chậm, người dùng có thể mất niềm tin.

Các chỉ số thường hữu ích gồm thời gian từ yêu cầu đến khi sẵn sàng, tỷ lệ workflow hoàn tất, tỷ lệ lỗi theo bước, số lần can thiệp thủ công, thời gian xử lý sự cố, chi phí tài nguyên và mức hài lòng của người dùng. Chọn chỉ số gắn trực tiếp với nhu cầu đã xác định; không thu thập số liệu chỉ vì hệ thống có thể đo được.

## 10. Những sai lầm thường gặp

- **Chấp nhận giải pháp ngay khi nghe đề xuất:** có thể đầu tư vào công cụ mà không giải quyết được nguyên nhân. Hãy hỏi về tình huống, trở ngại và tác động.
- **Chỉ phỏng vấn người yêu cầu:** một yêu cầu có thể ảnh hưởng đến developer, service owner, SRE và bảo mật. Hãy tìm các vai trò liên quan trong cùng hành trình.
- **Hỏi người dùng muốn tính năng gì:** câu trả lời thường là danh sách giải pháp. Hãy yêu cầu kể lại một lần thực hiện công việc gần đây.
- **Đồng nhất nhu cầu của một nhóm với nhu cầu toàn tổ chức:** các workload có thể có ràng buộc khác nhau. Hãy tìm điểm chung và các ngoại lệ có lý do.
- **Đếm yêu cầu thay cho đo tác động:** nhiều ticket chưa chắc đồng nghĩa vấn đề có giá trị cao. Hãy xem thời gian, rủi ro và phạm vi ảnh hưởng.
- **Xây công cụ trước khi thống nhất tiêu chí thành công:** nhóm có thể hoàn thành sản phẩm nhưng không biết vấn đề đã được giải quyết hay chưa.
- **Bỏ qua chi phí vận hành:** một capability mới cũng tạo ra trách nhiệm về hỗ trợ, bảo mật, nâng cấp và độ tin cậy.
- **Không quay lại kiểm chứng:** nhu cầu và bối cảnh thay đổi. Hãy đo lường sau triển khai và cập nhật hiểu biết theo phản hồi mới.

## 11. Kết luận

Yêu cầu thêm một công cụ là một giả thuyết về giải pháp; nhu cầu thực tế nằm ở công việc người dùng cần hoàn thành, kết quả mong muốn và trở ngại đang gặp. Đội IDP cần khám phá bối cảnh bằng phỏng vấn, quan sát và dữ liệu vận hành; sau đó mô tả outcome, tiêu chí chấp nhận, ràng buộc và cách kiểm chứng.

Khi bắt đầu từ nhu cầu đã được xác minh, đội nền tảng có thể lựa chọn đúng capability, workflow, tích hợp hoặc thay đổi quy trình. Điều đó giúp IDP trở thành sản phẩm giải quyết công việc hằng ngày của lập trình viên, đồng thời giữ được các yêu cầu về bảo mật, độ tin cậy, chi phí và khả năng vận hành.
