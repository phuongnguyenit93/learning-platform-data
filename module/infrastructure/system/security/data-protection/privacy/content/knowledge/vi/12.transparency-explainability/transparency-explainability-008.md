# Thông báo khi dữ liệu được chia sẻ

> **Chương:** Minh bạch và giải thích  
> **Phạm vi:** Giải thích cho chủ thể dữ liệu về việc thông tin cá nhân được chuyển, cung cấp quyền truy cập, công bố hoặc dùng bởi tổ chức/bên nhận khác; xác định nội dung, thời điểm và kênh thông báo phù hợp; kết nối với giới hạn mục đích, tối thiểu hóa, căn cứ xử lý, Privacy by Design, đồng ý và lựa chọn, lưu giữ, xóa, quyền chủ thể và PIA/DPIA.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chia sẻ dữ liệu** với truy cập nội bộ, xử lý bởi nhà cung cấp, chuyển giao cho bên nhận độc lập, công khai dữ liệu và chuyển dữ liệu qua biên giới.
2. Xác định **ai cần được thông báo, nội dung gì, ở thời điểm và kênh nào**, mà không mặc định mọi lượt gọi API đều cần gửi một thông báo riêng.
3. Lập **bản đồ người nhận (recipient map)** và **sổ chia sẻ dữ liệu** liên kết mục đích, trường dữ liệu, vai trò bên nhận, căn cứ, thời hạn và trách nhiệm.
4. Thiết kế thông báo ngắn tại điểm chia sẻ cùng trang chi tiết, phù hợp với những thay đổi mục đích hoặc bên nhận.
5. Kết hợp thông báo với các kiểm soát thực thi như allowlist trường, phân quyền, data contract, sự đồng ý khi cần, nhật ký truy cập và cơ chế thông báo bất đồng bộ.
6. Phân biệt thông báo chia sẻ thông thường với **thông báo vi phạm dữ liệu**, phản hồi yêu cầu quyền chủ thể và các nghĩa vụ khác nhau theo luật áp dụng.
7. Đề xuất kiểm thử và chỉ số để chứng minh thông báo khớp **dòng dữ liệu thực tế**, không chỉ đúng trên văn bản.

## 1. Vì sao thông báo chia sẻ dữ liệu là một phần quan trọng của minh bạch?

Một khách hàng mua hàng trực tuyến cung cấp địa chỉ để giao đơn. Trong quá trình thực hiện, nền tảng có thể cần gửi địa chỉ đến đơn vị vận chuyển, dùng đối tác email để gửi trạng thái đơn, truyền thông tin cho nhà cung cấp thanh toán và tổng hợp dữ liệu phục vụ báo cáo.

Người dùng có thể hiểu rằng đơn vị vận chuyển cần **địa chỉ giao hàng**. Nhưng họ có thể bất ngờ nếu toàn bộ lịch sử mua, số điện thoại, thông tin định danh và hành vi duyệt web cũng được chuyển đến một công ty quảng cáo để tạo hồ sơ tiếp thị.

Hai hoạt động đều có thể được gọi chung là “chia sẻ dữ liệu”, nhưng khác nhau về:

- **Mục đích:** hoàn thành giao hàng hay tạo hồ sơ quảng cáo.
- **Mức cần thiết:** đối tác có cần địa chỉ, email, mã đơn hay toàn bộ hồ sơ?
- **Vai trò và quyền:** bên nhận xử lý theo chỉ dẫn hay quyết định mục đích độc lập?
- **Kỳ vọng của chủ thể:** họ đã được giải thích rõ ở đâu, lúc nào?
- **Điều kiện pháp lý:** căn cứ xử lý, chia sẻ và chuyển dữ liệu có thực sự phù hợp?
- **Vòng đời:** bên nhận lưu bao lâu, có được dùng tiếp, có hỗ trợ xóa/chỉnh sửa không?

**Thông báo khi dữ liệu được chia sẻ** giúp chủ thể hiểu những chuyển động quan trọng của dữ liệu ngoài phạm vi họ nhìn thấy trực tiếp. Nhưng thông báo chỉ là **một biện pháp minh bạch**; việc thông báo **không tự tạo ra quyền chia sẻ** nếu mục đích, cơ sở xử lý hoặc các điều kiện khác chưa đáp ứng.

### 1.1. Câu hỏi trung tâm

> “Dữ liệu nào của tôi được gửi cho ai, để làm gì, khi nào hoặc trong hoàn cảnh nào, họ có được sử dụng tiếp không, lưu giữ đến bao giờ và tôi có thể tìm thông tin hoặc thực hiện quyền như thế nào?”

Một bản thông báo hữu ích cần giúp trả lời các câu hỏi đó ở mức phù hợp, chứ không chỉ nói “chúng tôi có thể chia sẻ thông tin với đối tác đáng tin cậy”.

## 2. “Chia sẻ” không chỉ là gửi một file sang công ty khác

Trong quản trị quyền riêng tư, cần xem cả **việc truyền dữ liệu** và **việc cho phép bên khác truy cập hoặc sử dụng**, dù dữ liệu không rời máy chủ.

| Hình thức | Ví dụ | Vấn đề cần đánh giá |
| --- | --- | --- |
| **Truy cập nội bộ** | Nhân viên hỗ trợ mở hồ sơ khách hàng | Quyền theo nhiệm vụ, mục đích, mức trường được xem; không mặc định là chia sẻ cho tổ chức ngoài |
| **Nhà cung cấp xử lý dịch vụ** | Dịch vụ gửi email nhận địa chỉ và nội dung thư | Vai trò bên nhận, giới hạn chỉ dẫn/hợp đồng, dữ liệu cần thiết |
| **Bên nhận độc lập** | Đơn vị khác quyết định dùng dữ liệu cho mục đích riêng | Cơ sở, mục đích, vai trò, minh bạch và quyền của chủ thể |
| **Chia sẻ liên tổ chức/đối tác** | Hệ thống bán hàng chuyển dữ liệu đơn sang hãng giao nhận | Trường cần, phạm vi nhiệm vụ, chính sách truy cập và lưu giữ |
| **Cho truy cập qua API** | Đối tác truy vấn hồ sơ theo token và scope | Dù không xuất file, vẫn có thể là tiết lộ dữ liệu |
| **Đồng bộ SDK/analytics** | SDK truyền ID thiết bị, URL và sự kiện tới nhà cung cấp | Trường tự thu, mục đích, công nghệ phía client, bên nhận tiếp |
| **Công bố/công khai** | Danh sách người được hiển thị trên website | Phạm vi tiếp cận lớn, nguy cơ index, sao chép và tái sử dụng |
| **Chuyển dữ liệu qua biên giới** | Hệ thống hoặc nhà cung cấp xử lý tại địa bàn khác | Yêu cầu chuyển, địa điểm, vai trò và biện pháp theo luật áp dụng |
| **Bên nhận tiếp tục chia sẻ** | Nhà cung cấp dùng nhà thầu phụ hoặc chuyển cho bên khác | Onward transfer, mục đích, thẩm quyền, hợp đồng và danh mục bên nhận |

**Một nhà cung cấp cloud có thể lưu dữ liệu thay tổ chức mà không quyết định mục đích độc lập**, nhưng vẫn phải được xem xét như một mắt xích trong dòng xử lý và nghĩa vụ minh bạch tương ứng. Ngược lại, hai hệ thống nằm trong cùng công ty vẫn có thể có **mục đích độc lập** khiến việc cho truy cập cần rà soát.

**Không suy ra vai trò pháp lý từ tên “vendor”, “partner” hoặc “data owner”.** Theo từng khung pháp luật, bên kiểm soát dữ liệu, bên xử lý, bên kiểm soát chung hoặc vai trò tương ứng được xác định dựa trên thực tế ra quyết định và xử lý.

## 3. Ba thời điểm cần suy nghĩ về việc thông báo

Một hiểu lầm phổ biến là mỗi lần dịch vụ gọi API của bên vận chuyển thì phải gửi email riêng cho người mua. Điều đó **không phải quy tắc chung**. Trong nhiều tình huống, nghĩa vụ minh bạch có thể được đáp ứng bằng thông báo rõ về nhóm người nhận hoặc người nhận cụ thể, tại thời điểm phù hợp theo pháp luật áp dụng.

### 3.1. Trước hoặc tại thời điểm thu dữ liệu

Người dùng đang nhập địa chỉ giao hàng. Ngay tại form, có thể giải thích:

> “Chúng tôi dùng địa chỉ và thông tin liên hệ cần thiết để giao đơn hàng. Những thông tin phù hợp sẽ được chia sẻ với đơn vị vận chuyển được phân công; xem chi tiết các bên nhận, thời hạn lưu và quyền của bạn trong Thông báo quyền riêng tư.”

Sau đó, trang chi tiết cung cấp các thông tin bắt buộc theo khung áp dụng. Thông báo sớm giúp người dùng hiểu **luồng chia sẻ dự kiến** trước khi cung cấp dữ liệu.

### 3.2. Trước khi mở chia sẻ mới hoặc thay đổi đáng kể

Nếu doanh nghiệp muốn dùng địa chỉ từ đơn hàng cho một dịch vụ quảng cáo theo vị trí, đó không đơn thuần là thay tên nhà vận chuyển. Cần đánh giá lại mục đích, căn cứ xử lý, tính cần thiết, bên nhận, quyền và **việc thông báo bổ sung hoặc lựa chọn mới khi cần**.

Ví dụ một giao diện phù hợp với hoạt động tùy chọn:

> “Nếu bạn bật tính năng này, ứng dụng sẽ gửi vị trí gần đúng của bạn cho nhà cung cấp bản đồ để hiển thị điểm nhận hàng gần nhất. Chi tiết dữ liệu và bên nhận có tại ‘Cách tính năng bản đồ sử dụng vị trí’.”

**Phải đánh giá điều kiện xử lý trước khi truyền**. Một pop-up xuất hiện sau khi SDK đã gửi tọa độ không thể tự sửa tính hợp lệ của thao tác trước đó.

### 3.3. Sau khi dữ liệu được chia sẻ, trong trường hợp cần thiết

Có những hoạt động mà quy định hoặc bối cảnh yêu cầu **thông báo, xác nhận hoặc cung cấp lịch sử sau khi xử lý**; có thể qua thông báo trong ứng dụng, email, biên nhận hoặc phản hồi yêu cầu quyền.

Nhưng không mặc định **mọi** chia sẻ đều phải có thông báo thời gian thực. Một hệ thống gửi email mỗi lần log được chuyển tới nhà cung cấp giám sát có thể gây quá tải và làm che khuất chia sẻ thực sự đáng chú ý. Hãy xác định nghĩa vụ và mức minh bạch theo loại hoạt động.

### 3.4. Cách chọn cơ chế phù hợp

| Loại hoạt động | Cơ chế thông báo thường đáng cân nhắc | Điều không được suy ra |
| --- | --- | --- |
| Chia sẻ dự kiến để giao hàng | Tóm tắt ở checkout + trang chi tiết | Không cần email riêng cho từng API call chỉ vì có dữ liệu chuyển |
| Gửi email qua vendor | Notice mô tả nhóm/bên nhận và mục đích | Không thể coi mọi vendor có quyền tái sử dụng email |
| Thêm SDK quảng cáo | Thông tin nổi bật, điều kiện lựa chọn trước khi kích hoạt nếu áp dụng | Việc cài SDK không tự tạo quyền xử lý |
| Chuyển sang mục đích mới độc lập | Rà soát tính tương thích/căn cứ, notice mới và lựa chọn khi cần | Thông báo đơn thuần không đủ thay cho cơ sở xử lý |
| Cung cấp dữ liệu theo yêu cầu cơ quan có thẩm quyền | Đánh giá nhiệm vụ, luật, giới hạn và ngoại lệ thông báo | Không mặc định phải thông báo ngay nếu pháp luật hạn chế; cũng không mặc định miễn tất cả |
| Bên nhận thay đổi trong cùng nhóm đã giải thích | Xem lại tính chính xác/đầy đủ của notice và rủi ro thay đổi | Tên vendor mới không tự động là thay đổi mục đích, cũng không thể bỏ qua đánh giá |
| Chủ thể yêu cầu biết dữ liệu đã được chia sẻ với ai | Quy trình quyền truy cập/thông tin theo luật áp dụng | Không hứa cung cấp mọi bản ghi kỹ thuật hoặc danh tính ngoài phạm vi quyền |

## 4. Điều gì cần được giải thích?

Thông báo chia sẻ hữu ích phải kết nối **người nhận** với **dữ liệu** và **mục đích**, thay vì chỉ liệt kê logo đối tác.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Đơn vị chịu trách nhiệm | Ai tổ chức hoạt động chia sẻ và liên hệ ở đâu? | Nền tảng thương mại điện tử và kênh Privacy |
| Người/bên nhận | Tên hoặc nhóm bên nhận theo yêu cầu áp dụng | Đơn vị vận chuyển được phân công; provider gửi vé |
| Vai trò | Bên nhận xử lý theo chỉ dẫn hay mục đích độc lập? | Dịch vụ gửi email theo hợp đồng |
| Loại dữ liệu | Những trường gì được chuyển/truy cập? | Địa chỉ nhận, mã đơn, số liên lạc cần thiết |
| Mục đích | Tại sao người nhận cần dữ liệu? | Thực hiện giao hàng và xử lý tình trạng đơn |
| Cơ sở và điều kiện | Hoạt động dựa trên căn cứ/điều kiện nào? | Quyết định do Legal/Privacy đánh giá theo pháp luật áp dụng |
| Thời điểm/điều kiện | Khi nào luồng chia sẻ diễn ra? | Khi đơn được chuyển cho nhà vận chuyển |
| Thời hạn/tiêu chí | Bên nhận giữ đến khi nào, theo chính sách nào? | Trong thời gian thực hiện và xử lý các nghĩa vụ liên quan |
| Chia sẻ tiếp | Bên nhận có thể dùng nhà thầu phụ hoặc bên khác không? | Theo phạm vi hợp đồng, chính sách và nghĩa vụ liên quan |
| Địa bàn xử lý | Có chuyển hoặc cho truy cập từ nơi khác không? | Chỉ mô tả khi biết rõ và đáp ứng nghĩa vụ công bố |
| Quyền và lựa chọn | Người dùng xem, sửa, xóa, phản đối/rút đồng ý thế nào? | Trung tâm quyền riêng tư, hỗ trợ yêu cầu |
| Rủi ro đáng chú ý | Có theo dõi, suy luận hoặc công khai ngoài kỳ vọng? | SDK quảng cáo nhận ID thiết bị phục vụ đo/phân phối quảng cáo |

Không nhất thiết nhồi toàn bộ các nội dung vào một modal. Có thể dùng **layered notice**: lớp đầu tóm tắt điều quan trọng ở thời điểm người dùng cần hiểu, lớp chi tiết đầy đủ theo quy định, và thông báo theo ngữ cảnh cho xử lý mới đáng chú ý.

### 4.1. Tránh ngôn ngữ quá chung chung

| Câu không rõ | Cách diễn đạt có thể kiểm chứng hơn |
| --- | --- |
| “Chúng tôi chia sẻ dữ liệu với các đối tác đáng tin cậy.” | “Chúng tôi chuyển tên người nhận, địa chỉ và số liên hệ cần thiết cho đơn vị vận chuyển xử lý đơn hàng.” |
| “Có thể chuyển mọi dữ liệu để cải thiện dịch vụ.” | “Chúng tôi gửi số liệu tương tác được mô tả tại mục Phân tích để đo hiệu quả tính năng; thông tin về bên nhận và lựa chọn được trình bày ở đó.” |
| “Không chia sẻ với bên thứ ba.” | Nếu thực tế có nhà cung cấp xử lý, mô tả vai trò và nhóm bên nhận đúng với quy định thay vì hứa tuyệt đối |
| “Đọc chính sách để biết thêm.” | Liên kết đến đúng phần “Dữ liệu được chia sẻ với đơn vị vận chuyển” |
| “Chia sẻ trong thời gian cần thiết.” | Nêu tiêu chí/mốc lưu giữ đã được xác minh cho loại dữ liệu và mục đích liên quan |

**Không tự công bố tên bên nhận, thời hạn hoặc khẳng định pháp lý nếu chưa được xác minh**. Với thông báo thật, thông tin phải khớp hợp đồng, cấu hình hệ thống và data flow hiện hành.

## 5. Phân biệt công khai người nhận và sự cố rò rỉ dữ liệu

Có ba việc khác nhau:

1. **Privacy notice về chia sẻ dự kiến:** giải thích việc dữ liệu được chuyển cho những người nhận/mục đích hợp lệ như một phần của hoạt động bình thường.
2. **Thông báo thay đổi chia sẻ:** cập nhật khi một hoạt động, mục đích hoặc bên nhận thay đổi đến mức yêu cầu thông tin hoặc lựa chọn bổ sung.
3. **Thông báo vi phạm/sự cố dữ liệu:** xử lý tình huống dữ liệu bị truy cập, mất, tiết lộ hoặc sử dụng trái phép và các nghĩa vụ báo cáo/thông báo tương ứng.

**Một email “chúng tôi đã thay đơn vị vận chuyển” không phải thông báo vi phạm**, và một privacy notice chung không thay thế thủ tục ứng phó vi phạm. Ngưỡng thông báo, thời hạn và đối tượng nhận thông báo sự cố phụ thuộc luật áp dụng, đánh giá rủi ro và vai trò tổ chức.

Nếu cơ quan có thẩm quyền yêu cầu dữ liệu theo một thủ tục hợp lệ, vẫn cần đánh giá phạm vi, tính cần thiết, nghĩa vụ bảo mật và **các hạn chế thông báo theo luật**. Không mặc định công khai yêu cầu có thể làm ảnh hưởng điều tra, cũng không tự gắn nhãn “theo pháp luật” để miễn mọi đánh giá.

## 6. Mỗi hoạt động chia sẻ phải có owner và mục đích được duyệt

Một file export chứa dữ liệu khách hàng có thể được chuyển qua nhiều nhóm. Nếu không ai biết **ai đề xuất, ai phê duyệt và ai nhận**, hệ thống khó giải thích cho chủ thể dữ liệu và khó thực hiện yêu cầu quyền.

Trước khi tạo dữ liệu ra ngoài, cần:

1. **Owner mục đích** xác nhận dữ liệu nào cần chuyển và vì sao.
2. **Privacy/Legal** đánh giá cơ sở xử lý, vai trò các bên, thông báo và nghĩa vụ khác khi cần.
3. **Technical custodian** xác định trường, endpoint, nơi nhận, quyền truy cập, cách truyền và xóa.
4. **Security** đánh giá kiểm soát bảo mật, phân quyền, theo dõi và rủi ro.
5. **Vendor Management** xác minh hợp đồng, nhà thầu phụ, phạm vi xử lý và chuyển dữ liệu liên quan.
6. **Data Steward** duy trì danh mục người nhận, mục đích, notice/version và trạng thái review.

### 6.1. Mẫu sổ chia sẻ dữ liệu (sharing register)

| Field metadata | Ý nghĩa |
| --- | --- |
| `sharing_activity_id` | ID ổn định của một luồng chia sẻ |
| `data_categories` | Nhóm/trường dữ liệu cá nhân được truyền hoặc truy cập |
| `purpose_id` | Mục đích cụ thể đã được duyệt |
| `source_system` | Nguồn và nơi có thể phát sinh bản sao |
| `recipient_id` | Bên/nhóm nhận thực tế |
| `recipient_role` | Vai trò pháp lý được đánh giá, không suy từ tên gọi |
| `lawful_basis_reference` | Tham chiếu kết luận về cơ sở và điều kiện |
| `permitted_operations` | Trường được đọc, nhận, lưu, biến đổi hoặc dùng tiếp trong phạm vi nào |
| `transfer_location` | Địa bàn xử lý/chuyển liên quan nếu cần |
| `recipient_retention` | Thời hạn/tiêu chí và nghĩa vụ xóa/trả lại dữ liệu |
| `subprocessor_policy` | Nhà thầu phụ/chia sẻ tiếp và kiểm soát khi áp dụng |
| `accountable_owner` | Người chịu trách nhiệm nghiệp vụ |
| `notice_id` và `notice_version` | Thông báo nào giải thích chia sẻ này |
| `choice_requirement` | Cơ chế đồng ý/lựa chọn riêng nếu hoạt động cần |
| `approval_status` | DRAFT/APPROVED/SUSPENDED/RETIRED |
| `last_reviewed_at` | Bằng chứng và thời điểm rà soát |
| `rights_handling` | Cách phối hợp yêu cầu sửa/xóa/đình chỉ khi áp dụng |

Sổ chia sẻ không thay thế hợp đồng, bản đánh giá tác động hoặc record of processing activities khi được yêu cầu. Nó là **điểm kết nối giữa quyết định quản trị, dòng dữ liệu thực tế và thông báo được công bố**.

### 6.2. Mẫu YAML minh họa

```yaml
sharing_activity_id: order-to-delivery-provider
purpose_id: complete_assigned_delivery
source_system: order-service
recipient_id: approved-delivery-provider
recipient_role: reviewed-role-required
data_categories:
  - delivery_address
  - recipient_contact_phone_if_needed
  - order_delivery_reference
permitted_operations:
  - receive_assigned_delivery
  - contact_recipient_for_delivery
lawful_basis_reference: privacy-legal-review-required
recipient_retention: approved-delivery-retention-policy
onward_transfer: governed-by-reviewed-contract
accountable_owner: fulfillment-operations
technical_custodian: order-platform
notice_id: order-fulfillment-privacy
notice_version: reviewed-published-version
choice_requirement: determined-per-activity
approval_status: DRAFT
```

Đây là **cấu trúc mô phỏng chưa phê duyệt**. Các giá trị `reviewed-role-required` và `privacy-legal-review-required` cố ý thể hiện nội dung phải được đánh giá; không được xem `approved-delivery-provider` là tên đối tác thật hoặc coi file ví dụ đã chứng minh điều kiện pháp lý.

## 7. Bản đồ luồng: chia sẻ ở đâu thì cần minh bạch ở đó

```mermaid
flowchart TD
    CUSTOMER[Khách hàng] --> CHECKOUT[Biểu mẫu đặt hàng]
    CHECKOUT --> ORDER[Order API]
    ORDER --> DB[(Order DB)]
    ORDER --> DELIVERY[API đơn vị vận chuyển]
    ORDER --> EMAIL[Đối tác gửi email giao dịch]
    ORDER --> ANALYTICS[Pipeline báo cáo nội bộ]
    ORDER -.-> LOG[(Log / Tracing)]
    DB -.-> BACKUP[(Backup)]
    DELIVERY --> SUB[Nhà thầu phụ nếu được phép]
    INVENTORY[Sharing Register] -.-> DELIVERY
    INVENTORY -.-> EMAIL
    INVENTORY -.-> ANALYTICS
    INVENTORY -.-> SUB
    NOTICE[Privacy Notice / Layered Notice] -.-> INVENTORY
    RIGHTS[Quy trình quyền chủ thể] -.-> INVENTORY
```

Các đường liền là luồng ví dụ; đường nét đứt liên kết metadata/quản trị. Những câu hỏi kiểm tra:

- Nhà vận chuyển **được nhận những trường nào**, có cần toàn bộ địa chỉ và số điện thoại không?
- Đối tác gửi email **có nhận thêm dữ liệu hành vi hoặc lịch sử mua không**, hay chỉ cần nội dung thông báo?
- Pipeline phân tích chỉ cần thống kê số đơn theo vùng hay cần định danh cá nhân?
- Log/backup có chứa payload gửi đối tác không; quyền truy cập, thời hạn và xóa ra sao?
- Có nhà thầu phụ hoặc bên nhận tiếp chưa có trong sharing register không?
- Thông báo công bố có đúng với các nơi nhận **thực tế**, kể cả SDK chạy ở client?

**Một API nội bộ truyền dữ liệu nhưng không hiển thị trên sơ đồ chia sẻ có thể làm privacy notice lỗi thời**, ngay cả khi không có sự cố an ninh.

## 8. Ví dụ: giao đơn hàng và thay đổi đối tác vận chuyển

### 8.1. Chia sẻ dự kiến tại checkout

Nếu người mua cần địa chỉ để giao hàng, một thông báo ngắn có thể nêu:

> “Tên người nhận, địa chỉ giao hàng và số liên hệ cần thiết được chuyển cho đơn vị vận chuyển được phân công để giao đơn. Bạn có thể xem chi tiết về bên nhận, cách dùng dữ liệu, thời hạn và các quyền liên quan tại mục ‘Giao hàng và chia sẻ dữ liệu’.”

Nội dung này cần được đối chiếu với **dữ liệu thật sự chuyển**. Nếu đối tác còn nhận thông tin thanh toán hoặc quảng cáo, phải đánh giá và giải thích phạm vi khác; không thể chỉ cập nhật từ “cần thiết” là đủ.

### 8.2. Khi chuyển từ hãng vận chuyển A sang B

Các câu hỏi:

- B cùng thực hiện chức năng giao hàng đã công bố hay có thêm mục đích độc lập?
- B có lưu dữ liệu ở địa bàn khác, dùng nhà thầu phụ khác, giữ dài hơn hoặc thu thêm trường không?
- Notice đã mô tả nhóm đơn vị vận chuyển và yêu cầu nêu tên cụ thể đến mức nào?
- Có nghĩa vụ hoặc lợi ích minh bạch nào cần thông báo cập nhật không?
- Có cần thông tin người vận chuyển thực tế trên màn hình theo dõi đơn vì tính minh bạch vận hành không?
- Hồ sơ của A sẽ được xử lý như thế nào khi chấm dứt hợp đồng?

**Đổi vendor không tự động yêu cầu đồng ý lại**, nhưng cũng không được bỏ qua rà soát chỉ vì công việc có cùng tên. Kết luận phụ thuộc mục đích, điều kiện pháp lý, thay đổi thực chất và phạm vi thông báo đã công bố.

### 8.3. Thông báo trong giao diện theo dõi

Một màn hình theo dõi có thể hiển thị tên đơn vị giao nhận để khách biết ai xử lý đơn; đó là **minh bạch theo tác vụ**. Cần tránh làm lộ số điện thoại, dữ liệu nhân sự của tài xế hoặc mã truy cập nội bộ nếu không cần.

Không phải tất cả trường dữ liệu trao đổi giữa hai doanh nghiệp đều phải công khai trong response cho người mua; cách trình bày phù hợp là **giải thích những dữ liệu cá nhân của người mua được chia sẻ và quyền của họ**, không tiết lộ bí mật của bên khác.

## 9. Khi chia sẻ cho nhà cung cấp phân tích hoặc SDK

Ví dụ ứng dụng có SDK đo hành vi gửi `deviceId`, đường dẫn màn hình, timestamp và sự kiện mua hàng cho nhà cung cấp.

Đội sản phẩm có thể mô tả SDK là “thư viện kỹ thuật”, nhưng về thực tế:

- SDK có thể **tự gửi dữ liệu về máy chủ bên ngoài**.
- Một đường dẫn URL có thể chứa email hoặc mã hồ sơ nếu thiết kế không cẩn thận.
- Định danh thiết bị và tập sự kiện có thể liên kết đến người dùng.
- Nhà cung cấp có thể có **vai trò và quyền sử dụng riêng** cần kiểm tra.
- Công nghệ có thể chịu điều kiện về đồng ý/lựa chọn hoặc nghĩa vụ minh bạch khác tùy luật.

**Thông báo phù hợp không chỉ là thêm tên SDK vào danh sách đối tác.** Cần xác định mục đích đo lường cụ thể, dữ liệu tối thiểu, thời điểm kích hoạt, căn cứ, quyền lựa chọn và khả năng thực thi sau khi người dùng thay đổi lựa chọn.

### 9.1. Đừng gửi nguyên đối tượng người dùng

**Phản ví dụ:**

```java
// Không nên đẩy entity chứa mọi PII sang analytics.
analyticsClient.track("ORDER_COMPLETED", orderEntity);
```

Có thể chỉ cần một event tổng hợp:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

public record DailyOrderMetric(
    String cityCode,
    LocalDate day,
    long orderCount,
    BigDecimal totalAmount
) {}
```

Việc dùng số liệu tổng hợp giúp giảm chia sẻ định danh nhưng **không tự bảo đảm vô danh trong mọi hoàn cảnh**, đặc biệt nhóm dữ liệu nhỏ có thể bị suy ra. Mục đích và bên nhận vẫn phải được rà soát.

## 10. Chia sẻ liên cơ quan, dữ liệu nhạy cảm và yêu cầu pháp lý

Một số lĩnh vực như y tế, giáo dục, dịch vụ công và tài chính có nhu cầu phối hợp dữ liệu nhưng cũng có rủi ro cao về mất quyền kiểm soát hoặc suy luận nhạy cảm.

Ví dụ dữ liệu người bệnh được chuyển từ bệnh viện đến phòng xét nghiệm. Người dùng cần hiểu ai nhận dữ liệu, phục vụ dịch vụ gì và cách kiểm soát thông tin sức khỏe. Tuy nhiên, việc thông báo và căn cứ xử lý có thể chịu yêu cầu/ngoại lệ chuyên ngành, không thể sao chép một mẫu “đồng ý chuyển dữ liệu” cho mọi tình huống.

### 10.1. Trường hợp cơ quan có thẩm quyền yêu cầu

Quy trình cần phân biệt:

1. **Yêu cầu có cơ sở và thẩm quyền:** xem tính hợp lệ, phạm vi, đối tượng, thủ tục và ngoại lệ.
2. **Dữ liệu thật sự phải/được cung cấp:** tránh xuất nhiều hơn phạm vi.
3. **Quyền và thông báo:** xác định nghĩa vụ, thời điểm và bất kỳ hạn chế thông tin nào theo luật.
4. **Bảo mật và chứng cứ:** truyền an toàn, kiểm soát người nhận, lưu log tối thiểu.
5. **Rà soát định kỳ:** hoạt động cung cấp kéo dài cần giới hạn và đánh giá lại.

Không được khẳng định “mọi yêu cầu đều phải báo ngay cho chủ thể” hoặc “cơ quan yêu cầu thì không bao giờ phải thông báo”. Các kết luận phụ thuộc luật, tính chất thủ tục và các giới hạn hợp lệ.

### 10.2. Với dữ liệu nhạy cảm hoặc trẻ em

Nếu dữ liệu được chia sẻ có thể bao gồm sức khỏe, sinh trắc học, dữ liệu trẻ em hoặc nhóm dữ liệu đặc biệt theo luật áp dụng, cần đánh giá:

- Điều kiện xử lý bổ sung và giới hạn người nhận.
- Ngôn ngữ thông báo phù hợp với chủ thể/người đại diện khi áp dụng.
- Tính cần thiết theo trường, giảm độ chi tiết hoặc dùng xác nhận thay vì bản gốc.
- Nguy cơ gây hại nếu thông tin bị công khai, ghép hồ sơ hoặc dùng sai.
- Có phải thực hiện PIA/DPIA hoặc cơ chế đánh giá tương ứng không.

Một thông báo dài không thay thế điều kiện bảo vệ đặc biệt.

## 11. Chia sẻ xuyên biên giới: minh bạch đi cùng kiểm soát chuyển dữ liệu

Việc một nhà cung cấp có tên miền `.com` không tự chứng minh dữ liệu đang được chuyển ra nước ngoài; ngược lại, server nội địa cũng không loại trừ khả năng nhân sự/đơn vị ở quốc gia khác truy cập hoặc xử lý từ xa.

Cần bản đồ về:

- Nơi dữ liệu được lưu, nơi xử lý thực tế và địa bàn của bên nhận/nhà thầu phụ.
- Vai trò của các bên và ai quyết định mục đích.
- Điều kiện chuyển dữ liệu, hợp đồng và biện pháp theo luật áp dụng.
- Các quốc gia/nhóm địa bàn hoặc thông tin khác phải cung cấp cho chủ thể theo quy định.
- Quy trình thay đổi khi bên nhận mở vùng xử lý hoặc thêm nhà thầu phụ.
- Quy trình trả lại/xóa và kiểm soát yêu cầu quyền của chủ thể.

Không ghi chung “Dữ liệu của bạn có thể được gửi đến bất kỳ quốc gia nào” để thay cho việc kiểm kê luồng thực tế và xác định nghĩa vụ. Đồng thời, không hứa “Dữ liệu không bao giờ rời Việt Nam” nếu chưa xác minh luồng support, backup, logging và truy cập từ bên ngoài.

**Lưu ý pháp lý:** Quy định chuyển dữ liệu có thể thay đổi theo quốc gia, thời điểm, vai trò và ngành; bài học trình bày phương pháp, không khẳng định một cơ chế chuyển cụ thể luôn đủ hoặc luôn bắt buộc.

## 12. Thiết kế thông báo nhiều lớp cho việc chia sẻ

Layered notice giúp giải thích việc chia sẻ ở độ chi tiết phù hợp mà không nhồi hợp đồng và danh mục hệ thống vào một câu tại checkout.

### 12.1. Lớp đầu ở đúng ngữ cảnh

Trên màn hình:

> “Khi bạn đặt giao hàng, chúng tôi chia sẻ tên, địa chỉ nhận và thông tin liên hệ cần thiết với đơn vị vận chuyển được phân công.”

Ngay bên cạnh:

> “Xem bên nhận và cách chúng tôi bảo vệ dữ liệu giao hàng.”

Nếu có mục đích quảng cáo độc lập hoặc theo dõi vị trí nền, nó có thể cần thông báo nổi bật riêng trước khi xử lý, không bị giấu dưới đoạn về giao hàng.

### 12.2. Lớp chi tiết

Trang chi tiết nên có các phần dễ tìm:

- **Chúng tôi chia sẻ với ai?** Nhóm và tên bên nhận khi phải hoặc cần công bố.
- **Dữ liệu nào?** Loại trường cho từng mục đích, không chỉ “thông tin bạn cung cấp”.
- **Vì sao và theo điều kiện nào?** Mục đích, căn cứ và hạn chế xử lý.
- **Những nơi dữ liệu có thể được xử lý?** Địa bàn, nhà thầu phụ và điều kiện liên quan.
- **Giữ đến khi nào?** Tiêu chí/hạn lưu, cách xóa và ngoại lệ hợp lệ.
- **Quyền của bạn?** Kênh truy cập, sửa, xóa, quản lý lựa chọn và phản đối khi áp dụng.
- **Thay đổi bên nhận?** Chính sách cập nhật và kênh thông báo.

Các đề mục phải dẫn tới nội dung thật, không để placeholder hoặc liên kết không hoạt động.

### 12.3. Thông báo đúng thời điểm khi bật tính năng mới

Ví dụ ứng dụng đưa ra tính năng “Đề xuất cửa hàng gần bạn” cần vị trí:

> “Nếu bật tính năng này, ứng dụng sẽ gửi vị trí gần đúng cho nhà cung cấp bản đồ để tìm điểm gần nhất. Bạn có thể tiếp tục mà không bật định vị; xem chi tiết cách dữ liệu vị trí được xử lý.”

Nếu thực tế dịch vụ **bắt buộc** dùng vị trí chính xác hoặc người dùng không thể tiếp tục, phải mô tả đúng; không hứa lựa chọn không tồn tại. Với các xử lý dựa trên đồng ý hoặc quyền truy cập thiết bị, cần có **cơ chế điều khiển thực sự**, không chỉ dòng thông báo.

## 13. Java/Spring Boot: ngăn chia sẻ khi thiếu quy tắc được phê duyệt

Một kỹ sư không thể chứng minh căn cứ pháp lý chỉ bằng annotation. Tuy nhiên, ứng dụng có thể **gắn mục đích và bên nhận vào data contract**, kiểm tra trạng thái phê duyệt và chỉ truyền các trường đã được đánh giá.

### 13.1. Policy model cho một luồng chia sẻ

```java
import java.time.Instant;
import java.util.Set;

public record SharingPolicy(
    String sharingActivityId,
    String purposeId,
    String recipientId,
    Set<String> allowedFieldNames,
    String noticeId,
    String publishedNoticeVersion,
    String lawfulBasisReviewReference,
    Instant approvedAt,
    boolean active
) {}
```

Tên trường `lawfulBasisReviewReference` là **tham chiếu tới đánh giá đã có**, không phải một giá trị tùy chọn để lập trình viên tự khai “OK”. `approvedAt` cũng không chứng minh đủ nghĩa vụ nếu metadata hoặc tình huống đã thay đổi.

Các giá trị `allowedFieldNames` chỉ là một lớp phòng thủ; backend vẫn cần DTO hoặc projection thực tế, xác thực/phân quyền, kiểm tra sở hữu đơn hàng, kiểm soát hợp đồng và các điều kiện xử lý khác.

### 13.2. DTO chỉ chứa dữ liệu giao hàng được phê duyệt

```java
public record DeliveryRecipient(
    String fullName,
    String deliveryAddress,
    String contactPhone
) {}

public record DeliveryHandoff(
    String deliveryReference,
    DeliveryRecipient recipient
) {}
```

Đây là payload minh họa khi thông tin liên hệ đầy đủ **thực sự cần** cho giao hàng. Nếu bên vận chuyển có phương thức liên lạc ẩn số hoặc chỉ cần vùng giao, nên cân nhắc giảm mức dữ liệu. Không đưa `customerEmail`, `paymentCard`, `riskScore` hay `supportNotes` vào DTO theo thói quen.

### 13.3. Guard kiểm tra hoạt động có rule được duyệt

```java
public final class SharingPolicyGuard {
    private final SharingPolicyCatalog catalog;

    public SharingPolicyGuard(SharingPolicyCatalog catalog) {
        this.catalog = catalog;
    }

    public SharingPolicy requireApproved(
            String sharingActivityId,
            String expectedPurpose,
            String expectedRecipient
    ) {
        SharingPolicy rule = catalog.current(sharingActivityId)
            .orElseThrow(() -> new IllegalStateException(
                "No approved sharing policy"));

        if (!rule.active()
                || rule.approvedAt() == null
                || !rule.purposeId().equals(expectedPurpose)
                || !rule.recipientId().equals(expectedRecipient)
                || rule.lawfulBasisReviewReference().isBlank()) {
            throw new IllegalStateException(
                "Sharing activity is not approved for this scope");
        }

        return rule;
    }
}
```

`SharingPolicyCatalog` là giao diện ứng dụng giả định; guard không thể tự xác định hiệu lực pháp lý, người nhận có thực sự dùng đúng mục đích hoặc notice đã hiển thị phù hợp. Cần cập nhật policy khi pháp luật, hợp đồng, mục đích hoặc sơ đồ dữ liệu thay đổi.

### 13.4. Service chuyển đúng trường cho đối tác

```java
public final class DeliverySharingService {
    private final SharingPolicyGuard guard;
    private final DeliveryReadRepository repository;
    private final DeliveryProviderClient provider;
    private final SharingAuditWriter audit;

    public DeliverySharingService(
            SharingPolicyGuard guard,
            DeliveryReadRepository repository,
            DeliveryProviderClient provider,
            SharingAuditWriter audit) {
        this.guard = guard;
        this.repository = repository;
        this.provider = provider;
        this.audit = audit;
    }

    public void handoffAssignedDelivery(
            String deliveryReference,
            String authenticatedTenantId,
            String providerId) {

        var policy = guard.requireApproved(
            "order-to-delivery-provider",
            "complete_assigned_delivery",
            providerId);

        var delivery = repository.findAuthorizedForHandoff(
                deliveryReference, authenticatedTenantId)
            .orElseThrow(DeliveryNotFoundException::new);

        DeliveryHandoff payload = new DeliveryHandoff(
            delivery.reference(),
            new DeliveryRecipient(
                delivery.recipientName(),
                delivery.address(),
                delivery.contactPhone()));

        provider.send(providerId, payload);
        audit.recordMinimalEvent(policy.sharingActivityId(),
                delivery.reference(), providerId, "HANDED_OFF");
    }
}
```

Các kiểu repository/client/audit/exception là giả định để học. Ứng dụng sản xuất cần xử lý thêm:

- Ràng buộc **provider đúng đơn được phân công**; không chỉ tin `providerId` từ client.
- Quyền tenant, đối tượng, trạng thái đơn và mục đích, kể cả việc chia sẻ lặp.
- Giao tiếp có xác thực hai phía hoặc cơ chế bảo mật thích hợp, giới hạn timeout/retry.
- Không log payload đầy đủ, token hoặc PII không cần thiết.
- Outbox/job bền vững nếu cần đảm bảo giao hàng khi có lỗi; tránh đồng bộ sai trạng thái hoặc gửi trùng nguy hiểm.
- Cơ chế kiểm soát `allowedFieldNames` phải khớp DTO, schema và kiểm thử; trong ví dụ guard chưa kiểm tra từng field động.
- Kiểm tra việc truyền tiếp và retention của nhà cung cấp qua quy trình và hợp đồng phù hợp.

**Thành công của API call không tự chứng minh người dùng đã được thông báo đầy đủ**, và cũng không chứng minh nhà cung cấp tuân thủ mọi điều kiện. Cần kiểm tra phối hợp của notice registry, sharing register, data contract và thực tế.

## 14. Có phải gửi thông báo riêng mỗi khi chia sẻ xảy ra?

Câu trả lời không thể là “luôn phải” hoặc “không bao giờ”. Cần xác định **loại hoạt động, luật áp dụng, sự thay đổi, kỳ vọng người dùng, tính nhạy cảm và hình thức đã thông báo trước**.

Một cách phân nhóm vận hành:

| Cấp độ | Ví dụ | Biện pháp thông tin phù hợp để xem xét |
| --- | --- | --- |
| **Chia sẻ thường lệ, đã mô tả rõ** | API giao hàng cho đối tác đã được phê duyệt | Privacy notice tại checkout và chi tiết bên nhận; có thể hiển thị thông tin đơn vị giao trong hành trình |
| **Đổi nhà cung cấp trong cùng chức năng** | Thay nền tảng gửi email | Rà soát notice/recipient, hợp đồng, nơi xử lý; cập nhật theo mức thay đổi và luật |
| **Mở người nhận/mục đích đáng kể** | Bắt đầu chia sẻ dữ liệu mua hàng cho bên quảng cáo | Đánh giá mục đích/cơ sở, thông tin nổi bật và lựa chọn phù hợp trước khi xử lý |
| **Chia sẻ rủi ro cao hoặc bất ngờ** | Gửi dữ liệu sức khỏe sang đơn vị mới phục vụ phân tích độc lập | Xem điều kiện riêng, tác động, quyền, thông báo và PIA/DPIA |
| **Công khai dữ liệu** | Đưa hồ sơ có định danh lên website công khai | Xác minh nghĩa vụ/căn cứ, giới hạn trường, cảnh báo tác động và thông báo theo yêu cầu |
| **Yêu cầu có hạn chế thông báo** | Yêu cầu của cơ quan có thẩm quyền trong trường hợp pháp luật quy định | Legal xác định phạm vi, điều kiện, thời điểm và ngoại lệ |
| **Sự cố rò rỉ** | Tài liệu khách hàng lộ cho bên không được phép | Quy trình ứng phó và nghĩa vụ thông báo sự cố riêng, không trộn với chia sẻ thường lệ |

Hệ thống có thể bổ sung **lịch sử chia sẻ trong tài khoản** khi hữu ích và phù hợp, nhưng phải kiểm soát thông tin nhạy cảm và chi phí dữ liệu của lịch sử đó. Không nên gửi thông báo trùng lặp gây mệt mỏi và khiến các thay đổi đáng chú ý bị bỏ qua.

## 15. Thiết kế workflow thông báo khi có thay đổi chia sẻ

Không nên để một commit thêm SDK hoặc endpoint mới tự động gửi dữ liệu rồi đến ngày audit mới cập nhật thông báo.

```mermaid
flowchart TD
    CHANGE[Đề xuất chia sẻ / đổi người nhận / mục đích] --> DISCOVER[Kiểm kê fields, nguồn, bên nhận, địa bàn]
    DISCOVER --> ASSESS[Owner + Privacy/Legal đánh giá căn cứ và cần thiết]
    ASSESS --> DECIDE{Điều kiện xử lý và chia sẻ đã đáp ứng?}
    DECIDE -->|Không / chưa rõ| STOP[Dừng mở luồng, thiết kế lại hoặc bổ sung đánh giá]
    DECIDE -->|Có| NOTICE{Cần sửa notice / thông báo cụ thể / lựa chọn?}
    NOTICE -->|Có| UPDATE[Soạn, duyệt, công bố đúng kênh/thời điểm]
    NOTICE -->|Không| RECORD[Ghi nhận lý do và phạm vi thông báo hiện có]
    UPDATE --> CONTROL[Kiểm tra điều kiện lựa chọn khi áp dụng]
    RECORD --> CONTROL
    CONTROL --> CONTRACT[Chốt sharing policy, contract và allowlist]
    CONTRACT --> TEST[Kiểm thử mạng/API và bên nhận thực tế]
    TEST --> ENABLE[Bật luồng chia sẻ có kiểm soát]
    ENABLE --> MONITOR[Theo dõi, rà soát thay đổi và quyền]
```

Lưu đồ chỉ thể hiện **đường kiểm soát tổng quát**. Trong dự án thật, thông báo có thể phải xuất hiện trước thời điểm thu dữ liệu hoặc theo những thời hạn riêng. Không dùng nhánh “đã thông báo” thay cho quyết định **căn cứ xử lý hợp lệ**.

### 15.1. Khi cần gửi email/in-app về thay đổi

Nếu việc thay đổi thật sự cần thông báo cá nhân theo quy định hoặc quyết định rủi ro:

1. Xác định **ai bị ảnh hưởng** từ data flow/recipient map, không xuất toàn bộ danh sách tùy tiện.
2. Soạn nội dung trung thực: thay đổi gì, dữ liệu nào, bên nào, khi nào, quyền/lựa chọn nào.
3. Phê duyệt **phiên bản nội dung, locale, kênh và thời điểm**.
4. Ghi job thông báo qua **transactional outbox** hoặc quy trình bền vững nếu phù hợp.
5. Gửi đúng người, tránh tiết lộ PII trong tiêu đề email/URL/log; không CC danh sách cá nhân.
6. Theo dõi trạng thái gửi, lỗi, người yêu cầu hỗ trợ và các trường hợp không liên hệ được.
7. Kiểm tra luồng chia sẻ **chỉ bật khi điều kiện xử lý thực sự đã đáp ứng**, không chỉ khi job thông báo đã xếp hàng.

**Báo “đã thông báo” ngay khi tạo job** có thể gây sai lệch. Phải phân biệt nội dung đã duyệt, đã xuất bản, đã gửi, đã nhận xác nhận kỹ thuật và đã được người dùng lựa chọn khi cần.

### 15.2. Ví dụ payload công việc thông báo

```json
{
  "noticeEventId": "55555555-5555-4555-8555-555555555555",
  "subjectReference": "opaque-subject-ref",
  "sharingActivityId": "delivery-recipient-change",
  "noticeVersion": "sharing-update-2026-11",
  "locale": "vi",
  "deliveryChannel": "IN_APP",
  "effectiveAt": "2026-12-10T00:00:00Z"
}
```

Đây là dữ liệu minh họa. Mã tham chiếu chủ thể vẫn có thể là dữ liệu cá nhân. Payload chỉ chứa metadata cần thiết; **không đính kèm toàn bộ hồ sơ** vào thông điệp broker. Thời điểm hiệu lực phải phản ánh quyết định thực tế và nghĩa vụ thông báo theo luật, không tự lấy ngày ví dụ để triển khai.

## 16. Bằng chứng chia sẻ khác với bằng chứng thông báo

Một hệ thống có thể ghi hai loại thông tin, nhưng không nên trộn:

**Bằng chứng thông báo** có thể gồm: `notice_id`, `version`, kênh, trạng thái xuất bản/gửi, thời điểm, mục đích và tham chiếu người nhận khi thật sự cần.

**Bằng chứng chia sẻ** có thể gồm: `sharing_activity_id`, ID bên nhận, ID hoạt động/đơn, tập trường hoặc phiên bản contract, thời điểm, kết quả truyền và audit reference.

Không nhất thiết ghi đủ **toàn bộ payload gốc**. Nếu có luật hoặc nghiệp vụ yêu cầu giữ dữ liệu chứng cứ, cần phê duyệt phạm vi, quyền truy cập, hạn lưu và cơ chế xóa phù hợp.

### 16.1. Schema SQL minh họa

```sql
CREATE TABLE sharing_activity (
    sharing_activity_id TEXT PRIMARY KEY,
    purpose_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL,
    accountable_owner TEXT NOT NULL,
    notice_id TEXT NOT NULL,
    notice_version TEXT NOT NULL,
    approval_status TEXT NOT NULL CHECK (
        approval_status IN ('DRAFT','APPROVED','SUSPENDED','RETIRED')
    )
);

CREATE TABLE sharing_event (
    sharing_event_id UUID PRIMARY KEY,
    sharing_activity_id TEXT NOT NULL
        REFERENCES sharing_activity(sharing_activity_id),
    subject_reference TEXT,
    recipient_id TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    delivery_status TEXT NOT NULL
);

CREATE TABLE notice_delivery_event (
    notice_event_id UUID PRIMARY KEY,
    notice_id TEXT NOT NULL,
    notice_version TEXT NOT NULL,
    subject_reference TEXT,
    delivery_channel TEXT NOT NULL,
    delivery_status TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
);
```

Schema trên giản lược. Trong sản xuất cần:

- Xác định **khóa idempotency** và cơ chế đồng thời khi retry.
- Tránh nhập thông tin nhạy cảm vào cột `subject_reference` nếu không cần.
- Phân quyền audit, quản lý bản ghi nhiều tenant, chỉ mục, mã hóa và kiểm soát thao tác bulk export.
- Retention khác nhau cho **sharing event**, **notice event** và **dữ liệu kinh doanh**.
- Liên kết tới dữ liệu nguồn và bản sao đủ để xử lý quyền khi có yêu cầu.
- Kiểm soát tính nhất quán khi thay notice/contract, không giả định một trường `notice_version` đảm bảo đã hiển thị.

### 16.2. Truy vấn rà soát luồng chưa có thông báo được duyệt

Ví dụ nếu quản trị thêm trạng thái của notice tại bảng khác:

```sql
-- Truy vấn minh họa; notice_registry là bảng quản trị giả định.
SELECT s.sharing_activity_id, s.purpose_id, s.recipient_id
FROM sharing_activity s
LEFT JOIN notice_registry n
  ON n.notice_id = s.notice_id
 AND n.version = s.notice_version
 AND n.status = 'PUBLISHED'
WHERE s.approval_status = 'APPROVED'
  AND n.notice_id IS NULL;
```

Kết quả phát hiện **chênh lệch metadata**, chưa chứng minh hoạt động vi phạm pháp luật. Một notice có thể chưa cần thông báo mới vì đối tượng đã được thông tin qua cách khác phù hợp; cần đánh giá thực tế và cấu trúc catalog. Ngược lại, sự hiện diện của notice registry **không chứng minh** thông tin đã được truyền đúng thời điểm cho chủ thể.

## 17. Thực thi quyền của chủ thể khi đã có nhiều bên nhận

Khi người dùng muốn biết thông tin của họ được chia sẻ với ai, hoặc yêu cầu sửa/xóa dữ liệu, tổ chức phải có khả năng **truy vết các luồng và phối hợp người nhận** theo quy định áp dụng.

Một quy trình điển hình:

1. Tiếp nhận yêu cầu qua kênh đã công bố, xác minh danh tính với mức tương xứng.
2. Dựa trên `subject_id`/hồ sơ và data inventory, xác định những hoạt động và bên nhận liên quan.
3. Xem phạm vi quyền cụ thể: truy cập/thông tin, sửa, xóa, phản đối, hạn chế xử lý, rút đồng ý khi áp dụng.
4. Phân biệt dữ liệu giữ theo mục đích còn hợp lệ, nghĩa vụ pháp lý hoặc ngoại lệ; không yêu cầu các bên xóa bừa dữ liệu phải bảo toàn.
5. Gửi hướng dẫn và yêu cầu phù hợp tới custodian, processor và bên nhận theo vai trò và nghĩa vụ; theo dõi xác nhận.
6. Kiểm tra cache, queue, log, analytics, bản sao, nhà thầu phụ và backup trong phạm vi cần thiết.
7. Phản hồi trung thực kết quả và ngoại lệ theo thời hạn/quy định thực tế.

Không nên trả lời “chúng tôi không chia sẻ dữ liệu” chỉ vì CRM chính không có export log; dữ liệu có thể đã đi qua SDK, API gateway hoặc bên vận chuyển.

### 17.1. Khi có quyền biết người nhận

Trong những khuôn khổ như GDPR, quyền truy cập có thể bao gồm thông tin về **người nhận hoặc nhóm người nhận** theo quy định; yêu cầu và mức chi tiết cụ thể cần đối chiếu luật và thực tiễn áp dụng. Không tự hứa rằng người dùng luôn được nhận toàn bộ log kỹ thuật, tên cá nhân nhân viên, khóa nội bộ hoặc dữ liệu của người khác.

Cần chuẩn bị **câu trả lời dễ hiểu** về các mục đích, bên nhận và khoảng thời gian liên quan, đồng thời bảo vệ thông tin mật và quyền của người khác theo quy định.

### 17.2. Chỉnh sửa và xóa khi dữ liệu đã được chuyển

Một địa chỉ giao hàng bị sửa trong lúc đơn chưa hoàn tất có thể cần thông báo cho nhà vận chuyển được phân công. Nếu dữ liệu bản tin đã được chuyển cho nhà cung cấp gửi thư, việc rút đồng ý hoặc yêu cầu xóa cần phản ánh đúng ở hệ thống của họ.

**Thông báo cho bên nhận về việc chỉnh sửa/xóa** và **thông báo cho chủ thể về việc chia sẻ** là hai luồng khác nhau, dù có liên quan. Vai trò của từng bên và yêu cầu cụ thể phụ thuộc pháp luật và hợp đồng; không suy ra rằng một webhook thành công đã hoàn tất mọi nghĩa vụ.

## 18. Giới hạn mục đích và minimization trước khi chia sẻ

Minh bạch không làm biến mất nguyên tắc **chỉ chia sẻ dữ liệu cần thiết**.

Ví dụ chức năng thống kê hiệu quả giao hàng theo thành phố chỉ cần `cityCode`, `month`, `deliveryCount`, `lateDeliveryCount`. Việc chuyển cho một đối tác BI toàn bộ tên, email, số điện thoại, địa chỉ và lịch sử mua có thể vượt nhu cầu đã mô tả.

### 18.1. Các biện pháp giảm dữ liệu

| Biện pháp | Khi nào hữu ích | Giới hạn cần hiểu |
| --- | --- | --- |
| **Projection/DTO** | API bên nhận chỉ cần vài trường | Vẫn phải kiểm tra quyền hàng/tài nguyên |
| **Allowlist** | Nhiều consumer hoặc schema hay thay đổi | Phải được kiểm soát phía server, không tin `fields` do client gửi |
| **Tổng hợp** | Báo cáo số lượng, tỷ lệ theo nhóm | Nhóm nhỏ vẫn có nguy cơ suy luận |
| **Giảm độ chính xác** | Chỉ cần quận/tỉnh thay GPS hoặc địa chỉ chi tiết | Có thể vẫn liên kết tới cá nhân khi ghép dữ liệu |
| **Tokenization/pseudonymization** | Bên nhận không cần định danh trực tiếp | Dữ liệu bí danh hóa không mặc nhiên là ẩn danh |
| **Truy vấn theo yêu cầu** | Đối tác chỉ cần xác minh một trạng thái | Cần authz, giới hạn tần suất và audit, tránh scraping |
| **TTL/retention theo mục đích** | Bên nhận chỉ cần dữ liệu đến khi hoàn tất nhiệm vụ | Phải có quy trình xóa/kiểm chứng thực tế |
| **Giới hạn truy cập theo đơn** | Nhà vận chuyển chỉ làm đơn đã phân công | Role chung không đủ; cần đối tượng và trạng thái |

**Privacy by Design ưu tiên loại bỏ việc chia sẻ không cần thiết trước khi phụ thuộc vào encryption, NDA hoặc thông báo thật dài.**

## 19. Bên nhận lưu dữ liệu bao lâu và chia sẻ tiếp cho ai?

Khi dữ liệu sang bên nhận khác, chủ thể có thể quan tâm liệu dữ liệu đã được chuyển có còn được sử dụng sau khi dịch vụ chính kết thúc.

Các biện pháp cần xác định:

- **Giới hạn mục đích và sử dụng tiếp:** bên nhận có được dùng dữ liệu để huấn luyện mô hình, tiếp thị, bán lại hay không? Nếu không được, phải thể hiện trong quyền/hợp đồng và kiểm soát.
- **Thời hạn lưu:** mốc tính hạn theo công việc, nghĩa vụ và chính sách; không nói “đến khi cần” nếu có thể xác định tiêu chí cụ thể hơn.
- **Nhà thầu phụ:** quy tắc được phép sử dụng, vị trí, phạm vi, trách nhiệm và cách cập nhật khi thay đổi.
- **Kết thúc hợp đồng:** trả lại/xóa hoặc bảo toàn theo nghĩa vụ hợp lệ, có bằng chứng.
- **Xử lý quyền và sự cố:** thời hạn/đầu mối phối hợp, phạm vi cần phản hồi.
- **Backup/archive:** chính sách vòng đời và kiểm soát tránh khôi phục rồi xử lý dữ liệu đã hết mục đích.

Tổ chức không nên hứa rằng dữ liệu ở bên nhận đã bị xóa nếu chỉ mới gửi một yêu cầu mà chưa có cơ chế xác nhận phù hợp.

**Chia sẻ tiếp (onward transfer)** không chỉ là bài toán hợp đồng. Nó cũng có thể thay đổi thông tin phải giải thích cho chủ thể, phạm vi xử lý và rủi ro được đánh giá.

## 20. Khi thay đổi mục đích hoặc công nghệ

Một số thay đổi dễ làm thông báo mất hiệu lực:

- Tích hợp SDK đo hành vi tự động nhận thêm `deviceId`, `emailHash` hoặc URL có token.
- Thêm API bulk export cho đối tác.
- Chuyển dữ liệu giao hàng cho nhà cung cấp tối ưu quảng cáo.
- Thêm nhà thầu phụ truy cập dữ liệu từ quốc gia khác.
- Ghép dữ liệu hỗ trợ với lịch sử thanh toán để chấm điểm rủi ro khách hàng.
- Dùng ticket hỗ trợ để huấn luyện mô hình bên ngoài.
- Công khai danh sách cá nhân phục vụ báo cáo hoạt động.

**Không phải thay đổi nào cũng cần cùng một loại thông báo**, nhưng mỗi thay đổi phải đi qua bước đánh giá xem nó có tác động tới căn cứ, mục đích, trường, người nhận, thời điểm xử lý, quyền và cách giải thích hay không.

### 20.1. Tiêu chí chấp nhận trong PR/thiết kế

- `sharing_activity_id` có tồn tại và còn được duyệt?
- Owner và bộ phận Privacy/Legal đã xác nhận điều kiện cần thiết?
- Dữ liệu/field mới đã có giải trình và phương án giảm chi tiết?
- Vai trò bên nhận, mục đích và onward transfer có được kiểm tra?
- Privacy notice/lớp thông tin theo ngữ cảnh đã phản ánh xử lý thực tế chưa?
- Nếu cần lựa chọn/đồng ý, luồng mới đã được chặn cho đến khi đủ điều kiện?
- Data contract, authz, rate limit, audit log và retention có được kiểm thử?
- Có tác động rủi ro cao cần PIA/DPIA hoặc đánh giá khác?
- Khi bên nhận/luồng bị tắt, có kế hoạch xử lý dữ liệu còn tồn tại không?

## 21. Kiểm thử: thông báo nói gì và hệ thống thực sự gửi gì?

### 21.1. Đối chiếu dựa trên kịch bản

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Đặt đơn và giao cho đối tác đã được duyệt | Chỉ chuyển trường cần cho đơn đó; notice mô tả đúng mục đích/nhóm bên nhận |
| Khách khác thử đoán `orderId` | Không lấy được thông tin giao hàng của người khác |
| Vendor mới được cấu hình | Không mở tự động nếu chưa có đánh giá/điều kiện cần thiết |
| Thêm trường `internalRiskScore` vào entity | Payload vận chuyển không tự lộ trường đó |
| Người dùng không chọn mục đích tiếp thị tùy chọn | SDK/pipeline phụ thuộc đồng ý không được gửi dữ liệu |
| Nhà cung cấp có subprocessor mới | Có quy trình xem xét hợp đồng, thông tin phải cập nhật và quyền |
| Đổi vùng lưu/truy cập | Đánh giá điều kiện chuyển dữ liệu và nội dung công bố |
| Người dùng yêu cầu biết nơi nhận dữ liệu | Có thể tra cứu từ danh mục/luồng, phản hồi theo quyền áp dụng |
| Người dùng sửa địa chỉ lúc đơn chưa giao | Luồng đồng bộ bên nhận được xác minh theo phạm vi |
| Xóa tài khoản khi còn chứng từ bắt buộc | Xóa/giới hạn đúng loại, giải thích ngoại lệ phù hợp |
| Job thông báo bị lỗi | Có retry/cảnh báo; không đánh đồng “đã xếp hàng” với “đã gửi” |
| Sự cố tiết lộ trái phép | Kích hoạt quy trình sự cố riêng, không dùng notice thường kỳ làm thay thế |

### 21.2. Exact-field test với Java/JUnit

Để giảm nguy cơ mở rộng payload ngoài mục đích, có thể test danh sách trường JSON:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

class DeliveryHandoffTest {

    @Test
    void containsOnlyApprovedFields() throws Exception {
        var handoff = new DeliveryHandoff(
            "delivery-001",
            new DeliveryRecipient(
                "Người nhận", "Địa chỉ giao", "+84xxxxxxxxx"));

        var root = new ObjectMapper().readTree(
            new ObjectMapper().writeValueAsString(handoff));

        Set<String> topFields = new HashSet<>();
        root.fieldNames().forEachRemaining(topFields::add);
        assertEquals(Set.of("deliveryReference", "recipient"),
                     topFields);

        Set<String> recipientFields = new HashSet<>();
        root.get("recipient").fieldNames()
            .forEachRemaining(recipientFields::add);
        assertEquals(Set.of("fullName", "deliveryAddress", "contactPhone"),
                     recipientFields);
    }
}
```

Bài test minh họa **đúng số trường trong DTO**, chưa chứng minh trường đó cần thiết, đã được pháp lý duyệt, người gửi có quyền hay đối tác nhận được đúng dữ liệu. Cần thêm integration tests của HTTP, contract, quyền theo đối tượng, event bus, log và privacy notice/consent khi áp dụng.

### 21.3. Runtime inspection có kiểm soát

Một kiểm thử end-to-end với dữ liệu giả lập có thể:

1. Thực hiện checkout.
2. Quan sát request outbound tới đối tác giao hàng qua mock server.
3. So sánh field/recipient/purpose với sharing register đã duyệt.
4. Kiểm tra nội dung notice trên màn hình/mobile/API cùng phiên bản thực tế.
5. Kiểm tra không có request tới SDK phụ bị chặn.
6. Kiểm tra log, tracing, cache và retry không sao chép payload ngoài phạm vi.
7. Thử khi đổi vendor hoặc tắt luồng để xem policy và notice xử lý ra sao.

Không dùng dữ liệu thật hoặc tài khoản sản xuất không cần thiết trong môi trường kiểm thử; việc giám sát mạng cũng phải được quản trị theo mục đích và quyền.

## 22. Đo lường và quản lý chất lượng minh bạch

Một dashboard hữu ích không chỉ đếm số email thông báo đã gửi.

| Chỉ số | Muốn biết điều gì | Dễ hiểu nhầm ở đâu? |
| --- | --- | --- |
| Tỷ lệ luồng chia sẻ có owner/purpose được duyệt | Có người chịu trách nhiệm và mục đích rõ | Có nhãn không chứng minh điều kiện pháp lý đúng |
| Tỷ lệ recipient trong thực tế xuất hiện ở register | Danh mục có khớp data flow thật? | SDK hoặc subprocessor có thể bị bỏ sót |
| Tỷ lệ luồng có notice phù hợp, còn hiệu lực | Thông tin minh bạch gắn với việc xử lý | Notice tồn tại không chứng minh người dùng tiếp cận đúng lúc |
| Số thay đổi bên nhận chưa rà soát | Phát hiện purpose creep và vendor drift | Không phải mọi đổi vendor là vi phạm |
| Tỷ lệ thông báo thay đổi được phát hành/gửi đúng | Vận hành kênh thông báo thế nào | Job gửi không đồng nghĩa người dùng đã đọc |
| Tỷ lệ quyền truy cập/sửa/xóa phối hợp xong với bên nhận | Có giải quyết dữ liệu sau chia sẻ? | Không được báo hoàn tất nếu đối tác chưa xử lý |
| Số sự kiện chia sẻ thừa trường phát hiện qua test | Hiệu lực của allowlist và contract | Test ít ca không chứng minh tất cả luồng an toàn |
| Số yêu cầu quyền không truy vết được recipient | Lỗ hổng kiểm kê và data lineage | Nên ưu tiên theo rủi ro, không chỉ số lượng |

**Không tối ưu tỷ lệ mở email hoặc click notice để biện minh việc gửi thông báo gây phiền.** Thành công là người dùng **có thông tin đủ, đúng và tiếp cận được khi cần**, và hệ thống xử lý đúng giới hạn đã giải thích.

## 23. PIA/DPIA cho chia sẻ dữ liệu

Một thay đổi chia sẻ dữ liệu có thể tăng rủi ro kể cả khi nội dung JSON không đổi, ví dụ chuyển cho một bên có khả năng ghép nhiều nguồn dữ liệu hoặc dùng vào quyết định ảnh hưởng lớn tới người dùng.

Khi phải thực hiện **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** theo luật hoặc mức rủi ro, đánh giá nên bao gồm:

1. **Dữ liệu và nhóm chủ thể:** loại thông tin, dữ liệu suy luận, người dễ bị tổn thương hoặc trẻ em.
2. **Mục đích và cơ sở xử lý:** vì sao cần chia sẻ, có phương án không chia sẻ/giảm dữ liệu không?
3. **Bên nhận:** vai trò pháp lý, quyền truy cập, xử lý tiếp, nhà thầu phụ, vị trí.
4. **Tác hại:** mất kiểm soát, theo dõi, phân biệt đối xử, tái nhận diện, công bố rộng, sai dữ liệu.
5. **Thông báo và kỳ vọng:** chủ thể có thể hiểu và kiểm soát gì, có cần thông tin bổ sung hay lựa chọn không?
6. **Biện pháp:** DTO, pseudonymization phù hợp, authz, retention, contract, log hạn chế và kiểm toán.
7. **Quyền và kết thúc:** cách sửa/xóa, trả lại dữ liệu, khi có sự cố hoặc dừng hợp đồng.
8. **Người quyết định:** owner, Privacy, Legal, Security và cấp phê duyệt rủi ro còn lại.
9. **Điểm đánh giá lại:** thay đổi data field, công nghệ, mục đích, người nhận, địa bàn hoặc quy mô.

Không phải mọi luồng chia sẻ đều bắt buộc làm DPIA theo cùng một biểu mẫu. Nghĩa vụ cụ thể phụ thuộc luật, bối cảnh và rủi ro. Tuy nhiên, **mọi luồng chia sẻ nên có quyết định và kiểm soát tương xứng với mức rủi ro**, thay vì chờ tới khi có sự cố.

## 24. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Chúng tôi có privacy policy nên muốn chia sẻ sao cũng được” | Nhầm thông báo với căn cứ xử lý | Đánh giá mục đích, điều kiện và giới hạn độc lập |
| Gộp mọi bên nhận thành “đối tác” | Người dùng không hiểu ai dùng dữ liệu vì sao | Mô tả nhóm/tên bên nhận phù hợp và vai trò |
| Chỉ ghi nơi lưu DB chính | Bỏ SDK, queue, API, subprocessor và backup | Data lineage và sharing register |
| Thông báo sau khi SDK đã gửi dữ liệu | Minh bạch sai thời điểm, lựa chọn không có hiệu lực | Gate xử lý trước khi bật SDK hoặc luồng |
| Coi thay vendor là tự động phải xin đồng ý lại | Có thể nhầm nghĩa vụ và gây phiền | Rà soát mức thay đổi, luật và cơ sở xử lý thật |
| Coi thay vendor là không cần rà soát | Bỏ sót địa bàn, subprocessor, retention, mục đích | Change control, vendor review, notice review |
| Dùng đồng ý chung cho chia sẻ không xác định | Không có phạm vi và bằng chứng hợp lệ | Tách mục đích và cơ chế lựa chọn khi áp dụng |
| Chia sẻ nguyên entity JPA cho mọi đối tác | Lộ trường nội bộ/PII thừa | DTO/allowlist/projection theo consumer |
| Lưu toàn bộ outbound payload trong audit log | Tạo thêm kho dữ liệu cá nhân | Metadata log tối thiểu, quyền và hạn lưu |
| Hứa dữ liệu không ra nước ngoài khi chưa rà soát | Notice không khớp xử lý từ xa/subprocessor | Kiểm kê địa bàn lưu/truy cập thực tế |
| Đồng nhất chia sẻ thông thường và vi phạm dữ liệu | Bỏ quy trình ứng phó riêng | Phân loại hoạt động, kích hoạt nghĩa vụ sự cố khi cần |
| Báo đã thông báo ngay khi tạo message | Trạng thái thực tế không đúng | Tách approved/published/queued/sent/delivered |
| Không xử lý người nhận sau yêu cầu xóa | Dữ liệu còn nằm ở bên ngoài | Workflow phối hợp, xác nhận và ngoại lệ hợp lệ |
| Cập nhật notice nhưng vẫn chia sẻ ngoài mục đích | Sửa văn bản không giải quyết xử lý trái phạm vi | Chặn/thiết kế lại luồng, đánh giá trước khi truyền |
| Giữ data sharing log vô hạn | Tạo rủi ro và nghĩa vụ mới | Retention và minimization cho bằng chứng |

## 25. Bài tập vận dụng

### Bài tập 1 — Thông báo về giao hàng

**Bối cảnh:** Website nhận địa chỉ, tên, số điện thoại để giao hàng. Khi đặt hàng, form chỉ ghi “Thông tin của bạn có thể được chia sẻ với đối tác”. Nhà vận chuyển thật sự nhận tên, địa chỉ và số liên hệ, nhưng không cần lịch sử mua.

**Yêu cầu:** Viết lớp thông tin ngắn gần nút Đặt hàng và liệt kê các thông tin cần cung cấp ở trang chi tiết. Nêu tối thiểu hai kiểm soát kỹ thuật.

*Gợi ý:* Mục đích giao hàng, loại dữ liệu và đơn vị vận chuyển được phân công; trang chi tiết nêu vai trò, hạn lưu, quyền, kênh liên hệ; API DTO chỉ chứa trường cần và kiểm tra đơn được phân công.

### Bài tập 2 — Thêm SDK phân tích bên ngoài

**Bối cảnh:** Một SDK mới tự gửi `deviceId`, URL màn hình và lịch sử click về bên cung cấp ngay lúc người dùng mở app. Privacy notice chỉ nói “phân tích số lượng người dùng” và không có lựa chọn phù hợp trong khi hoạt động này có thể cần điều kiện bổ sung.

**Yêu cầu:** Xác định các bước cần làm trước khi bật SDK và nội dung thông báo theo ngữ cảnh phù hợp.

*Gợi ý:* Kiểm kê payload thực tế; xác định mục đích/luật, vai trò bên nhận, căn cứ/lựa chọn, minimization và khả năng tổng hợp; cập nhật notice; gate việc truyền, test network trước và sau lựa chọn.

### Bài tập 3 — Đổi đối tác vận chuyển

**Bối cảnh:** Công ty đổi từ nhà vận chuyển A sang B. B lưu dữ liệu lâu hơn, dùng nhà thầu phụ ở địa bàn khác và đề nghị nhận email khách hàng.

**Yêu cầu:** Những thay đổi nào phải được đánh giá? Có mặc định cần người dùng đồng ý lại không? Khi nào cần thông báo cụ thể?

*Gợi ý:* Không tự kết luận từ việc đổi tên vendor. Kiểm tra nhu cầu email, thời hạn, onward transfer, điều kiện chuyển, hợp đồng, mục đích và phạm vi notice cũ; cập nhật thông tin và lựa chọn theo kết luận của luật áp dụng.

### Bài tập 4 — Công khai danh sách người tham gia

**Bối cảnh:** Ban tổ chức muốn đăng công khai tên, số điện thoại và email của người tham dự để “dễ kết nối”, dù khi đăng ký chỉ giải thích việc gửi vé.

**Yêu cầu:** Phân tích mục đích mới, tính cần, rủi ro sao chép/tìm kiếm và cách thiết kế ít xâm lấn hơn.

*Gợi ý:* Không dùng consent gửi vé để công bố danh sách; xem căn cứ, kỳ vọng và quyền; cân nhắc cơ chế hồ sơ tự nguyện, hiển thị tên rút gọn hoặc kết nối qua relay, kiểm soát người xem và xóa.

### Bài tập 5 — Yêu cầu biết dữ liệu đã chuyển cho ai

**Bối cảnh:** Một khách hàng hỏi dữ liệu đã được chia sẻ với bên nào trong sáu tháng gần đây. Công ty chỉ có danh sách nhà cung cấp hiện tại, không có bản đồ API và nhà thầu phụ đã ngừng dùng.

**Yêu cầu:** Lập phương án khôi phục/đối soát thông tin, phân biệt điều gì chắc chắn với điều gì chưa xác minh và cách phản hồi theo quyền áp dụng.

*Gợi ý:* Tra cứu sharing register, hợp đồng, config, log có kiểm soát, dữ liệu nguồn và lịch sử tích hợp; tránh bịa danh sách; ghi nhận khoảng trống, ưu tiên kiểm tra và phản hồi chính xác trong phạm vi pháp luật áp dụng.

### Bài tập 6 — Xóa sau khi dữ liệu đã chuyển

**Bối cảnh:** Người dùng rút lựa chọn tiếp thị và yêu cầu xóa dữ liệu không còn cần. Hệ thống đã chuyển email cho đối tác gửi bản tin, còn đơn hàng có chứng từ với hạn lưu hợp lệ riêng.

**Yêu cầu:** Vẽ luồng xử lý và thông tin trạng thái cần trả cho người dùng.

*Gợi ý:* Dừng xử lý tiếp thị theo phạm vi, xử lý job/queue, liên hệ đối tác và xác minh, đánh giá chứng từ giao dịch độc lập, phân biệt “yêu cầu đã gửi” với “xóa đã được xác nhận”, trả lời rõ các phần được giữ có căn cứ.

### Bài tập 7 — Dữ liệu sức khỏe chuyển sang bên phân tích

**Bối cảnh:** Một ứng dụng chăm sóc sức khỏe muốn chuyển hồ sơ chi tiết sang bên phân tích mô hình để dự đoán nguy cơ bệnh. Bên nhận có thể ghép dữ liệu với các nguồn khác.

**Yêu cầu:** Xác định yếu tố khiến việc này không thể xử lý như một hợp đồng gửi email thông thường, nội dung minh bạch cần có và câu hỏi PIA/DPIA.

*Gợi ý:* Dữ liệu đặc biệt, tác động suy luận, mục đích độc lập, điều kiện pháp lý bổ sung, khả năng ẩn danh hóa hoặc tính toán tại nguồn, vai trò của bên nhận, kiểm soát dùng tiếp, quyền chủ thể và đánh giá rủi ro trước khi chạy.

## 26. Checklist triển khai

- [ ] Đã phân loại hình thức chia sẻ: nội bộ, nhà cung cấp xử lý, bên nhận độc lập, công khai, chuyển qua biên giới hoặc onward transfer.
- [ ] Mỗi luồng có `sharing_activity_id`, purpose, owner, trường dữ liệu và bên nhận cụ thể.
- [ ] Vai trò bên nhận, căn cứ/điều kiện và phạm vi chia sẻ được bộ phận có thẩm quyền rà soát.
- [ ] Có phương án **không chia sẻ**, giảm số trường, giảm độ chi tiết hoặc trả kết quả xác minh thay dữ liệu gốc.
- [ ] Privacy notice giải thích đúng các bên nhận/nhóm bên nhận và mục đích theo nghĩa vụ áp dụng.
- [ ] Tóm tắt ở điểm thu và thông báo theo ngữ cảnh cho xử lý mới đáng chú ý được thiết kế trước thời điểm cần.
- [ ] Không nhầm cung cấp thông tin với đồng ý; cơ chế lựa chọn riêng hoạt động thực tế khi cần.
- [ ] Các thay đổi vendor, subprocessor, địa bàn, trường và mục đích đều có quy trình rà soát.
- [ ] Khi cần thông báo riêng, nội dung, phiên bản, kênh, thời điểm, nhóm người bị ảnh hưởng và trạng thái gửi được quản lý.
- [ ] Không hứa đã thông báo chỉ vì job đã xếp hàng; không coi người dùng mở notice là đã đồng ý.
- [ ] Data contract và DTO giới hạn payload theo consumer; quyền theo đối tượng, tenant và mục đích được kiểm tra.
- [ ] Có kiểm thử để phát hiện field/SDK/API mới truyền dữ liệu ngoài sharing register.
- [ ] Log, queue, cache, analytics, backup, nhà thầu phụ và đối tác được kiểm kê theo luồng thực tế.
- [ ] Retention, dùng tiếp và xóa/trả lại dữ liệu tại bên nhận có chính sách, cơ chế và bằng chứng.
- [ ] Quy trình quyền của chủ thể hỗ trợ tra cứu các bên nhận, phối hợp sửa/xóa và phản hồi ngoại lệ hợp lệ.
- [ ] Thông báo sự cố được phân biệt với thông báo chia sẻ thường lệ; kích hoạt khi điều kiện tương ứng xảy ra.
- [ ] Các hoạt động chia sẻ rủi ro cao có đánh giá tác động PIA/DPIA hoặc tương ứng khi yêu cầu.
- [ ] Có người chịu trách nhiệm khi notice không khớp xử lý thực tế; luồng phải được sửa hoặc tạm dừng khi cần.

## 27. Tổng kết

1. **Thông báo chia sẻ dữ liệu là để người dùng hiểu dữ liệu của họ đến ai và vì sao**; nó không phải giấy phép xử lý thay cho căn cứ và giới hạn mục đích.
2. **Không có quy tắc chung rằng mọi lần gọi API đều phải gửi một thông báo riêng**. Cần xem yêu cầu pháp luật, thông tin đã cung cấp, thay đổi thực chất, loại dữ liệu và kỳ vọng của chủ thể.
3. **Bản đồ dữ liệu và sharing register là cầu nối giữa văn bản minh bạch và kỹ thuật.** Nếu không biết luồng dữ liệu thật, không thể giải thích chính xác về bên nhận.
4. **Giảm dữ liệu trước khi chia sẻ**: chỉ chuyển trường cần cho mục đích, đúng người nhận, thời điểm, phạm vi và thời hạn.
5. **Chia sẻ không kết thúc trách nhiệm ở API thành công.** Cần xem việc dùng tiếp, lưu giữ, quyền chủ thể, bên nhận phụ và việc xóa/trả dữ liệu khi kết thúc.
6. **Thay đổi mục đích, bên nhận hoặc công nghệ cần được đánh giá trước khi bật**, cùng thông báo, lựa chọn và PIA/DPIA khi yêu cầu.
7. **Minh bạch phải có thể kiểm chứng:** nội dung được duyệt, xuất bản đúng lúc, có thể truy cập, và phản ánh dữ liệu thực sự được truyền.

> **Câu hỏi code review cốt lõi:** “Nếu người có dữ liệu hỏi tại sao *trường này* được chuyển cho *bên nhận này*, vào *thời điểm này*, dùng trong *bao lâu* và được thông báo ở đâu, nhóm sản phẩm có trả lời được bằng bản đồ luồng, quyết định đã duyệt, notice đang áp dụng và bằng chứng thực thi phù hợp không?”
