# Incident commander

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích vai trò và trách nhiệm của Incident Commander trong quản trị sự cố an toàn thông tin.
- Phân biệt quyền chỉ huy sự cố với trách nhiệm điều tra kỹ thuật, vận hành hệ thống và quyết định kinh doanh.
- Kích hoạt cơ chế chỉ huy phù hợp với mức độ nghiêm trọng và phạm vi ảnh hưởng.
- Thiết lập cơ cấu điều phối, phân công vai trò và duy trì một bức tranh tình huống thống nhất.
- Đưa ra quyết định kịp thời dựa trên bằng chứng, tác động, rủi ro và thẩm quyền.
- Điều phối hoạt động ngăn chặn, khắc phục, phục hồi, truyền thông và phối hợp bên ngoài.
- Quản lý nhật ký quyết định, bàn giao chỉ huy và tiêu chí kết thúc sự cố.
- Đánh giá hiệu lực chỉ huy thông qua diễn tập, rà soát sau sự cố và chỉ số vận hành.

## 1. Incident Commander là ai?

**Incident Commander (IC)**, hay chỉ huy sự cố, là người được chỉ định để điều phối và chỉ huy tổng thể hoạt động ứng phó với một sự cố. IC chịu trách nhiệm duy trì mục tiêu ứng phó, thiết lập ưu tiên, phân công người phụ trách, giải quyết xung đột nguồn lực, đưa ra hoặc điều phối quyết định trong phạm vi thẩm quyền và bảo đảm các bên liên quan có cùng hiểu biết về tình hình.

Trong sự cố an toàn thông tin, nhiều nhóm thường cùng tham gia: SOC phát hiện và phân tích cảnh báo; đội ứng cứu sự cố điều tra; CNTT cô lập hoặc khôi phục hệ thống; chủ sở hữu nghiệp vụ đánh giá tác động; pháp chế và quyền riêng tư xem xét nghĩa vụ; truyền thông chuẩn bị thông điệp; lãnh đạo quyết định các vấn đề vượt thẩm quyền vận hành. Nếu không có một đầu mối chỉ huy rõ ràng, các nhóm có thể làm việc theo mục tiêu khác nhau, đưa ra chỉ thị mâu thuẫn, trì hoãn quyết định hoặc bỏ sót trách nhiệm.

IC tạo ra cơ chế điều phối thống nhất. Người này không nhất thiết là chuyên gia kỹ thuật giỏi nhất và cũng không phải người trực tiếp thực hiện mọi thao tác. IC cần hiểu đủ bối cảnh để đặt câu hỏi, đánh giá lựa chọn và yêu cầu chuyên gia cung cấp bằng chứng; đồng thời giữ cho hoạt động ứng phó có trật tự, có mục tiêu và có thể giải trình.

Ví dụ, khi phát hiện một tài khoản đặc quyền có dấu hiệu bị chiếm quyền, nhóm an toàn thông tin có thể đề xuất khóa tài khoản ngay. Nhưng tài khoản đó đang được dùng để vận hành một dịch vụ trọng yếu. IC điều phối đánh giá tác động, yêu cầu phương án thay thế, xác định ai có quyền phê duyệt việc cô lập và thống nhất thời điểm thực hiện. Nhóm kỹ thuật vẫn chịu trách nhiệm về tính đúng đắn của thao tác; IC chịu trách nhiệm điều phối quyết định ứng phó trong phạm vi được giao.

## 2. Vì sao cần một Incident Commander?

Sự cố thường diễn biến trong điều kiện thông tin chưa đầy đủ, áp lực thời gian cao và nhiều bên có lợi ích khác nhau. Cơ chế chỉ huy giúp tổ chức chuyển từ phản ứng rời rạc sang hoạt động phối hợp có mục tiêu.

IC giúp:

- **Thiết lập ưu tiên chung:** bảo vệ con người, dữ liệu, dịch vụ trọng yếu và khả năng phục hồi theo thứ tự phù hợp.
- **Tạo bức tranh tình huống thống nhất:** tổng hợp thông tin đã xác minh, giả định và điểm chưa rõ.
- **Phân công rõ trách nhiệm:** xác định ai điều tra, ai thực hiện, ai phê duyệt, ai thông báo và ai theo dõi.
- **Tăng tốc quyết định:** xác định lựa chọn, rủi ro, người có thẩm quyền và thời hạn ra quyết định.
- **Giảm xung đột:** xử lý chỉ thị mâu thuẫn, trùng lặp công việc và cạnh tranh nguồn lực.
- **Bảo đảm phối hợp liên chức năng:** kết nối an toàn thông tin, CNTT, nghiệp vụ, pháp chế, quyền riêng tư, nhân sự và truyền thông.
- **Giữ bằng chứng và khả năng giải trình:** ghi nhận quyết định, người phê duyệt, căn cứ và kết quả.
- **Quản lý chuyển giai đoạn:** chuyển từ phát hiện sang ngăn chặn, khắc phục, phục hồi và kết thúc có kiểm soát.
- **Bảo vệ tính liên tục:** cân bằng giữa ngăn chặn sự cố và duy trì dịch vụ thiết yếu.

Không có IC, một nhóm có thể cô lập hệ thống để giảm nguy cơ lan rộng trong khi nhóm khác đồng thời khởi động lại hệ thống để phục hồi. Cả hai hành động đều có thể hợp lý trong một bối cảnh riêng, nhưng nếu không được điều phối, chúng có thể làm mất bằng chứng hoặc khiến sự cố lan rộng hơn.

## 3. Incident Commander và các vai trò liên quan

IC chỉ huy tổng thể nhưng không thay thế chuyên môn hoặc trách nhiệm pháp lý của các chức năng khác. Cần phân biệt rõ quyền điều phối với quyền sở hữu kỹ thuật, nghiệp vụ và nghĩa vụ tuân thủ.

| Vai trò | Trách nhiệm chính | Quan hệ với IC |
|---|---|---|
| Incident Commander | Chỉ huy tổng thể, ưu tiên, phân công, điều phối quyết định và báo cáo | Đầu mối chỉ huy duy nhất tại một thời điểm |
| Technical Lead/Incident Response Lead | Điều phối điều tra kỹ thuật, phân tích nguyên nhân và đề xuất biện pháp | Cung cấp đánh giá kỹ thuật và thực hiện theo kế hoạch được thống nhất |
| SOC/Detection Lead | Xác minh cảnh báo, theo dõi tín hiệu, cung cấp dữ liệu phát hiện | Duy trì thông tin về dấu hiệu và phạm vi quan sát |
| Operations Lead | Thực hiện cô lập, thay đổi cấu hình, khôi phục và vận hành | Chịu trách nhiệm kỹ thuật về thao tác vận hành |
| Business Owner | Đánh giá tác động đến quy trình, khách hàng và dịch vụ | Xác định ưu tiên nghiệp vụ và chấp nhận tác động vận hành trong thẩm quyền |
| Legal Counsel | Tư vấn pháp lý, nghĩa vụ hợp đồng, bảo toàn hồ sơ và tranh chấp | Cung cấp ý kiến pháp lý; IC điều phối việc thực hiện |
| Privacy/Data Protection Lead | Đánh giá dữ liệu cá nhân, quyền cá nhân và nghĩa vụ thông báo | Hỗ trợ xác định phạm vi dữ liệu và hành động cần thiết |
| Communications Lead | Chuẩn bị thông tin nội bộ, khách hàng, đối tác và công chúng | Điều phối thông điệp theo quyết định và quy trình phê duyệt |
| HR/Safety Lead | Xử lý vấn đề nhân sự, an toàn con người và hỗ trợ nhân viên | Tham gia khi sự cố liên quan đến nhân viên hoặc địa điểm |
| Risk/Compliance Lead | Liên kết sự cố với khẩu vị, nghĩa vụ, rủi ro còn lại và báo cáo | Theo dõi quyết định rủi ro và nghĩa vụ kiểm soát |
| Executive Sponsor | Cung cấp thẩm quyền, nguồn lực và quyết định chiến lược | Nhận báo cáo, xử lý vấn đề vượt thẩm quyền IC |
| Scribe/Recorder | Ghi nhật ký tình huống, quyết định, hành động và mốc thời gian | Hỗ trợ IC duy trì hồ sơ chính xác |

Ở tổ chức nhỏ, một người có thể kiêm nhiều vai trò. Tuy nhiên, IC cần tránh tự thực hiện mọi công việc và tự xác nhận mọi quyết định. Với hành động có tác động lớn, nên có người chuyên môn xác nhận, người có thẩm quyền phê duyệt và người ghi nhận độc lập khi khả thi.

## 4. Quyền hạn và giới hạn của IC

Quyền của IC phải được xác định trước trong chính sách ứng phó sự cố, kế hoạch khẩn cấp, ma trận thẩm quyền hoặc quyết định chỉ định. Khi sự cố xảy ra, không nên mất thời gian tranh luận xem ai có quyền triệu tập nhóm hoặc yêu cầu cung cấp thông tin.

### 4.1. Quyền hạn thường được giao

Trong phạm vi được ủy quyền, IC có thể:

- Kích hoạt cơ chế ứng phó và triệu tập nhóm liên chức năng.
- Chỉ định người phụ trách các nhánh công việc và thiết lập kênh điều phối.
- Yêu cầu cập nhật tình hình, bằng chứng và đánh giá tác động.
- Xác định mục tiêu ứng phó và ưu tiên theo từng giai đoạn.
- Điều phối việc cô lập, hạn chế truy cập hoặc tạm dừng dịch vụ theo thẩm quyền.
- Yêu cầu bảo toàn bằng chứng và hạn chế thao tác có thể làm thay đổi hiện trường.
- Điều phối nguồn lực, lịch làm việc và hỗ trợ từ nhà cung cấp.
- Phê duyệt hành động vận hành nằm trong giới hạn được giao.
- Chuyển cấp cho lãnh đạo khi quyết định vượt thẩm quyền hoặc vượt khẩu vị rủi ro.
- Phê duyệt cập nhật tình huống nội bộ theo quy trình.

### 4.2. Những quyết định thường cần cấp có thẩm quyền cao hơn

Tùy chính sách và pháp luật áp dụng, IC có thể cần chuyển cấp đối với:

- Chấp nhận rủi ro còn lại vượt ngưỡng hoặc ảnh hưởng lớn đến mục tiêu tổ chức.
- Dừng dài hạn một dịch vụ trọng yếu hoặc thay đổi hoạt động kinh doanh.
- Chi tiêu khẩn cấp vượt hạn mức được ủy quyền.
- Thông báo chính thức cho cơ quan nhà nước, khách hàng hoặc công chúng khi cần phê duyệt theo quy trình.
- Quyết định liên quan đến tranh chấp, nghĩa vụ pháp lý hoặc chiến lược truyền thông.
- Chấp thuận ngoại lệ bảo mật có ảnh hưởng rộng hoặc kéo dài.
- Quyết định liên quan đến nhân sự nhạy cảm hoặc điều tra nội bộ.

IC không nên tự nhận quyền pháp lý mà tổ chức hoặc luật không giao. Nếu có yêu cầu thông báo theo thời hạn cụ thể, IC cần kích hoạt phối hợp với pháp chế và người có thẩm quyền ngay khi có đủ dấu hiệu; việc chờ hoàn tất toàn bộ điều tra có thể làm tổ chức bỏ lỡ thời hạn.

### 4.3. Quyền hạn phải đi kèm điều kiện

Mỗi quyền khẩn cấp nên có phạm vi, giới hạn, điều kiện kích hoạt, người phê duyệt thay thế và cách hậu kiểm. Ví dụ, quyền yêu cầu cô lập một máy chủ cần xác định ai có thể ra lệnh, ai thực hiện, trường hợp nào phải tham vấn chủ sở hữu dịch vụ, cách bảo toàn dữ liệu và cách ghi nhận quyết định.

## 5. Khi nào cần chỉ định IC?

Tổ chức nên xác định tiêu chí kích hoạt dựa trên mức độ nghiêm trọng, độ bất định, phạm vi ảnh hưởng và nhu cầu phối hợp. Không cần lập cơ cấu chỉ huy lớn cho mọi cảnh báo nhỏ, nhưng cần kích hoạt sớm khi sự cố có khả năng vượt phạm vi một nhóm.

Các dấu hiệu thường cần chỉ định IC:

- Nhiều hệ thống, đơn vị hoặc địa điểm cùng bị ảnh hưởng.
- Có dấu hiệu truy cập trái phép vào dữ liệu nhạy cảm hoặc tài khoản đặc quyền.
- Dịch vụ trọng yếu bị gián đoạn hoặc có nguy cơ gián đoạn.
- Sự cố có khả năng lan rộng hoặc chưa xác định được phạm vi.
- Cần phối hợp nhiều nhóm kỹ thuật và nghiệp vụ.
- Có thể phát sinh nghĩa vụ pháp lý, hợp đồng hoặc thông báo.
- Nhà cung cấp hoặc chuỗi cung ứng bị ảnh hưởng.
- Có nguy cơ ảnh hưởng khách hàng, nhân viên, đối tác hoặc uy tín.
- Cần quyết định nhanh về cô lập, tạm dừng, phục hồi hoặc chấp nhận rủi ro.

### 5.1. Phân cấp sự cố

Một thang phân cấp minh họa:

| Mức | Đặc điểm | Cơ chế chỉ huy tham khảo |
|---|---|---|
| SEV 1 - Nghiêm trọng | Ảnh hưởng diện rộng, dịch vụ trọng yếu, dữ liệu nhạy cảm hoặc nguy cơ lan rộng lớn | IC được chỉ định ngay; nhóm chỉ huy liên chức năng; báo cáo lãnh đạo theo nhịp ngắn |
| SEV 2 - Cao | Ảnh hưởng đáng kể đến một số dịch vụ hoặc đơn vị; cần phối hợp nhiều nhóm | IC hoặc người chỉ huy trực ca; điều phối liên nhóm và theo dõi thường xuyên |
| SEV 3 - Trung bình | Phạm vi giới hạn, có thể xử lý theo playbook của một nhóm nhưng cần giám sát | Trưởng nhóm ứng phó có thể kiêm IC; chuyển cấp nếu phạm vi tăng |
| SEV 4 - Thấp | Cảnh báo hoặc sự kiện được kiểm soát, chưa có tác động đáng kể | Nhóm vận hành xử lý theo quy trình chuẩn; ghi nhận và đóng theo tiêu chí |

Tên mức và ngưỡng cần được tổ chức định nghĩa theo dịch vụ, dữ liệu và khả năng chịu đựng. Không nên chỉ dựa vào số lượng máy bị ảnh hưởng; một hệ thống duy nhất có thể là hệ thống trọng yếu.

### 5.2. Kích hoạt có thể nâng hoặc hạ mức

Phân cấp ban đầu dựa trên thông tin sẵn có và cần được cập nhật khi có bằng chứng mới. IC có thể đề xuất nâng mức khi phát hiện thêm dữ liệu bị ảnh hưởng, phạm vi lan rộng, kiểm soát không hiệu lực hoặc khả năng phục hồi suy giảm. Hạ mức cần có căn cứ và ghi nhận lý do.

## 6. Chuẩn bị trước sự cố

Khả năng chỉ huy phụ thuộc nhiều vào công việc chuẩn bị. Nếu danh sách liên hệ lỗi thời, thẩm quyền chưa rõ hoặc không có kênh dự phòng, IC sẽ mất thời gian vào các vấn đề tổ chức thay vì xử lý sự cố.

### 6.1. Những nội dung cần chuẩn bị

- Chính sách ứng phó sự cố và tiêu chí kích hoạt.
- Ma trận thẩm quyền và người thay thế IC.
- Danh sách liên hệ nội bộ, nhà cung cấp và bên liên quan.
- Cơ cấu nhóm chỉ huy và mô tả vai trò.
- Kênh liên lạc chính và kênh dự phòng đã được kiểm tra.
- Mẫu nhật ký sự cố, nhật ký quyết định và báo cáo tình huống.
- Danh mục dịch vụ, tài sản và chủ sở hữu trọng yếu.
- Bản đồ phụ thuộc, nhà cung cấp và luồng dữ liệu.
- Playbook cho các nhóm sự cố thường gặp.
- Quy trình bảo toàn bằng chứng và phối hợp điều tra.
- Quy trình truyền thông và phê duyệt thông báo.
- Cơ chế gọi hỗ trợ pháp lý, quyền riêng tư, bảo hiểm và chuyên gia ngoài.
- Kế hoạch diễn tập và rà soát sau sự cố.

### 6.2. Chỉ định IC và người thay thế

Tổ chức cần có danh sách người có thể đảm nhiệm vai trò IC theo ca, đơn vị hoặc mức độ sự cố. Người thay thế cần được đào tạo và có quyền truy cập thông tin, danh sách liên hệ, biểu mẫu và kênh điều phối. Không nên phụ thuộc vào một cá nhân duy nhất.

### 6.3. Đào tạo năng lực chỉ huy

IC cần rèn luyện:

- Đánh giá tình huống khi thông tin chưa đầy đủ.
- Giao tiếp ngắn gọn, xác nhận lại chỉ thị.
- Ra quyết định có cấu trúc và ghi nhận giả định.
- Điều phối cuộc họp và xử lý bất đồng.
- Hiểu tác động nghiệp vụ và rủi ro bảo mật.
- Quản lý áp lực, nhịp làm việc và bàn giao.
- Nhận biết khi nào cần chuyển cấp.

## 7. Cơ cấu chỉ huy sự cố

Với sự cố lớn, có thể tổ chức nhóm theo các nhánh chức năng để IC không phải quản lý trực tiếp từng người thực hiện.

~~~mermaid
flowchart TD
    IC[Incident Commander]
    IC --> OPS[Operations / Technical Lead]
    IC --> PLAN[Planning / Situation Lead]
    IC --> LOG[Logistics / Resource Lead]
    IC --> COMMS[Communications Lead]
    IC --> LEGAL[Legal / Privacy / Compliance]
    IC --> SCRIBE[Scribe / Decision Recorder]
    OPS --> SOC[SOC / Detection]
    OPS --> IR[Incident Response]
    OPS --> IT[IT / Platform Operations]
    OPS --> BIZ[Business Service Owners]
    PLAN --> SITREP[Situation Report]
    PLAN --> IMPACT[Impact and Dependency Analysis]
    LOG --> PEOPLE[People / Tools / Vendor Support]
    COMMS --> INTERNAL[Internal Updates]
    COMMS --> EXTERNAL[Customer / Partner Updates]
~~~

Đây là cơ cấu tham khảo, có thể rút gọn hoặc mở rộng theo quy mô. Một sự cố nhỏ có thể chỉ cần IC, technical lead và người ghi nhận. Một sự cố diện rộng có thể cần các nhánh riêng về vận hành, lập kế hoạch, hậu cần, truyền thông và pháp lý.

### 7.1. Nguyên tắc một đầu mối chỉ huy

Tại một thời điểm, cần có một người được công bố rõ là IC. Các chuyên gia có thể đưa ra khuyến nghị và người có thẩm quyền có thể quyết định vấn đề thuộc trách nhiệm của họ, nhưng chỉ thị điều phối chung cần được thống nhất qua IC. Nếu có thay đổi người chỉ huy, phải thực hiện bàn giao chính thức.

### 7.2. Phạm vi quản lý hợp lý

IC nên quản lý các đầu mối nhánh thay vì nhận mọi cập nhật từ từng kỹ sư. Technical lead tổng hợp tình hình kỹ thuật; communications lead tổng hợp nhu cầu thông tin; planning lead duy trì bức tranh tình huống. Cách này giảm quá tải và giúp IC tập trung vào quyết định.

### 7.3. Khi cần nhiều nhóm chỉ huy

Sự cố liên quan nhiều công ty, đối tác hoặc đơn vị có thể cần cơ chế chỉ huy phối hợp. Mỗi tổ chức vẫn giữ quyền và trách nhiệm của mình, nhưng cần thống nhất đầu mối, mục tiêu chung, cách trao đổi thông tin và ranh giới quyết định. Không nên giả định IC của một tổ chức có quyền ra lệnh cho nhân sự của tổ chức khác.

## 8. Các giai đoạn chỉ huy sự cố

IC điều phối xuyên suốt vòng đời ứng phó. Các giai đoạn có thể diễn ra song song và lặp lại khi có thông tin mới.

### 8.1. Kích hoạt và thiết lập chỉ huy

- Xác nhận sự kiện đủ điều kiện kích hoạt.
- Công bố người giữ vai trò IC và người thay thế.
- Chọn kênh liên lạc và địa điểm hoặc phòng điều phối.
- Triệu tập các vai trò cần thiết.
- Xác định mức độ ban đầu, phạm vi đã biết và thông tin còn thiếu.
- Thiết lập mục tiêu ứng phó trước mắt và nhịp cập nhật.

### 8.2. Đánh giá tình huống

IC yêu cầu các nhóm trả lời:

- Điều gì đã xảy ra và được phát hiện khi nào?
- Tài sản, dữ liệu và dịch vụ nào có thể bị ảnh hưởng?
- Bằng chứng nào đã được xác minh?
- Điều gì vẫn là giả thuyết?
- Có dấu hiệu sự cố đang tiếp diễn không?
- Các biện pháp hiện tại có hiệu lực không?
- Quyết định nào cần đưa ra ngay?

### 8.3. Ngăn chặn

IC điều phối lựa chọn biện pháp nhằm giới hạn tác động và ngăn sự cố lan rộng. Biện pháp có thể gồm thu hồi thông tin xác thực, giới hạn truy cập, cô lập thành phần, chặn luồng dữ liệu hoặc tạm dừng chức năng. Cần đánh giá ảnh hưởng đến nghiệp vụ, bảo toàn bằng chứng và điều kiện khôi phục.

### 8.4. Khắc phục

Nhóm kỹ thuật xử lý nguyên nhân hoặc điểm yếu đã được xác định, loại bỏ quyền truy cập không hợp lệ, sửa cấu hình hoặc thay thế thành phần bị ảnh hưởng. IC theo dõi mục tiêu, phụ thuộc, rủi ro còn lại và điều kiện để chuyển sang phục hồi.

### 8.5. Phục hồi

IC điều phối khôi phục theo thứ tự ưu tiên nghiệp vụ, xác minh kiểm soát và theo dõi dấu hiệu tái diễn. Không nên mở lại toàn bộ dịch vụ chỉ vì thành phần đã khởi động; cần xác nhận tính toàn vẹn, quyền truy cập, giám sát và khả năng vận hành.

### 8.6. Kết thúc và chuyển sang cải tiến

IC xác nhận tiêu chí kết thúc đã đạt, các rủi ro còn lại có chủ sở hữu, hoạt động truyền thông cần thiết đã được điều phối và hồ sơ được hoàn thiện. Sau đó, tổ chức tổ chức rà soát sau sự cố và theo dõi hành động cải tiến.

## 9. Thiết lập mục tiêu ứng phó và ưu tiên

Mục tiêu ứng phó giúp các nhóm hiểu kết quả cần đạt trong một khoảng thời gian. Mục tiêu cần cụ thể, có thể kiểm tra và gắn với tác động.

Ví dụ mục tiêu:

- Xác định phạm vi tài khoản và hệ thống có dấu hiệu bị ảnh hưởng.
- Ngăn truy cập tiếp diễn đối với danh tính nghi bị xâm phạm.
- Bảo toàn nhật ký và bằng chứng cần cho điều tra.
- Duy trì dịch vụ nghiệp vụ tối thiểu trong giới hạn rủi ro được phê duyệt.
- Xác định dữ liệu cá nhân hoặc dữ liệu nhạy cảm có khả năng bị tác động.
- Khôi phục dịch vụ theo thứ tự ưu tiên và xác minh kiểm soát.
- Cung cấp cập nhật tình huống đúng nhịp cho lãnh đạo và bên liên quan.

### 9.1. Ưu tiên theo tác động

Khi nguồn lực hạn chế, IC cần ưu tiên dựa trên:

- An toàn con người và hoạt động thiết yếu.
- Mức độ nhạy cảm và phạm vi dữ liệu.
- Tính trọng yếu của dịch vụ và thời gian chịu đựng gián đoạn.
- Khả năng sự cố tiếp tục hoặc lan rộng.
- Khả năng bảo toàn bằng chứng.
- Nghĩa vụ pháp lý, hợp đồng và thời hạn thông báo.
- Khả năng phục hồi và phụ thuộc dùng chung.

### 9.2. Không đồng nhất khẩn cấp với ưu tiên cao nhất

Một yêu cầu có thể rất gấp đối với một nhóm nhưng không có tác động lớn nhất đối với tổ chức. IC cần cân bằng yêu cầu trước mắt với mục tiêu chung và giải thích rõ thứ tự ưu tiên.

## 10. Xây dựng bức tranh tình huống chung

Common Operating Picture (COP) là tập hợp thông tin được thống nhất để các nhóm cùng hiểu sự cố đang ở trạng thái nào. COP giúp giảm việc mỗi nhóm sử dụng một phiên bản thông tin khác nhau.

### 10.1. Nội dung COP

- Mã sự cố, mức độ và người chỉ huy.
- Thời điểm phát hiện, thời điểm bắt đầu ước tính và mốc quan trọng.
- Mô tả sự kiện đã xác minh.
- Hệ thống, dịch vụ, dữ liệu và đơn vị có thể bị ảnh hưởng.
- Trạng thái ngăn chặn, điều tra, khắc phục và phục hồi.
- Các quyết định đã đưa ra và quyết định đang chờ.
- Rủi ro, giả định, điểm chưa rõ và phụ thuộc.
- Chủ sở hữu từng hành động, thời hạn và trạng thái.
- Nghĩa vụ thông báo và trạng thái phê duyệt.
- Thời điểm cập nhật tiếp theo.

### 10.2. Phân biệt sự kiện, giả thuyết và kết luận

Mỗi thông tin quan trọng nên được đánh dấu là:

- **Đã xác minh:** có bằng chứng hoặc nguồn đáng tin cậy hỗ trợ.
- **Đang xác minh:** có dấu hiệu nhưng chưa đủ bằng chứng.
- **Giả thuyết:** khả năng đang được xem xét.
- **Bác bỏ:** giả thuyết đã được kiểm tra và không còn phù hợp.

Phân biệt này giúp tránh việc giả thuyết được lặp lại nhiều lần rồi bị hiểu nhầm thành sự thật.

### 10.3. Mẫu Situation Report (SITREP)

~~~text
MÃ SỰ CỐ: IR-YYYY-NNN
MỨC ĐỘ: SEV 1 / SEV 2 / SEV 3 / SEV 4
INCIDENT COMMANDER:
THỜI ĐIỂM CẬP NHẬT:

1. TÓM TẮT TÌNH HÌNH
2. SỰ KIỆN ĐÃ XÁC MINH
3. PHẠM VI HỆ THỐNG / DỮ LIỆU / DỊCH VỤ
4. TÁC ĐỘNG NGHIỆP VỤ VÀ KHÁCH HÀNG
5. HÀNH ĐỘNG ĐANG THỰC HIỆN
6. QUYẾT ĐỊNH ĐÃ ĐƯA RA
7. RỦI RO VÀ ĐIỂM CHƯA RÕ
8. QUYẾT ĐỊNH CẦN CHUYỂN CẤP
9. CHỦ SỞ HỮU VÀ THỜI HẠN
10. THỜI ĐIỂM CẬP NHẬT TIẾP THEO
~~~

SITREP nên ngắn gọn, nhất quán và hướng đến người nhận. Bản gửi lãnh đạo tập trung vào tác động, lựa chọn, quyết định và nguồn lực; bản kỹ thuật có thể chi tiết hơn về chỉ báo, hệ thống và hành động.

## 11. Ra quyết định trong điều kiện chưa đầy đủ thông tin

IC hiếm khi có đầy đủ dữ liệu trước khi phải hành động. Cần dùng một quy trình quyết định có cấu trúc để giảm thiên kiến và tránh trì hoãn không cần thiết.

### 11.1. Cấu trúc quyết định

Với mỗi quyết định quan trọng, ghi nhận:

1. Vấn đề cần giải quyết.
2. Mục tiêu cần đạt.
3. Bằng chứng đã xác minh và giả định.
4. Các lựa chọn khả thi.
5. Lợi ích, rủi ro và tác động của từng lựa chọn.
6. Người có thẩm quyền quyết định.
7. Thời hạn cần quyết định.
8. Hành động, chủ sở hữu và tiêu chí kiểm tra.
9. Điều kiện xem xét lại hoặc quay lui.

### 11.2. Ví dụ: có nên cô lập một dịch vụ?

Nhóm kỹ thuật phát hiện dấu hiệu truy cập bất thường vào một máy chủ hỗ trợ dịch vụ khách hàng. Cô lập máy chủ có thể ngăn truy cập tiếp diễn nhưng làm gián đoạn một phần hoạt động chăm sóc khách hàng.

IC cần yêu cầu nhóm kỹ thuật đánh giá bằng chứng và phương án cô lập có phạm vi hẹp; chủ sở hữu dịch vụ xác định tác động và phương án vận hành thay thế; nhóm pháp lý/quyền riêng tư xác định nghĩa vụ có thể phát sinh; người có thẩm quyền phê duyệt nếu quyết định vượt giới hạn IC. Quyết định cần ghi rõ lý do, thời điểm, người thực hiện, rủi ro được chấp nhận và cách kiểm tra hiệu quả.

### 11.3. Đặt thời hạn quyết định

Không phải mọi câu hỏi đều cần được giải quyết trước khi hành động. IC có thể đặt thời hạn ngắn để thu thập thông tin cần thiết, sau đó quyết định theo bằng chứng hiện có. Với tình huống có nguy cơ tiếp diễn, cần cân nhắc hành động tạm thời có thể đảo ngược trong khi tiếp tục điều tra.

### 11.4. Khi bất đồng

IC cần yêu cầu các bên trình bày bằng chứng, tác động và lựa chọn thay vì tranh luận theo chức danh. Nếu vấn đề vượt thẩm quyền hoặc liên quan chấp nhận rủi ro lớn, cần chuyển cấp cho người có quyền quyết định. Bất đồng và cách giải quyết cần được ghi nhận nếu ảnh hưởng đến quyết định.

## 12. Nhật ký quyết định và nhật ký hành động

Nhật ký là bằng chứng quan trọng để tái dựng quá trình ứng phó, giải trình quyết định và cải thiện quy trình.

### 12.1. Nhật ký quyết định

| Trường | Nội dung |
|---|---|
| Mã quyết định | Định danh duy nhất |
| Thời điểm | Thời gian và múi giờ |
| Người quyết định | IC hoặc người có thẩm quyền |
| Vấn đề | Câu hỏi cần quyết định |
| Bằng chứng | Thông tin đã xác minh và nguồn |
| Giả định | Điểm chưa được xác minh |
| Lựa chọn | Các phương án đã xem xét |
| Quyết định | Hành động được chọn và lý do |
| Rủi ro chấp nhận | Tác động hoặc rủi ro còn lại |
| Người thực hiện | Chủ sở hữu hành động |
| Thời hạn | Mốc cần hoàn tất |
| Kết quả | Hiệu quả, sai lệch và quyết định tiếp theo |

### 12.2. Nhật ký hành động

Nhật ký hành động ghi việc gì đã được giao, ai thực hiện, trạng thái, thời gian bắt đầu/kết thúc và kết quả. Cần phân biệt “đã yêu cầu”, “đang thực hiện”, “đã hoàn tất” và “đã xác minh”. Một thao tác được báo hoàn tất chưa chắc đã đạt mục tiêu.

### 12.3. Đồng bộ thời gian

Khi nhiều hệ thống và nhóm tham gia, cần ghi thời gian có múi giờ hoặc quy ước UTC nhất quán. Sai lệch đồng hồ có thể làm khó việc tái dựng chuỗi sự kiện. Người ghi nhận cần giữ nguyên thời gian nguồn và ghi chú khi phải quy đổi.

### 12.4. Bảo vệ nhật ký

Nhật ký sự cố có thể chứa thông tin nhạy cảm, dữ liệu cá nhân, thông tin điều tra hoặc bí mật kỹ thuật. Cần giới hạn người truy cập, bảo vệ tính toàn vẹn, lưu giữ theo chính sách và tránh đưa bí mật xác thực vào ghi chú.

## 13. Điều phối ngăn chặn, khắc phục và phục hồi

IC điều phối mục tiêu và thứ tự công việc; nhóm chuyên môn chịu trách nhiệm đề xuất và thực hiện thao tác kỹ thuật trong phạm vi được giao.

### 13.1. Ngăn chặn

Mục tiêu là hạn chế tác động và ngăn sự cố tiếp tục. Các hành động có thể gồm:

- Thu hồi hoặc thay đổi thông tin xác thực bị nghi ngờ.
- Tạm dừng tài khoản hoặc phiên truy cập không hợp lệ.
- Cô lập thành phần bị ảnh hưởng theo phạm vi đã đánh giá.
- Giới hạn luồng dữ liệu hoặc kết nối bên ngoài.
- Tạm dừng chức năng có nguy cơ tạo thêm tác động.
- Tăng giám sát đối với hệ thống liên quan.

Trước khi thực hiện, cần cân nhắc tác động đến dịch vụ, khả năng mất bằng chứng, phương án thay thế và điều kiện khôi phục. Một số hành động cần được phối hợp với chủ sở hữu dịch vụ hoặc nhà cung cấp.

### 13.2. Khắc phục

Khắc phục nhằm xử lý nguyên nhân hoặc điều kiện cho phép sự cố xảy ra. Có thể gồm sửa cấu hình, vá thành phần, loại bỏ quyền không hợp lệ, thay khóa, khôi phục cấu hình chuẩn hoặc thay thế dịch vụ. IC cần yêu cầu bằng chứng cho thấy nguyên nhân đã được xử lý và nguy cơ tái diễn đã giảm.

### 13.3. Phục hồi

Phục hồi đưa dịch vụ trở lại trạng thái vận hành được chấp nhận. Cần xác minh:

- Tính toàn vẹn và khả năng truy cập dữ liệu.
- Danh tính, quyền và thông tin xác thực.
- Cấu hình bảo mật và phân đoạn.
- Nhật ký, cảnh báo và giám sát.
- Sao lưu, phục hồi và khả năng quay lui.
- Tích hợp và phụ thuộc bên ngoài.
- Khả năng vận hành và hỗ trợ người dùng.

### 13.4. Khôi phục theo thứ tự ưu tiên

Không nhất thiết khôi phục tất cả hệ thống cùng lúc. Chủ sở hữu nghiệp vụ và nhóm liên tục kinh doanh cung cấp thứ tự dựa trên tác động, thời gian chịu đựng, RTO/RPO và phụ thuộc. IC điều phối nguồn lực và xử lý xung đột giữa các nhóm.

### 13.5. Xác minh trước khi đóng biện pháp

Mỗi hành động cần tiêu chí hoàn tất. Ví dụ, “đã khóa tài khoản” cần được xác minh trên hệ thống; “đã khôi phục” cần kiểm tra dịch vụ và dữ liệu; “đã xóa mã độc” cần có kết quả kiểm tra phù hợp. Tránh đóng hành động chỉ dựa trên thông báo miệng.

## 14. Bảo toàn bằng chứng và phối hợp điều tra

Trong ứng phó sự cố, quyết định vận hành có thể ảnh hưởng đến bằng chứng cần cho điều tra kỹ thuật, xử lý pháp lý hoặc yêu cầu kiểm toán. IC cần bảo đảm hoạt động điều tra và khắc phục được phối hợp.

### 14.1. Nguyên tắc bảo toàn

- Xác định người chịu trách nhiệm thu thập và quản lý bằng chứng.
- Ghi nhận nguồn, thời điểm, người thu thập và phương pháp.
- Bảo vệ tính toàn vẹn và hạn chế truy cập.
- Lưu dấu vết chuyển giao bằng chứng.
- Giữ bản gốc hoặc bản sao pháp chứng theo quy trình phù hợp.
- Không tự ý thay đổi, xóa hoặc ghi đè dữ liệu có thể cần điều tra.
- Ghi rõ thao tác khẩn cấp đã thực hiện trước khi thu thập bằng chứng.

### 14.2. Cân bằng giữa ngăn chặn và điều tra

Trong một số tình huống, cần hành động nhanh để ngăn thiệt hại; trong tình huống khác, việc thu thập bằng chứng trước một thao tác có thể rất quan trọng. IC điều phối để nhóm điều tra và vận hành đánh giá lựa chọn, nhưng không thay thế chuyên môn pháp chứng hoặc tư vấn pháp lý.

### 14.3. Chuỗi quản lý bằng chứng

Hồ sơ bằng chứng nên ghi mã, mô tả, nguồn, người thu thập, thời gian, phương pháp, giá trị kiểm tra tính toàn vẹn nếu áp dụng, vị trí lưu, người nhận và mọi lần chuyển giao. Quy trình cần phù hợp với mục đích điều tra, chính sách và yêu cầu pháp lý.

### 14.4. Phạm vi truy cập hồ sơ

Thông tin điều tra có thể nhạy cảm. Chỉ người có nhiệm vụ mới được truy cập; các bản cập nhật cho lãnh đạo hoặc bên ngoài cần loại bỏ thông tin không cần thiết. Không gửi bằng chứng hoặc dữ liệu cá nhân qua kênh chưa được phê duyệt.

## 15. Điều phối truyền thông và thông báo

Truyền thông trong sự cố cần chính xác, kịp thời, nhất quán và phù hợp với người nhận. IC điều phối thông tin nhưng việc phát ngôn chính thức thường thuộc người hoặc bộ phận được tổ chức ủy quyền.

### 15.1. Các nhóm người nhận

- Nhân viên và quản lý nội bộ.
- Ban lãnh đạo hoặc hội đồng quản trị.
- Khách hàng và người dùng bị ảnh hưởng.
- Nhà cung cấp, đối tác và bên xử lý dữ liệu.
- Cơ quan quản lý hoặc cơ quan có thẩm quyền khi nghĩa vụ áp dụng.
- Cơ quan thực thi pháp luật khi tổ chức quyết định hoặc có nghĩa vụ phối hợp.
- Công chúng và truyền thông.

### 15.2. Nguyên tắc nội dung

Thông điệp nên nêu những gì đã biết, những gì đang được xác minh, tác động đã xác nhận, hành động tổ chức đang thực hiện và hướng dẫn người nhận nếu cần. Không suy đoán nguyên nhân, phạm vi hoặc trách nhiệm khi chưa có bằng chứng.

### 15.3. Quy trình phê duyệt

IC xác định nhu cầu và thời điểm cập nhật; communications lead soạn thông điệp; pháp chế, quyền riêng tư và chủ sở hữu nghiệp vụ rà soát nội dung liên quan; người phát ngôn hoặc cấp có thẩm quyền phê duyệt theo chính sách. Cần ghi nhận phiên bản, người duyệt và thời điểm phát hành.

### 15.4. Nghĩa vụ thông báo

Nghĩa vụ và thời hạn thông báo phụ thuộc pháp luật, hợp đồng, ngành và loại dữ liệu/sự cố. IC cần yêu cầu pháp chế và quyền riêng tư xác định yêu cầu áp dụng ngay khi có dấu hiệu liên quan; không tự suy ra một thời hạn chung cho mọi sự cố. Việc đánh giá nghĩa vụ có thể diễn ra song song với điều tra.

### 15.5. Tránh thông tin không nhất quán

Các nhóm không nên tự phát hành thông tin ra bên ngoài. Cần có một nguồn thông tin chính thức, người phát ngôn, quy trình cập nhật và cách sửa thông tin nếu có sai lệch.

## 16. Phối hợp với nhà cung cấp và bên thứ ba

Sự cố có thể xảy ra tại nhà cung cấp, nhà thầu phụ hoặc thành phần dùng chung. IC cần biết ai có quyền điều phối từng bên và thông tin nào được phép chia sẻ.

### 16.1. Chuẩn bị trước

- Danh sách nhà cung cấp trọng yếu và đầu mối ứng cứu.
- Điều khoản thông báo sự cố và thời hạn phối hợp.
- Quyền nhận thông tin, log, báo cáo và bằng chứng.
- Cơ chế gọi hỗ trợ khẩn cấp và người có thẩm quyền.
- Danh sách subprocessor và phụ thuộc liên quan.
- Kế hoạch duy trì hoặc chuyển đổi dịch vụ.

### 16.2. Khi sự cố liên quan nhà cung cấp

IC cần:

- Xác định dịch vụ và dữ liệu của tổ chức có liên quan.
- Mở kênh phối hợp chính thức với nhà cung cấp.
- Yêu cầu thông tin đã xác minh, phạm vi, thời điểm và hành động.
- Làm rõ ai điều tra, ai bảo toàn bằng chứng và ai chịu trách nhiệm khắc phục.
- Đánh giá ảnh hưởng đến các dịch vụ khác dùng chung nhà cung cấp.
- Xác định khả năng thay thế hoặc chuyển sang phương án dự phòng.
- Theo dõi cam kết, thời hạn và bằng chứng hoàn tất.

### 16.3. Không chuyển giao quyền chỉ huy

Nhà cung cấp có thể chỉ huy đội ứng cứu nội bộ của họ, nhưng IC của tổ chức vẫn chịu trách nhiệm điều phối tác động và quyết định thuộc tổ chức. Cần thống nhất đầu mối và cơ chế chia sẻ thông tin, tránh để nhiều bên ra chỉ thị trái ngược cho cùng một nhóm thực hiện.

## 17. Báo cáo lãnh đạo và chuyển cấp

Lãnh đạo cần thông tin đủ để đưa ra quyết định, cấp nguồn lực và chấp nhận rủi ro trong thẩm quyền. Báo cáo không nên chỉ liệt kê chỉ báo kỹ thuật mà thiếu tác động nghiệp vụ và lựa chọn.

### 17.1. Nội dung báo cáo lãnh đạo

- Mức độ và xu hướng sự cố.
- Dịch vụ, dữ liệu, khách hàng và đơn vị có thể bị ảnh hưởng.
- Những gì đã xác minh và điểm chưa rõ.
- Biện pháp đang thực hiện và hiệu quả quan sát được.
- Tác động hiện tại và kịch bản xấu có thể xảy ra.
- Quyết định cần lãnh đạo đưa ra.
- Nguồn lực, ngân sách hoặc hỗ trợ cần thiết.
- Nghĩa vụ thông báo và rủi ro pháp lý đang được đánh giá.
- Dự kiến mốc cập nhật tiếp theo.

### 17.2. Chuyển cấp đúng thời điểm

IC cần chuyển cấp khi:

- Quyết định vượt thẩm quyền hoặc hạn mức.
- Rủi ro còn lại vượt khẩu vị.
- Tác động đến nhiều đơn vị hoặc mục tiêu chiến lược.
- Có xung đột giữa duy trì dịch vụ và biện pháp ngăn chặn.
- Có nghĩa vụ pháp lý hoặc thông báo cần quyết định cấp cao.
- Nguồn lực hiện tại không đủ để kiểm soát tình hình.
- Sự cố kéo dài hoặc vượt khả năng của nhóm ứng phó.

### 17.3. Đưa ra lựa chọn rõ ràng

Khi xin quyết định, IC nên trình bày các phương án, tác động, rủi ro, chi phí, thời gian và khuyến nghị. Nếu không có lựa chọn an toàn hoàn toàn, cần nêu rõ rủi ro còn lại và người có thẩm quyền cần chấp nhận phần nào.

## 18. Bàn giao chỉ huy

IC có thể cần bàn giao do thay ca, kéo dài sự cố, thay đổi mức độ hoặc cần người có thẩm quyền khác. Bàn giao cần có cấu trúc để không mất thông tin hoặc tạo khoảng trống chỉ huy.

### 18.1. Khi nào cần bàn giao?

- Kết thúc ca trực hoặc thời gian làm việc.
- Sự cố kéo dài qua nhiều giai đoạn.
- Mức độ tăng khiến cần IC cấp cao hơn.
- Người chỉ huy hiện tại không còn khả năng tiếp tục.
- Cần chuyển sang cơ cấu chỉ huy khủng hoảng hoặc phối hợp liên tổ chức.

### 18.2. Nội dung bàn giao

1. Tóm tắt sự cố và mức độ hiện tại.
2. Mục tiêu ứng phó đang được theo đuổi.
3. Phạm vi ảnh hưởng đã xác minh và điểm chưa rõ.
4. Hành động đã hoàn tất, đang thực hiện và đang chờ.
5. Quyết định quan trọng, lý do và rủi ro được chấp nhận.
6. Các vấn đề cần chuyển cấp và người đang xử lý.
7. Đầu mối, nhà cung cấp và bên liên quan.
8. Nghĩa vụ thông báo, thời hạn và trạng thái phê duyệt.
9. Thời điểm cập nhật tiếp theo và cuộc họp đã lên lịch.
10. Vị trí hồ sơ, nhật ký và bằng chứng.

### 18.3. Xác nhận bàn giao

Người nhận cần xác nhận đã hiểu tình hình và chấp nhận vai trò. Ghi lại thời điểm kết thúc và bắt đầu quyền chỉ huy. Không nên để hai người cùng được hiểu là IC hiện tại trong cùng thời điểm.

## 19. Tiêu chí kết thúc sự cố

Sự cố không nên được đóng chỉ vì cảnh báo đã biến mất hoặc dịch vụ đã hoạt động trở lại. IC cần xác nhận các điều kiện kết thúc theo chính sách.

Tiêu chí tham khảo:

- Tác động đã được giới hạn và không còn dấu hiệu sự cố tiếp diễn trong phạm vi theo dõi đã xác định.
- Nguyên nhân hoặc điều kiện chính đã được xử lý hoặc có kế hoạch quản lý rủi ro còn lại.
- Dịch vụ đã phục hồi và được chủ sở hữu nghiệp vụ xác nhận.
- Kiểm soát bảo mật, giám sát và sao lưu đã được xác minh.
- Quyền truy cập tạm thời và thông tin xác thực liên quan đã được xử lý.
- Bằng chứng cần thiết đã được bảo toàn.
- Nghĩa vụ thông báo và phối hợp đã được thực hiện hoặc có chủ sở hữu, thời hạn.
- Hành động còn mở có người chịu trách nhiệm và ngày hoàn tất.
- Hồ sơ sự cố và nhật ký quyết định đã được cập nhật.
- Rủi ro còn lại được chuyển vào quy trình quản lý rủi ro phù hợp.

Đóng sự cố không có nghĩa mọi hành động cải tiến đã hoàn tất. Có thể đóng hoạt động chỉ huy khẩn cấp và chuyển các hành động dài hạn sang kế hoạch khắc phục có theo dõi.

## 20. Rà soát sau sự cố và cải tiến

Sau khi kết thúc giai đoạn ứng phó, tổ chức cần tổ chức post-incident review hoặc lessons learned. Mục tiêu là hiểu điều gì đã xảy ra, điều gì hoạt động tốt, điều gì cần cải thiện và ai chịu trách nhiệm thực hiện.

### 20.1. Câu hỏi rà soát

- Sự cố được phát hiện và phân cấp có kịp thời không?
- IC có được chỉ định đúng lúc và có đủ thẩm quyền không?
- Cơ cấu vai trò có rõ ràng và phù hợp không?
- Thông tin tình huống có chính xác, nhất quán và cập nhật không?
- Quyết định quan trọng có đủ bằng chứng và đúng thẩm quyền không?
- Có hành động nào gây mất bằng chứng hoặc làm tăng tác động không?
- Phối hợp giữa kỹ thuật, nghiệp vụ, pháp lý và truyền thông có hiệu quả không?
- Nhà cung cấp có đáp ứng nghĩa vụ và thời gian phối hợp không?
- Việc phục hồi có đáp ứng yêu cầu nghiệp vụ không?
- Các kiểm soát nào cần thay đổi và rủi ro nào còn tồn tại?

### 20.2. Không biến rà soát thành tìm người đổ lỗi

Rà soát cần tập trung vào sự kiện, quyết định, điều kiện hệ thống và cơ hội cải tiến. Khi có dấu hiệu vi phạm cố ý, tổ chức xử lý theo quy trình điều tra riêng; không suy diễn trách nhiệm cá nhân chỉ từ kết quả sự cố.

### 20.3. Kế hoạch hành động

Mỗi phát hiện cần có:

- Mô tả vấn đề và bằng chứng.
- Nguyên nhân gốc hoặc giả thuyết cần xác minh.
- Hành động khắc phục/phòng ngừa.
- Chủ sở hữu và người phê duyệt.
- Mức ưu tiên, thời hạn và nguồn lực.
- Tiêu chí hoàn tất và cách kiểm tra hiệu lực.
- Trạng thái, bằng chứng đóng và rủi ro còn lại.

### 20.4. Cập nhật tài liệu quản trị

Kết quả rà soát có thể yêu cầu cập nhật playbook, danh sách liên hệ, ma trận thẩm quyền, bản đồ phụ thuộc, risk register, chính sách, hợp đồng hoặc chương trình đào tạo. IC cần bảo đảm phát hiện được chuyển đến đúng chủ sở hữu thay vì chỉ lưu trong báo cáo.

## 21. Diễn tập năng lực chỉ huy

Diễn tập giúp kiểm tra khả năng phối hợp và ra quyết định trước khi sự cố thật xảy ra. Không chỉ kiểm tra kỹ thuật; cần đánh giá khả năng IC duy trì bức tranh tình huống và điều phối người có thẩm quyền.

### 21.1. Các hình thức diễn tập

- **Tabletop exercise:** thảo luận theo kịch bản, tập trung vào quyết định, vai trò và thông tin.
- **Functional exercise:** các nhóm thực hiện một phần quy trình và phối hợp qua kênh mô phỏng.
- **Technical simulation:** kiểm tra khả năng phát hiện, điều tra, cô lập và phục hồi trong môi trường kiểm soát.
- **Crisis communication exercise:** kiểm tra phê duyệt và phát hành thông điệp nội bộ/bên ngoài.
- **Handover exercise:** mô phỏng bàn giao IC qua ca hoặc khi mức độ thay đổi.

### 21.2. Tiêu chí đánh giá IC

- Thời gian kích hoạt và chỉ định người chỉ huy.
- Mức rõ ràng của mục tiêu và ưu tiên.
- Khả năng phân công và xác nhận trách nhiệm.
- Chất lượng SITREP và COP.
- Thời gian ra quyết định và căn cứ.
- Khả năng chuyển cấp đúng lúc.
- Mức đầy đủ của nhật ký quyết định.
- Chất lượng phối hợp liên chức năng.
- Khả năng bàn giao mà không mất thông tin.
- Mức hoàn tất hành động sau diễn tập.

### 21.3. Học từ diễn tập

Sau diễn tập, cần ghi nhận điểm mạnh, khoảng trống, hành động, chủ sở hữu và thời hạn. Nếu phát hiện không có người thay thế IC hoặc danh sách liên hệ lỗi thời, cần xử lý như một vấn đề quản trị có chủ sở hữu và theo dõi.

## 22. Chỉ số theo dõi hiệu lực chỉ huy

Chỉ số giúp đánh giá cơ chế chỉ huy có hỗ trợ ứng phó hiệu quả hay không. Không nên dùng một chỉ số đơn lẻ để kết luận chất lượng IC.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian từ phát hiện đến kích hoạt chỉ huy | Tốc độ tổ chức phản ứng | Cần so sánh theo mức độ và loại sự cố |
| Thời gian chỉ định IC | Mức rõ ràng của cơ chế thẩm quyền | Tính cả trường hợp phải chuyển người chỉ huy |
| Thời gian tạo SITREP đầu tiên | Tốc độ hình thành bức tranh chung | Chất lượng và độ chính xác quan trọng hơn tốc độ đơn thuần |
| Tỷ lệ hành động có chủ sở hữu và thời hạn | Mức rõ ràng trách nhiệm | Kiểm tra hành động có được xác minh hoàn tất |
| Tỷ lệ quyết định quan trọng có nhật ký | Khả năng giải trình | Đánh giá chất lượng căn cứ và người quyết định |
| Thời gian chuyển cấp khi vượt thẩm quyền | Khả năng tiếp cận người ra quyết định | Xem cả độ phù hợp của cấp nhận |
| Tỷ lệ bàn giao đầy đủ | Khả năng duy trì chỉ huy liên tục | Kiểm tra người nhận hiểu và xác nhận tình hình |
| Tỷ lệ hành động sau sự cố hoàn tất đúng hạn | Hiệu quả cải tiến | Đo cả việc kiểm tra hiệu lực sau hoàn tất |
| Tỷ lệ diễn tập đạt mục tiêu | Mức sẵn sàng của cơ chế chỉ huy | Cần mục tiêu đo được và kịch bản phù hợp |
| Số lần chỉ thị mâu thuẫn hoặc trùng lặp | Chất lượng điều phối | Phân tích nguyên nhân về quyền hạn và kênh liên lạc |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, kỳ đo và ngưỡng hành động. Mục tiêu không phải giảm thời gian bằng mọi giá; quyết định nhanh nhưng thiếu căn cứ hoặc sai thẩm quyền có thể làm tăng rủi ro.

## 23. Ví dụ thực tế: điều phối sự cố nghi lộ dữ liệu khách hàng

Một doanh nghiệp phát hiện tài khoản dịch vụ của ứng dụng chăm sóc khách hàng có hoạt động truy cập bất thường. Nhóm SOC xác minh có truy vấn dữ liệu vượt mức thường lệ. Chưa rõ dữ liệu nào đã được xem hoặc xuất; dịch vụ chăm sóc khách hàng đang hoạt động và phụ thuộc vào tài khoản dịch vụ này.

### 23.1. Kích hoạt chỉ huy

Theo tiêu chí của tổ chức, sự cố được nâng lên mức cao do có khả năng liên quan dữ liệu khách hàng và tài khoản dịch vụ có phạm vi truy cập rộng. Người trực ca được chỉ định làm IC. IC mở kênh điều phối, gọi technical lead, SOC, chủ sở hữu dịch vụ, IAM, quyền riêng tư, pháp chế và người ghi nhận.

### 23.2. Thiết lập mục tiêu ban đầu

- Xác định phạm vi truy cập và dữ liệu có thể bị ảnh hưởng.
- Ngăn truy cập bất thường tiếp diễn.
- Bảo toàn log ứng dụng, IAM và nền tảng dữ liệu.
- Duy trì hoạt động chăm sóc khách hàng bằng phương án an toàn thay thế.
- Xác định nghĩa vụ thông báo và mốc quyết định.

### 23.3. Phân công

| Nhánh | Người phụ trách | Đầu ra |
|---|---|---|
| Điều tra | Technical lead và SOC | Dòng thời gian, dấu hiệu, phạm vi truy cập |
| IAM | Chủ sở hữu IAM | Trạng thái tài khoản, token, quyền và phương án thu hồi |
| Vận hành dịch vụ | Chủ sở hữu ứng dụng | Tác động nếu khóa tài khoản và phương án thay thế |
| Dữ liệu/quyền riêng tư | Privacy lead và chủ sở hữu dữ liệu | Loại dữ liệu, nhóm chủ thể và khả năng bị ảnh hưởng |
| Pháp lý | Legal counsel | Nghĩa vụ hợp đồng, thông báo và bảo toàn hồ sơ |
| Truyền thông | Communications lead | Thông điệp nội bộ và bản nháp khi cần |
| Ghi nhận | Scribe | SITREP, quyết định, hành động và mốc thời gian |

### 23.4. Quyết định ngăn chặn

Technical lead đề xuất thu hồi token và giới hạn quyền của tài khoản. Chủ sở hữu dịch vụ đánh giá phương án dùng tài khoản thay thế với quyền tối thiểu để duy trì hoạt động. IC yêu cầu xác minh token đang được dùng ở thành phần nào, tác động khi thu hồi và cách bảo toàn log. Người có thẩm quyền phê duyệt nếu hành động vượt giới hạn được ủy quyền. Quyết định và điều kiện được ghi vào decision log.

### 23.5. Theo dõi và báo cáo

IC yêu cầu cập nhật theo nhịp thống nhất. SITREP phân biệt dữ liệu đã xác minh với phạm vi đang điều tra; không khẳng định có rò rỉ nếu chưa có bằng chứng. Privacy lead và pháp chế đánh giá nghĩa vụ dựa trên thông tin đã xác nhận. Communications lead chuẩn bị thông điệp nhưng chỉ phát hành sau phê duyệt đúng quy trình.

### 23.6. Phục hồi và kết thúc

Sau khi thu hồi token, thay thông tin xác thực, thu hẹp quyền và xác minh giám sát, nhóm kỹ thuật kiểm tra hoạt động dịch vụ. Chủ sở hữu nghiệp vụ xác nhận dịch vụ hoạt động ổn định. IC kiểm tra quyền tạm thời, bằng chứng, nghĩa vụ thông báo và hành động còn mở. Khi tiêu chí kết thúc đạt, IC đóng giai đoạn chỉ huy khẩn cấp và chuyển các hành động cải tiến sang kế hoạch có chủ sở hữu.

Ví dụ cho thấy IC không cần tự điều tra truy vấn hoặc tự thay token. Vai trò của IC là giữ mục tiêu chung, điều phối chuyên môn, bảo đảm quyết định đúng thẩm quyền và theo dõi đến khi các điều kiện kết thúc được xác minh.

## 24. Những sai lầm thường gặp

- **Không chỉ định người chỉ huy:** nhiều nhóm tự ra quyết định và tạo chỉ thị mâu thuẫn.
- **Chọn IC chỉ dựa trên chức danh:** người được chỉ định không có thời gian, kỹ năng hoặc quyền hạn phù hợp.
- **IC làm thay chuyên gia:** người chỉ huy can thiệp vào thao tác kỹ thuật mà không có đủ thông tin chuyên môn.
- **Không công bố quyền hạn:** nhóm ứng phó không biết quyết định nào IC được phép đưa ra.
- **Chỉ tập trung vào kỹ thuật:** bỏ qua tác động nghiệp vụ, khách hàng, quyền riêng tư và nghĩa vụ hợp đồng.
- **Không có bức tranh tình huống chung:** các nhóm sử dụng mốc thời gian, phạm vi và giả thuyết khác nhau.
- **Không phân biệt giả thuyết với sự kiện:** thông tin chưa xác minh bị lan truyền như kết luận.
- **Họp liên tục nhưng không ra quyết định:** cuộc họp không có mục tiêu, người chịu trách nhiệm và thời hạn.
- **Không ghi nhật ký quyết định:** sau sự cố không thể giải thích vì sao chọn một hành động.
- **Bỏ qua bảo toàn bằng chứng:** thao tác khẩn cấp làm mất log hoặc thay đổi hiện trường mà không ghi nhận.
- **Truyền thông không thống nhất:** nhiều nhóm tự gửi thông tin ra ngoài.
- **Chậm chuyển cấp:** IC cố tự xử lý vấn đề vượt thẩm quyền hoặc nguồn lực.
- **Không bàn giao chính thức:** người mới thiếu bối cảnh và các quyết định đang mở.
- **Đóng sự cố quá sớm:** dịch vụ hoạt động lại nhưng quyền, giám sát hoặc nguyên nhân chưa được xác minh.
- **Không theo dõi hành động sau sự cố:** bài học được ghi nhận nhưng không có chủ sở hữu hoặc thời hạn.
- **Phụ thuộc một IC duy nhất:** không có người thay thế hoặc đào tạo kế nhiệm.

## 25. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức cung cấp dịch vụ trực tuyến phát hiện nhiều cảnh báo truy cập bất thường trên nền tảng quản lý khách hàng. Nhóm SOC cho rằng có thể có tài khoản đặc quyền bị lạm dụng; nhóm vận hành muốn tạm dừng một số chức năng để hạn chế truy cập; bộ phận kinh doanh lo ngại việc tạm dừng sẽ ảnh hưởng đến giao dịch của khách hàng. Nhà cung cấp nền tảng đang điều tra một sự kiện tương tự ở hạ tầng dùng chung. Chưa có bằng chứng xác nhận dữ liệu đã bị lấy ra.

Hãy thực hiện các yêu cầu sau:

1. Xác định tiêu chí kích hoạt và mức độ sự cố ban đầu; nêu thông tin cần xác minh.
2. Chỉ định cơ cấu chỉ huy và phân công ít nhất sáu nhánh công việc phù hợp.
3. Xây dựng ba mục tiêu ứng phó trong giai đoạn đầu.
4. Nêu cách IC xử lý bất đồng giữa nhóm vận hành và kinh doanh về việc tạm dừng chức năng.
5. Soạn một SITREP ngắn, phân biệt sự kiện đã xác minh, giả thuyết và thông tin còn thiếu.
6. Xác định các quyết định cần ghi nhật ký và trường hợp phải chuyển cấp.
7. Nêu yêu cầu phối hợp với nhà cung cấp, pháp chế, quyền riêng tư và truyền thông.
8. Đề xuất tiêu chí phục hồi, kết thúc sự cố và các hành động rà soát sau sự cố.

Một phương án phù hợp cần chỉ định một IC duy nhất, phân công technical lead, SOC, vận hành, chủ sở hữu nghiệp vụ, pháp chế/quyền riêng tư, truyền thông và người ghi nhận. Mục tiêu đầu tiên nên tập trung xác minh phạm vi, hạn chế truy cập bất thường và bảo toàn bằng chứng. Quyết định tạm dừng chức năng cần dựa trên tác động và lựa chọn thay thế, có người phê duyệt đúng thẩm quyền và điều kiện xem xét lại. SITREP phải ghi rõ chưa có bằng chứng xác nhận dữ liệu bị lấy ra; thông tin về sự kiện tại nhà cung cấp cần được xác minh độc lập. Phục hồi chỉ được xác nhận sau khi quyền, cấu hình, giám sát và hoạt động nghiệp vụ được kiểm tra.

## Kết luận

Incident Commander là đầu mối chịu trách nhiệm điều phối tổng thể hoạt động ứng phó, duy trì mục tiêu chung, phân công trách nhiệm, quản lý thông tin và bảo đảm quyết định được đưa ra đúng thẩm quyền. Chỉ huy hiệu quả cần được chuẩn bị trước bằng chính sách, tiêu chí kích hoạt, ma trận quyền hạn, người thay thế, cơ cấu vai trò và kênh liên lạc. Trong sự cố, IC duy trì bức tranh tình huống thống nhất, điều phối ngăn chặn, khắc phục, phục hồi, truyền thông và phối hợp bên thứ ba; đồng thời bảo đảm nhật ký quyết định, bằng chứng và bàn giao được thực hiện đầy đủ. Sau sự cố, các phát hiện phải chuyển thành hành động có chủ sở hữu, thời hạn và tiêu chí kiểm tra để nâng cao năng lực ứng phó của tổ chức.
