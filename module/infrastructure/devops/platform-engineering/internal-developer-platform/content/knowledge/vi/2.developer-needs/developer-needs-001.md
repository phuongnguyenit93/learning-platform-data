# Xác định nhóm người dùng và các công việc họ cần hoàn thành

Một Internal Developer Platform (IDP) chỉ tạo ra giá trị khi giúp những người xây dựng và vận hành phần mềm hoàn thành công việc hằng ngày dễ dàng, an toàn và nhất quán hơn. Vì vậy, bước đầu tiên khi thiết kế nền tảng là hiểu ai sẽ sử dụng nó, họ đang cố gắng đạt kết quả gì, quy trình hiện tại gặp trở ngại ở đâu và những giới hạn nào họ phải tuân thủ.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được xem như một sản phẩm nội bộ: lập trình viên có thể tự khởi tạo dịch vụ, yêu cầu tài nguyên và triển khai thông qua những lộ trình chuẩn; đội nền tảng cung cấp các năng lực dùng chung, chính sách bảo vệ và hoạt động vận hành. Cách nhìn này đặt nhu cầu và kết quả của người dùng làm cơ sở cho service catalog, template, self-service API, guardrail và các chỉ số trải nghiệm nhà phát triển.

## 1. Xem IDP như một sản phẩm phục vụ nhiều nhóm người dùng

Người dùng của IDP không chỉ là lập trình viên. Một quy trình phát triển và đưa phần mềm vào vận hành thường có nhiều vai trò cùng tham gia. Mỗi vai trò nhìn thấy một phần khác nhau của quy trình, chịu trách nhiệm với những kết quả khác nhau và có thể đánh giá cùng một thay đổi theo những tiêu chí khác nhau.

| Nhóm người dùng | Mục tiêu thường gặp | Công việc cần hoàn thành |
|---|---|---|
| Lập trình viên ứng dụng | Tập trung vào việc tạo và thay đổi tính năng | Tìm dịch vụ hoặc thư viện phù hợp, khởi tạo repository, chạy môi trường phát triển, cấu hình ứng dụng, triển khai và xem log |
| Tech lead hoặc kiến trúc sư nhóm | Giữ chất lượng kỹ thuật và tính nhất quán của hệ thống | Chọn mẫu kiến trúc, xác định phụ thuộc, thiết lập cấu hình chuẩn, xem tình trạng tuân thủ và phối hợp giữa các nhóm |
| Đội nền tảng (platform engineering) | Cung cấp năng lực dùng chung có thể tái sử dụng | Xây dựng template, duy trì catalog, cấp phát tài nguyên, phát triển API tự phục vụ, quản lý phiên bản và hỗ trợ người dùng |
| SRE hoặc đội vận hành | Duy trì độ tin cậy và khả năng khôi phục | Theo dõi dịch vụ, quản lý cảnh báo, điều tra sự cố, thực hiện rollback và kiểm tra mức độ sẵn sàng vận hành |
| Đội bảo mật và tuân thủ | Giảm rủi ro trong toàn bộ vòng đời phần mềm | Áp dụng kiểm soát truy cập, quản lý bí mật, quét lỗ hổng, lưu dấu kiểm toán và xác minh chính sách |
| Quản lý kỹ thuật hoặc chủ sở hữu sản phẩm | Cải thiện năng suất và khả năng dự đoán khi phân phối phần mềm | Theo dõi thời gian đưa thay đổi vào sản xuất, mức độ sử dụng nền tảng, chi phí vận hành và các điểm nghẽn liên nhóm |

Các nhóm trên không phải lúc nào cũng là những nhóm độc lập. Một lập trình viên có thể đồng thời là người trực vận hành; một tech lead có thể chịu trách nhiệm về tuân thủ của dịch vụ. Khi khảo sát, hãy ghi nhận vai trò thực tế trong từng quy trình thay vì chỉ dựa vào chức danh trên sơ đồ tổ chức.

### 1.1. Phân biệt người dùng trực tiếp và bên liên quan

**Người dùng trực tiếp** thao tác với portal, CLI, API, template, pipeline hoặc tài liệu của nền tảng. Họ cần hoàn thành công việc cụ thể và nhận được phản hồi rõ ràng từ hệ thống.

**Bên liên quan** có thể không trực tiếp thao tác nhưng đặt ra yêu cầu hoặc chịu ảnh hưởng từ kết quả, chẳng hạn nhóm bảo mật, quản lý chi phí, chủ sở hữu dữ liệu và lãnh đạo kỹ thuật. Họ quan tâm đến khả năng kiểm soát, khả năng truy vết, chi phí, rủi ro và chất lượng dịch vụ.

IDP cần cân bằng hai góc nhìn. Một quy trình tự phục vụ nhanh nhưng bỏ qua kiểm soát truy cập sẽ tạo rủi ro cho tổ chức. Ngược lại, một quy trình kiểm soát chặt chẽ nhưng buộc lập trình viên mở nhiều ticket và chờ phê duyệt thủ công có thể làm chậm việc phân phối phần mềm. Mục tiêu thiết kế là đưa các yêu cầu cần thiết vào luồng làm việc để người dùng có thể hoàn thành nhiệm vụ với ít thao tác và ít chờ đợi hơn.

## 2. Mô tả công việc bằng kết quả người dùng muốn đạt được

Khi thu thập nhu cầu, không nên bắt đầu bằng câu hỏi “Người dùng muốn có tính năng nào?”. Câu trả lời thường phản ánh giải pháp mà họ đã quen dùng, chưa chắc chỉ ra vấn đề cốt lõi. Hãy hỏi họ đang cố hoàn thành việc gì, trong hoàn cảnh nào, kết quả được xem là tốt ra sao và điều gì đang cản trở.

Một cách diễn đạt hữu ích là **Jobs to Be Done (JTBD)**, tức công việc người dùng cần hoàn thành. Công việc được mô tả bằng mục tiêu và bối cảnh, không gắn chặt với một công cụ cụ thể.

Ví dụ:

- Yêu cầu tính năng: “Tôi cần một nút tạo service trong portal.”
- Công việc cần hoàn thành: “Khi bắt đầu một dịch vụ mới, tôi cần tạo được cấu trúc dự án có cấu hình build, kiểm tra chất lượng và triển khai cơ bản để nhóm có thể đưa thay đổi đầu tiên lên môi trường thử nghiệm mà không phải ghép nối thủ công nhiều hướng dẫn.”

Mô tả thứ hai cho biết người dùng cần kết quả gì và trong hoàn cảnh nào. Sau đó, nhóm nền tảng mới đánh giá liệu template, service catalog, API hay một tổ hợp năng lực sẽ giải quyết tốt nhất.

### 2.1. Những nhóm công việc phổ biến trong vòng đời dịch vụ

Các công việc thường xuất hiện từ lúc một ý tưởng được chuyển thành dịch vụ cho đến khi dịch vụ được vận hành và cải tiến:

1. **Khám phá và lựa chọn:** tìm dịch vụ hiện có, thư viện, thành phần dùng chung, chủ sở hữu, tài liệu và tiêu chuẩn kỹ thuật liên quan.
2. **Khởi tạo dịch vụ:** tạo repository, chọn template, thiết lập cấu trúc mã nguồn, pipeline, quyền truy cập và cấu hình mặc định.
3. **Thiết lập môi trường:** yêu cầu cơ sở dữ liệu, hàng đợi, tài khoản dịch vụ, namespace, secrets và các tài nguyên cần thiết.
4. **Phát triển và kiểm tra:** chạy ứng dụng, thực hiện test, kiểm tra chất lượng mã, quét bảo mật và xử lý lỗi từ các bước kiểm tra.
5. **Triển khai và phát hành:** đưa phiên bản lên môi trường phù hợp, cấu hình biến môi trường, quản lý phê duyệt cần thiết, theo dõi tiến trình và rollback khi cần.
6. **Vận hành và xử lý sự cố:** xem dashboard, log, trace, cảnh báo, kiểm tra sức khỏe dịch vụ và phối hợp khôi phục.
7. **Thay đổi và kết thúc vòng đời:** nâng cấp runtime, thay đổi cấu hình, chuyển giao quyền sở hữu, lưu trữ hoặc ngừng dịch vụ an toàn.

Danh sách này là điểm khởi đầu để khảo sát. Không phải tổ chức nào cũng có cùng quy trình hoặc cùng mức độ trưởng thành. Hãy xác minh các bước thực tế, các ngoại lệ và những điểm bàn giao giữa các nhóm.

### 2.2. Nhu cầu chức năng và nhu cầu về chất lượng

Nhu cầu chức năng mô tả việc người dùng cần thực hiện, ví dụ tạo dịch vụ, cấp cơ sở dữ liệu, tra cứu chủ sở hữu hoặc triển khai phiên bản.

Nhu cầu về chất lượng mô tả cách công việc cần diễn ra:

- **Nhanh và dễ dự đoán:** biết trước thời gian xử lý, trạng thái yêu cầu và bước tiếp theo.
- **Dễ học và dễ tìm:** có hướng dẫn phù hợp với ngữ cảnh, tên gọi nhất quán và ví dụ có thể chạy được.
- **An toàn:** quyền được cấp theo vai trò, bí mật được bảo vệ và hành động nhạy cảm có kiểm soát.
- **Tin cậy:** thao tác có thể lặp lại, lỗi có thông báo hữu ích và có cách khôi phục.
- **Có thể quan sát:** người dùng biết yêu cầu đang ở đâu, vì sao thất bại và ai có thể hỗ trợ.
- **Có thể mở rộng:** quy trình phục vụ được nhiều nhóm và nhiều dịch vụ mà không tạo thêm khối lượng thao tác thủ công tương ứng.

Một giải pháp có đủ chức năng nhưng khó sử dụng, thiếu phản hồi hoặc không đáng tin cậy vẫn không đáp ứng nhu cầu. Do đó, mỗi nhu cầu nên ghi nhận cả kết quả công việc và tiêu chí chất lượng liên quan.

## 3. Khám phá nhu cầu từ công việc thực tế

Không nên suy đoán nhu cầu chỉ từ ý kiến của một người hoặc một buổi họp. Hãy kết hợp nhiều nguồn bằng chứng để hiểu cả quy trình được mô tả và cách công việc thực sự diễn ra.

### 3.1. Phỏng vấn theo sự kiện cụ thể

Chọn người tham gia đại diện cho các vai trò và mức độ kinh nghiệm khác nhau. Yêu cầu họ kể lại lần gần nhất họ thực hiện một công việc, từ lúc phát sinh nhu cầu đến khi nhận được kết quả.

Một số câu hỏi gợi mở:

- Lần gần nhất bạn tạo một dịch vụ mới diễn ra như thế nào?
- Bạn bắt đầu ở đâu và cần tìm những thông tin nào?
- Bước nào phải chờ người khác hoặc phải xin quyền?
- Bạn đã phải chuyển giữa những công cụ, tài liệu hay nhóm nào?
- Khi một bước thất bại, bạn biết nguyên nhân và cách xử lý bằng cách nào?
- Có bước nào bạn thường bỏ qua hoặc làm theo cách riêng? Vì sao?
- Bạn dựa vào dấu hiệu nào để biết công việc đã hoàn tất và có thể tiếp tục?

Ưu tiên câu hỏi về hành vi đã xảy ra thay vì câu hỏi giả định như “Bạn có dùng tính năng X không?”. Ví dụ cụ thể giúp phát hiện thao tác lặp lại, thông tin bị thiếu, phụ thuộc ẩn và các trường hợp ngoại lệ.

### 3.2. Quan sát quy trình và thu thập bằng chứng vận hành

Khi phù hợp, quan sát người dùng thực hiện công việc trong môi trường của họ. Ghi lại các bước, thời gian chờ, lần chuyển ngữ cảnh, thông tin phải nhập lại, lỗi gặp phải và cách họ tìm trợ giúp.

Các nguồn dữ liệu bổ sung có thể gồm:

- Ticket yêu cầu cấp tài nguyên, quyền truy cập và hỗ trợ triển khai.
- Lịch sử pipeline, thời gian chờ phê duyệt và tỷ lệ chạy thất bại.
- Tài liệu nội bộ, hướng dẫn tự phát và script mà các nhóm tự duy trì.
- Kênh hỗ trợ, câu hỏi lặp lại và các sự cố liên quan đến cấu hình nền tảng.
- Dữ liệu sử dụng portal, CLI hoặc API, nếu được thu thập minh bạch và phù hợp với chính sách của tổ chức.

Dữ liệu định lượng cho biết vấn đề xảy ra thường xuyên đến đâu; phỏng vấn và quan sát giúp giải thích vì sao. Cần xem xét bối cảnh trước khi kết luận: một pipeline chạy lâu có thể do kiểm tra bảo mật cần thiết, do tài nguyên thiếu, hoặc do cấu hình không phù hợp. Chỉ số thời gian đơn lẻ chưa đủ để xác định nguyên nhân.

### 3.3. Vẽ hành trình người dùng

Với một công việc quan trọng, lập bản đồ hành trình từ điểm bắt đầu đến kết quả cuối cùng. Mỗi bước nên thể hiện:

- Hành động của người dùng và công cụ họ sử dụng.
- Thông tin đầu vào, quyền hạn và phụ thuộc cần có.
- Nhóm hoặc hệ thống chịu trách nhiệm xử lý.
- Thời gian thao tác và thời gian chờ, nếu đo được.
- Điểm gây nhầm lẫn, lỗi, làm lại hoặc bàn giao.
- Kết quả và cách người dùng xác nhận bước đã hoàn thành.

Ví dụ, hành trình tạo dịch vụ có thể đi qua yêu cầu tạo repository, cấu hình pipeline, xin quyền cloud, tạo secrets, thiết lập môi trường và triển khai lần đầu. Nếu mỗi bước thuộc một nhóm và một hệ thống khác nhau, bản đồ sẽ làm lộ các điểm đứt gãy mà một danh sách yêu cầu tính năng khó thể hiện.

## 4. Chuyển quan sát thành nhu cầu có thể hành động

Ghi chép từ phỏng vấn cần được tổng hợp thành những phát biểu rõ ràng, có thể kiểm chứng và đủ trung lập để nhóm thiết kế đánh giá nhiều giải pháp.

Một mẫu phát biểu nhu cầu:

> Khi **[bối cảnh]**, **[nhóm người dùng]** cần **[khả năng hoặc kết quả]**, để **[giá trị đạt được]**, trong các ràng buộc **[bảo mật, vận hành, kỹ thuật hoặc tổ chức]**.

Ví dụ:

> Khi bắt đầu một dịch vụ mới, lập trình viên cần khởi tạo một dự án có cấu hình build, kiểm tra và triển khai đã được tổ chức hỗ trợ, để có thể đưa thay đổi đầu tiên lên môi trường thử nghiệm nhanh chóng và có thể lặp lại, đồng thời tuân thủ quy tắc quản lý mã nguồn và bảo mật.

Phát biểu này chưa quyết định phải dùng một template duy nhất hay nhiều template. Nó xác định kết quả cần đạt để nhóm nền tảng lựa chọn thiết kế phù hợp.

Với mỗi nhu cầu, nên lưu các thông tin sau trong hồ sơ khám phá hoặc backlog sản phẩm:

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Nhóm và vai trò | Ai thực hiện công việc; có những bên liên quan nào |
| Bối cảnh | Khi nào và vì sao công việc phát sinh |
| Công việc và kết quả | Người dùng cần làm gì và thế nào là hoàn tất |
| Trở ngại hiện tại | Thời gian chờ, thao tác thủ công, lỗi, thiếu thông tin hoặc phụ thuộc |
| Bằng chứng | Trích dẫn phỏng vấn đã ẩn thông tin nhạy cảm, quan sát, ticket hoặc số liệu liên quan |
| Tần suất và phạm vi ảnh hưởng | Xảy ra bao lâu một lần, bao nhiêu nhóm hoặc dịch vụ bị ảnh hưởng |
| Ràng buộc | Chính sách bảo mật, phân quyền, chi phí, kiến trúc và yêu cầu vận hành |
| Kết quả mong đợi | Thay đổi có thể quan sát hoặc đo lường sau khi giải quyết |
| Mức độ tin cậy | Đã được xác nhận bởi nhiều nguồn hay mới là giả thuyết |

Phân biệt rõ **nhu cầu đã có bằng chứng** với **giả thuyết cần kiểm chứng**. Điều này giúp tránh biến một ý kiến cá nhân thành yêu cầu bắt buộc cho toàn bộ nền tảng.

## 5. Ưu tiên nhu cầu theo giá trị và rủi ro

Một tổ chức thường có nhiều nhu cầu hơn khả năng triển khai của đội nền tảng. Việc ưu tiên cần xem xét đồng thời mức độ đau của người dùng, phạm vi ảnh hưởng, giá trị đối với tổ chức và chi phí thực hiện.

Có thể đánh giá mỗi nhu cầu theo các tiêu chí:

1. **Tần suất:** công việc xảy ra hằng ngày, theo mỗi lần phát hành hay chỉ một lần mỗi quý?
2. **Mức độ cản trở:** công việc mất bao lâu, có bao nhiêu bước thủ công và thường xuyên phải làm lại không?
3. **Phạm vi ảnh hưởng:** một cá nhân, một nhóm hay nhiều nhóm cùng gặp vấn đề?
4. **Tác động:** vấn đề ảnh hưởng thế nào đến thời gian đưa sản phẩm ra thị trường, độ tin cậy, bảo mật hoặc chi phí?
5. **Khả năng chuẩn hóa:** nhiều nhóm có thể dùng chung một năng lực hoặc lộ trình không?
6. **Rủi ro và nghĩa vụ:** nhu cầu có liên quan đến kiểm soát bắt buộc, dữ liệu nhạy cảm hoặc yêu cầu kiểm toán không?
7. **Chi phí và phụ thuộc:** cần đầu tư, thay đổi kiến trúc hoặc phối hợp với những đội nào?

Không nên chỉ xếp hạng bằng một điểm tổng nếu điều đó che khuất rủi ro nghiêm trọng. Ví dụ, một kiểm soát bảo mật bắt buộc có thể cần được xử lý dù tần suất sử dụng thấp. Tương tự, một nhu cầu chỉ xuất hiện ở một nhóm nhưng liên quan đến hệ thống trọng yếu vẫn có thể có mức ưu tiên cao.

Một cách thực tế là phân loại nhu cầu thành:

- **Nền tảng bắt buộc:** yêu cầu về bảo mật, phân quyền, kiểm toán, độ tin cậy hoặc vận hành.
- **Đường đi phổ biến:** công việc lặp lại ở nhiều nhóm, có thể chuẩn hóa thành template hoặc self-service workflow.
- **Năng lực chuyên biệt:** chỉ phục vụ một số loại dịch vụ hoặc nhóm có yêu cầu riêng.
- **Cải tiến trải nghiệm:** giảm thao tác, tăng khả năng tìm kiếm, cải thiện tài liệu và phản hồi lỗi.

Sau khi ưu tiên, hãy kiểm tra lại với đại diện người dùng. Thứ tự ưu tiên của đội nền tảng cần phản ánh tác động thực tế, không chỉ mức độ dễ triển khai hoặc sở thích công nghệ.

## 6. Liên kết nhu cầu với năng lực của Internal Developer Platform

Khi đã hiểu công việc và trở ngại, nhóm nền tảng có thể xác định năng lực nào cần cung cấp. Mỗi năng lực nên gắn với một hoặc nhiều nhu cầu đã được xác nhận.

| Nhu cầu người dùng | Năng lực IDP có thể đáp ứng | Kết quả cần quan sát |
|---|---|---|
| Tìm dịch vụ hiện có, tài liệu và chủ sở hữu | Service catalog với metadata, tài liệu, quan hệ phụ thuộc và thông tin ownership | Người dùng tìm đúng thành phần và biết nơi cần liên hệ |
| Khởi tạo dịch vụ theo chuẩn của tổ chức | Template và golden path cho repository, cấu hình build, test và triển khai | Dịch vụ mới có cấu hình nền nhất quán và sẵn sàng cho bước phát triển tiếp theo |
| Cấp tài nguyên mà không phải tạo ticket cho từng bước | Self-service API hoặc workflow có xác thực, phân quyền, kiểm tra chính sách và trạng thái yêu cầu | Yêu cầu hợp lệ được xử lý có thể dự đoán, có dấu vết và có thể tự phục vụ |
| Biết cấu hình nào được phép và vì sao | Guardrail, policy-as-code, kiểm tra tự động và hướng dẫn khắc phục | Người dùng phát hiện vi phạm sớm và biết cách đưa cấu hình về trạng thái phù hợp |
| Đưa dịch vụ vào vận hành an toàn | Tích hợp pipeline, secrets, observability, triển khai và rollback | Dịch vụ có các năng lực vận hành cần thiết trước khi phát hành |
| Biết nền tảng có hữu ích và đáng tin cậy không | Đo trải nghiệm, telemetry sử dụng, phản hồi và chỉ số vận hành nền tảng | Đội nền tảng phát hiện điểm nghẽn và cải tiến dựa trên bằng chứng |

Một nhu cầu có thể cần nhiều năng lực phối hợp. Chẳng hạn, “tạo dịch vụ mới và triển khai lần đầu” có thể bao gồm template, catalog, API cấp tài nguyên, pipeline, quản lý secrets và dashboard. Thiết kế cần đảm bảo các phần này tạo thành một hành trình liền mạch đối với người dùng.

Các lộ trình chuẩn (golden paths) nên cung cấp cách làm được khuyến nghị cho những tình huống phổ biến. Chúng cần có thể điều chỉnh trong giới hạn được hỗ trợ và giải thích rõ những mặc định quan trọng. Nếu một trường hợp đặc thù không phù hợp với lộ trình chuẩn, người dùng cần biết cách yêu cầu ngoại lệ và ai chịu trách nhiệm đánh giá.

## 7. Đo xem nhu cầu đã được đáp ứng hay chưa

Hoàn thành một tính năng không đồng nghĩa công việc của người dùng đã trở nên dễ dàng hơn. Hãy đo kết quả trước và sau khi đưa năng lực vào sử dụng, kết hợp số liệu hệ thống với phản hồi của người dùng.

| Khía cạnh | Ví dụ chỉ số | Cách diễn giải |
|---|---|---|
| Khả năng bắt đầu | Thời gian từ yêu cầu khởi tạo đến lần triển khai đầu tiên | Phản ánh mức độ thuận lợi của hành trình tạo dịch vụ |
| Tự phục vụ | Tỷ lệ yêu cầu hợp lệ hoàn tất mà không cần can thiệp thủ công | Cho biết workflow và tài liệu có đủ rõ ràng không |
| Hiệu quả quy trình | Thời gian chờ, số lần bàn giao và số bước phải làm lại | Giúp xác định điểm nghẽn trong hành trình |
| Độ tin cậy | Tỷ lệ workflow thành công, tỷ lệ rollback và thời gian khôi phục | Cho biết năng lực nền tảng có hoạt động ổn định không |
| Mức độ sử dụng | Số nhóm, dịch vụ và người dùng hoạt động trên từng năng lực | Phản ánh mức độ tiếp nhận, cần được đọc cùng bối cảnh và giá trị thực tế |
| Trải nghiệm | Mức độ dễ hoàn thành công việc, phản hồi về tài liệu và mức độ hài lòng | Giải thích chất lượng mà các chỉ số kỹ thuật không thể hiện |
| Kiểm soát | Tỷ lệ tuân thủ chính sách và số ngoại lệ cần xử lý | Cho biết quy trình tự phục vụ có đáp ứng yêu cầu quản trị không |

Chọn chỉ số gắn với nhu cầu cụ thể. Nếu mục tiêu là giảm thời gian tạo dịch vụ, chỉ đếm số lần bấm nút tạo service sẽ không chứng minh được kết quả. Cần theo dõi toàn bộ thời gian đến khi dịch vụ thực sự có thể chạy và được nhóm tiếp nhận.

Khi đọc số liệu, cần phân biệt tương quan với nguyên nhân. Tỷ lệ sử dụng thấp có thể do nhu cầu không phổ biến, do người dùng chưa biết tính năng, do lộ trình khó dùng hoặc do quy trình hiện tại chưa cho phép áp dụng. Hãy kết hợp dữ liệu với trao đổi trực tiếp trước khi quyết định thay đổi sản phẩm.

## 8. Ví dụ tổng hợp: nhu cầu tạo và triển khai một dịch vụ mới

Giả sử một nhóm phát triển cần tạo dịch vụ xử lý đơn hàng. Quy trình hiện tại yêu cầu họ tìm repository mẫu, tự cấu hình pipeline, mở ticket xin namespace và secrets, hỏi đội vận hành cách bật dashboard, rồi chờ nhiều nhóm xác nhận. Mỗi nhóm thực hiện hơi khác nhau nên cấu hình dễ thiếu hoặc sai.

Qua phỏng vấn và quan sát, nhóm nền tảng ghi nhận:

- Lập trình viên cần có một điểm bắt đầu rõ ràng và biết phải cung cấp thông tin gì.
- Tech lead cần kiểm tra cấu hình ban đầu có phù hợp tiêu chuẩn kiến trúc không.
- Đội vận hành cần nhận được metadata, ownership và cấu hình quan sát cần thiết.
- Đội bảo mật cần bảo đảm quyền truy cập, secrets và kiểm tra chính sách được áp dụng nhất quán.
- Người dùng thường không biết yêu cầu tài nguyên đang được xử lý ở đâu hoặc vì sao bị từ chối.

Từ bằng chứng đó, nhóm có thể xác định một nhu cầu chính: **khi tạo dịch vụ mới, nhóm phát triển cần khởi tạo và đưa dịch vụ lên môi trường thử nghiệm qua một quy trình có hướng dẫn, có trạng thái và đáp ứng tiêu chuẩn vận hành, để bắt đầu phát triển mà không phải tự phối hợp từng bước thủ công**.

Một giải pháp khả thi có thể gồm:

1. Service catalog giúp chọn loại dịch vụ và xem ví dụ, chủ sở hữu cùng tiêu chuẩn liên quan.
2. Template tạo repository và cấu hình mặc định cho build, test, metadata và pipeline.
3. Self-service workflow thu thập thông tin, xác thực quyền và yêu cầu các tài nguyên cần thiết.
4. Guardrail kiểm tra chính sách, trả về lý do từ chối và hướng dẫn sửa cấu hình.
5. Pipeline triển khai lên môi trường thử nghiệm, đồng thời tích hợp secrets và khả năng quan sát.
6. Trạng thái workflow cho biết bước đã hoàn thành, bước đang chờ và nơi cần hỗ trợ.

Để đánh giá kết quả, nhóm đo thời gian từ lúc bắt đầu khởi tạo đến lần triển khai thử nghiệm đầu tiên, tỷ lệ workflow hoàn tất tự phục vụ, số lần phải mở ticket, tỷ lệ cấu hình đạt kiểm tra ngay lần đầu và phản hồi của nhóm phát triển. Các chỉ số này cho biết quy trình mới có giúp người dùng hoàn thành công việc tốt hơn hay không.

## 9. Những sai lầm thường gặp khi xác định nhu cầu

- **Chỉ hỏi người quản lý:** quyết định có thể bỏ sót thao tác và khó khăn mà người trực tiếp làm việc gặp mỗi ngày. Hãy phỏng vấn cả người thực hiện và bên chịu trách nhiệm.
- **Đồng nhất nhu cầu với tính năng:** người dùng đề xuất một công cụ vì đó là giải pháp họ biết. Hãy tìm hiểu kết quả họ muốn đạt trước khi chọn công nghệ.
- **Chỉ nghiên cứu một nhóm tiên phong:** nhu cầu của nhóm có kinh nghiệm cao có thể khác với nhóm mới hoặc nhóm vận hành hệ thống cũ. Cần có mẫu đại diện cho các bối cảnh quan trọng.
- **Bỏ qua thời gian chờ và bàn giao:** thời gian thao tác có thể ngắn nhưng tổng thời gian hoàn thành kéo dài do phê duyệt, ticket hoặc phụ thuộc giữa các đội.
- **Coi mọi quy trình đều phải giống nhau:** chuẩn hóa nên tập trung vào phần lặp lại và có giá trị chung, đồng thời xác định rõ cách xử lý trường hợp đặc thù.
- **Đo mức sử dụng thay cho giá trị:** nhiều lượt truy cập chưa chứng minh công việc đã nhanh hơn, an toàn hơn hoặc ít lỗi hơn.
- **Không xác minh giả thuyết:** một yêu cầu được nhắc lại nhiều lần vẫn cần được đặt trong bối cảnh, kiểm tra nguyên nhân và đối chiếu với dữ liệu.

## 10. Danh sách kiểm tra trước khi thiết kế giải pháp

Trước khi chuyển nhu cầu sang thiết kế hoặc backlog, hãy xác nhận:

- [ ] Đã xác định các nhóm người dùng trực tiếp và bên liên quan chịu ảnh hưởng.
- [ ] Đã mô tả công việc theo bối cảnh, hành động và kết quả cần đạt.
- [ ] Đã tìm hiểu quy trình hiện tại, gồm thao tác, thời gian chờ, bàn giao và trường hợp ngoại lệ.
- [ ] Đã kết hợp phỏng vấn hoặc quan sát với dữ liệu vận hành phù hợp.
- [ ] Đã ghi rõ trở ngại, ràng buộc và bằng chứng hỗ trợ từng nhu cầu.
- [ ] Đã phân biệt nhu cầu đã xác nhận với giả thuyết cần kiểm chứng.
- [ ] Đã ưu tiên theo tần suất, tác động, phạm vi, rủi ro và chi phí.
- [ ] Đã liên kết nhu cầu với năng lực IDP dự kiến và kết quả có thể đo lường.
- [ ] Đã trao đổi lại với đại diện người dùng để xác nhận cách hiểu.

Khi các điểm trên đã rõ, nhóm nền tảng có cơ sở để quyết định nên xây dựng hoặc cải tiến service catalog, template, self-service API, guardrail hay năng lực vận hành nào trước. Việc tiếp tục kiểm chứng nhu cầu trong quá trình triển khai cũng giúp IDP phát triển theo công việc thực tế của các nhóm, thay vì trở thành một tập hợp công cụ khó gắn với kết quả.
