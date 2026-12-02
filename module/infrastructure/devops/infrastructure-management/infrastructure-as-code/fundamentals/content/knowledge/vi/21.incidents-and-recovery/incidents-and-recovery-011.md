# Ghi nhận nguyên nhân sự cố và cập nhật quy trình phòng ngừa

Sự cố hạ tầng có thể bắt đầu từ một thay đổi IaC, một lần apply không hoàn chỉnh, quyền truy cập sai, state không nhất quán, lỗi của provider hoặc sự cố từ nền tảng cloud. Khôi phục dịch vụ là ưu tiên đầu tiên, nhưng công việc chưa kết thúc khi hệ thống hoạt động trở lại. Nhóm cần ghi nhận điều gì đã xảy ra, vì sao các lớp bảo vệ không ngăn được sự cố và phải thay đổi quy trình nào để giảm khả năng tái diễn.

Trong môi trường Infrastructure as Code, một sự cố thường liên quan đồng thời đến mã nguồn, pipeline, state, danh tính triển khai và tài nguyên thực tế. Vì vậy, việc điều tra phải bảo toàn bằng chứng và tránh làm tình hình phức tạp hơn bằng các lần apply hoặc chỉnh state thiếu kiểm soát.

Bài viết trình bày cách ghi nhận nguyên nhân sự cố và chuyển kết quả điều tra thành các biện pháp phòng ngừa có thể kiểm chứng. Trọng tâm là một quy trình học hỏi sau sự cố (post-incident review) gắn với vòng đời IaC: phát hiện, khoanh vùng, khôi phục, phân tích nguyên nhân, cải tiến và xác minh hiệu quả.

## 1. Sự cố IaC là gì?

Sự cố IaC là sự kiện làm hạ tầng hoặc dịch vụ bị gián đoạn, suy giảm, mất an toàn hoặc không còn được quản lý đúng theo trạng thái mong muốn. Sự cố có thể xuất phát từ một thay đổi được triển khai bằng IaC hoặc từ hoạt động bên ngoài IaC làm môi trường thay đổi ngoài dự kiến.

Ví dụ thường gặp:

- Một thay đổi security group chặn lưu lượng đến ứng dụng production.
- Một plan thay thế database do thay đổi thuộc tính không tương thích.
- Pipeline chạy nhầm account hoặc workspace và thay đổi sai môi trường.
- Backend state không truy cập được, khiến pipeline không thể plan hoặc apply.
- Một lần apply thất bại giữa chừng, để lại một số tài nguyên đã thay đổi.
- Quyền IAM bị thu hồi khiến workload không đọc được secret.
- State bị ghi đồng thời hoặc một thao tác phục hồi dùng nhầm bản state.
- Một thay đổi DNS trỏ người dùng đến endpoint chưa sẵn sàng.
- Module dùng chung phát hành phiên bản mới gây ảnh hưởng nhiều môi trường.

Không phải mọi lỗi pipeline đều là sự cố dịch vụ. Một bước validate thất bại trước khi thay đổi hạ tầng thường là lỗi phát triển được chặn đúng lúc. Ngược lại, nếu apply đã thay đổi tài nguyên và gây gián đoạn, cần quy trình incident response tương ứng.

## 2. Mục tiêu của phản ứng và đánh giá sau sự cố

Quy trình cần phục vụ bốn mục tiêu:

**Bảo vệ con người, dữ liệu và dịch vụ.** Giảm tác động đến người dùng, ngăn mất dữ liệu, hạn chế truy cập trái phép và tránh mở rộng phạm vi ảnh hưởng.

**Khôi phục hoạt động an toàn.** Đưa dịch vụ về trạng thái vận hành được, đồng thời bảo toàn state và tránh tạo ra thay đổi khó đảo ngược.

**Hiểu nguyên nhân và điều kiện góp phần.** Xác định chuỗi sự kiện, quyết định, thiếu sót trong thiết kế và những kiểm soát đã không hoạt động như kỳ vọng.

**Cải thiện hệ thống.** Chuyển kết luận thành hành động cụ thể trong mã IaC, pipeline, policy, quyền truy cập, monitoring, runbook và diễn tập.

Khôi phục nhanh mà không tìm nguyên nhân có thể khiến cùng lỗi lặp lại. Điều tra kéo dài trong khi dịch vụ vẫn gián đoạn cũng không phù hợp. Tách giai đoạn khôi phục và giai đoạn phân tích giúp nhóm ưu tiên đúng việc theo thời điểm.

## 3. Chuẩn bị trước khi có sự cố

Một quy trình ứng phó chỉ hiệu quả khi thông tin và quyền cần thiết đã sẵn sàng.

### Xác định owner và kênh liên lạc

Mỗi hệ thống nên có:

- Service owner chịu trách nhiệm về hành vi và mức độ sẵn sàng của dịch vụ.
- IaC/platform owner chịu trách nhiệm về root configuration, module và pipeline.
- Cloud/network/IAM owner cho các thành phần nền tảng liên quan.
- Incident commander hoặc người điều phối khi sự cố lớn.
- Kênh thông báo và escalation phù hợp.
- Người có quyền phê duyệt hành động khẩn cấp.

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm ra quyết định và cập nhật thông tin phải rõ.

### Duy trì thông tin phục hồi

Các thông tin sau cần được cập nhật trước sự cố:

- Sơ đồ kiến trúc và dependency.
- Root configuration, module version và provider version.
- Backend, workspace và cách truy cập state.
- Quy trình backup và phục hồi state.
- Runbook triển khai, rollback và restore.
- Danh tính break-glass và quy trình cấp quyền khẩn cấp.
- Dashboard, log, alert và health endpoint.
- RTO, RPO hoặc mục tiêu phục hồi phù hợp với dịch vụ.
- Danh sách tài nguyên có dữ liệu và thao tác không thể đảo ngược.

Không lưu credential khẩn cấp trong README hoặc runbook. Tài liệu chỉ nên trỏ đến quy trình cấp quyền và kho bí mật được bảo vệ.

### Diễn tập quy trình

Diễn tập có thể dùng môi trường thử nghiệm để thực hành:

- Apply thất bại giữa chừng.
- State backend mất kết nối.
- Pipeline triển khai nhầm biến hoặc sai môi trường.
- Rule mạng gây gián đoạn.
- Database cần phục hồi từ backup.
- Credential bị lộ và cần thu hồi.
- Module dùng chung phát hành lỗi.

Diễn tập giúp xác định quyền còn thiếu, tài liệu lỗi thời và các bước phục hồi chưa thể thực hiện trong điều kiện thực tế.

## 4. Phát hiện, phân loại và điều phối sự cố

Khi nhận cảnh báo, bước đầu tiên là xác nhận tác động và xác định người điều phối.

### Ghi nhận tín hiệu ban đầu

Nguồn phát hiện có thể gồm:

- Alert về error rate, latency, saturation hoặc availability.
- Health check thất bại sau deployment.
- Cloud audit log ghi nhận thay đổi bất thường.
- Terraform plan phát hiện drift nguy hiểm.
- Pipeline báo apply thất bại hoặc thay đổi ngoài dự kiến.
- Người dùng hoặc đội hỗ trợ báo lỗi.
- Cảnh báo bảo mật về IAM, network hoặc secret.

Ghi thời điểm phát hiện, nguồn cảnh báo, dịch vụ, môi trường, phạm vi người dùng bị ảnh hưởng và thay đổi gần nhất. Dùng timestamp thống nhất, tốt nhất theo UTC, để ghép log từ nhiều hệ thống.

### Phân loại mức độ

Tổ chức nên định nghĩa severity theo tác động thực tế. Ví dụ:

| Mức | Tác động | Cách điều phối |
|---|---|---|
| SEV-1 | Dịch vụ trọng yếu ngừng hoạt động, mất dữ liệu hoặc sự cố bảo mật nghiêm trọng | Kích hoạt incident response, điều phối liên nhóm và cập nhật thường xuyên |
| SEV-2 | Chức năng quan trọng suy giảm, nhiều người dùng bị ảnh hưởng | Ưu tiên khôi phục, chỉ định owner kỹ thuật và theo dõi sát |
| SEV-3 | Ảnh hưởng giới hạn, có workaround | Giao nhóm phụ trách xử lý theo thời hạn |
| SEV-4 | Lỗi nhỏ hoặc vấn đề nội bộ không ảnh hưởng đáng kể | Ghi nhận và đưa vào backlog phù hợp |

Bảng là ví dụ; mức độ và thời hạn phản hồi phải theo chính sách của tổ chức. Severity cần dựa trên ảnh hưởng, không chỉ dựa vào tên resource hoặc độ phức tạp của lỗi.

### Thiết lập nhịp cập nhật

Incident commander nên duy trì một bản ghi ngắn:

- Tình trạng hiện tại.
- Tác động đã xác nhận.
- Hành động đang thực hiện.
- Quyết định cần phê duyệt.
- Owner từng việc.
- Thời điểm cập nhật tiếp theo.

Điều này giúp tránh nhiều người cùng chạy lệnh thay đổi hạ tầng hoặc đưa ra chỉ dẫn mâu thuẫn.

## 5. Bảo toàn bằng chứng và trạng thái trước khi sửa

Trong sự cố IaC, thao tác khắc phục thiếu kiểm soát có thể làm mất thông tin cần thiết để điều tra hoặc khiến state không còn phản ánh tài nguyên thực tế.

Trước khi thay đổi, nếu tình hình cho phép, hãy ghi lại:

- Commit SHA và pull request gần nhất.
- Pipeline run ID, plan/apply log và thời điểm chạy.
- Root configuration, backend, workspace và provider identity.
- Terraform version và module/provider version.
- State serial/lineage hoặc metadata cần thiết theo quy trình.
- Resource ID và trạng thái thực tế từ API nền tảng.
- Cloud audit event và các thay đổi thủ công liên quan.
- Kết quả health check, metric, log và alert.
- Ảnh chụp hoặc bản xuất cấu hình cần thiết.

### Bảo vệ state

State có thể chứa password, token, endpoint nội bộ và thuộc tính nhạy cảm. Chỉ người được phép mới được đọc hoặc sao lưu. Lưu backup ở nơi mã hóa và có quyền truy cập giới hạn; không đính kèm state thô vào ticket hoặc kênh chat.

Nếu cần xuất state để điều tra, dùng lệnh và quy trình được hỗ trợ, ví dụ:

~~~bash
terraform state pull
~~~

Không chỉnh sửa JSON state bằng tay. Không xóa lock chỉ vì lệnh đang chờ. Trước khi dùng force-unlock, phải xác định tiến trình giữ lock đã dừng và lock thực sự bị bỏ lại.

### Không làm mất bằng chứng

Không xóa log, pipeline artifact hoặc audit record để làm sạch trạng thái. Không ghi đè backup nguồn bằng một bản state chưa xác minh. Nếu phải hành động ngay để ngăn thiệt hại, ghi lại những gì đã biết và thực hiện trong phạm vi cần thiết; phần thu thập bằng chứng còn lại có thể tiếp tục sau khi đã khoanh vùng.

## 6. Khoanh vùng tác động và ngăn sự cố lan rộng

Containment nhằm ngăn tình hình xấu đi trong khi nhóm xác định nguyên nhân.

Các hành động có thể phù hợp:

- Tạm dừng pipeline apply hoặc promotion liên quan.
- Khóa thay đổi đối với root configuration bị ảnh hưởng.
- Thu hồi hoặc tạm khóa credential bị lộ.
- Chặn luồng mạng nguy hiểm.
- Cô lập workload hoặc endpoint có dấu hiệu bị xâm nhập.
- Tạm dừng một job tự động đang lặp lại thay đổi lỗi.
- Ngăn các consumer khác nâng cấp module dùng chung đang gặp lỗi.

Chỉ thực hiện hành động có phạm vi rõ ràng và người chịu trách nhiệm. Không tắt toàn bộ CI/CD hoặc chặn toàn bộ mạng nếu sự cố chỉ liên quan một thành phần, trừ khi cần để bảo vệ hệ thống và đã được điều phối.

Nếu pipeline có thể tiếp tục chạy sau khi incident responder đã sửa thủ công, cần vô hiệu hóa job hoặc bảo đảm lần chạy tiếp theo không ghi đè hành động containment. Sau khi kiểm soát, đưa thay đổi khẩn cấp vào hồ sơ để quyết định giữ lại hay hoàn nguyên.

## 7. Phục hồi dịch vụ: rollback hay forward-fix?

Không có một cách phục hồi phù hợp cho mọi sự cố. Quyết định phụ thuộc loại thay đổi, khả năng đảo ngược, dữ liệu và trạng thái hiện tại.

### Rollback

Rollback đưa ứng dụng hoặc cấu hình về phiên bản trước. Có thể phù hợp khi:

- Phiên bản mới gây lỗi rõ ràng.
- Phiên bản trước tương thích với state và hạ tầng hiện tại.
- Không có migration dữ liệu hoặc thay đổi không thể đảo ngược.
- Có artifact và cấu hình trước đó đã được xác minh.

Với IaC, rollback không đơn giản là checkout commit cũ rồi apply. Commit cũ có thể giả định tài nguyên hoặc schema trước đây, trong khi hạ tầng đã thay đổi. Cần tạo plan mới và kiểm tra toàn bộ thao tác trước khi apply.

### Forward-fix

Forward-fix sửa trạng thái hiện tại bằng một thay đổi mới. Phù hợp khi:

- Rollback có nguy cơ mất dữ liệu hoặc không tương thích.
- Một cấu hình sai có thể được sửa trực tiếp.
- Dịch vụ đã có thay đổi không thể đảo ngược.
- Thay đổi nhỏ có thể khôi phục nhanh hơn.

Ví dụ, nếu một security group thiếu rule cần thiết, nhóm có thể cập nhật IaC để thêm đúng rule, review plan và apply. Nếu rule nguy hiểm được mở nhầm, có thể khôi phục rule theo cấu hình đã phê duyệt.

### Phục hồi dữ liệu hoặc state

Nếu database bị mất dữ liệu, phục hồi cần dựa trên backup và RPO. Nếu state bị lỗi, cần xác định bản state đáng tin cậy và trạng thái tài nguyên thực tế trước khi phục hồi. Không dùng state backup cũ một cách mù quáng nếu tài nguyên đã thay đổi sau thời điểm backup.

| Tình huống | Hướng xử lý có thể phù hợp | Điều cần xác minh |
|---|---|---|
| Ứng dụng lỗi sau release | Rollback artifact hoặc forward-fix | Tương thích schema và dependency |
| Rule mạng chặn dịch vụ | Forward-fix rule hoặc hoàn nguyên thay đổi | Source, destination, port và security policy |
| IAM role thiếu quyền | Sửa policy tối thiểu cần thiết | Principal, action và resource scope |
| Apply dở dang | Kiểm tra state và plan mới | Resource đã tạo, state binding và thao tác còn lại |
| Database mất dữ liệu | Restore theo backup và runbook | RPO, RTO, tính toàn vẹn và thứ tự phục hồi |
| State backend lỗi | Khôi phục kết nối hoặc state theo quy trình | Backend đúng, lineage, serial, lock và backup |

## 8. Xử lý apply thất bại giữa chừng

Terraform apply có thể hoàn thành một số thao tác trước khi gặp lỗi. Khi đó, một phần hạ tầng đã thay đổi và state có thể đã được cập nhật một phần. Không giả định toàn bộ lần apply đã rollback tự động.

Quy trình an toàn:

1. Dừng pipeline khác có thể ghi cùng state.
2. Ghi nhận lỗi và resource cuối cùng được xử lý.
3. Xác minh backend và workspace đang được sử dụng.
4. Kiểm tra lock owner và tiến trình còn chạy.
5. Đọc state và kiểm tra resource list.
6. Đối chiếu các resource liên quan với API nền tảng.
7. Tạo plan mới từ cấu hình và state hiện tại.
8. Review mọi create, update, replace và destroy.
9. Chỉ apply khi đã hiểu các hành động và có phê duyệt phù hợp.

Không chạy lại apply một cách máy móc khi chưa xem plan mới. Không dùng state rm hoặc import để làm cho plan hết lỗi nếu chưa hiểu resource binding. Những lệnh này có thể khiến Terraform mất hoặc tạo sai ánh xạ với tài nguyên thật.

## 9. Phục hồi khi state hoặc backend gặp sự cố

State backend có thể mất kết nối, bị khóa, bị ghi nhầm hoặc chứa phiên bản không còn phù hợp. Cần phân biệt lỗi truy cập backend với hỏng state.

### Backend không truy cập được

Kiểm tra:

- Account, role và credential.
- Network route đến backend.
- Backend endpoint và region.
- Quyền đọc, ghi và lock.
- Trạng thái dịch vụ lưu trữ.
- Lock có thuộc một tiến trình còn hoạt động không.

Không chuyển sang local state tạm thời rồi tiếp tục apply nếu chưa có quy trình rõ. Điều đó có thể tạo hai nguồn state độc lập.

### State bị nghi ngờ không nhất quán

- Dừng các tiến trình ghi.
- Xác định bản state chính thức cuối cùng.
- Lấy metadata và backup phù hợp.
- Đối chiếu resource ID với hạ tầng thực tế.
- Kiểm tra lineage và serial theo quy trình.
- Không sửa state thủ công.
- Không push một bản backup cũ lên backend đang hoạt động nếu chưa đánh giá thay đổi xảy ra sau backup.

Các lệnh state push hoặc force-unlock có rủi ro cao. Chỉ dùng trong quy trình phục hồi đã được đánh giá, với người có thẩm quyền và bằng chứng rõ ràng.

## 10. Lập timeline sự cố

Timeline là nền tảng để phân tích nguyên nhân. Cần phân biệt thời điểm sự kiện xảy ra, thời điểm hệ thống phát hiện và thời điểm đội phản ứng.

Ví dụ:

| Thời điểm UTC | Sự kiện | Nguồn bằng chứng |
|---|---|---|
| 09:02 | Pull request thay đổi security group được merge | Git history |
| 09:08 | Pipeline plan được phê duyệt | CI/CD run |
| 09:11 | Apply hoàn tất | Apply log |
| 09:14 | Health check bắt đầu thất bại | Monitoring |
| 09:17 | Alert được gửi đến nhóm trực | Alert history |
| 09:23 | Incident được khai báo | Incident record |
| 09:31 | Pipeline apply tiếp theo bị tạm dừng | CI/CD control |
| 09:42 | Rule mạng được sửa bằng forward-fix đã review | Pull request và plan |
| 09:48 | Smoke test đạt | Test artifact |
| 10:05 | Error rate trở lại ngưỡng bình thường | Metrics |

Đây là ví dụ minh họa, không phải dữ liệu của một sự cố thực tế. Timeline thực tế nên được tạo từ log và audit event, không dựa hoàn toàn vào trí nhớ.

Nếu các hệ thống có clock lệch nhau, ghi rõ nguồn thời gian và hiệu chỉnh theo timestamp gốc. Không thay đổi log nguồn để làm timeline đẹp hơn.

## 11. Phân tích nguyên nhân gốc

Root cause analysis (RCA) tìm hiểu vì sao sự cố xảy ra và vì sao các lớp kiểm soát không ngăn được hoặc không phát hiện sớm hơn. Mục tiêu là cải thiện hệ thống, không phải tìm một cá nhân để quy trách nhiệm.

### Phân biệt nguyên nhân trực tiếp và điều kiện góp phần

Ví dụ:

- **Sự kiện trực tiếp:** rule ingress bị thay đổi và chặn traffic từ load balancer.
- **Điều kiện góp phần:** module security group có input mặc định quá rộng hoặc không được test theo source thực tế.
- **Lỗ hổng kiểm soát:** pipeline không chạy network smoke test sau apply.
- **Lỗ hổng phát hiện:** alert chỉ theo dõi instance status, không theo dõi request success.
- **Yếu tố vận hành:** runbook không nêu rõ cách kiểm tra route và security group.

Chỉ nói “kỹ sư cấu hình sai” không giải thích vì sao hệ thống cho phép thay đổi đó đi vào production và không phát hiện trước khi người dùng bị ảnh hưởng.

### Dùng 5 Whys có kiểm chứng

Ví dụ:

1. Vì sao người dùng không truy cập được API? Vì load balancer không thể kết nối target.
2. Vì sao target không nhận traffic? Vì security group của ứng dụng thiếu rule từ security group của load balancer.
3. Vì sao rule bị thiếu? Vì thay đổi module đã thay thế danh sách ingress rule.
4. Vì sao thay đổi không được phát hiện trước release? Vì test chỉ xác minh resource tồn tại, không kiểm tra kết nối end-to-end.
5. Vì sao pipeline không có kiểm tra đó? Vì tiêu chí nghiệm thu chưa quy định network reachability là gate bắt buộc.

Câu trả lời cần được đối chiếu với plan, diff, audit log và test artifact. Không tiếp tục hỏi “vì sao” chỉ để đạt đủ năm câu; có thể có nhiều nhánh nguyên nhân và nhiều điều kiện góp phần.

### Xem xét các lớp bảo vệ

RCA nên đặt câu hỏi:

- Thiết kế có ranh giới trách nhiệm rõ không?
- Input và default có an toàn không?
- Review có nhìn thấy tác động không?
- Policy có chặn cấu hình nguy hiểm không?
- Test có kiểm tra hành vi thật không?
- Monitoring có phát hiện đúng triệu chứng không?
- Runbook có giúp phản ứng đúng không?
- Quyền truy cập có giới hạn không?
- Quy trình thay đổi khẩn cấp có được ghi nhận và đồng bộ lại IaC không?

## 12. Viết post-incident review không đổ lỗi

Một bản post-incident review hữu ích nên mô tả sự kiện bằng dữ kiện, giải thích quyết định trong bối cảnh lúc đó và xác định cải tiến hệ thống.

Nội dung nên có:

1. Tóm tắt sự cố.
2. Phạm vi ảnh hưởng và người dùng bị tác động.
3. Severity và thời gian kéo dài.
4. Timeline có nguồn bằng chứng.
5. Hành động containment và recovery.
6. Nguyên nhân trực tiếp và điều kiện góp phần.
7. Các kiểm soát đã hoạt động và chưa hoạt động.
8. Bài học rút ra.
9. Hành động phòng ngừa, owner và thời hạn.
10. Cách xác minh hành động đã có hiệu quả.

Ngôn ngữ nên mô tả hành vi và điều kiện hệ thống. Ví dụ, viết “pipeline cho phép apply khi network reachability test chưa được cấu hình” thay vì “người triển khai bất cẩn”. Cách viết này giúp nhóm tìm giải pháp trong thiết kế và quy trình.

Không nên kết luận “do con người” khi chưa xem xét giao diện, mặc định, quyền, hướng dẫn và áp lực vận hành đã góp phần tạo điều kiện cho lỗi.

## 13. Chuyển nguyên nhân thành hành động phòng ngừa

Một RCA chỉ có giá trị khi tạo ra thay đổi cụ thể. Mỗi action item cần có:

- Vấn đề hoặc nguyên nhân mà hành động xử lý.
- Thay đổi cần thực hiện.
- Owner chịu trách nhiệm.
- Mức ưu tiên.
- Hạn hoàn thành.
- Tiêu chí nghiệm thu.
- Bằng chứng đóng việc.
- Cách theo dõi hiệu quả sau khi triển khai.

Ví dụ:

| Phát hiện | Hành động phòng ngừa | Tiêu chí xác minh |
|---|---|---|
| Plan thay đổi firewall nhưng không ai nhận ra tác động | Thêm policy check cho public ingress và thay đổi rule nhạy cảm | Pull request vi phạm bị chặn trong test |
| Apply xong nhưng API không truy cập được | Thêm network smoke test từ private runner | Pipeline thất bại khi route hoặc rule sai |
| Pipeline dùng nhầm account | Thêm assertion account ID và role trước plan/apply | Job sai account dừng trước khi thay đổi resource |
| Apply đồng thời gây state lock | Điều phối concurrency theo backend/state key | Hai job cùng state không thể ghi đồng thời |
| Backup có nhưng chưa kiểm tra restore | Lập lịch restore exercise | Có bằng chứng restore và kiểm tra dữ liệu |
| Thay đổi khẩn cấp không cập nhật mã | Bắt buộc tạo change record và PR follow-up | Mọi break-glass change có mã hoặc quyết định hoàn nguyên |

Ưu tiên hành động loại bỏ nguyên nhân hoặc tăng khả năng phát hiện. Đào tạo có thể hữu ích, nhưng không thay thế một policy gate, test tự động hoặc quyền truy cập phù hợp khi lỗi xuất phát từ thiếu kiểm soát hệ thống.

## 14. Cập nhật quy trình IaC sau sự cố

Tùy nguyên nhân, bài học có thể dẫn đến thay đổi ở nhiều lớp.

### Mã và module

- Thêm validation cho input nguy hiểm.
- Đặt default an toàn.
- Giảm quyền tùy chọn hoặc wildcard không cần thiết.
- Bổ sung output và mô tả dependency.
- Tách resource có vòng đời khác nhau.
- Thêm test cho module và ví dụ sử dụng.
- Ghi rõ thuộc tính do hệ thống khác quản lý.

### CI/CD

- Xác minh account, role, backend và workspace.
- Bắt buộc review plan cho production.
- Chạy policy check trước apply.
- Thêm network, permission và readiness test sau apply.
- Giới hạn concurrency theo state.
- Lưu plan và evidence theo commit/run ID.
- Dừng promotion khi post-apply verification thất bại.

### IAM và vận hành

- Giảm quyền ghi trực tiếp trên cloud console.
- Dùng credential ngắn hạn.
- Phân tách quyền break-glass và quyền pipeline.
- Thêm audit alert cho thay đổi nhạy cảm.
- Cập nhật runbook và danh sách owner.
- Xác định quy trình thu hồi credential.

### Backup và phục hồi

- Bật versioning hoặc snapshot cho backend state.
- Kiểm tra restore định kỳ.
- Đặt RPO/RTO phù hợp.
- Ghi rõ thứ tự phục hồi dependency.
- Kiểm tra tính nhất quán dữ liệu sau restore.
- Diễn tập phục hồi khi backend không truy cập được.

## 15. Theo dõi hiệu quả của hành động phòng ngừa

Không nên đóng action item chỉ vì đã merge một pull request. Cần kiểm tra kiểm soát mới có hoạt động và giảm rủi ro như mong đợi.

Một số chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| MTTD | Thời gian trung bình để phát hiện | Đánh giá monitoring và alert |
| MTTA | Thời gian trung bình để xác nhận/tiếp nhận | Đánh giá escalation và on-call |
| MTTR | Thời gian trung bình để khôi phục | Theo dõi khả năng phản ứng và phục hồi |
| Change failure rate | Tỷ lệ thay đổi gây rollback, incident hoặc hotfix | Đánh giá chất lượng change pipeline |
| Recurrence rate | Tỷ lệ sự cố cùng nguyên nhân tái diễn | Đánh giá hiệu quả action items |
| Restore test success | Tỷ lệ diễn tập restore đạt | Đánh giá khả năng phục hồi |
| Policy violation blocked | Số lần policy chặn cấu hình vi phạm | Đánh giá lớp phòng ngừa |

Các chỉ số cần được diễn giải theo bối cảnh. MTTR giảm không nhất thiết có nghĩa rủi ro đã giảm nếu nhóm chỉ che giấu hoặc phân loại lại sự cố. Không dùng chỉ số để khuyến khích trì hoãn báo cáo sự cố.

## 16. Mẫu bản ghi post-incident review

Có thể dùng mẫu sau để chuẩn hóa thông tin. Đây là cấu trúc tham khảo; các giá trị trong dấu ngoặc nhọn phải được thay bằng dữ liệu đã xác minh.

~~~yaml
incident:
  id: "<incident-id>"
  service: "<service-name>"
  environment: "<environment>"
  severity: "<severity>"
  started_at: "<timestamp-utc>"
  detected_at: "<timestamp-utc>"
  mitigated_at: "<timestamp-utc>"
  resolved_at: "<timestamp-utc>"
impact:
  affected_users: "<scope>"
  affected_components:
    - "<component>"
  data_loss: "<yes-no-and-details>"
change:
  commit: "<commit-sha>"
  pull_request: "<reference>"
  pipeline_run: "<run-id>"
  root_configuration: "<path-or-name>"
  backend_workspace: "<reference>"
timeline:
  - at: "<timestamp-utc>"
    event: "<verified-event>"
    evidence: "<log-or-audit-reference>"
root_cause:
  direct_cause: "<verified-cause>"
  contributing_factors:
    - "<factor>"
  detection_gap: "<gap>"
  recovery_gap: "<gap>"
recovery:
  strategy: "<rollback-forward-fix-restore>"
  actions:
    - "<action>"
  verification:
    - "<test-and-result>"
prevention_actions:
  - id: "<action-id>"
    description: "<specific-change>"
    owner: "<team-or-role>"
    due_date: "<date>"
    acceptance_criteria: "<measurable-condition>"
    status: "<open-in-progress-done>"
review:
  facilitator: "<role>"
  participants:
    - "<team-or-role>"
  reviewed_at: "<timestamp-utc>"
~~~

Không đưa secret, credential, private key hoặc state đầy đủ vào postmortem. Dùng reference đến kho log hoặc artifact có kiểm soát quyền truy cập.

## 17. Diễn tập và kiểm tra quy trình phục hồi

Sau khi cập nhật quy trình, cần kiểm tra khả năng thực hiện trong điều kiện gần với thực tế.

Một số bài diễn tập:

- **Pipeline sai môi trường:** xác minh guardrail chặn job khi account ID không khớp.
- **Network regression:** triển khai cấu hình test có rule sai và xác minh smoke test phát hiện.
- **State backend unavailable:** kiểm tra quy trình dừng pipeline, liên lạc owner và phục hồi truy cập.
- **Apply partial failure:** diễn tập kiểm tra state và tạo plan mới trước khi tiếp tục.
- **Credential exposure:** kiểm tra thu hồi, rotation và xác minh workload dùng credential mới.
- **Database restore:** phục hồi vào môi trường cô lập và kiểm tra tính toàn vẹn dữ liệu.
- **Alert routing:** phát sự kiện test và xác minh người trực nhận được cảnh báo.

Diễn tập phải có phạm vi, người điều phối, điều kiện dừng và phương án phục hồi. Không thử gây sự cố trên production nếu chưa có phê duyệt và kiểm soát tương ứng.

## 18. Những lỗi thường gặp khi xử lý và học hỏi sau sự cố

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ khôi phục dịch vụ rồi đóng incident | Nguyên nhân có thể tái diễn | Thực hiện post-incident review |
| Apply lại ngay sau lỗi mà chưa kiểm tra state | Có thể tạo thêm thay đổi ngoài dự kiến | Xác minh state, resource và plan mới |
| Ghi đè state backup cũ | Mất điểm phục hồi đáng tin cậy | Bảo vệ bản sao và lưu metadata nguồn |
| Force-unlock khi chưa xác định lock owner | Có thể tạo ghi đồng thời | Xác minh tiến trình và backend trước |
| Rollback commit cũ mà không tạo plan | Cấu hình cũ có thể không tương thích trạng thái hiện tại | Plan và review mọi thao tác |
| Chỉ ghi “lỗi con người” | Không sửa được lỗ hổng thiết kế và kiểm soát | Phân tích điều kiện hệ thống |
| Action item không có owner hoặc hạn | Bài học không được thực hiện | Gán owner, due date và acceptance criteria |
| Đóng việc khi chỉ mới merge code | Không biết kiểm soát mới có hoạt động | Chạy test hoặc diễn tập xác minh |
| Lưu state và log nhạy cảm trong ticket | Tăng nguy cơ lộ dữ liệu | Dùng artifact store có phân quyền |
| Không cập nhật runbook | Người trực tiếp theo vẫn làm theo quy trình cũ | Gắn cập nhật runbook vào action item |

## Danh sách kiểm tra sau sự cố IaC

- [ ] Dịch vụ và dữ liệu đã được đưa về trạng thái an toàn.
- [ ] Pipeline và các tiến trình ghi có nguy cơ đã được kiểm soát.
- [ ] State, backup, lock và backend đã được xác minh.
- [ ] Commit, plan, apply log và audit event liên quan được bảo toàn.
- [ ] Timeline sử dụng timestamp và nguồn bằng chứng rõ ràng.
- [ ] Tác động, severity và phạm vi tài nguyên đã được ghi nhận.
- [ ] Nguyên nhân trực tiếp và điều kiện góp phần đã được phân biệt.
- [ ] Phân tích xem xét mã, module, policy, pipeline, IAM và monitoring.
- [ ] Post-incident review tập trung vào cải tiến hệ thống, không quy kết cá nhân.
- [ ] Mỗi hành động phòng ngừa có owner, thời hạn và tiêu chí nghiệm thu.
- [ ] Mã IaC, pipeline, policy hoặc runbook đã được cập nhật khi cần.
- [ ] Hành động phòng ngừa đã được kiểm tra bằng test hoặc diễn tập.
- [ ] Backup và quy trình restore đã được xác minh.
- [ ] Bài học được chia sẻ với các nhóm sở hữu consumer liên quan.
- [ ] Chỉ đóng incident review khi các việc bắt buộc có trạng thái và người theo dõi rõ ràng.

Một sự cố chỉ tạo ra giá trị học hỏi khi nhóm biến dữ kiện thành thay đổi có thể kiểm chứng. Bảo toàn state và bằng chứng giúp điều tra đáng tin cậy; khôi phục có kiểm soát giúp hạn chế thiệt hại; phân tích nguyên nhân giúp nhận ra lỗ hổng trong thiết kế và vận hành; action item có owner và tiêu chí nghiệm thu giúp quy trình phòng ngừa thực sự được cải thiện.
