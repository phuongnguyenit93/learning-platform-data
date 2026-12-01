# Khảo sát hành trình từ tạo dự án đến vận hành và ngừng dịch vụ

Internal Developer Platform (IDP) là một sản phẩm nội bộ phục vụ những người xây dựng và vận hành phần mềm trong tổ chức. Để thiết kế nền tảng hữu ích, đội nền tảng cần hiểu công việc của lập trình viên diễn ra như thế nào từ lúc có ý tưởng về một dịch vụ mới đến khi dịch vụ được đưa vào vận hành, thay đổi và cuối cùng ngừng hoạt động. Khảo sát toàn bộ hành trình giúp nhận ra những điểm chờ, thao tác lặp lại, quyết định khó hiểu và lần bàn giao khiến nhóm phát triển mất thời gian.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, hành trình này kết nối service catalog, project template, self-service API, cấp phát tài nguyên, golden path, chính sách bảo vệ và hoạt động vận hành. Mỗi thành phần cần giải quyết một nhu cầu có thật trong công việc của người dùng. Nền tảng chỉ tạo ra giá trị khi giúp họ hoàn thành công việc an toàn, có thể dự đoán và ít phải nhờ can thiệp thủ công.

## 1. Hành trình nhà phát triển là gì?

Hành trình nhà phát triển (developer journey) là chuỗi hoạt động, quyết định và tương tác mà một cá nhân hoặc nhóm thực hiện để đạt được một kết quả kỹ thuật. Một hành trình có thể bắt đầu khi nhóm nhận yêu cầu tạo dịch vụ mới, sau đó tìm hiểu tiêu chuẩn, khởi tạo repository, phát triển ứng dụng, xin tài nguyên, triển khai, theo dõi, xử lý sự cố và thay đổi dịch vụ. Khi dịch vụ không còn cần thiết, hành trình tiếp tục với việc ngừng lưu lượng, lưu giữ dữ liệu theo quy định và thu hồi tài nguyên.

Hành trình không chỉ là danh sách màn hình trong portal. Người dùng có thể tương tác qua giao diện web, CLI, API, repository, pipeline, tài liệu, hệ thống ticket, kênh hỗ trợ hoặc cuộc trao đổi với đội vận hành. Một bước có vẻ đơn giản trên giao diện vẫn có thể đòi hỏi nhiều lần chờ phê duyệt, tìm thông tin ở nơi khác hoặc nhập lại dữ liệu.

Khi khảo sát, cần phân biệt ba khái niệm:

- **Hành trình (journey):** chuỗi trải nghiệm từ góc nhìn của người dùng để đạt mục tiêu, bao gồm cả tương tác trực tiếp và thời gian chờ.
- **Quy trình (process):** các bước và quy tắc mà tổ chức hoặc hệ thống thực hiện để tạo ra kết quả.
- **Service blueprint:** bản mô tả cách trải nghiệm phía trước được hỗ trợ bởi con người, hệ thống, dữ liệu và hoạt động phía sau.

Ví dụ, lập trình viên chọn template trong portal là một điểm chạm của hành trình. Quy trình phía sau có thể xác thực quyền, kết xuất tệp, gọi API tạo repository và đăng ký metadata vào catalog. Service blueprint cho thấy các hệ thống và nhóm nào tham gia, dữ liệu nào được trao đổi và cách xử lý nếu một bước thất bại.

## 2. Xác định người dùng và mục tiêu cần đạt

IDP có nhiều nhóm người dùng với mục tiêu khác nhau. Không nên giả định tất cả đều là lập trình viên sử dụng portal hằng ngày.

| Nhóm người dùng | Công việc cần hoàn thành | Nhu cầu thường gặp |
|---|---|---|
| Lập trình viên | Tạo, sửa, kiểm thử và phát hành mã nguồn | Hướng dẫn dễ tìm, môi trường chạy được, phản hồi nhanh, ít thao tác lặp lại |
| Tech lead hoặc kiến trúc sư | Chọn cấu trúc dịch vụ và bảo đảm thiết kế phù hợp | Template được hỗ trợ, thông tin về giới hạn, khả năng tái sử dụng và tiêu chuẩn rõ ràng |
| Chủ sở hữu dịch vụ | Chịu trách nhiệm về chất lượng và vòng đời dịch vụ | Catalog chính xác, quyền sở hữu rõ, chi phí và trạng thái vận hành có thể theo dõi |
| Đội vận hành hoặc SRE | Duy trì độ tin cậy và xử lý sự cố | Telemetry, runbook, cảnh báo có ngữ cảnh và cơ chế chuyển giao trách nhiệm |
| Đội bảo mật hoặc quản trị | Bảo đảm hoạt động tuân theo chính sách | Bằng chứng kiểm soát, quyền tối thiểu, truy vết và khả năng kiểm tra |
| Đội nền tảng | Cung cấp năng lực tự phục vụ và duy trì nền tảng | Nhu cầu có thể đo lường, cơ chế hỗ trợ, khả năng cập nhật và vận hành ở quy mô lớn |

Các nhóm có thể cùng tham gia một hành trình nhưng quan tâm đến kết quả khác nhau. Lập trình viên muốn triển khai nhanh; đội bảo mật cần kiểm soát phù hợp; chủ sở hữu dịch vụ cần biết ai chịu trách nhiệm khi có sự cố. Thiết kế tốt cần thể hiện rõ những yêu cầu này và đưa ra cách giải quyết mà người dùng hiểu được.

Một cách diễn đạt mục tiêu hữu ích là Job to Be Done (JTBD): “Khi [hoàn cảnh], tôi muốn [việc cần làm], để [kết quả mong muốn]”. Ví dụ: “Khi nhóm nhận một yêu cầu sản phẩm mới, tôi muốn tạo dịch vụ theo cấu trúc đã được hỗ trợ, để có thể bắt đầu viết mã và đưa dịch vụ qua pipeline mà không phải tự tìm hiểu từng cấu hình nền tảng”. Câu này mô tả công việc và kết quả, không áp đặt trước rằng người dùng phải mở một portal hay dùng một công cụ cụ thể.

## 3. Các giai đoạn trong vòng đời dịch vụ

Hành trình có thể được chia thành các giai đoạn để khảo sát. Ranh giới thực tế phụ thuộc vào cách tổ chức làm việc; một số giai đoạn diễn ra lặp lại hoặc song song.

| Giai đoạn | Mục tiêu của người dùng | Điểm chạm và hoạt động | Kết quả mong đợi |
|---|---|---|---|
| Khám phá và lựa chọn | Hiểu tiêu chuẩn, năng lực và lựa chọn phù hợp | Tìm service catalog, đọc tài liệu, xem template và golden path, hỏi nhóm nền tảng | Biết nên bắt đầu từ đâu và lựa chọn nào được hỗ trợ |
| Tạo dự án | Khởi tạo một dịch vụ mới | Chọn template, nhập metadata, xác thực quyền, tạo repository | Repository và thông tin sở hữu được tạo đúng |
| Khởi động phát triển | Chạy được ứng dụng và kiểm thử ban đầu | Cài runtime, lấy dependency, cấu hình môi trường, chạy mẫu và pipeline | Nhóm có thể thay đổi mã và nhận phản hồi tự động |
| Cấp tài nguyên | Có môi trường và năng lực cần thiết | Yêu cầu database, queue, storage, network hoặc môi trường chạy | Tài nguyên được cấp theo chính sách và có thông tin truy cập phù hợp |
| Phát hành và triển khai | Đưa phiên bản phần mềm tới môi trường mục tiêu | Build artifact, kiểm tra, phê duyệt nếu cần, triển khai và xác minh | Phiên bản được phát hành với trạng thái rõ ràng và có thể truy vết |
| Vận hành | Duy trì dịch vụ đáp ứng yêu cầu | Theo dõi telemetry, nhận cảnh báo, xử lý sự cố, thay đổi cấu hình và mở rộng | Dịch vụ ổn định, có người chịu trách nhiệm và có hướng xử lý |
| Cải tiến và thay đổi | Thích ứng với yêu cầu mới | Nâng cấp runtime, dependency, cấu hình, năng lực hoặc kiến trúc | Thay đổi được kiểm soát và có thể đánh giá tác động |
| Ngừng dịch vụ | Kết thúc sử dụng một cách an toàn | Thông báo, chuyển lưu lượng, xử lý dữ liệu, thu hồi quyền và tài nguyên | Không còn phụ thuộc hoạt động, dữ liệu được xử lý đúng và chi phí vận hành không cần thiết được loại bỏ |

Hành trình tổng quát có thể biểu diễn như sau:

```mermaid
flowchart LR
    A[Khám phá] --> B[Tạo dự án]
    B --> C[Khởi động phát triển]
    C --> D[Cấp tài nguyên]
    D --> E[Phát hành và triển khai]
    E --> F[Vận hành]
    F --> G[Cải tiến và thay đổi]
    G --> E
    F --> H[Ngừng dịch vụ]
```

Sơ đồ này mô tả vòng đời ở mức khái quát. Trong thực tế, nhóm có thể cần cấp thêm tài nguyên sau khi triển khai, quay lại bước phát triển khi xử lý sự cố hoặc ngừng một thành phần trong khi các thành phần khác vẫn hoạt động.

## 4. Khảo sát từng giai đoạn và các điểm ma sát

### 4.1. Khám phá và lựa chọn

Trước khi tạo dự án, lập trình viên cần biết tổ chức đã có dịch vụ tương tự chưa, template nào phù hợp, tiêu chuẩn nào bắt buộc và ai có thể hỗ trợ. Service catalog có thể giúp tìm dịch vụ, chủ sở hữu, quan hệ phụ thuộc và tài liệu liên quan. Danh mục template cần giải thích mục đích, runtime được hỗ trợ, đầu vào, kết quả và giới hạn.

Các điểm ma sát thường gặp gồm tài liệu nằm rải rác, tên gọi không nhất quán, catalog thiếu chủ sở hữu, template có mô tả mơ hồ hoặc người dùng không biết một lựa chọn còn được hỗ trợ hay không. Hệ quả là họ hỏi nhiều kênh, tự sao chép repository cũ hoặc chọn một mẫu không phù hợp.

Nhu cầu của nền tảng ở giai đoạn này là khả năng khám phá và tin cậy: tìm được thông tin đúng, biết thông tin được cập nhật khi nào và hiểu rõ bước tiếp theo. Không nên chỉ đo lượt xem portal; cần biết người dùng có tìm thấy lựa chọn phù hợp và hoàn thành tác vụ hay không.

### 4.2. Tạo dự án

Người dùng chọn template, cung cấp tên dịch vụ, nhóm sở hữu, runtime và các thông tin bắt buộc khác. Nền tảng xác thực cú pháp, kiểm tra quyền, kết xuất skeleton, tạo repository và đăng ký metadata vào catalog.

Các câu hỏi cần khảo sát:

- Người dùng có hiểu từng trường đầu vào và lý do trường đó bắt buộc không?
- Họ có phải tìm mã nhóm, tên namespace hoặc thông tin môi trường ở hệ thống khác không?
- Khi tên repository đã tồn tại hoặc người dùng thiếu quyền, lỗi có chỉ rõ cách khắc phục không?
- Nếu repository được tạo nhưng bước đăng ký catalog thất bại, trạng thái có được hiển thị chính xác không?
- Người dùng có thể biết template và phiên bản nào đã tạo dự án của mình không?

Một trải nghiệm tốt giúp người dùng dự đoán được kết quả trước khi gửi yêu cầu và biết rõ điều gì đã hoàn thành sau khi gửi. Những thao tác có thể thử lại cần có cách xử lý lặp an toàn để người dùng không vô tình tạo nhiều repository giống nhau.

### 4.3. Khởi động phát triển

Sau khi có repository, lập trình viên cần cài môi trường, tải dependency, hiểu cấu trúc mã nguồn, chạy ứng dụng và kiểm thử. README, ví dụ mã, cấu hình editor, dev container hoặc lệnh khởi động có thể rút ngắn thời gian này.

Điểm ma sát thường xuất hiện khi tài liệu không khớp với phiên bản runtime, dependency không thể tải, lệnh mẫu không chạy, biến môi trường không được giải thích hoặc pipeline đầu tiên thất bại mà không chỉ ra nguyên nhân. Một repository được tạo thành công nhưng không thể build hoặc chạy chưa phải là một khởi đầu thành công.

Đội nền tảng nên xem xét liệu dự án mới có thể chạy một vòng lặp nhỏ hay không: sửa một dòng mã, chạy kiểm thử, build và nhận kết quả. Thời gian đến lần chạy đầu tiên là chỉ số hữu ích để phát hiện ma sát trong giai đoạn này.

### 4.4. Cấp tài nguyên

Ứng dụng có thể cần database, hàng đợi, object storage, network, secrets, môi trường thử nghiệm hoặc tài nguyên tính toán. Người dùng cần biết dịch vụ nào có sẵn, lựa chọn nào phù hợp, chi phí và giới hạn của chúng, cũng như cách yêu cầu quyền truy cập.

Điểm ma sát gồm phải mở ticket cho yêu cầu thông thường, không biết ai phê duyệt, không thấy trạng thái yêu cầu, chờ lâu mà không có lý do, hoặc nhận tài nguyên nhưng không biết cách kết nối. Cấp tài nguyên tự phục vụ cần kết hợp với chính sách về phân loại dữ liệu, quota, vùng triển khai, quyền và chi phí.

Giao diện hoặc API nên thể hiện trạng thái như đã nhận yêu cầu, đang xác thực, đang cấp phát, sẵn sàng hoặc thất bại. Nếu yêu cầu bị từ chối, thông tin phản hồi cần nêu quy tắc liên quan và hướng xử lý. Nền tảng cũng nên công bố giới hạn và chi phí dự kiến trước khi người dùng tạo tài nguyên khi có thể.

### 4.5. Phát hành và triển khai

Ở giai đoạn này, người dùng cần biết cách build artifact, cách pipeline kiểm tra chất lượng, điều kiện phát hành và cách đưa phiên bản tới môi trường đích. Golden path có thể kết nối kiểm thử, quét bảo mật, tạo artifact, phê duyệt và triển khai theo quy trình được tổ chức hỗ trợ.

Các điểm ma sát thường gặp là pipeline khác nhau giữa các repository, secret hoặc quyền triển khai khó cấu hình, môi trường không đồng nhất, bước phê duyệt không rõ người chịu trách nhiệm và trạng thái triển khai không được phản hồi về nơi lập trình viên làm việc. Khi triển khai thất bại, người dùng cần biết phiên bản nào bị ảnh hưởng, bước nào thất bại và cách khôi phục.

Khảo sát nên ghi nhận thời gian chờ ở từng bước, số lần phải chạy lại và những lần chuyển công việc giữa nhóm phát triển, bảo mật và vận hành. Thời gian pipeline chạy không phản ánh toàn bộ thời gian phát hành nếu phần lớn thời gian bị tiêu tốn cho chờ quyền hoặc chờ phê duyệt.

### 4.6. Vận hành và xử lý sự cố

Khi dịch vụ chạy, chủ sở hữu cần theo dõi sức khỏe, độ trễ, lưu lượng, lỗi, chi phí và mức sử dụng tài nguyên. Họ cần biết dashboard ở đâu, log và trace được truy cập thế nào, cảnh báo gửi tới ai, runbook nào áp dụng và cách yêu cầu hỗ trợ khi sự cố vượt quá khả năng của nhóm.

Điểm ma sát thường gặp gồm dashboard không có liên kết từ catalog, cảnh báo thiếu ngữ cảnh, không rõ ai trực, log không thể truy cập do thiếu quyền, runbook lỗi thời hoặc phải hỏi nhiều đội để tìm nguyên nhân. Một cảnh báo chỉ có tên metric mà không gắn với dịch vụ, phiên bản, môi trường và hướng xử lý sẽ làm tăng thời gian điều tra.

IDP có thể giảm ma sát bằng cách liên kết metadata dịch vụ với telemetry, chủ sở hữu, tài liệu vận hành và trạng thái triển khai. Các mẫu khởi tạo nên cung cấp cấu hình quan sát phù hợp ngay từ đầu. Nền tảng cũng cần làm rõ trách nhiệm giữa chủ sở hữu dịch vụ và đội nền tảng trong việc phản ứng, khôi phục và cải tiến sau sự cố.

### 4.7. Cải tiến và thay đổi

Dịch vụ cần được cập nhật liên tục: vá lỗ hổng, nâng cấp runtime, thay đổi schema, tăng năng lực, thay cấu hình hoặc chuyển sang thành phần dùng chung mới. Người dùng cần biết thay đổi nào bắt buộc, thời hạn áp dụng, tác động và cách kiểm tra.

Điểm ma sát xuất hiện khi không biết dịch vụ nào đang dùng phiên bản cũ, không có lộ trình nâng cấp, thay đổi nền tảng phá vỡ cấu hình hiện có hoặc không thể kiểm tra tác động trước khi áp dụng. Catalog và dữ liệu quan hệ phụ thuộc có thể giúp xác định nhóm dịch vụ bị ảnh hưởng.

Một thay đổi nền tảng nên có thông tin tương thích, hướng dẫn migration, thời gian hỗ trợ và cách nhận trợ giúp. Nếu có thể, hãy cung cấp công cụ kiểm tra hoặc tự động hóa những bước nâng cấp lặp lại.

### 4.8. Ngừng dịch vụ

Ngừng dịch vụ là một phần chính thức của vòng đời phần mềm. Nếu bỏ qua giai đoạn này, tổ chức có thể giữ lại tài nguyên không dùng, endpoint không còn chủ sở hữu, secret cũ, quyền truy cập dư thừa hoặc dữ liệu không được xử lý theo yêu cầu.

Một quy trình ngừng dịch vụ thường cần:

1. Xác nhận chủ sở hữu, lý do ngừng, thời điểm và các bên phụ thuộc.
2. Thông báo cho người dùng và nhóm phụ thuộc; xác định dịch vụ hoặc luồng thay thế nếu cần.
3. Chuyển lưu lượng hoặc ngừng nhận yêu cầu mới theo kế hoạch; theo dõi để xác nhận không còn phụ thuộc hoạt động.
4. Sao lưu, lưu trữ hoặc xóa dữ liệu theo chính sách lưu giữ, quyền riêng tư và yêu cầu pháp lý.
5. Thu hồi credential, secret, chứng chỉ, tài khoản dịch vụ và quyền truy cập không còn cần thiết.
6. Gỡ cấu hình DNS, endpoint, cảnh báo, pipeline, lịch tác vụ và tích hợp liên quan khi đã xác minh không còn sử dụng.
7. Thu hồi compute, storage, network và các tài nguyên phát sinh chi phí; xác nhận chi phí vận hành đã dừng hoặc được chuyển sang chủ sở hữu mới.
8. Cập nhật service catalog thành trạng thái đã ngừng, lưu thông tin lịch sử cần thiết và đóng các yêu cầu vận hành liên quan.

Không nên xóa tài nguyên chỉ dựa trên một tín hiệu như lưu lượng thấp. Cần kiểm tra quan hệ phụ thuộc, lịch tác vụ, luồng dữ liệu, yêu cầu lưu giữ và khả năng khôi phục. Một số thành phần có thể được giữ lại trong thời hạn lưu trữ trong khi endpoint và quyền truy cập đã bị thu hồi.

## 5. Lập bản đồ hành trình (Journey Map)

Journey map là bản mô tả có cấu trúc về trải nghiệm của một nhóm người dùng trong một kịch bản cụ thể. Nó giúp nhóm thiết kế nhìn thấy mục tiêu, hành động, điểm chạm, suy nghĩ, cảm xúc, trở ngại và cơ hội cải tiến theo thời gian.

Một journey map cơ bản có thể gồm các hàng sau:

| Hàng thông tin | Nội dung cần ghi |
|---|---|
| Giai đoạn | Các chặng từ lúc bắt đầu đến khi đạt mục tiêu |
| Mục tiêu | Người dùng muốn đạt điều gì ở từng chặng |
| Hành động | Việc người dùng thực sự làm, theo đúng thứ tự |
| Điểm chạm | Portal, CLI, API, repository, pipeline, tài liệu, ticket hoặc người hỗ trợ |
| Câu hỏi và cảm nhận | Điều người dùng chưa chắc chắn, kỳ vọng, mức độ tự tin hoặc thất vọng |
| Điểm ma sát | Chờ đợi, nhập lại dữ liệu, lỗi, chuyển giao hoặc thiếu thông tin |
| Hệ thống và nhóm hỗ trợ | Thành phần nền tảng, đội phụ trách và hoạt động phía sau |
| Cơ hội cải tiến | Thay đổi có thể giảm thời gian, lỗi hoặc nỗ lực của người dùng |
| Bằng chứng và chỉ số | Phỏng vấn, quan sát, log sự kiện, thời gian hoàn thành, tỷ lệ lỗi |

Ví dụ rút gọn cho một nhóm muốn tạo dịch vụ API:

| Giai đoạn | Hành động và điểm chạm | Trở ngại được phát hiện | Cơ hội cho IDP |
|---|---|---|---|
| Khám phá | Tìm template và dịch vụ tương tự trong catalog | Không rõ template nào còn được hỗ trợ | Hiển thị chủ sở hữu, phiên bản và trạng thái hỗ trợ |
| Tạo dự án | Chọn template, nhập tên và nhóm sở hữu | Không biết mã nhóm hoặc tên đã tồn tại | Tra cứu nhóm, kiểm tra tên ngay khi nhập và mô tả trường |
| Khởi động | Clone repository, cài runtime và chạy test | README thiếu phiên bản chính xác | Sinh hướng dẫn khớp runtime và cung cấp lệnh kiểm tra ban đầu |
| Cấp tài nguyên | Yêu cầu database và môi trường thử nghiệm | Không thấy trạng thái và thời gian dự kiến | Theo dõi yêu cầu, hiển thị chính sách và kết quả cấp phát |
| Triển khai | Chạy pipeline và triển khai bản đầu | Không rõ bước phê duyệt hoặc lý do thất bại | Tập trung trạng thái pipeline, quyền và hướng khắc phục |
| Vận hành | Mở dashboard, nhận cảnh báo và xử lý lỗi | Không tìm được runbook và chủ sở hữu | Liên kết telemetry, runbook và thông tin trực từ catalog |
| Ngừng dịch vụ | Xác nhận phụ thuộc, lưu dữ liệu và thu hồi tài nguyên | Bỏ sót tài nguyên hoặc quyền còn tồn tại | Quy trình ngừng dịch vụ có checklist, xác nhận và audit trail |

Journey map không nên được tạo ra chỉ bằng suy đoán trong phòng họp. Các hành động và trở ngại cần được kiểm chứng với người dùng hoặc dữ liệu thực tế. Khi chưa có bằng chứng, hãy ghi rõ đó là giả thuyết cần xác minh.

## 6. Bổ sung service blueprint để thấy hoạt động phía sau

Journey map cho biết người dùng trải nghiệm điều gì; service blueprint giải thích hệ thống cần làm gì để hỗ trợ trải nghiệm đó. Blueprint thường phân biệt:

- **Hành động của người dùng:** thao tác và quyết định có thể quan sát được.
- **Tương tác phía trước (frontstage):** portal, CLI, API response, thông báo hoặc hỗ trợ trực tiếp mà người dùng nhìn thấy.
- **Hoạt động phía sau (backstage):** xác thực, kiểm tra chính sách, điều phối workflow, cấp tài nguyên và đồng bộ metadata.
- **Hệ thống hỗ trợ:** identity provider, source control, CI/CD, cloud API, secrets manager, observability và service catalog.
- **Dữ liệu và bằng chứng:** yêu cầu, danh tính, trạng thái, log kiểm toán, kết quả kiểm tra và thông tin cấu hình.

Ví dụ, khi người dùng yêu cầu database, frontstage hiển thị biểu mẫu và trạng thái. Backstage xác minh nhóm sở hữu, quota, phân loại dữ liệu và quyền; sau đó gọi hệ thống cấp phát, lưu thông tin tài nguyên vào catalog và trả thông tin kết nối qua kênh được bảo vệ. Nếu bước cấp phát thất bại, blueprint cần chỉ ra ai chịu trách nhiệm, trạng thái nào được lưu và người dùng nhận được hướng dẫn gì.

Blueprint hữu ích khi trải nghiệm bị ảnh hưởng bởi nhiều đội hoặc hệ thống. Nó làm lộ ra các điểm bàn giao không có chủ sở hữu, dữ liệu phải nhập nhiều lần, API không trả trạng thái cuối cùng hoặc bước thủ công không có cơ chế dự phòng.

## 7. Cách tiến hành khảo sát hành trình

### Bước 1: Chọn kịch bản và phạm vi

Chọn một công việc cụ thể, chẳng hạn “tạo và triển khai dịch vụ API mới” hoặc “ngừng một dịch vụ không còn sử dụng”. Xác định điểm bắt đầu, điểm kết thúc, nhóm người dùng, loại dịch vụ và môi trường liên quan. Phạm vi quá rộng sẽ khiến bản đồ trở thành danh sách mọi hoạt động trong tổ chức; phạm vi quá hẹp có thể bỏ qua những lần chuyển giao gây ra phần lớn thời gian chờ.

### Bước 2: Xác định người tham gia

Mời những người trực tiếp thực hiện công việc và các nhóm hỗ trợ có liên quan. Nên bao gồm cả người mới và người có kinh nghiệm, nhóm đã hoàn thành thành công và nhóm từng gặp lỗi. Với hành trình liên chức năng, hãy tìm hiểu cả phía lập trình viên, đội nền tảng, vận hành, bảo mật và chủ sở hữu dịch vụ.

### Bước 3: Thu thập bằng chứng

Kết hợp nhiều phương pháp để tránh chỉ dựa vào lời kể:

- **Phỏng vấn theo sự kiện gần đây:** yêu cầu người tham gia kể lại lần gần nhất họ tạo, triển khai hoặc ngừng một dịch vụ, bao gồm các lần chờ và cách họ xử lý.
- **Quan sát công việc:** xem người dùng tìm tài liệu, điền biểu mẫu, chạy lệnh và xử lý lỗi trong bối cảnh thực tế, với sự đồng ý phù hợp.
- **Phân tích dữ liệu sử dụng:** xem thời gian giữa các trạng thái, tỷ lệ lỗi, số lần thử lại, lượt yêu cầu hỗ trợ và điểm rơi trong funnel.
- **Phân tích ticket và kênh hỗ trợ:** nhóm các câu hỏi lặp lại, nguyên nhân phải can thiệp và thông tin thường thiếu.
- **Usability testing:** giao một nhiệm vụ cụ thể và quan sát người dùng có thể hoàn thành bằng portal, CLI hoặc API hiện có hay không.
- **Khảo sát ngắn sau tác vụ:** hỏi mức độ dễ hoàn thành, bước khó nhất và điều người dùng phải làm ngoài quy trình.

Không nên chỉ hỏi “Bạn có thích portal không?”. Câu hỏi đó dễ thu về ý kiến chung chung. Hãy hỏi “Lần gần nhất pipeline thất bại, bạn tìm nguyên nhân ở đâu?”, “Bạn phải chờ ai trước khi có database?” hoặc “Trước khi ngừng dịch vụ, bạn đã kiểm tra những phụ thuộc nào?”. Câu hỏi gắn với sự kiện cụ thể thường tạo ra dữ liệu có thể hành động.

### Bước 4: Dựng bản đồ hiện trạng

Sắp xếp các bước theo trình tự thực tế. Ghi rõ hành động của người dùng, hệ thống họ tương tác, thời gian xử lý và thời gian chờ. Phân biệt thời gian máy chạy với thời gian người dùng phải chờ quyết định, tìm thông tin hoặc yêu cầu hỗ trợ. Đánh dấu điểm chuyển giao và những nơi dữ liệu bị nhập lại.

### Bước 5: Xác minh và ưu tiên điểm ma sát

Đưa bản đồ trở lại cho người tham gia kiểm tra. Với mỗi điểm ma sát, ghi nhận mức độ thường xuyên, ảnh hưởng, nhóm bị ảnh hưởng và bằng chứng. Có thể ưu tiên theo ma trận tác động và tần suất: vấn đề thường xuyên và làm gián đoạn công việc cần được xử lý trước; vấn đề hiếm nhưng gây rủi ro nghiêm trọng cũng cần được đánh giá riêng.

### Bước 6: Thiết kế hành trình mục tiêu và thử nghiệm

Mô tả cách trải nghiệm nên diễn ra sau cải tiến. Chọn một thay đổi có phạm vi kiểm soát được, ví dụ tự động tra cứu nhóm sở hữu hoặc hiển thị trạng thái cấp phát tài nguyên. Thử nghiệm với nhóm người dùng đại diện, đo kết quả và thu thập phản hồi trước khi mở rộng.

## 8. Từ nhu cầu đến năng lực của Internal Developer Platform

Sau khi hiểu hành trình, đội nền tảng có thể ánh xạ điểm ma sát sang năng lực phù hợp. Việc ánh xạ này giúp tránh xây dựng tính năng chỉ vì công nghệ đó đang phổ biến.

| Nhu cầu trong hành trình | Năng lực nền tảng có thể hỗ trợ | Bằng chứng trải nghiệm tốt |
|---|---|---|
| Tìm lựa chọn và dịch vụ đáng tin cậy | Service catalog, tìm kiếm, tài liệu và metadata chủ sở hữu | Người dùng tìm được dịch vụ hoặc template phù hợp mà không phải hỏi nhiều nơi |
| Bắt đầu dự án theo chuẩn | Project templates, repository bootstrap và ví dụ chạy được | Repository mới có cấu trúc, hướng dẫn và kiểm thử ban đầu hoạt động |
| Tự thực hiện tác vụ lặp lại | Self-service API, portal hoặc CLI | Người dùng hoàn thành tác vụ phổ biến với trạng thái và lỗi rõ ràng |
| Cấp tài nguyên an toàn | Workflow provisioning, quota, policy checks và secrets integration | Tài nguyên được cấp đúng quyền, có metadata và có thể truy vết |
| Triển khai có thể dự đoán | Golden paths, pipeline dùng chung và kiểm tra tự động | Người dùng biết điều kiện phát hành và nhận được kết quả triển khai |
| Vận hành có ngữ cảnh | Liên kết catalog với log, metric, trace, alert và runbook | Người trực tìm được thông tin cần thiết để chẩn đoán và khôi phục |
| Nâng cấp có kiểm soát | Quản lý phiên bản, cảnh báo tương thích và migration workflow | Nhóm biết dịch vụ nào bị ảnh hưởng và cách cập nhật |
| Ngừng dịch vụ đầy đủ | Workflow decommission, kiểm tra phụ thuộc và thu hồi tài nguyên | Dữ liệu, quyền, endpoint và chi phí được xử lý theo chính sách |

Năng lực nền tảng cần tạo cảm giác tự phục vụ thực sự: người dùng biết mình có thể làm gì, có quyền làm gì, yêu cầu đang ở trạng thái nào và phải làm gì tiếp theo. Nếu một thao tác thường xuyên vẫn yêu cầu người dùng tìm đúng người trong chat để được hướng dẫn, điểm nghẽn của hành trình chưa được giải quyết.

## 9. Đo lường trải nghiệm qua toàn bộ hành trình

Không có một chỉ số đơn lẻ nào mô tả đầy đủ trải nghiệm nhà phát triển. Cần kết hợp thời gian, tỷ lệ hoàn thành, chất lượng kết quả, mức độ tự chủ và phản hồi của người dùng.

| Chỉ số | Cách xác định | Giai đoạn phản ánh |
|---|---|---|
| Thời gian tìm được lựa chọn phù hợp | Từ lúc bắt đầu tìm đến khi chọn được template hoặc dịch vụ phù hợp | Khám phá |
| Tỷ lệ tạo dự án thành công | Số yêu cầu tạo dự án hoàn tất trên tổng yêu cầu hợp lệ | Tạo dự án |
| Time to first successful run | Thời gian từ khi tạo repository đến khi ứng dụng chạy hoặc kiểm thử mẫu thành công | Khởi động phát triển |
| Thời gian cấp tài nguyên | Từ khi gửi yêu cầu hợp lệ đến khi tài nguyên sẵn sàng | Provisioning |
| Lead time for change | Thời gian từ lúc thay đổi được cam kết đến khi chạy trong môi trường mục tiêu, theo định nghĩa của tổ chức | Phát hành |
| Tỷ lệ triển khai thất bại | Số lần triển khai thất bại trên tổng số lần triển khai trong cùng phạm vi đo | Phát hành và vận hành |
| Mean time to restore | Thời gian trung bình để khôi phục dịch vụ sau sự cố, với quy tắc bắt đầu và kết thúc được định nghĩa rõ | Vận hành |
| Tỷ lệ yêu cầu phải can thiệp thủ công | Số yêu cầu cần đội khác xử lý thủ công trên tổng yêu cầu | Xuyên suốt hành trình |
| Tỷ lệ hoàn tất ngừng dịch vụ | Số lượt ngừng dịch vụ hoàn thành đủ các bước bắt buộc trên tổng lượt đã bắt đầu | Ngừng dịch vụ |
| Mức độ nỗ lực của người dùng | Khảo sát ngắn sau tác vụ, kèm câu hỏi về bước gây khó khăn | Xuyên suốt hành trình |

Khi sử dụng các chỉ số, phải công bố phạm vi, mẫu số và cách tính. Ví dụ, “thời gian cấp tài nguyên” cần xác định đồng hồ bắt đầu khi nào: lúc người dùng mở biểu mẫu, lúc gửi yêu cầu hay lúc yêu cầu đã hợp lệ. “Triển khai thành công” cũng cần phân biệt triển khai hoàn tất về mặt kỹ thuật với dịch vụ thực sự đáp ứng health check.

Nên kết hợp chỉ số trải nghiệm với các chỉ số bảo vệ như sự cố do thay đổi, vi phạm chính sách, chi phí trên dịch vụ, tài nguyên không sử dụng và số lượng secret hoặc quyền tồn tại sau khi ngừng dịch vụ. Rút ngắn thời gian bằng cách bỏ kiểm tra cần thiết có thể làm trải nghiệm xấu đi về lâu dài.

Tránh tối ưu một chỉ số cục bộ. Nếu đội nền tảng giảm thời gian tạo repository nhưng dự án mới thường không build được, tổng hành trình không tốt hơn. Cần đo cả thời gian đến kết quả hữu ích đầu tiên và tỷ lệ hoàn thành các giai đoạn tiếp theo.

## 10. Ví dụ xuyên suốt: hành trình của `invoice-api`

Giả sử nhóm tài chính cần một dịch vụ `invoice-api` để xử lý hóa đơn. Nhóm muốn tự tạo dự án, dùng database, triển khai lên môi trường thử nghiệm, theo dõi hoạt động và sau một thời gian sẽ ngừng dịch vụ khi chức năng được hợp nhất vào một hệ thống khác.

**Khám phá.** Tech lead tìm dịch vụ liên quan trong catalog, xem nhóm sở hữu, các phụ thuộc và template backend đang được hỗ trợ. Nếu catalog thiếu thông tin về template hoặc chính sách dữ liệu, nhóm phải hỏi đội nền tảng trước khi bắt đầu. Đây là dấu hiệu cần cải thiện metadata và tài liệu.

**Tạo dự án.** Lập trình viên chọn template, nhập tên `invoice-api`, nhóm sở hữu `team-finance` và runtime phù hợp. Nền tảng kiểm tra tên, quyền và các trường bắt buộc, sau đó tạo repository và đăng ký metadata. Nếu bước đăng ký catalog lỗi, trạng thái cần thể hiện repository đã tồn tại và cho phép hoàn tất bước còn thiếu.

**Khởi động.** Nhóm đọc README, chạy ứng dụng mẫu và unit test. Pipeline đầu tiên kiểm tra định dạng, test và build. Nếu lệnh khởi động không khớp phiên bản runtime được khai báo, nhóm phải tự tìm cách sửa; đây là tín hiệu để đồng bộ template, tài liệu và môi trường.

**Cấp tài nguyên.** Nhóm yêu cầu database theo phân loại dữ liệu và môi trường. Workflow kiểm tra quyền, quota và chính sách, sau đó cấp tài nguyên và tạo tham chiếu secret. Catalog lưu quan hệ giữa dịch vụ và database để hỗ trợ vận hành cũng như ngừng dịch vụ sau này.

**Triển khai.** Pipeline tạo artifact, chạy các kiểm tra bắt buộc và triển khai vào môi trường thử nghiệm. Người dùng xem được phiên bản, trạng thái, kết quả kiểm tra và cách xử lý khi thất bại. Sau khi xác minh, nhóm tiếp tục quy trình phát hành lên môi trường cao hơn theo chính sách.

**Vận hành.** Catalog liên kết tới dashboard, log, runbook và nhóm sở hữu. Khi độ trễ tăng, cảnh báo chứa tên dịch vụ, môi trường và liên kết tới thông tin chẩn đoán. Nhóm có thể xác định phiên bản vừa triển khai và thực hiện quy trình khôi phục.

**Ngừng dịch vụ.** Khi chức năng được hợp nhất, chủ sở hữu xác định dịch vụ và các consumer còn phụ thuộc. Nhóm thông báo thời điểm ngừng, chuyển lưu lượng, xác nhận không còn consumer, xử lý dữ liệu hóa đơn theo chính sách lưu giữ, thu hồi secret và quyền, gỡ endpoint và thu hồi database cùng compute. Cuối cùng, catalog được cập nhật trạng thái đã ngừng và giữ lại thông tin lịch sử cần thiết.

Qua ví dụ này, có thể thấy dữ liệu được tạo ở giai đoạn đầu như chủ sở hữu, phân loại dữ liệu và quan hệ phụ thuộc tiếp tục có ích trong vận hành và ngừng dịch vụ. Nếu mỗi bước dùng một biểu mẫu và kho dữ liệu riêng, người dùng phải nhập lại thông tin và đội nền tảng khó theo dõi vòng đời đầy đủ.

## 11. Những sai lầm khi khảo sát hành trình

**Chỉ khảo sát portal.** Người dùng làm việc qua nhiều công cụ và kênh. Nếu chỉ quan sát màn hình portal, nhóm sẽ bỏ sót thời gian chờ, ticket, thao tác CLI và trao đổi hỗ trợ.

**Chỉ phỏng vấn người dùng nhiều kinh nghiệm.** Người có kinh nghiệm thường biết đường vòng và tên người cần liên hệ. Người mới sẽ bộc lộ vấn đề về khả năng khám phá, tài liệu và cách diễn đạt mà người lâu năm đã quen thuộc.

**Gộp các vai trò khác nhau thành một persona.** Lập trình viên, chủ sở hữu dịch vụ và đội bảo mật có mục tiêu và quyền khác nhau. Bản đồ cần ghi rõ vai trò nào thực hiện hoặc quyết định ở mỗi bước.

**Nhầm thời gian xử lý với thời gian chờ.** Một API có thể chạy trong vài giây nhưng yêu cầu phải chờ phê duyệt hai ngày. Chỉ đo thời gian thực thi hệ thống sẽ che khuất điểm ma sát lớn nhất.

**Đưa giải pháp vào bản đồ quá sớm.** Viết “cần thêm nút tự động” trước khi hiểu nguyên nhân có thể dẫn đến tính năng không giải quyết được vấn đề. Trước hết cần ghi lại mục tiêu, hành động và bằng chứng.

**Chỉ tối ưu giai đoạn tạo dự án.** Tạo repository nhanh không đủ nếu nhóm không thể chạy ứng dụng, cấp tài nguyên hoặc triển khai. Hãy đo kết quả xuyên suốt đến lúc dịch vụ vận hành.

**Bỏ qua ngừng dịch vụ.** Thiếu quy trình decommission khiến chi phí, quyền và dữ liệu tồn tại sau khi dịch vụ không còn chủ sở hữu. Cần khảo sát cả đường đi để kết thúc dịch vụ an toàn.

**Dùng số liệu mà không có định nghĩa.** Các nhóm có thể tính thời gian triển khai, tỷ lệ thành công hoặc mức độ sử dụng theo cách khác nhau. Cần thống nhất sự kiện bắt đầu, kết thúc, mẫu số và ngoại lệ trước khi so sánh.

## 12. Danh sách kiểm tra cho một cuộc khảo sát

- [ ] Kịch bản khảo sát có điểm bắt đầu, điểm kết thúc và nhóm người dùng rõ ràng.
- [ ] Có đại diện người mới, người có kinh nghiệm và các nhóm hỗ trợ liên quan.
- [ ] Bằng chứng đến từ phỏng vấn, quan sát hoặc dữ liệu thực tế, không chỉ từ giả định.
- [ ] Bản đồ ghi hành động, điểm chạm, thời gian xử lý, thời gian chờ và lần bàn giao.
- [ ] Điểm ma sát được gắn với tần suất, tác động và bằng chứng.
- [ ] Hoạt động phía sau và hệ thống phụ thuộc được thể hiện trong service blueprint khi cần.
- [ ] Các cơ hội cải tiến gắn với năng lực nền tảng và kết quả người dùng mong muốn.
- [ ] Chỉ số có định nghĩa, mẫu số, phạm vi và cách thu thập rõ ràng.
- [ ] Có chỉ số bảo vệ về độ tin cậy, bảo mật, chi phí và chính sách.
- [ ] Hành trình bao gồm thay đổi, vận hành và ngừng dịch vụ.
- [ ] Bản đồ đã được người tham gia xác minh và có kế hoạch thử nghiệm cải tiến.

## 13. Bài tập áp dụng

Chọn một dịch vụ nội bộ mà nhóm của bạn hiểu rõ và mô tả hành trình từ lúc yêu cầu tạo dự án đến khi dịch vụ ngừng hoạt động. Với mỗi giai đoạn, ghi ít nhất một mục tiêu của người dùng, hai hành động, các điểm chạm, một điểm ma sát và bằng chứng có thể thu thập. Sau đó chọn một điểm ma sát có ảnh hưởng lớn, đề xuất năng lực IDP để giải quyết và xác định một chỉ số kết quả cùng một chỉ số bảo vệ.

Ví dụ: nếu người dùng phải chờ lâu để được cấp database, chỉ số kết quả có thể là thời gian từ lúc yêu cầu hợp lệ đến lúc database sẵn sàng; chỉ số bảo vệ có thể là tỷ lệ yêu cầu bị từ chối đúng chính sách hoặc số sự cố cấu hình quyền. Cách đo này cho biết quy trình nhanh hơn có giữ được mức kiểm soát cần thiết hay không.

## Kết luận

Khảo sát hành trình từ tạo dự án đến vận hành và ngừng dịch vụ giúp đội nền tảng hiểu công việc thực tế của các nhóm phát triển qua toàn bộ vòng đời phần mềm. Journey map cho thấy người dùng làm gì và gặp khó ở đâu; service blueprint giải thích hệ thống, dữ liệu và nhóm hỗ trợ phía sau. Khi kết hợp bằng chứng định tính với số liệu về thời gian, tỷ lệ hoàn thành, độ tin cậy, chi phí và mức độ tự chủ, đội nền tảng có thể ưu tiên những cải tiến làm cho công việc của lập trình viên dễ dự đoán hơn và dịch vụ được quản lý an toàn từ lúc bắt đầu đến khi kết thúc.
