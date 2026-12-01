# Công bố lộ trình, giới hạn hỗ trợ và cách tiếp nhận yêu cầu

Internal Developer Platform (IDP) là một sản phẩm nội bộ phục vụ nhiều đội phát triển. Khi số lượng người dùng và năng lực nền tảng tăng lên, lập trình viên cần biết nền tảng đang ưu tiên cải tiến điều gì, những khả năng nào được hỗ trợ, giới hạn sử dụng nằm ở đâu và nên gửi yêu cầu qua kênh nào. Nếu những thông tin này không rõ ràng, người dùng sẽ hỏi trực tiếp từng kỹ sư nền tảng, gửi yêu cầu trùng lặp hoặc kỳ vọng những năng lực chưa được cung cấp. Đội nền tảng lại phải giải thích cùng một nội dung nhiều lần và khó phân biệt sự cố cần xử lý ngay với đề xuất sản phẩm dài hạn.

Công bố lộ trình, giới hạn hỗ trợ và quy trình tiếp nhận yêu cầu là một phần của hoạt động quản lý IDP như một sản phẩm. Chúng tạo ra một hợp đồng làm việc dễ hiểu giữa đội nền tảng và các đội sử dụng: nền tảng đang hướng đến kết quả nào, hiện cung cấp những gì, cam kết hỗ trợ đến đâu, người dùng cần cung cấp thông tin gì và điều gì sẽ xảy ra sau khi gửi yêu cầu.

## 1. Vì sao IDP cần công khai thông tin sản phẩm?

IDP thường cung cấp nhiều năng lực liên kết với nhau như service catalog, template, self-service API, golden path, cấp phát tài nguyên, chính sách bảo vệ, pipeline và khả năng quan sát. Mỗi năng lực có người sở hữu, phạm vi hỗ trợ, điều kiện sử dụng và tốc độ thay đổi riêng. Nếu người dùng chỉ biết đến nền tảng qua các cuộc trao đổi không chính thức, tri thức sẽ phân tán và phụ thuộc vào những cá nhân cụ thể.

Thông tin sản phẩm được công bố rõ ràng giúp:

- **Định hướng kỳ vọng:** lập trình viên biết năng lực nào đã sẵn sàng, đang thử nghiệm, đang được phát triển hoặc chưa nằm trong kế hoạch.
- **Giảm câu hỏi lặp lại:** tài liệu hỗ trợ trả lời trước các câu hỏi về điều kiện sử dụng, giới hạn, trách nhiệm và kênh liên hệ.
- **Tăng chất lượng yêu cầu:** người dùng biết cần cung cấp bối cảnh, tác động và bằng chứng nào để đội nền tảng đánh giá.
- **Tạo cơ sở ưu tiên minh bạch:** các đội hiểu vì sao một yêu cầu được làm trước, đưa vào lộ trình sau hoặc bị từ chối.
- **Phát hiện nhu cầu chung:** nhiều yêu cầu tương tự có thể cho thấy một khoảng trống trong golden path hoặc một năng lực nền tảng cần được sản phẩm hóa.
- **Giữ trách nhiệm rõ ràng:** người dùng biết nhóm nào vận hành nền tảng, nhóm nào sở hữu dịch vụ và ai xử lý từng loại vấn đề.

Một trang roadmap đẹp không thể thay thế tài liệu hỗ trợ; một biểu mẫu tiếp nhận cũng không thể thay thế việc thông báo trạng thái. Ba phần này cần liên kết với service catalog và quy trình vận hành để thông tin luôn có ngữ cảnh và có người chịu trách nhiệm cập nhật.

## 2. Công bố lộ trình sản phẩm (product roadmap)

Roadmap mô tả những kết quả sản phẩm mà đội nền tảng dự định tập trung trong các khoảng thời gian hoặc mức độ ưu tiên khác nhau. Nó giúp người dùng hiểu hướng phát triển của IDP và giúp đội nền tảng giải thích lựa chọn đầu tư.

Roadmap không nên chỉ là danh sách công việc kỹ thuật như “nâng phiên bản Kubernetes” hoặc “viết lại portal”. Hãy diễn đạt bằng kết quả mà người dùng hoặc tổ chức nhận được. Ví dụ:

- “Rút ngắn thời gian tạo dịch vụ mới bằng cách tự động đăng ký repository, pipeline và catalog.”
- “Cho phép đội sản phẩm tạo môi trường kiểm thử tạm thời theo pull request.”
- “Cải thiện khả năng tự điều tra lỗi cấp phát bằng trạng thái workflow và mã tương quan thống nhất.”
- “Bổ sung chính sách kiểm soát chi phí cho tài nguyên cloud được tạo qua self-service.”

Những mục tiêu này vẫn có thể liên kết tới các hạng mục kỹ thuật trong backlog, nhưng người đọc hiểu lý do công việc được thực hiện và thay đổi nào sẽ xuất hiện trong trải nghiệm.

### 2.1. Phân biệt roadmap, backlog và kế hoạch phát hành

Ba loại thông tin có mục đích khác nhau:

| Loại thông tin | Trả lời câu hỏi | Đối tượng đọc chính |
|---|---|---|
| Product roadmap | Sản phẩm đang tập trung giải quyết vấn đề nào và dự kiến theo hướng nào? | Người dùng IDP, lãnh đạo kỹ thuật, đội nền tảng |
| Product backlog | Những ý tưởng, lỗi, việc kỹ thuật và yêu cầu cụ thể nào đang được xem xét hoặc thực hiện? | Product manager, kỹ sư và người phụ trách triển khai |
| Release plan / release notes | Phiên bản hoặc thay đổi nào sẽ được phát hành, khi nào và ảnh hưởng ra sao? | Người dùng bị ảnh hưởng, đội vận hành và hỗ trợ |

Roadmap cần đủ ổn định để người dùng định hướng nhưng đủ linh hoạt để phản ánh dữ liệu mới. Backlog có thể chứa nhiều chi tiết nội bộ không cần công khai. Release notes cần mô tả thay đổi thực tế sau khi đã được xác nhận, bao gồm hướng dẫn nâng cấp hoặc tác động tương thích nếu có.

### 2.2. Dùng các khoảng thời gian có mức độ cam kết khác nhau

Một cách phổ biến là chia roadmap thành ba vùng:

| Vùng | Ý nghĩa | Cách diễn đạt phù hợp |
|---|---|---|
| Now | Đang được đội cam kết ưu tiên và thực hiện | Nêu mục tiêu, phạm vi hiện tại và trạng thái |
| Next | Được ưu tiên cho giai đoạn kế tiếp, nhưng phạm vi có thể còn điều chỉnh | Nêu kết quả dự kiến và điều kiện có thể làm thay đổi thứ tự |
| Later | Hướng đầu tư hoặc nhu cầu đang được nghiên cứu | Tránh hứa ngày hoàn thành; nêu vấn đề đang tìm hiểu |

Nếu tổ chức cần công bố theo quý hoặc mốc lịch, hãy ghi rõ độ tin cậy. Một mốc đã được cam kết sau khi xác nhận nguồn lực khác với ước lượng ban đầu. Không nên công bố ngày chính xác cho công việc còn phụ thuộc nhà cung cấp, phê duyệt bảo mật, tích hợp bên ngoài hoặc khám phá kỹ thuật.

Roadmap cũng cần phân biệt trạng thái của mục tiêu với trạng thái phát hành. Một hạng mục có thể đang được phát triển nhưng chưa có sẵn cho người dùng; một tính năng có thể đã ở giai đoạn beta nhưng chỉ hỗ trợ một số nhóm. Hãy ghi rõ ai có thể sử dụng, cách đăng ký thử nghiệm và giới hạn hiện tại.

### 2.3. Viết một mục roadmap có ích

Mỗi mục roadmap nên có:

- **Tên kết quả:** ngắn, diễn đạt từ góc nhìn người dùng.
- **Vấn đề cần giải quyết:** tình huống hoặc điểm nghẽn hiện tại.
- **Người dùng bị ảnh hưởng:** nhóm, loại dịch vụ hoặc hành trình cụ thể.
- **Kết quả mong đợi:** hành vi hoặc năng lực sẽ thay đổi.
- **Khoảng thời gian và mức độ tin cậy:** Now, Next, Later hoặc mốc đã xác nhận.
- **Trạng thái:** đang khám phá, đã lên kế hoạch, đang thực hiện, beta, phát hành hoặc tạm dừng.
- **Điều kiện và phụ thuộc:** quyết định bảo mật, ngân sách, nhà cung cấp hoặc tích hợp cần hoàn tất.
- **Cách phản hồi:** nơi người dùng có thể bổ sung tình huống, tham gia thử nghiệm hoặc đặt câu hỏi.

Ví dụ về cách viết mục tiêu:

> **Môi trường preview cho pull request**  
> Vấn đề: đội phát triển phải chờ môi trường kiểm thử dùng chung và khó tái hiện lỗi theo từng nhánh.  
> Kết quả: tạo môi trường tạm thời từ template, tự gắn liên kết vào pull request và thu hồi theo chính sách hết hạn.  
> Vùng roadmap: Next.  
> Phụ thuộc: hạn mức tài nguyên, quản lý dữ liệu thử nghiệm và cơ chế dọn dẹp.  
> Phản hồi: gửi ví dụ repository và tần suất cần môi trường preview qua kênh yêu cầu tính năng.

Ví dụ này cho người dùng biết lý do và kết quả dự kiến mà không tạo cam kết ngày phát hành khi các phụ thuộc còn đang được giải quyết.

### 2.4. Công khai thay đổi và duy trì roadmap

Roadmap là thông tin sống. Khi thứ tự ưu tiên thay đổi, đội nền tảng nên cập nhật trạng thái, giải thích lý do ở mức phù hợp và cho biết tác động tới người dùng. Các lý do có thể gồm sự cố nghiêm trọng, yêu cầu bảo mật, thay đổi từ nhà cung cấp, dữ liệu sử dụng mới hoặc phụ thuộc chưa hoàn tất.

Một nhịp quản lý có thể gồm:

1. Thu thập dữ liệu sử dụng, phản hồi, sự cố và yêu cầu từ các đội.
2. Rà soát mục tiêu và mức ưu tiên định kỳ, chẳng hạn mỗi tháng hoặc mỗi quý.
3. Xác nhận năng lực, người phụ trách, phụ thuộc và nguồn lực trước khi đưa mục tiêu vào vùng cam kết.
4. Cập nhật roadmap sau các quyết định quan trọng, không đợi đến kỳ rà soát tiếp theo nếu thay đổi ảnh hưởng trực tiếp đến người dùng.
5. Công bố release notes khi năng lực thực sự sẵn sàng và ghi rõ thay đổi về giới hạn hỗ trợ.

Roadmap nên có ngày cập nhật gần nhất và chủ sở hữu. Một trang không được cập nhật trong thời gian dài làm người dùng mất niềm tin và quay lại hỏi trực tiếp.

## 3. Xác định giới hạn hỗ trợ của nền tảng

Giới hạn hỗ trợ (support boundaries) mô tả phạm vi mà đội IDP chịu trách nhiệm cung cấp, vận hành và hỗ trợ. Chúng giúp người dùng chọn cách sử dụng phù hợp, đồng thời tránh kỳ vọng rằng đội nền tảng sẽ vận hành mọi ứng dụng hoặc xử lý mọi vấn đề liên quan đến cloud.

Giới hạn hỗ trợ cần cụ thể và dễ tìm. Không nên chỉ viết “liên hệ đội nền tảng nếu cần trợ giúp”. Hãy nêu năng lực được hỗ trợ, phiên bản hoặc cấu hình hợp lệ, điều kiện sử dụng, nhóm chịu trách nhiệm, mức hỗ trợ và trường hợp nằm ngoài phạm vi.

### 3.1. Phân định trách nhiệm giữa nền tảng và đội sản phẩm

IDP cung cấp năng lực dùng chung và con đường chuẩn. Đội sản phẩm vẫn chịu trách nhiệm với ứng dụng và hành vi nghiệp vụ của mình. Ranh giới có thể được mô tả như sau:

| Lĩnh vực | Đội nền tảng thường chịu trách nhiệm | Đội phát triển sản phẩm thường chịu trách nhiệm |
|---|---|---|
| Service catalog | Cấu trúc catalog, metadata chuẩn, tìm kiếm và khả năng tích hợp | Cập nhật mô tả, chủ sở hữu, repository, tài liệu và phụ thuộc của dịch vụ |
| Template và golden path | Duy trì template, pipeline mẫu, phiên bản và hướng dẫn | Chọn mẫu phù hợp, tùy chỉnh trong phạm vi cho phép, duy trì mã ứng dụng |
| Self-service API | Tính sẵn sàng, hợp đồng API, xác thực, workflow và lỗi nền tảng | Gửi yêu cầu hợp lệ, bảo vệ thông tin tích hợp và xử lý lỗi trong ứng dụng |
| Tài nguyên dùng chung | Cấp phát, cấu hình nền, quota, policy và khả năng quan sát của dịch vụ tài nguyên | Sử dụng đúng mục đích, quản lý dữ liệu và theo dõi mức tiêu thụ của ứng dụng |
| CI/CD | Cung cấp runner, pipeline mẫu và cơ chế phát hành dùng chung | Kiểm thử ứng dụng, quản lý artifact và quyết định nội dung phát hành |
| Vận hành ứng dụng | Hỗ trợ năng lực nền tảng và các thành phần do đội nền tảng sở hữu | On-call ứng dụng, xử lý lỗi nghiệp vụ, hiệu năng và dữ liệu của dịch vụ |
| Bảo mật | Guardrails, danh tính nền tảng, policy và công cụ kiểm soát chung | Sửa lỗ hổng trong mã, quản lý quyền ứng dụng và tuân thủ yêu cầu dữ liệu |

Đây là phân công tham khảo. Mỗi tổ chức cần điều chỉnh theo mô hình vận hành, hợp đồng nội bộ và trách nhiệm thực tế. Điều quan trọng là từng thành phần có một chủ sở hữu được công bố và người dùng biết điểm bàn giao khi sự cố đi qua ranh giới.

### 3.2. Công bố ma trận hỗ trợ

Một ma trận hỗ trợ nên mô tả từng năng lực theo các chiều:

- **Phạm vi:** chức năng nào được hỗ trợ và chức năng nào chưa được cung cấp.
- **Phiên bản:** phiên bản runtime, template, API, cluster hoặc integration được kiểm thử.
- **Môi trường:** development, staging, production hoặc môi trường tạm thời.
- **Mức dịch vụ:** mức độ quan trọng, thời gian hỗ trợ, cách phản hồi và kênh xử lý.
- **Điều kiện:** quota, region, loại dữ liệu, yêu cầu bảo mật và cấu hình bắt buộc.
- **Chủ sở hữu:** nhóm vận hành và nhóm sản phẩm sử dụng.
- **Ngoài phạm vi:** công việc cần đội khác thực hiện hoặc cần đánh giá riêng.

Ví dụ:

| Năng lực | Phạm vi hỗ trợ | Giới hạn cần công bố | Chủ sở hữu xử lý |
|---|---|---|---|
| Template dịch vụ web | Các template đã được phát hành và còn trong thời hạn hỗ trợ | Ngôn ngữ hoặc runtime ngoài danh sách cần đánh giá | Đội Developer Platform |
| Database self-service | Loại database, phiên bản và vùng được công bố trong catalog | Kích thước, quota, phân loại dữ liệu và tùy chọn backup | Đội nền tảng dữ liệu |
| Kubernetes workload | Namespace và cấu hình workload theo policy | Không cấp quyền quản trị cluster trực tiếp theo yêu cầu thông thường | Đội Container Platform |
| Pipeline CI/CD | Pipeline chuẩn và runner do nền tảng quản lý | Pipeline đặc thù cần xem xét bảo mật và năng lực vận hành | Đội CI/CD Platform |
| Ứng dụng đã triển khai | Hỗ trợ hạ tầng và công cụ nền tảng | Lỗi nghiệp vụ, mã ứng dụng và truy vấn do đội sản phẩm sở hữu | Đội sở hữu ứng dụng |

Ma trận này nên được liên kết từ catalog và tài liệu từng năng lực. Khi người dùng chọn một template hoặc tài nguyên, họ có thể thấy ngay các phiên bản được hỗ trợ, quota, môi trường được phép và cách nhận trợ giúp.

### 3.3. Phân biệt hỗ trợ theo mức độ và loại cam kết

Một mô hình hỗ trợ có thể chia thành các cấp:

- **Tự phục vụ (self-help):** tài liệu, hướng dẫn, FAQ, trạng thái dịch vụ và thông báo thay đổi để người dùng tự giải quyết câu hỏi phổ biến.
- **Hỗ trợ tiếp nhận (service desk / triage):** xác nhận yêu cầu, phân loại, kiểm tra thông tin và định tuyến đến nhóm sở hữu.
- **Hỗ trợ chuyên môn nền tảng:** kỹ sư phụ trách API, template, workflow, cluster, pipeline hoặc tài nguyên dùng chung xử lý vấn đề trong phạm vi của họ.
- **Chuyển tuyến chuyên trách hoặc nhà cung cấp:** sự cố ở hệ thống cloud, công cụ bên thứ ba hoặc thành phần thuộc một đội khác được chuyển theo thỏa thuận hỗ trợ tương ứng.

Khi công bố thời gian hỗ trợ, cần phân biệt **thời gian phản hồi** với **thời gian giải quyết**. Thời gian phản hồi cho biết khi nào người dùng nhận được xác nhận hoặc cập nhật đầu tiên; thời gian giải quyết phụ thuộc mức độ phức tạp, nhà cung cấp và tác động. Không nên hứa một thời gian khôi phục cố định nếu đội không kiểm soát toàn bộ phụ thuộc.

Nếu có SLA hoặc SLO nội bộ, hãy công bố phạm vi áp dụng, lịch hỗ trợ, cách tính, điều kiện loại trừ và cách báo cáo. Mục tiêu phản hồi cho yêu cầu thông thường không nên bị nhầm với cam kết xử lý sự cố production. Với hỗ trợ ngoài giờ, cần nêu rõ loại sự cố nào được trực và kênh gọi khẩn cấp nào được phép sử dụng.

### 3.4. Công bố giới hạn kỹ thuật và vòng đời

Giới hạn kỹ thuật có thể gồm:

- Phiên bản runtime, ngôn ngữ, base image và template được duy trì.
- Loại workload, vùng cloud, cluster, network và storage được hỗ trợ.
- Hạn mức CPU, bộ nhớ, dung lượng, số lượng tài nguyên và quota theo nhóm.
- Quy tắc về dữ liệu, mã hóa, backup, retention, secret và danh tính.
- Giới hạn kích thước artifact, thời gian pipeline, concurrency và thời gian sống của môi trường tạm.
- Phiên bản API, thời gian tương thích ngược, quy trình deprecation và thời hạn di chuyển.

Mỗi giới hạn nên có lý do và cách yêu cầu ngoại lệ. Ví dụ, quota mặc định giúp kiểm soát chi phí và bảo vệ năng lực dùng chung; nếu một đội cần tăng quota, họ cần cung cấp tải dự kiến, thời gian sử dụng, môi trường và phương án tối ưu. Yêu cầu được đánh giá theo tác động và khả năng đáp ứng, không nên được chấp nhận tự động chỉ vì có người gửi.

Khi một phiên bản sắp hết hỗ trợ, đội nền tảng cần công bố thời điểm ngừng hỗ trợ, phiên bản thay thế, hướng dẫn nâng cấp và cách xin gia hạn có kiểm soát. Việc ngừng một template hoặc API cần có kế hoạch chuyển đổi để tránh làm gián đoạn dịch vụ đang vận hành.

## 4. Thiết kế một cửa tiếp nhận yêu cầu (request intake)

Request intake là quy trình tiếp nhận nhu cầu từ người dùng, xác nhận thông tin, phân loại, ưu tiên, giao chủ sở hữu và phản hồi kết quả. Một cửa tiếp nhận thống nhất giúp giảm việc gửi cùng một vấn đề qua nhiều kênh và tạo dữ liệu có thể phân tích.

Một cửa tiếp nhận không nhất thiết là một công cụ duy nhất. Portal, form, CLI hoặc chatops có thể là các giao diện khác nhau, nhưng nên đưa yêu cầu vào cùng một hệ thống quản lý, dùng chung định danh, trạng thái, quy tắc phân loại và lịch sử xử lý.

### 4.1. Phân loại yêu cầu ngay từ đầu

Không nên đưa mọi loại nhu cầu vào một hàng đợi. Các nhóm phổ biến gồm:

| Loại yêu cầu | Mục đích | Ví dụ | Đường xử lý |
|---|---|---|---|
| Sự cố (incident) | Khôi phục dịch vụ hoặc năng lực đang suy giảm | Portal không truy cập được, API cấp phát lỗi trên diện rộng | Kênh incident/on-call theo mức độ ảnh hưởng |
| Yêu cầu dịch vụ (service request) | Thực hiện một thao tác đã được chuẩn hóa | Tạo database, cấp namespace, thêm thành viên vào nhóm | Self-service workflow hoặc hàng đợi dịch vụ |
| Báo lỗi sản phẩm (bug) | Sửa hành vi không đúng như mô tả | Template tạo pipeline sai cấu hình | Triage lỗi, xác nhận tái hiện và lập kế hoạch sửa |
| Đề xuất tính năng (feature request) | Bổ sung hoặc thay đổi năng lực | Hỗ trợ một runtime mới, thêm loại tài nguyên | Product discovery và roadmap |
| Yêu cầu truy cập hoặc ngoại lệ policy | Thay đổi quyền hoặc xin ngoại lệ có kiểm soát | Mở quyền production, tăng quota | Quy trình phê duyệt và kiểm soát bảo mật |
| Tư vấn kiến trúc / hỗ trợ sử dụng | Làm rõ cách dùng hoặc thiết kế giải pháp | Chọn golden path, kết nối một hệ thống mới | Office hours, tài liệu hoặc tư vấn chuyên môn |

Sự cố đang ảnh hưởng đến người dùng cần đi theo kênh khẩn cấp đã công bố. Không nên yêu cầu người dùng tạo một feature request rồi chờ roadmap để xử lý sự cố. Ngược lại, một đề xuất tính năng không nên được gắn mức khẩn cấp chỉ vì người gửi muốn có câu trả lời nhanh.

### 4.2. Thu thập thông tin tối thiểu nhưng đủ để xử lý

Form tiếp nhận nên yêu cầu thông tin theo loại yêu cầu. Các trường thường hữu ích gồm:

- Người gửi, nhóm và thông tin liên hệ.
- Loại yêu cầu và dịch vụ, thành phần hoặc tài nguyên liên quan.
- Môi trường và vùng bị ảnh hưởng.
- Mục tiêu hoặc vấn đề cần giải quyết.
- Tác động đến người dùng, công việc hoặc hệ thống.
- Mức độ khẩn cấp và lý do gắn với thời hạn cụ thể nếu có.
- Kết quả mong muốn hoặc hành vi thực tế so với kỳ vọng.
- Bằng chứng: request ID, log đã loại bỏ dữ liệu nhạy cảm, ảnh chụp lỗi, bước tái hiện hoặc liên kết dashboard.
- Phụ thuộc, ràng buộc bảo mật, dữ liệu và yêu cầu tuân thủ.

Đối với feature request, nên hỏi thêm số đội có nhu cầu, cách họ đang giải quyết, tần suất gặp vấn đề và giá trị kỳ vọng. Đối với incident, cần ưu tiên tác động, thời điểm bắt đầu, phạm vi ảnh hưởng và kênh liên hệ trực tiếp. Đối với yêu cầu truy cập, cần xác định người hoặc service account, tài nguyên, quyền cần thiết, mục đích và thời hạn.

Không nên bắt người dùng điền mọi trường trong mọi tình huống. Form có thể hiển thị trường theo loại yêu cầu và cho phép gửi với thông tin tối thiểu; triage sẽ hỏi thêm nếu thiếu dữ liệu quan trọng. Hướng dẫn cần nói rõ không gửi mật khẩu, token, private key hoặc dữ liệu cá nhân không cần thiết vào ticket.

### 4.3. Quy trình triage và trạng thái

Một quy trình triage điển hình gồm:

1. **Received:** hệ thống ghi nhận yêu cầu, tạo ID và gửi xác nhận.
2. **Needs information:** yêu cầu thiếu dữ liệu cần thiết; nêu cụ thể thông tin còn thiếu.
3. **Classified:** xác định loại, phạm vi, mức độ ảnh hưởng và nhóm sở hữu.
4. **Prioritized:** đánh giá thứ tự xử lý theo tác động, độ khẩn cấp, giá trị, rủi ro và công sức.
5. **Assigned:** giao cho người hoặc nhóm chịu trách nhiệm và đặt kỳ vọng cập nhật.
6. **In progress:** công việc đang được xử lý; ghi nhận phụ thuộc hoặc trở ngại.
7. **Waiting / Blocked:** đang chờ người gửi, phê duyệt, nhà cung cấp hoặc quyết định khác; nêu rõ bên cần hành động.
8. **Resolved / Delivered:** đã sửa lỗi hoặc cung cấp kết quả; liên kết tài liệu và release notes nếu có.
9. **Closed:** người gửi xác nhận hoặc quy trình đóng theo quy tắc đã công bố.

Các trạng thái có thể được gộp hoặc đổi tên theo công cụ, nhưng phải có định nghĩa và điều kiện chuyển trạng thái rõ ràng. Nếu yêu cầu bị từ chối hoặc không được lên kế hoạch, cần ghi lý do, lựa chọn thay thế hoặc điều kiện để xem xét lại.

~~~mermaid
flowchart TD
    A["Người dùng gửi yêu cầu"] --> B["Ghi nhận ID và xác nhận"]
    B --> C{"Đủ thông tin?"}
    C -- "Chưa" --> D["Yêu cầu bổ sung dữ liệu"]
    D --> C
    C -- "Đủ" --> E["Phân loại và xác định phạm vi"]
    E --> F{"Incident đang ảnh hưởng?"}
    F -- "Có" --> G["Kích hoạt quy trình incident"]
    F -- "Không" --> H["Triage và đánh giá ưu tiên"]
    G --> I["Cập nhật kết quả và bài học"]
    H --> J{"Có trong phạm vi hỗ trợ?"}
    J -- "Không" --> K["Giải thích giới hạn và chuyển đúng đầu mối"]
    J -- "Có" --> L["Giao chủ sở hữu và xử lý"]
    L --> M["Cập nhật trạng thái và phản hồi"]
    M --> N["Giao kết quả hoặc cập nhật roadmap"]
    I --> O["Đóng yêu cầu và liên kết hồ sơ"]
    K --> O
    N --> O
~~~

### 4.4. Xác nhận tiếp nhận không đồng nghĩa cam kết thực hiện

Ngay sau khi gửi, người dùng nên nhận được mã yêu cầu, bản tóm tắt nội dung, loại yêu cầu và cách theo dõi. Đây là xác nhận hệ thống đã nhận thông tin. Sau khi triage, đội nền tảng mới có thể xác nhận phạm vi, mức ưu tiên, chủ sở hữu và bước tiếp theo.

Với feature request, việc được ghi nhận không có nghĩa tính năng đã được chấp nhận vào roadmap. Với yêu cầu tài nguyên, việc được xác thực không có nghĩa tài nguyên đã sẵn sàng. Với bug, việc xác nhận tái hiện không nhất thiết đồng nghĩa có ngày sửa cụ thể. Phân biệt các bước này giúp người dùng không hiểu nhầm trạng thái và giảm việc phải hỏi lại.

## 5. Đánh giá và ưu tiên yêu cầu

Yêu cầu thường nhiều hơn năng lực xử lý. Đội IDP cần một cách ưu tiên có thể giải thích, nhất quán và liên kết với mục tiêu sản phẩm. Việc ưu tiên không nên chỉ dựa trên chức danh người gửi hoặc ai gửi tin nhắn nhiều nhất.

Các chiều đánh giá có thể gồm:

- **Tác động:** số đội, dịch vụ hoặc người dùng được hưởng lợi; mức giảm thời gian chờ hoặc công việc thủ công.
- **Mức độ đau:** vấn đề có thường xuyên, nghiêm trọng và tốn công hay không.
- **Khẩn cấp:** hậu quả nếu chậm xử lý, thời hạn pháp lý hoặc thay đổi phụ thuộc.
- **Rủi ro:** bảo mật, dữ liệu, độ tin cậy, chi phí và tác động tới hệ thống dùng chung.
- **Khả năng tái sử dụng:** giải pháp có giúp nhiều đội hay chỉ một tình huống đặc biệt.
- **Công sức và độ không chắc chắn:** thời gian kỹ thuật, chi phí vận hành, phụ thuộc và nhu cầu nghiên cứu.
- **Mức phù hợp chiến lược:** liên hệ với mục tiêu roadmap và khoảng trống trong golden path.

Có thể dùng điểm số hỗ trợ so sánh, nhưng điểm số không thay thế thảo luận và phán đoán. Ví dụ, đội có thể chấm mỗi chiều từ 1 đến 5 và áp trọng số theo mục tiêu quý. Công thức minh họa:

~~~text
Priority score =
  0.25 * Reach
  + 0.25 * Impact
  + 0.20 * Urgency
  + 0.15 * Reuse
  + 0.15 * Strategic fit
  - Effort adjustment
~~~

Đội cần định nghĩa thang điểm để hai người đánh giá không hiểu khác nhau. Effort adjustment có thể được dùng như một hệ số hoặc một chiều riêng; không nên cộng trừ các điểm không cùng thang đo mà không giải thích. Những sự cố bảo mật hoặc độ tin cậy nghiêm trọng có thể được xử lý theo quy trình khẩn cấp độc lập thay vì chờ xếp hạng backlog.

Khi từ chối, hoãn hoặc chuyển một yêu cầu, hãy nêu lý do cụ thể. Ví dụ: “Chưa đưa runtime X vào roadmap vì hiện chỉ có một trường hợp sử dụng và chưa có người vận hành”; “Yêu cầu tăng quota được chuyển sang đánh giá chi phí do vượt hạn mức nhóm”; hoặc “Tính năng đã có trong template phiên bản mới, đây là hướng dẫn nâng cấp”. Phản hồi này giúp người dùng hiểu quyết định và tránh gửi lại cùng một yêu cầu ở kênh khác.

## 6. Liên kết intake, roadmap và support catalog

Ba cơ chế cần tạo thành một vòng phản hồi:

1. Support catalog cho biết người dùng có thể làm gì, giới hạn nào áp dụng và ai hỗ trợ.
2. Request intake ghi nhận vấn đề hoặc nhu cầu khi khả năng hiện có chưa đáp ứng.
3. Triage phân loại vấn đề và xác định cách giải quyết: hướng dẫn, sửa lỗi, thay đổi cấu hình, ngoại lệ hay phát triển năng lực mới.
4. Các nhu cầu có tính lặp lại và giá trị rộng được đưa vào quy trình product discovery, sau đó cân nhắc trong roadmap.
5. Khi năng lực được phát hành, support catalog và tài liệu được cập nhật; người gửi yêu cầu được thông báo kết quả.

Ví dụ, nhiều đội liên tục yêu cầu thêm bước phê duyệt thủ công khi tạo database production. Triage có thể phát hiện vấn đề không nằm ở thao tác cấp database mà ở việc policy và lý do phê duyệt chưa hiển thị rõ. Đội nền tảng có thể cải thiện form và trạng thái workflow trước khi xây thêm một tính năng mới. Nếu nhiều đội cần cùng một loại database chưa được hỗ trợ, đó có thể là nhu cầu roadmap.

Việc liên kết bằng ID yêu cầu, service ID, component ID và resource ID giúp đội sản phẩm biết một vấn đề ảnh hưởng đến dịch vụ nào, yêu cầu nào đã được xử lý và thay đổi nào giải quyết nhóm vấn đề đó.

## 7. Ví dụ thực tế: yêu cầu hỗ trợ môi trường preview

Một đội sản phẩm muốn có môi trường preview tự động cho mỗi pull request. Họ gửi feature request qua portal IDP với thông tin: repository, số pull request trung bình mỗi tháng, thời gian môi trường cần tồn tại, loại dữ liệu sử dụng, tài nguyên ước tính và vấn đề hiện tại khi kiểm thử.

Đội tiếp nhận xác nhận yêu cầu, phân loại là đề xuất tính năng, rồi chuyển cho product owner của Developer Platform. Trong triage, đội nhận thấy nhiều nhóm gặp cùng vấn đề và thời gian chờ môi trường kiểm thử dùng chung đang kéo dài. Yêu cầu được đánh giá cùng các mục tiêu roadmap khác.

Trước khi đưa vào roadmap, đội nền tảng công bố giới hạn hỗ trợ dự kiến: chỉ hỗ trợ một số template, dùng dữ liệu giả lập, giới hạn số môi trường đồng thời theo nhóm, tự động hết hạn và không được dùng để xử lý dữ liệu production. Các điều kiện này giúp kiểm soát chi phí và rủi ro ngay từ thiết kế.

Nếu được ưu tiên, mục tiêu được công bố ở vùng Next với kết quả mong đợi và các phụ thuộc cần giải quyết. Một số đội được mời thử nghiệm beta. Sau khi phát hành, support catalog ghi rõ template, quota, thời hạn, cách mở rộng và kênh báo lỗi. Những yêu cầu vượt giới hạn đi theo luồng ngoại lệ có chủ sở hữu rõ ràng.

Ví dụ cho thấy intake cung cấp bằng chứng để ưu tiên; roadmap truyền đạt quyết định; support boundary xác định cách sử dụng; và release communication đóng vòng phản hồi với người gửi.

## 8. Mẫu thông tin có thể công bố

Một trang thông tin sản phẩm IDP có thể tổ chức theo cấu trúc sau:

~~~markdown
# Internal Developer Platform

## Mục tiêu hiện tại
- Giảm thời gian khởi tạo dịch vụ mới.
- Chuẩn hóa việc cấp tài nguyên và triển khai.

## Roadmap
### Now
- Tự động đăng ký service catalog từ template.

### Next
- Môi trường preview theo pull request.

### Later
- Mở rộng catalog tài nguyên dữ liệu.

## Phạm vi hỗ trợ
- Template và runtime đang được duy trì.
- Các loại tài nguyên và môi trường được phép.
- Quota, giới hạn và chính sách áp dụng.
- Chủ sở hữu và lịch hỗ trợ.

## Tiếp nhận yêu cầu
- Incident: kênh on-call đã công bố.
- Service request: portal self-service.
- Bug / feature request: product intake.
- Access / policy exception: quy trình phê duyệt.

## Cập nhật gần nhất
- Ngày cập nhật, người phụ trách và liên kết release notes.
~~~

Đây là bố cục minh họa, không phải nội dung roadmap thật của một tổ chức. Mục tiêu và trạng thái chỉ nên được công bố sau khi product owner xác nhận nguồn lực, phụ thuộc và mức cam kết.

Một yêu cầu tính năng cũng có thể được chuẩn hóa thành dữ liệu có cấu trúc:

~~~yaml
requestType: feature
title: Môi trường preview cho pull request
requester:
  team: commerce
  contact: team-commerce-channel
context:
  service: order-service
  repository: commerce/order-service
problem:
  description: Thời gian chờ môi trường kiểm thử dùng chung kéo dài
  frequency: several-times-per-week
  impact: Chậm xác nhận thay đổi trước khi merge
desiredOutcome:
  description: Có môi trường tạm thời cho từng pull request
  constraints:
    - Dùng dữ liệu giả lập
    - Tự động thu hồi khi hết hạn
    - Giới hạn số môi trường đồng thời
status: received
~~~

Tên trường và giá trị ở đây chỉ minh họa cách tổ chức thông tin. Hệ thống thực tế cần định nghĩa schema, xác thực danh tính, kiểm soát quyền đọc và ghi, quy tắc lưu trữ cũng như chính sách dữ liệu phù hợp.

## 9. Trách nhiệm và quản trị thông tin sản phẩm

Thông tin roadmap, support và intake cần có chủ sở hữu. Nếu không, trang tài liệu dễ trở thành nội dung cũ không ai chịu trách nhiệm.

| Vai trò | Trách nhiệm chính |
|---|---|
| Product owner / platform product manager | Xác định mục tiêu, duyệt ưu tiên, duy trì roadmap và giải thích quyết định sản phẩm |
| Platform engineering lead | Xác nhận năng lực kỹ thuật, phụ thuộc, giới hạn và khả năng vận hành |
| Service owner | Duy trì thông tin dịch vụ, phiên bản được hỗ trợ và đầu mối xử lý |
| Support / triage owner | Tiếp nhận, phân loại, định tuyến và theo dõi thời gian phản hồi |
| Security / governance | Định nghĩa điều kiện kiểm soát, ngoại lệ và yêu cầu tuân thủ |
| Developer representatives | Cung cấp phản hồi, xác nhận mức độ hữu ích và tham gia thử nghiệm |

Một số nguyên tắc quản trị hữu ích:

- Mỗi trang roadmap, support matrix và quy trình intake có người chịu trách nhiệm cập nhật.
- Thay đổi ảnh hưởng đến người dùng cần có thông báo, ngày hiệu lực và hướng dẫn hành động.
- Nội dung công bố phải nhất quán với trạng thái thực tế trong catalog, portal và hệ thống quản lý yêu cầu.
- Quyết định ưu tiên và ngoại lệ cần có lý do có thể tra cứu.
- Dữ liệu yêu cầu chỉ được hiển thị cho người có quyền; log và bằng chứng cần tránh lưu bí mật.
- Các kênh chat có thể hỗ trợ trao đổi nhanh nhưng quyết định và trạng thái chính thức cần được ghi vào hệ thống quản lý.

## 10. Đo lường chất lượng roadmap, support và intake

Đo lường giúp đội nền tảng biết thông tin có dễ hiểu không, người dùng có gửi đúng kênh không và quy trình có tạo ra kết quả đúng kỳ vọng không.

| Nhóm | Chỉ số gợi ý | Cách diễn giải |
|---|---|---|
| Roadmap | Tỷ lệ mục tiêu đạt kết quả đã công bố; số lần thay đổi vùng ưu tiên; độ tuổi mục roadmap chưa cập nhật | Đánh giá tính rõ ràng và độ tin cậy của truyền thông |
| Roadmap | Tỷ lệ mục tiêu gắn với outcome hoặc nhu cầu người dùng | Tránh roadmap chỉ chứa đầu việc kỹ thuật |
| Support | Thời gian phản hồi đầu tiên theo loại yêu cầu và mức độ ưu tiên | Kiểm tra kỳ vọng hỗ trợ có được đáp ứng |
| Support | Tỷ lệ yêu cầu được chuyển đúng nhóm ngay lần đầu | Đánh giá chất lượng support boundary và định tuyến |
| Support | Số yêu cầu ngoài phạm vi hoặc phiên bản hết hỗ trợ | Phát hiện khoảng trống tài liệu hoặc nhu cầu mới |
| Intake | Thời gian từ Received đến Classified và Assigned | Đo tốc độ triage |
| Intake | Tỷ lệ yêu cầu thiếu thông tin, trùng lặp hoặc gửi sai loại | Đánh giá form, hướng dẫn và phân loại |
| Intake | Tuổi backlog theo nhóm yêu cầu | Phát hiện nhu cầu bị tồn đọng |
| Product | Tỷ lệ yêu cầu được giải quyết bằng tài liệu, cấu hình, tự động hóa hoặc phát triển tính năng | Hiểu cách đội sản phẩm tạo giá trị |
| Experience | Mức hài lòng sau khi gửi và sau khi hoàn tất yêu cầu | Đo cảm nhận về tính minh bạch và dễ sử dụng |

Các chỉ số cần được phân tách theo loại yêu cầu và mức độ ảnh hưởng. Thời gian phản hồi incident không nên gộp với feature request; tỷ lệ hoàn thành roadmap cũng cần xét đến việc mục tiêu có thay đổi hợp lý do dữ liệu mới hay không. Không nên khuyến khích đóng ticket nhanh bằng cách chuyển yêu cầu qua nhiều nhóm mà không giải quyết vấn đề.

Kết hợp số liệu với phỏng vấn và phản hồi định tính. Nếu người dùng thường xuyên gửi yêu cầu sai kênh, có thể trang hướng dẫn khó tìm. Nếu nhiều yêu cầu bị trả lại do thiếu thông tin, form chưa hỏi đúng dữ liệu. Nếu roadmap có nhiều mục bị trì hoãn, có thể đội nền tảng đang nhận quá nhiều công việc vận hành ngoài kế hoạch hoặc chưa quản lý tốt phụ thuộc.

## 11. Những sai lầm thường gặp

- **Roadmap như lời hứa tuyệt đối:** công bố ngày phát hành khi chưa xác nhận nguồn lực và phụ thuộc, khiến thay đổi bình thường trở thành mất niềm tin.
- **Roadmap chỉ liệt kê công nghệ:** người dùng không hiểu tính năng giúp họ giải quyết vấn đề nào.
- **Support boundary quá chung chung:** người dùng không biết runtime, phiên bản, môi trường hay quota nào được hỗ trợ.
- **Cam kết thời gian không có điều kiện:** nhầm thời gian phản hồi với thời gian giải quyết hoặc không nêu lịch trực và phạm vi áp dụng.
- **Mọi thứ vào một hàng đợi:** incident, service request, bug và feature request cạnh tranh sai cách, làm chậm việc khẩn cấp.
- **Biểu mẫu quá dài:** yêu cầu nhiều dữ liệu trước khi biết loại yêu cầu, làm người dùng bỏ qua kênh chính thức.
- **Không cập nhật người gửi:** yêu cầu được xử lý nội bộ nhưng người gửi không biết quyết định hoặc bước tiếp theo.
- **Từ chối không giải thích:** người dùng gửi lại qua kênh khác hoặc tự tìm cách vượt kiểm soát.
- **Thiếu liên kết giữa yêu cầu và thay đổi sản phẩm:** không biết release nào đã giải quyết vấn đề, khó đo tác động và trả lời người dùng.

## 12. Lộ trình xây dựng cơ chế công bố và tiếp nhận

Đội nền tảng có thể triển khai theo từng bước:

1. **Kiểm kê thông tin hiện có:** tập hợp tài liệu, danh mục dịch vụ, kênh chat, hàng đợi ticket, người sở hữu và các cam kết hỗ trợ đang được sử dụng.
2. **Thống nhất taxonomy:** định nghĩa incident, service request, bug, feature request, access request và tư vấn; quy định đường xử lý riêng.
3. **Xác định support boundary:** lập danh sách năng lực, phiên bản, môi trường, quota, lịch hỗ trợ, chủ sở hữu và trường hợp ngoài phạm vi.
4. **Thiết kế intake tối thiểu:** tạo một cửa tiếp nhận, trường thông tin theo loại yêu cầu, ID, trạng thái và định tuyến.
5. **Thiết lập quy trình roadmap:** xác định mục tiêu, vùng ưu tiên, mức cam kết, người phê duyệt và nhịp cập nhật.
6. **Liên kết các nguồn thông tin:** đưa roadmap, support matrix và intake từ service catalog hoặc portal IDP; liên kết release notes và trạng thái thực tế.
7. **Thử nghiệm với một số đội:** kiểm tra xem người dùng có tìm được thông tin, chọn đúng loại yêu cầu và hiểu phản hồi hay không.
8. **Đo lường và điều chỉnh:** theo dõi thời gian phản hồi, triage, yêu cầu ngoài phạm vi, tuổi backlog và mức hài lòng.

Nên bắt đầu từ một nhóm năng lực có nhu cầu cao như template dịch vụ hoặc database self-service. Sau khi quy trình hoạt động ổn định, có thể mở rộng sang pipeline, môi trường preview, quan sát và các dịch vụ nền tảng khác.

## 13. Kết luận

Công bố roadmap giúp người dùng hiểu IDP đang hướng đến kết quả nào và mức độ chắc chắn của kế hoạch. Support boundary làm rõ năng lực, giới hạn, trách nhiệm và cách nhận trợ giúp. Request intake tạo một quy trình thống nhất để ghi nhận, phân loại, ưu tiên, giao chủ sở hữu và phản hồi nhu cầu.

Khi ba cơ chế này liên kết với service catalog, template, self-service API và release communication, IDP trở nên dễ dự đoán và dễ sử dụng hơn. Lập trình viên biết cách tự giải quyết công việc phổ biến, biết khi nào cần hỗ trợ và hiểu điều gì sẽ xảy ra sau khi gửi yêu cầu. Đội nền tảng có dữ liệu để ưu tiên cải tiến, quản lý kỳ vọng và tập trung nguồn lực vào những năng lực tạo giá trị rộng cho tổ chức.
