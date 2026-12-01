# Thu thập phản hồi bằng phỏng vấn, quan sát và dữ liệu sử dụng

Một Internal Developer Platform (IDP) chỉ tạo ra giá trị khi giải quyết được những công việc mà developer thực sự cần hoàn thành. Service catalog có thể chứa hàng trăm dịch vụ, template có thể được chuẩn hóa rất kỹ và self-service API có thể phản hồi nhanh, nhưng các năng lực đó vẫn không hữu ích nếu developer không tìm thấy chúng, không hiểu cách dùng hoặc phải quay lại nhờ nhóm nền tảng xử lý thủ công.

Vì vậy, nhóm sản phẩm nền tảng cần tìm hiểu cách developer làm việc, nơi họ gặp trở ngại, điều gì khiến họ tin tưởng hoặc né tránh nền tảng và kết quả nào họ đang cố đạt được. Ba nguồn bằng chứng bổ sung cho nhau là **phỏng vấn**, **quan sát công việc thực tế** và **dữ liệu sử dụng**. Phỏng vấn giúp hiểu mục tiêu, động cơ và cách người dùng diễn giải vấn đề. Quan sát cho thấy hành vi và các bước thực tế, kể cả những khó khăn người dùng không nhớ hoặc không nghĩ cần kể. Dữ liệu sử dụng cho biết quy mô, tần suất, xu hướng và khác biệt giữa các nhóm người dùng trong môi trường thật.

Kết hợp ba nguồn này giúp đội IDP tránh xây dựng sản phẩm dựa trên một vài yêu cầu lớn tiếng, một giả định của nhóm kỹ thuật hoặc một biểu đồ lượt truy cập thiếu ngữ cảnh. Mục tiêu của hoạt động nghiên cứu là đưa ra quyết định sản phẩm có căn cứ: nên cải thiện bước nào trong golden path, bổ sung template nào, thay đổi API ra sao, cần tài liệu hay hỗ trợ nào và tác động có thể đo bằng chỉ số nào.

## Bắt đầu từ quyết định cần đưa ra

Trước khi đặt lịch phỏng vấn hoặc viết truy vấn analytics, hãy xác định quyết định mà nhóm đang cần hỗ trợ. Câu hỏi nghiên cứu nên mô tả điều chưa biết và ảnh hưởng của nó tới sản phẩm. Ví dụ:

- Developer mất nhiều thời gian ở bước nào khi tạo dịch vụ mới từ service catalog?
- Vì sao một số nhóm tiếp tục dùng pipeline riêng dù IDP đã cung cấp golden path?
- Template hiện tại có phù hợp với các loại dịch vụ đang được phát triển không?
- Khi yêu cầu cấp database, developer có hiểu các lựa chọn về môi trường, kích thước, backup và chi phí không?
- Tại sao một tỷ lệ đáng kể yêu cầu self-service bị bỏ dở trước khi triển khai thành công?
- Developer có thể tự xử lý lỗi phổ biến hay vẫn phải nhờ đội nền tảng can thiệp?

Một câu hỏi quá rộng như “Developer có thích IDP không?” thường tạo ra câu trả lời chung chung và khó chuyển thành hành động. Hãy thu hẹp thành hành vi, tình huống và kết quả cụ thể: “Khi một nhóm tạo dịch vụ HTTP mới cho môi trường development, họ dùng đường đi nào, phải chờ ở đâu và điều gì khiến họ rời khỏi quy trình tự phục vụ?”.

Nên phân biệt ba khái niệm:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Nhu cầu (need) | Người dùng cần hoàn thành công việc gì và vì sao? | Tạo môi trường thử nghiệm an toàn mà không phải chờ cấp quyền thủ công |
| Vấn đề (problem) | Điều gì đang cản trở họ đạt kết quả? | Form yêu cầu thiếu thông tin về quota nên yêu cầu bị trả lại nhiều lần |
| Giải pháp (solution) | Năng lực hoặc thay đổi nào có thể tháo gỡ trở ngại? | Hiển thị quota còn lại, mặc định hợp lý và kiểm tra trước khi gửi |

Không nên bắt đầu bằng việc hỏi người dùng muốn thêm tính năng gì. Hãy tìm hiểu công việc, bối cảnh và hậu quả trước; giải pháp có thể là một API, template, thay đổi quy trình, hướng dẫn, quyền truy cập hoặc cải thiện khả năng quan sát.

## Xác định người cần lắng nghe

Developer không phải một nhóm đồng nhất. Nhu cầu có thể khác nhau theo vai trò, kinh nghiệm, loại dịch vụ, quy mô tổ chức, môi trường triển khai và giai đoạn vòng đời phần mềm. Nhóm nghiên cứu cần chọn người tham gia dựa trên câu hỏi nghiên cứu, không chỉ dựa trên người dễ liên hệ hoặc những người thường xuyên góp ý.

Các nhóm có thể cần tìm hiểu gồm:

| Nhóm người tham gia | Bối cảnh cần hiểu |
| --- | --- |
| Developer mới tham gia tổ chức | Onboarding, quyền truy cập, tìm tài liệu, tạo dịch vụ đầu tiên và hiểu các tiêu chuẩn |
| Developer đã sử dụng IDP thường xuyên | Công việc lặp lại, tốc độ, khả năng tự phục vụ và các điểm gây gián đoạn |
| Tech lead hoặc engineering manager | Chuẩn hóa giữa các nhóm, trách nhiệm vận hành, rủi ro và khả năng dự đoán tiến độ |
| Platform engineer | Cách tiếp nhận yêu cầu, hỗ trợ, vận hành template, API và các tích hợp |
| SRE hoặc security engineer | Độ tin cậy, quyền hạn, policy, audit và các bước kiểm soát bắt buộc |
| Nhóm đang dùng giải pháp riêng | Lý do không áp dụng golden path, chi phí chuyển đổi và nhu cầu chưa được đáp ứng |
| Người dùng đã bỏ dở hoặc gặp lỗi | Rào cản, thông tin thiếu, thông báo lỗi và điểm đứt trong hành trình |

Một mẫu nghiên cứu tốt có sự đa dạng về hành vi. Chỉ phỏng vấn những người dùng tích cực sẽ làm đội sản phẩm đánh giá quá cao mức độ phù hợp của nền tảng. Cần chủ động tìm người dùng ít hoạt động, người mới, nhóm dùng giải pháp thay thế và người đã gặp sự cố. Với nghiên cứu định tính, mục tiêu là bao phủ các tình huống quan trọng và tìm hiểu sâu, không phải tạo một tỷ lệ đại diện thống kê bằng một mẫu nhỏ.

Có thể bắt đầu bằng một ma trận phân nhóm đơn giản:

| Trục phân nhóm | Các giá trị gợi ý |
| --- | --- |
| Mức độ sử dụng | Chưa dùng, mới dùng, dùng định kỳ, dùng thường xuyên, đã ngừng dùng |
| Kinh nghiệm | Mới với tổ chức, có kinh nghiệm với hệ thống nội bộ, chuyên gia vận hành |
| Loại công việc | Tạo service, cấp compute/storage, triển khai, quan sát, xử lý sự cố |
| Loại workload | API, worker, batch, data pipeline, frontend, service stateful |
| Mức độ tự chủ | Tự hoàn thành, cần hỗ trợ một phần, phụ thuộc nhóm nền tảng |

Không nhất thiết phải có đủ mọi tổ hợp. Hãy ưu tiên những phân nhóm có khả năng làm thay đổi quyết định thiết kế.

## Phỏng vấn: hiểu mục tiêu, ngữ cảnh và cách người dùng suy nghĩ

Phỏng vấn bán cấu trúc thường phù hợp với nghiên cứu nhu cầu developer. Người phỏng vấn chuẩn bị một số chủ đề và câu hỏi mở, nhưng có thể hỏi tiếp dựa trên câu chuyện của người tham gia. Cách này giữ được sự nhất quán giữa các buổi mà vẫn cho phép khám phá vấn đề bất ngờ.

### Chuẩn bị buổi phỏng vấn

Trước buổi phỏng vấn, hãy:

1. Viết câu hỏi nghiên cứu và nêu rõ quyết định sản phẩm mà kết quả có thể ảnh hưởng.
2. Chọn người tham gia có trải nghiệm liên quan, bao gồm cả người dùng gặp khó khăn hoặc không còn sử dụng tính năng.
3. Gửi lời mời nêu mục đích, thời lượng, cách sử dụng ghi chú và lựa chọn từ chối ghi âm.
4. Chuẩn bị hướng dẫn phỏng vấn, ví dụ hoặc artefact cần xem; tránh gửi trước một danh sách giải pháp để người tham gia không bị dẫn dắt.
5. Phân công người dẫn dắt và người ghi chú nếu có thể. Người ghi chú giúp người phỏng vấn tập trung lắng nghe.

Buổi phỏng vấn thường kéo dài 30–60 phút. Có thể bắt đầu bằng việc làm quen và xin phép, dành phần lớn thời gian cho một công việc cụ thể gần đây, rồi kết thúc bằng câu hỏi về mức độ ưu tiên và điều chưa được hỏi. Hãy tôn trọng thời gian và không yêu cầu người tham gia tiết lộ dữ liệu khách hàng, secret hoặc thông tin bảo mật của tổ chức.

### Hỏi về hành vi đã xảy ra

Câu hỏi về một tình huống cụ thể trong quá khứ thường có giá trị hơn câu hỏi giả định. Thay vì hỏi “Bạn có thích template mới không?”, hãy hỏi “Lần gần nhất bạn tạo một service mới, bạn bắt đầu từ đâu và đã làm những bước nào?”.

Một số câu hỏi gợi mở:

- Hãy kể về lần gần nhất bạn cần tạo hoặc triển khai một dịch vụ.
- Điều gì khiến bạn bắt đầu công việc đó? Bạn cần đạt kết quả gì?
- Bạn tìm hướng dẫn hoặc template ở đâu? Vì sao chọn nguồn đó?
- Bạn đã thử những cách nào trước khi hoàn tất?
- Có bước nào phải chờ người khác, xin quyền hoặc chuyển sang công cụ khác không?
- Bạn biết công việc đã thành công bằng cách nào?
- Nếu có lỗi, bạn đã tìm nguyên nhân và khắc phục ra sao?
- Điều gì khiến bạn chọn quy trình hiện tại thay vì quy trình do platform team cung cấp?
- Bạn có thể cho xem artefact đã dùng, chẳng hạn manifest, pipeline hoặc trang trạng thái đã bỏ thông tin nhạy cảm không?

Khi nghe một câu trả lời như “quy trình triển khai rất chậm”, hãy hỏi tiếp: “Lần gần nhất xảy ra việc đó là khi nào?”, “Bạn chờ bao lâu?”, “Trong lúc chờ bạn làm gì?” và “Bước nào phụ thuộc vào người khác?”. Những câu hỏi này chuyển một nhận xét chung thành bằng chứng có thể kiểm tra.

### Tránh câu hỏi dẫn dắt

| Câu hỏi kém hữu ích | Cách hỏi trung lập hơn |
| --- | --- |
| Bạn có thấy self-service API rất tiện không? | Bạn đã dùng API này trong công việc nào? Điều gì xảy ra khi dùng? |
| Bạn có muốn chúng tôi thêm template Kubernetes không? | Khi cần tạo workload Kubernetes, bạn đang dùng quy trình nào và điều gì còn thiếu? |
| Tại sao bạn không dùng golden path? | Lần gần nhất bạn chọn cách triển khai, những yếu tố nào ảnh hưởng tới lựa chọn đó? |
| Bạn có đồng ý rằng form quá phức tạp không? | Có phần nào trong form khiến bạn phải dừng lại hoặc tìm thêm thông tin không? |
| Nếu có nút tự động tạo database thì bạn sẽ dùng chứ? | Khi cần database, bạn đang thực hiện những bước nào và bước nào tốn công nhất? |

Tránh tranh luận hoặc giải thích để bảo vệ sản phẩm trong lúc phỏng vấn. Nếu người tham gia chỉ ra lỗi, hãy hỏi về tác động và bằng chứng. Mục tiêu là hiểu trải nghiệm của họ, không phải thuyết phục họ rằng thiết kế hiện tại là đúng.

### Ví dụ hướng dẫn phỏng vấn

```text
Mục tiêu: Hiểu cách developer tạo và triển khai một service mới.
Thời lượng: 45 phút

1. Bối cảnh (5 phút)
   - Vai trò của bạn trong service này là gì?
   - Bạn thường tham gia những bước nào từ lúc bắt đầu đến khi deploy?

2. Kể lại công việc gần nhất (15 phút)
   - Lần gần nhất bạn tạo service mới diễn ra như thế nào?
   - Bạn bắt đầu ở đâu? Vì sao?
   - Bạn đã dùng catalog, template, API hoặc tài liệu nào?
   - Có bước chờ, lỗi hoặc phải nhờ hỗ trợ không?

3. Khám phá điểm khó (15 phút)
   - Bước nào khó hiểu hoặc tốn thời gian nhất?
   - Bạn đã xử lý hoặc tìm cách thay thế ra sao?
   - Hậu quả đối với tiến độ, chất lượng hoặc vận hành là gì?

4. Kết thúc (10 phút)
   - Nếu có thể cải thiện một bước, bạn sẽ chọn bước nào? Vì sao?
   - Có điều gì quan trọng tôi chưa hỏi không?
```

Đây là khung tham khảo, không phải kịch bản cần đọc nguyên văn. Hãy điều chỉnh theo vai trò và câu hỏi nghiên cứu.

## Quan sát: xem công việc diễn ra trong thực tế

Người dùng có thể quên một bước nhỏ, coi một thao tác vòng vo là bình thường hoặc không nhận ra rằng họ đang dùng một quy trình thay thế. Quan sát giúp nhìn thấy công việc trong ngữ cảnh thật: công cụ đang mở, thông tin cần tra cứu, sự phối hợp giữa các nhóm, thời gian chờ và cách người dùng phản ứng khi hệ thống không hoạt động như mong đợi.

Với IDP, một buổi quan sát có thể theo dõi developer thực hiện một nhiệm vụ như:

- tìm một service trong catalog và hiểu ai sở hữu nó;
- tạo project hoặc repository từ template;
- yêu cầu namespace, database hoặc secret;
- cấu hình pipeline và triển khai bản đầu tiên;
- tìm log, metric hoặc trace để điều tra lỗi;
- nâng cấp template hoặc chuyển service sang golden path mới.

### Quan sát theo nhiệm vụ

Đề nghị người tham gia thực hiện một nhiệm vụ thật hoặc gần với công việc thật, ví dụ “Hãy tạo một service HTTP mới cho môi trường development bằng cách bạn thường làm”. Không hướng dẫn từng bước ngay từ đầu. Hãy quan sát cách họ tìm thông tin, lựa chọn, kiểm tra kết quả và xử lý trở ngại.

Người quan sát nên ghi lại:

- **Bước thực hiện:** người dùng làm gì, dùng công cụ nào và chuyển giữa các hệ thống ra sao.
- **Suy nghĩ được nói ra:** điều gì họ đang tìm, dự đoán hoặc chưa hiểu.
- **Điểm quyết định:** vì sao chọn một template, API hoặc cách làm.
- **Trở ngại:** lỗi, thông tin thiếu, thuật ngữ khó hiểu, quyền bị từ chối hoặc phải nhờ người khác.
- **Thời gian:** thời gian thao tác, thời gian chờ và số lần quay lại bước trước.
- **Kết quả:** nhiệm vụ hoàn tất, hoàn tất một phần, bỏ dở hay dùng giải pháp thay thế.

Có thể dùng kỹ thuật think-aloud: mời người tham gia nói ra điều họ đang nghĩ trong lúc thực hiện. Không nên yêu cầu họ giải thích mọi thao tác liên tục vì điều đó có thể làm thay đổi cách họ làm việc. Khi cần hỏi, đợi tới điểm dừng tự nhiên và dùng câu hỏi trung lập như “Bạn đang tìm thông tin gì ở bước này?”.

### Ghi nhận mà không làm sai lệch hành vi

Người quan sát nên hạn chế can thiệp, không sửa lỗi thay người tham gia và không biến buổi quan sát thành buổi đào tạo. Nếu người tham gia mắc lỗi, hãy ghi nhận cách họ nhận ra và xử lý. Nếu cần hỗ trợ để tránh ảnh hưởng công việc thật, ghi rõ thời điểm và mức hỗ trợ đã cung cấp.

Ví dụ ghi chú:

| Thời điểm | Quan sát | Diễn giải ban đầu | Câu hỏi cần xác minh |
| --- | --- | --- | --- |
| 09:05 | Developer tìm service bằng tên nhóm trong catalog nhưng không thấy | Bộ lọc hoặc metadata có thể không khớp cách người dùng tìm | Người dùng thường tìm theo tên service, team hay capability? |
| 09:08 | Mở README trong repository khác để tìm ví dụ manifest | Catalog chưa cung cấp đủ thông tin để bắt đầu | Ví dụ hiện có có lỗi thời hay thiếu trường? |
| 09:14 | Gửi yêu cầu database rồi chuyển sang chat hỏi platform team | Trạng thái và thời gian chờ có thể chưa rõ | Người dùng cần thông tin gì trong lúc chờ? |
| 09:21 | Pipeline chạy thành công nhưng người dùng không biết URL môi trường | Kết quả triển khai chưa được trình bày rõ | URL được công bố ở đâu và ai có quyền xem? |

Các diễn giải trong bảng chỉ là giả thuyết. Cần kiểm tra bằng phỏng vấn, dữ liệu sử dụng hoặc quan sát thêm trước khi coi chúng là nguyên nhân.

### Bản đồ hành trình và value stream

Sau quan sát, có thể tổng hợp công việc thành các bước từ lúc developer có nhu cầu đến khi đạt kết quả. Với mỗi bước, ghi lại hành động, hệ thống, người chịu trách nhiệm, thông tin đầu vào, thời gian xử lý, thời gian chờ và điểm lỗi. Bản đồ này giúp phân biệt thời gian tạo giá trị với thời gian chờ, bàn giao và làm lại.

Ví dụ hành trình tạo dịch vụ:

```mermaid
flowchart LR
    A[Nhận ra nhu cầu] --> B[Tìm service catalog]
    B --> C[Chọn template]
    C --> D[Tạo repository và cấu hình]
    D --> E[Yêu cầu tài nguyên]
    E --> F[Chạy pipeline]
    F --> G[Kiểm tra deployment]
    G --> H[Theo dõi và vận hành]
```

Với mỗi bước, nhóm nghiên cứu có thể đánh dấu:

- nơi người dùng phải rời khỏi IDP để dùng công cụ khác;
- điểm cần phê duyệt hoặc chờ nhóm khác;
- dữ liệu phải nhập lặp lại;
- lỗi khiến phải quay lại bước trước;
- thông tin trạng thái còn thiếu;
- bước mà người dùng không hiểu ai chịu trách nhiệm.

Không phải mọi bước thủ công đều là lãng phí. Một phê duyệt bảo mật có thể cần thiết. Câu hỏi là liệu mục đích của bước đó có rõ, dữ liệu có được cung cấp đầy đủ, thời gian có thể dự đoán và mức kiểm soát có tương xứng với rủi ro hay không.

## Dữ liệu sử dụng: hiểu hành vi ở quy mô rộng

Phỏng vấn và quan sát cung cấp chiều sâu nhưng thường chỉ bao phủ một số ít người và tình huống. Dữ liệu sử dụng cho biết một hành vi xảy ra bao nhiêu lần, thay đổi ra sao theo thời gian và khác biệt giữa các nhóm. Với IDP, nguồn dữ liệu có thể đến từ portal, catalog, self-service API, hệ thống workflow, CI/CD, deployment controller, ticket hỗ trợ và telemetry của nền tảng.

Các câu hỏi phù hợp với dữ liệu sử dụng gồm:

- Bao nhiêu developer bắt đầu và hoàn tất quy trình tạo service?
- Ở bước nào người dùng thường rời khỏi workflow?
- Template nào được sử dụng, template nào ít được chọn và phiên bản nào còn hoạt động?
- Thời gian từ lúc gửi yêu cầu tới khi tài nguyên sẵn sàng là bao lâu?
- Tỷ lệ yêu cầu phải retry, bị từ chối hoặc cần can thiệp thủ công là bao nhiêu?
- Nhóm nào thường phải mở ticket sau khi dùng self-service?
- Developer có quay lại dùng năng lực sau lần đầu hay chỉ thử một lần?

### Xây dựng event taxonomy

Trước khi đo, cần thống nhất sự kiện và ý nghĩa của chúng. Một event nên có tên rõ ràng, thời điểm, đối tượng, ngữ cảnh và định danh liên kết. Ví dụ:

| Event | Thời điểm phát sinh | Thuộc tính hữu ích |
| --- | --- | --- |
| `catalog.search_submitted` | Người dùng gửi truy vấn tìm kiếm | `query_category`, `result_count`, `surface` |
| `catalog.entity_viewed` | Người dùng mở chi tiết một service | `entity_type`, `owner_team`, `source` |
| `template.selected` | Người dùng chọn template | `template_id`, `template_version`, `project_type` |
| `service.request_submitted` | Yêu cầu tạo service được gửi | `job_id`, `template_id`, `environment` |
| `job.started` | Worker bắt đầu xử lý | `job_id`, `operation`, `queue_wait_ms` |
| `job.completed` | Job hoàn tất thành công | `job_id`, `duration_ms`, `result_type` |
| `job.failed` | Job kết thúc thất bại | `job_id`, `error_category`, `attempt` |
| `deployment.verified` | Developer hoặc hệ thống xác nhận deployment sẵn sàng | `service_id`, `environment`, `verification_type` |
| `support.request_created` | Tạo yêu cầu hỗ trợ liên quan workflow | `category`, `related_job_id`, `severity` |

Các tên event trên là ví dụ; tổ chức cần định nghĩa theo hệ thống thực tế. Nên dùng tên và schema ổn định, có phiên bản, tài liệu về điều kiện phát event và quy tắc chống ghi nhận trùng. Không nên đổi nghĩa một event đang được dashboard sử dụng mà không thông báo.

Một event mẫu:

```json
{
  "event_name": "job.completed",
  "event_version": 1,
  "occurred_at": "2026-11-30T09:42:13Z",
  "job_id": "job_01JABCDEF",
  "operation": "provision-service",
  "project_id": "payments",
  "template_id": "http-service",
  "template_version": "3.2.1",
  "duration_ms": 18400,
  "outcome": "succeeded",
  "trace_id": "trace_7f..."
}
```

Event không nên chứa access token, secret, nội dung mã nguồn, dữ liệu khách hàng hoặc chuỗi tìm kiếm tự do nếu không có mục đích và biện pháp bảo vệ phù hợp. Ưu tiên phân loại truy vấn hoặc lưu thuộc tính đã giảm định danh thay vì thu thập toàn bộ nội dung người dùng nhập.

### Chọn chỉ số có ý nghĩa

Chỉ số cần gắn với kết quả của developer, không chỉ với hoạt động của giao diện. Lượt xem trang hoặc số lần gọi API có thể cho biết mức sử dụng nhưng không chứng minh công việc đã hoàn tất.

| Nhóm chỉ số | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Khám phá | Tỷ lệ tìm kiếm có kết quả, tỷ lệ mở service detail sau tìm kiếm | Developer có tìm thấy năng lực hoặc service cần dùng không? |
| Hoàn thành công việc | Tỷ lệ job hoàn tất, tỷ lệ tạo service thành công | Developer có đạt kết quả mong muốn không? |
| Thời gian | p50/p95 từ gửi yêu cầu đến tài nguyên sẵn sàng; queue wait riêng | Công việc nhanh và có thể dự đoán không? |
| Chất lượng | Tỷ lệ retry, lỗi theo operation, tỷ lệ job phải can thiệp thủ công | Quy trình có ổn định và tự phục hồi không? |
| Tự chủ | Tỷ lệ workflow hoàn tất không cần ticket hỗ trợ | Người dùng có thể tự hoàn thành công việc không? |
| Áp dụng | Tỷ lệ service đủ điều kiện dùng golden path đã áp dụng | Năng lực chuẩn có được sử dụng trong phạm vi phù hợp không? |
| Trải nghiệm | Mức độ dễ hoàn thành nhiệm vụ, phản hồi định tính sau workflow | Người dùng cảm nhận quy trình ra sao và vì sao? |

Hãy định nghĩa mẫu số và điều kiện loại trừ. Ví dụ, “tỷ lệ job thành công” có thể là số job kết thúc `SUCCEEDED` chia cho số job đã kết thúc, hoặc chia cho tổng job được gửi trong một khoảng thời gian. Hai cách trả lời hai câu hỏi khác nhau. Cần xử lý job còn chạy, job bị hủy, job hết hạn và job trùng idempotency nhất quán.

Thời gian cũng cần tách thành các phần: thời gian chờ queue, thời gian worker thực thi, thời gian chờ phê duyệt và thời gian chờ hệ thống đích. Một con số end-to-end duy nhất không chỉ ra điểm cần cải thiện.

### Phân tích funnel và cohort

Funnel cho thấy tỷ lệ chuyển tiếp giữa các bước. Ví dụ, với workflow tạo service:

1. Developer mở trang catalog.
2. Developer xem một template.
3. Developer gửi yêu cầu.
4. Job bắt đầu.
5. Job hoàn tất.
6. Deployment được xác minh.

Nếu tỷ lệ giảm mạnh giữa bước 2 và 3, có thể template thiếu thông tin hoặc không phù hợp. Nếu giảm giữa bước 4 và 5, cần xem lỗi worker và hệ thống phụ thuộc. Nếu job hoàn tất nhưng deployment không được xác minh, kết quả có thể chưa được công bố rõ hoặc bước xác minh chưa thuận tiện. Funnel chỉ chỉ ra vị trí cần điều tra; nó không tự chứng minh nguyên nhân.

Phân tích cohort theo thời điểm onboarding, team, loại template hoặc loại workload giúp xem trải nghiệm có cải thiện theo thời gian không. Ví dụ, nhóm onboard sau khi cập nhật template có hoàn thành deployment đầu tiên nhanh hơn nhóm trước đó không? Cần so sánh các nhóm có bối cảnh tương đồng và xem xét các thay đổi đồng thời như năng lực hạ tầng, mùa cao điểm hoặc chính sách mới.

### Ví dụ truy vấn tổng hợp

Ví dụ SQL dưới đây minh họa cách tính tỷ lệ job thành công theo operation. Tên bảng và cú pháp có thể cần điều chỉnh theo hệ thống analytics của tổ chức.

```sql
SELECT
    operation,
    COUNT(*) AS completed_jobs,
    SUM(CASE WHEN outcome = 'succeeded' THEN 1 ELSE 0 END) AS succeeded_jobs,
    1.0 * SUM(CASE WHEN outcome = 'succeeded' THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS success_rate
FROM platform_job_events
WHERE occurred_at >= :start_time
  AND occurred_at < :end_time
  AND outcome IN ('succeeded', 'failed')
GROUP BY operation
ORDER BY completed_jobs DESC;
```

Truy vấn này chỉ tính job đã kết thúc thành công hoặc thất bại; job đang chạy, bị hủy và hết hạn chưa được tính. Dashboard cần công bố định nghĩa đó để người xem không diễn giải tỷ lệ thành công như tỷ lệ của mọi yêu cầu được gửi.

## Kết hợp ba nguồn bằng chứng

Không có một phương pháp nào trả lời được mọi câu hỏi. Phỏng vấn cho biết người dùng nói gì và vì sao họ nghĩ như vậy; quan sát cho thấy họ làm gì trong tình huống cụ thể; dữ liệu sử dụng cho biết hành vi đó phổ biến đến đâu và thay đổi như thế nào. Đối chiếu các nguồn giúp tăng độ tin cậy và phát hiện mâu thuẫn cần tìm hiểu thêm.

| Phát hiện ban đầu | Phỏng vấn | Quan sát | Dữ liệu sử dụng | Hướng kiểm tra |
| --- | --- | --- | --- | --- |
| Developer nói catalog khó tìm | Hỏi cách họ mô tả service và tiêu chí tìm | Quan sát truy vấn, bộ lọc và cách đọc kết quả | Tỷ lệ tìm kiếm không có kết quả, truy vấn lặp, lượt mở chi tiết | Cải thiện metadata, synonym, owner và search ranking |
| Developer cho rằng provisioning chậm | Tìm hiểu thời gian chờ ảnh hưởng công việc ra sao | Theo dõi bước chờ và việc chuyển sang kênh khác | p50/p95 queue wait và execution time | Xác định bottleneck ở queue, phê duyệt hay API đích |
| Team bỏ qua golden path | Hỏi lý do chọn pipeline riêng | So sánh các bước và cấu hình thực tế | Tỷ lệ áp dụng theo loại workload, lỗi và ticket | Tìm năng lực thiếu, ràng buộc không phù hợp hoặc chi phí chuyển đổi |
| Nhiều job bị bỏ dở | Hỏi người dùng đã dừng ở đâu và vì sao | Quan sát form, lỗi và thông tin trạng thái | Funnel, thời điểm rời workflow, error category | Kiểm tra độ rõ của đầu vào, quyền và phản hồi lỗi |

Khi các nguồn không đồng thuận, đừng chọn nguồn phù hợp với giả định sẵn có. Ví dụ, người dùng nói họ hiếm khi gặp lỗi nhưng telemetry cho thấy tỷ lệ retry cao. Có thể retry được xử lý tự động và người dùng không nhận ra; cũng có thể dữ liệu ghi nhận trùng. Hãy kiểm tra định nghĩa event, phỏng vấn theo một job cụ thể và quan sát workflow để hiểu sự khác biệt.

Một chu trình nghiên cứu thực tế:

```mermaid
flowchart TD
    A[Đặt câu hỏi nghiên cứu] --> B[Chọn nhóm developer và nhiệm vụ]
    B --> C[Phỏng vấn để hiểu bối cảnh]
    B --> D[Quan sát công việc thực tế]
    B --> E[Phân tích dữ liệu sử dụng]
    C --> F[Tổng hợp bằng chứng]
    D --> F
    E --> F
    F --> G[Phân biệt phát hiện và giả thuyết]
    G --> H[Ưu tiên vấn đề và thử nghiệm cải tiến]
    H --> I[Đo lại kết quả]
    I --> A
```

## Phân tích và tổng hợp phát hiện

Sau khi thu thập, hãy biến ghi chú và event thành các phát hiện có thể hành động. Một phát hiện tốt mô tả nhóm người dùng, tình huống, trở ngại, bằng chứng và tác động. Tránh viết kết luận mơ hồ như “developer cần UX tốt hơn” hoặc “cần thêm automation”.

### Mã hóa dữ liệu định tính

Đọc lại ghi chú phỏng vấn và quan sát, đánh dấu các đoạn liên quan tới hành vi, mục tiêu, trở ngại, cách xử lý, cảm xúc và hậu quả. Có thể bắt đầu bằng bộ mã ban đầu rồi bổ sung mã mới khi xuất hiện chủ đề chưa dự đoán.

Ví dụ bộ mã:

| Mã | Dùng khi ghi nhận |
| --- | --- |
| `DISCOVERY` | Không tìm thấy service, template hoặc tài liệu |
| `UNCLEAR_CONCEPT` | Không hiểu thuật ngữ, trạng thái hoặc lựa chọn |
| `ACCESS_BLOCKED` | Thiếu quyền hoặc không rõ cách xin quyền |
| `WAITING` | Phải chờ worker, phê duyệt hoặc hệ thống phụ thuộc |
| `REWORK` | Nhập lại dữ liệu hoặc làm lại bước đã hoàn thành |
| `WORKAROUND` | Dùng script, chat, ticket hoặc công cụ ngoài IDP |
| `LOW_CONFIDENCE` | Không chắc thao tác có an toàn hoặc thành công không |
| `SUPPORT_DEPENDENCY` | Cần platform team hoặc team khác can thiệp |

Với nhóm nghiên cứu có nhiều người mã hóa, hãy thống nhất định nghĩa và cùng mã hóa thử một phần dữ liệu. Thảo luận các trường hợp bất đồng để làm rõ cách hiểu. Mục tiêu là giảm diễn giải tùy tiện, không phải tạo ra một con số đồng thuận giả tạo.

### Tách quan sát khỏi diễn giải

Trong ghi chú, phân biệt điều đã thấy hoặc đã nghe với ý nghĩa nhóm nghiên cứu suy ra. Ví dụ:

- Quan sát: “Developer mở ba trang tài liệu, sao chép một manifest cũ rồi sửa thủ công tên namespace.”
- Diễn giải: “Thông tin khởi tạo trong template có thể chưa đủ hoặc khó tìm.”
- Câu hỏi tiếp theo: “Manifest cũ được tìm ở đâu và vì sao người dùng tin nó còn đúng?”

Việc tách này giúp nhóm không biến một suy đoán hợp lý thành sự thật trước khi có bằng chứng bổ sung.

### Viết problem statement

Một problem statement hữu ích thường nêu người dùng, tình huống, nhu cầu và tác động:

> Khi developer của một team cần tạo service mới cho môi trường development, họ phải ghép thông tin từ catalog, repository mẫu và tài liệu rời rạc vì template chưa giải thích rõ các lựa chọn bắt buộc. Việc này làm tăng thời gian khởi tạo, tạo cấu hình không nhất quán và khiến developer phải hỏi platform team để xác nhận.

Problem statement không cần nhắc tới giải pháp cụ thể. Sau khi thống nhất vấn đề, nhóm có thể khám phá nhiều cách xử lý như cải thiện metadata, bổ sung ví dụ, thay đổi schema, thêm validation hoặc thiết kế lại workflow.

### Đánh giá mức độ ưu tiên

Không nên ưu tiên chỉ dựa vào số người phàn nàn. Hãy cân nhắc tần suất, mức độ ảnh hưởng, số nhóm bị tác động, mức độ nghiêm trọng, chi phí khắc phục và độ tin cậy của bằng chứng.

| Tiêu chí | Câu hỏi gợi ý |
| --- | --- |
| Tần suất | Vấn đề xảy ra mỗi ngày, mỗi lần onboarding hay chỉ trong trường hợp hiếm? |
| Tác động | Làm chậm delivery, tăng lỗi, tăng chi phí hay tạo rủi ro vận hành? |
| Phạm vi | Một team, một loại workload hay nhiều nhóm cùng gặp? |
| Mức độ nghiêm trọng | Có workaround an toàn hay công việc bị chặn hoàn toàn? |
| Bằng chứng | Có quan sát trực tiếp, lời kể cụ thể và telemetry hỗ trợ không? |
| Khả năng cải thiện | Nhóm nền tảng có thể tác động và đo kết quả trong thời gian hợp lý không? |

Có thể dùng mô hình chấm điểm để hỗ trợ thảo luận, nhưng không nên biến điểm số thành sự chính xác giả tạo. Ghi rõ giả định và điều chưa biết để nhóm có thể điều chỉnh khi có bằng chứng mới.

## Từ phát hiện tới cải tiến IDP

Phát hiện nghiên cứu chỉ có giá trị khi được chuyển thành quyết định và kiểm tra lại. Mỗi cải tiến nên có giả thuyết, nhóm người dùng, thay đổi dự kiến, chỉ số kết quả và thời gian đánh giá.

Ví dụ:

| Phát hiện | Giả thuyết cải tiến | Thay đổi có thể thử | Chỉ số đánh giá |
| --- | --- | --- | --- |
| Developer tìm kiếm service theo tên team nhưng catalog chỉ hỗ trợ từ khóa service | Thêm metadata owner và bộ lọc theo team sẽ giúp tìm đúng service nhanh hơn | Bổ sung owner metadata, synonym và filter | Tỷ lệ tìm kiếm có kết quả, thời gian tới khi mở đúng service |
| Developer sao chép manifest cũ vì template thiếu ví dụ | Ví dụ có thể chạy được sẽ giảm cấu hình sai | Thêm sample manifest đã kiểm chứng và validation | Tỷ lệ lỗi đầu vào, số lần chỉnh sửa trước khi tạo job |
| Người dùng không biết job đang chờ hay bị treo | Trạng thái và thời gian dự kiến rõ ràng sẽ giảm yêu cầu hỗ trợ | Hiển thị trạng thái, bước hiện tại và liên kết log phù hợp | Ticket hỏi trạng thái, số lần refresh, thời gian hoàn tất |
| Team dùng pipeline riêng vì thiếu bước kiểm tra cần thiết | Bổ sung hook hoặc extension được hỗ trợ sẽ làm golden path phù hợp hơn | Thêm điểm mở rộng có policy và tài liệu | Tỷ lệ áp dụng, tỷ lệ bypass, lỗi triển khai |

Nên bắt đầu bằng thử nghiệm nhỏ nếu rủi ro thấp: prototype nội dung, thay đổi một template, cải thiện một bước trong portal hoặc thử một workflow với vài team. Với thay đổi ảnh hưởng tới quyền, bảo mật hoặc dữ liệu production, cần đánh giá kỹ policy và phạm vi trước khi mở rộng.

Sau khi phát hành, đo lại cùng định nghĩa chỉ số và quan sát phản ứng ngoài dự kiến. Nếu số lượt sử dụng tăng nhưng tỷ lệ hoàn thành giảm, cải tiến có thể làm người dùng bắt đầu nhiều hơn nhưng gặp khó ở bước sau. Nếu ticket giảm nhưng thời gian hoàn tất tăng, người dùng có thể tự xử lý nhiều hơn nhưng quy trình phức tạp hơn. Luôn đọc chỉ số cùng bằng chứng định tính.

## Quyền riêng tư, đạo đức và quản trị dữ liệu

Nghiên cứu trải nghiệm developer diễn ra trong môi trường làm việc và có thể chạm tới mã nguồn, thông tin hệ thống, dữ liệu khách hàng, danh tính hoặc hoạt động cá nhân. Việc thu thập phải có mục đích rõ, giới hạn dữ liệu và minh bạch với người tham gia.

Các nguyên tắc thực hành:

- Giải thích mục tiêu, loại dữ liệu, người được truy cập, thời gian lưu và cách sử dụng kết quả trước khi bắt đầu.
- Xin sự đồng ý phù hợp trước khi ghi âm, ghi hình hoặc thu thập artefact. Cho phép người tham gia từ chối ghi âm mà vẫn tham gia buổi nghiên cứu.
- Chỉ thu thập thông tin cần thiết cho câu hỏi nghiên cứu; không sao chép secret, token, dữ liệu khách hàng hoặc nội dung repository không liên quan.
- Ẩn danh hoặc giả danh khi tổng hợp; loại bỏ chi tiết có thể nhận diện người hoặc team nếu không cần thiết.
- Giới hạn quyền truy cập, thời hạn lưu trữ và nơi lưu ghi chú, bản ghi, log hoặc dữ liệu phân tích.
- Không dùng telemetry nghiên cứu để xếp hạng cá nhân, giám sát năng suất hoặc tạo đánh giá hiệu suất ngoài mục đích đã thông báo.
- Phân biệt lỗi của hệ thống với hành vi của người dùng; tránh ngôn ngữ đổ lỗi như “developer dùng sai” khi thiết kế có thể chưa rõ ràng.

Số liệu tổng hợp vẫn có thể nhận diện một cá nhân trong team nhỏ hoặc trong một khoảng thời gian hiếm. Cần đánh giá khả năng tái nhận diện trước khi chia sẻ dashboard hoặc báo cáo. Tuân thủ chính sách bảo mật, lưu trữ và pháp lý hiện hành của tổ chức.

## Những sai lầm thường gặp

| Sai lầm | Vì sao gây sai lệch | Cách cải thiện |
| --- | --- | --- |
| Chỉ hỏi người dùng tích cực | Bỏ qua nhóm đã bỏ dở hoặc dùng cách thay thế | Tuyển cả người mới, ít dùng và đã ngừng dùng |
| Hỏi người dùng chọn giải pháp có sẵn | Câu trả lời bị dẫn dắt và không làm rõ nhu cầu | Hỏi về công việc gần nhất, trở ngại và hậu quả |
| Chỉ nghe ý kiến mà không xem hành vi | Người dùng có thể quên hoặc mô tả khác với thao tác thực tế | Kết hợp phỏng vấn với quan sát nhiệm vụ |
| Chỉ nhìn dashboard | Biểu đồ cho biết điều gì xảy ra nhưng thường không giải thích vì sao | Dùng telemetry để chọn tình huống cần phỏng vấn và quan sát |
| Dùng page view làm thước đo thành công | Lượt xem không chứng minh công việc hoàn tất | Đo outcome, thời gian, chất lượng và nhu cầu hỗ trợ |
| Coi tương quan là nguyên nhân | Nhiều yếu tố có thể thay đổi cùng lúc | Kiểm tra giả thuyết bằng dữ liệu bổ sung hoặc thử nghiệm phù hợp |
| Thu thập quá nhiều telemetry | Tăng rủi ro riêng tư và chi phí mà không tạo insight | Định nghĩa event theo câu hỏi và mục đích sử dụng |
| Không ghi lại định nghĩa metric | Các nhóm hiểu cùng một chỉ số theo cách khác nhau | Công bố mẫu số, cửa sổ thời gian, loại trừ và nguồn dữ liệu |
| Chỉ báo cáo vấn đề, không đề xuất bước tiếp theo | Nghiên cứu không đi vào quyết định sản phẩm | Viết problem statement, giả thuyết và cách đo cải tiến |
| Không kiểm tra lại sau phát hành | Không biết thay đổi có tạo ra kết quả mong muốn không | Đo lại và tiếp tục phỏng vấn/quan sát sau cải tiến |

## Một kế hoạch nghiên cứu mẫu

Giả sử nhóm IDP muốn tìm hiểu vì sao developer mất nhiều thời gian để đưa service mới lên môi trường development. Một kế hoạch ngắn có thể triển khai như sau:

| Giai đoạn | Hoạt động | Đầu ra |
| --- | --- | --- |
| Xác định vấn đề | Xem ticket hỗ trợ và telemetry hiện có; chọn câu hỏi nghiên cứu | Câu hỏi, phạm vi, giả thuyết ban đầu |
| Tuyển người tham gia | Chọn developer mới, developer thường xuyên dùng IDP và team dùng pipeline riêng | Danh sách mẫu có chủ đích và lịch hẹn |
| Phỏng vấn | Trao đổi về lần tạo service gần nhất và các quyết định trong quy trình | Ghi chú về mục tiêu, động cơ, trở ngại và workaround |
| Quan sát | Theo dõi một nhiệm vụ tạo service, ghi bước và thời gian chờ | Bản đồ hành trình và điểm ma sát |
| Phân tích dữ liệu | Tính funnel, queue wait, execution time, lỗi và ticket theo operation | Baseline định lượng và các điểm cần điều tra |
| Tổng hợp | Đối chiếu ba nguồn, nhóm chủ đề và viết problem statement | Các phát hiện kèm bằng chứng, độ tin cậy và câu hỏi còn mở |
| Ưu tiên | Đánh giá tần suất, tác động, phạm vi và khả năng cải thiện | Danh sách vấn đề ưu tiên và quyết định |
| Thử nghiệm | Cải thiện template hoặc trạng thái job với một nhóm pilot | Giả thuyết, thay đổi, metric và kết quả thử nghiệm |
| Đánh giá lại | So sánh trước/sau và phỏng vấn người tham gia | Quyết định mở rộng, điều chỉnh hoặc dừng |

Kết quả bàn giao không chỉ là một báo cáo dài. Nên có bản tóm tắt cho người ra quyết định, bản đồ hành trình, các phát hiện được liên kết với bằng chứng, định nghĩa metric, danh sách giả thuyết và các hành động tiếp theo có người phụ trách.

## Checklist cho nhóm IDP

Trước khi kết thúc một vòng nghiên cứu, hãy xác nhận:

- câu hỏi nghiên cứu gắn với quyết định sản phẩm cụ thể;
- nhóm tham gia bao phủ các hành vi quan trọng, kể cả người dùng ít hoạt động hoặc đã bỏ dở;
- câu hỏi phỏng vấn trung lập và tập trung vào công việc đã xảy ra;
- quan sát ghi lại hành động, thời gian chờ, bàn giao, lỗi và workaround;
- event taxonomy có schema, định nghĩa và mục đích sử dụng rõ ràng;
- metric có mẫu số, cửa sổ thời gian và cách xử lý trạng thái ngoại lệ;
- phát hiện phân biệt bằng chứng, diễn giải và giả thuyết;
- các nguồn phỏng vấn, quan sát và dữ liệu sử dụng được đối chiếu;
- dữ liệu nghiên cứu được thu thập và lưu trữ theo nguyên tắc tối thiểu, có thông báo và kiểm soát truy cập;
- cải tiến có giả thuyết, chỉ số kết quả và kế hoạch đo lại.

Phỏng vấn giúp đội nền tảng hiểu lý do đằng sau lựa chọn của developer; quan sát làm lộ ra các bước và trở ngại trong công việc thật; dữ liệu sử dụng cho thấy mức độ phổ biến và xu hướng. Khi kết hợp có kỷ luật, ba nguồn bằng chứng tạo thành một vòng học liên tục: hiểu nhu cầu, chọn vấn đề, cải thiện IDP và kiểm tra xem developer có hoàn thành công việc dễ dàng, an toàn và đáng tin cậy hơn hay không.
