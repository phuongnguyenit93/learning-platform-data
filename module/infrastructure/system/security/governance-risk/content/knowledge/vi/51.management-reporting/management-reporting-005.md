# Risk appetite breach

## 1. Risk appetite breach là gì?

**Risk appetite breach (trường hợp vượt khẩu vị rủi ro)** xảy ra khi mức rủi ro thực tế hoặc dự kiến của tổ chức vượt quá giới hạn mà cấp có thẩm quyền đã xác định là có thể chấp nhận để theo đuổi mục tiêu. Việc vượt ngưỡng có thể liên quan đến một rủi ro riêng lẻ, một nhóm rủi ro, một chỉ số cảnh báo, một giới hạn tổn thất hoặc tổng mức phơi nhiễm của tổ chức.

Khẩu vị rủi ro thể hiện mức và loại rủi ro tổ chức sẵn sàng chấp nhận trong quá trình thực hiện chiến lược. Khi một chỉ số hoặc đánh giá rủi ro vượt ngưỡng, tổ chức cần xác định mức độ, thời gian, nguyên nhân, tác động, người chịu trách nhiệm và quyết định xử lý. Một breach không tự động có nghĩa đã xảy ra tổn thất; nó có thể là tín hiệu cho thấy mức phơi nhiễm đang vượt giới hạn đã được phê duyệt và cần hành động trước khi sự cố xảy ra.

Ví dụ, tổ chức quy định không chấp nhận việc tài khoản đặc quyền không được giám sát trong môi trường production. Một báo cáo phát hiện nhiều tài khoản quản trị không gửi log về hệ thống giám sát. Đây có thể là breach đối với tuyên bố khẩu vị hoặc ngưỡng kiểm soát đã phê duyệt, ngay cả khi chưa phát hiện hành vi lạm dụng. Tổ chức phải xác minh phạm vi, khôi phục giám sát, đánh giá rủi ro còn lại và báo cáo đúng cấp.

Trong module **SECURITY_GOVERNANCE_RISK**, quản lý risk appetite breach kết nối khẩu vị rủi ro với risk register, KRI, control, treatment plan, risk exception và management reporting. Mục tiêu là bảo đảm mọi trường hợp vượt ngưỡng được nhận diện, đánh giá, chuyển cấp, quyết định và theo dõi bằng bằng chứng có thể truy vết.

## 2. Phân biệt risk appetite, risk tolerance, risk capacity và breach

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk appetite – Khẩu vị rủi ro | Mức và loại rủi ro tổ chức sẵn sàng chấp nhận khi theo đuổi mục tiêu | Chấp nhận một mức gián đoạn giới hạn đối với dịch vụ nội bộ |
| Risk tolerance – Ngưỡng chấp nhận | Giới hạn cụ thể cho một chỉ số hoặc loại rủi ro | Tỷ lệ hệ thống trọng yếu không đạt baseline không vượt ngưỡng đã duyệt |
| Risk capacity – Năng lực chịu đựng rủi ro | Mức rủi ro tối đa tổ chức có thể chịu trước khi đe dọa khả năng tồn tại, nghĩa vụ hoặc mục tiêu trọng yếu | Tổn thất, gián đoạn hoặc trách nhiệm pháp lý mà tổ chức không thể hấp thụ |
| Risk limit – Giới hạn rủi ro | Ngưỡng vận hành hoặc giới hạn định lượng được giao cho đơn vị, dịch vụ hoặc hoạt động | Giới hạn số tài khoản đặc quyền chưa rà soát |
| Risk indicator – Chỉ báo rủi ro | Chỉ số theo dõi mức phơi nhiễm hoặc xu hướng rủi ro | Số finding cấu hình Critical đang mở |
| Risk appetite breach | Trường hợp mức rủi ro hoặc chỉ số vượt giới hạn đã được phê duyệt | Finding Critical quá hạn làm mức phơi nhiễm vượt ngưỡng |

Khẩu vị thường được thể hiện ở cấp chiến lược và có thể được cụ thể hóa thành tolerance, limit và KRI. Capacity là giới hạn trên mà tổ chức không thể vượt mà vẫn duy trì hoạt động hoặc đáp ứng nghĩa vụ. Khẩu vị cần nằm trong capacity và các giới hạn pháp lý, hợp đồng hoặc an toàn bắt buộc.

Một KRI vượt ngưỡng cảnh báo chưa chắc đã là breach chính thức nếu ngưỡng đó chỉ là tín hiệu sớm. Ngược lại, một breach có thể phát sinh từ đánh giá chuyên môn hoặc sự kiện định tính dù chưa có chỉ số tự động vượt giới hạn. Chính sách cần định nghĩa rõ ngưỡng cảnh báo, ngưỡng breach và người có quyền xác nhận.

## 3. Vì sao cần quản lý trường hợp vượt khẩu vị?

Nếu tổ chức chỉ theo dõi điểm rủi ro mà không có cơ chế xử lý vượt ngưỡng, khẩu vị rủi ro sẽ không có tác dụng quản trị. Breach có thể tồn tại lâu, bị chia nhỏ giữa nhiều đơn vị hoặc chỉ được phát hiện khi kiểm toán hay sự cố xảy ra.

Quản lý breach giúp:

- Phát hiện sớm mức phơi nhiễm vượt giới hạn được phê duyệt.
- Xác định tác động đến mục tiêu, dịch vụ, khách hàng và nghĩa vụ.
- Đưa quyết định đến đúng cấp có thẩm quyền.
- Ưu tiên nguồn lực và hành động khắc phục.
- Quản lý ngoại lệ có thời hạn, điều kiện và chủ sở hữu.
- Theo dõi rủi ro còn lại trong thời gian xử lý.
- Nhận diện xu hướng breach lặp lại hoặc tập trung ở một đơn vị.
- Cung cấp báo cáo minh bạch cho lãnh đạo và hội đồng quản trị.
- Tạo bằng chứng cho kiểm toán và giải trình.

Một breach được phát hiện và xử lý kịp thời có thể cho thấy cơ chế giám sát đang hoạt động. Điều đáng lo ngại là breach bị che giấu, không có owner, không được chuyển cấp hoặc được gia hạn liên tục mà không giảm rủi ro.

## 4. Những trường hợp có thể tạo thành breach

Risk appetite breach không chỉ giới hạn ở một điểm số tổng hợp. Các tình huống thường gặp gồm:

### 4.1. Vượt ngưỡng định lượng

- Tỷ lệ hệ thống trọng yếu chưa vá vượt ngưỡng.
- Số finding Critical hoặc High quá hạn vượt giới hạn.
- Thời gian gián đoạn dịch vụ vượt impact tolerance.
- Số tài khoản đặc quyền không được rà soát vượt ngưỡng.
- Tỷ lệ giao dịch bất thường hoặc tổn thất vượt mức đã duyệt.
- Mức tập trung vào một nhà cung cấp vượt giới hạn nội bộ.

### 4.2. Sự kiện định tính vượt khẩu vị

- Có dấu hiệu dữ liệu nhạy cảm bị truy cập trái phép.
- Một kiểm soát bắt buộc bị vô hiệu hóa hoặc bị bỏ qua.
- Tổ chức không thể đáp ứng nghĩa vụ pháp lý hoặc hợp đồng.
- Có hành vi gian lận, lạm dụng quyền hoặc vi phạm đạo đức nghiêm trọng.
- Phương án dự phòng không thể đáp ứng dịch vụ trọng yếu.
- Một quyết định kinh doanh tạo ra rủi ro mà tổ chức đã tuyên bố không chấp nhận.

### 4.3. Breach tích lũy hoặc mang tính hệ thống

Nhiều sai lệch riêng lẻ có thể cùng tạo ra mức phơi nhiễm tổng thể vượt khẩu vị. Ví dụ, mỗi đơn vị có một số finding quá hạn dưới giới hạn cục bộ, nhưng tổng số finding trên các hệ thống trọng yếu đã vượt mức tổ chức cho phép. Tổ chức cần theo dõi cả mức đơn vị, mức danh mục và mức toàn doanh nghiệp.

### 4.4. Breach dự kiến

Tổ chức có thể dự báo sẽ vượt ngưỡng trước khi breach thực sự xảy ra. Ví dụ, một nhà cung cấp thông báo sẽ ngừng dịch vụ trong khi phương án chuyển đổi chưa sẵn sàng; dự báo backlog cho thấy impact tolerance sẽ bị vượt; hoặc ngân sách xử lý lỗ hổng đã bị cắt khiến mục tiêu remediation không thể đạt. Trường hợp dự kiến vượt ngưỡng cần được báo cáo sớm, không chờ đến khi số đo chính thức vượt giới hạn.

## 5. Tuyên bố khẩu vị rủi ro và cách cụ thể hóa

Một risk appetite statement tốt cần mô tả loại rủi ro, mức chấp nhận, giới hạn, phạm vi và cách giám sát. Tuyên bố chung như “tổ chức có khẩu vị rủi ro thấp” chưa đủ để đơn vị vận hành quyết định.

Có thể cấu trúc tuyên bố theo các thành phần:

1. **Risk domain:** lĩnh vực rủi ro, ví dụ bảo mật dữ liệu, khả năng sẵn sàng, bên thứ ba hoặc tuân thủ.
2. **Appetite position:** không chấp nhận, thấp, vừa phải hoặc chấp nhận có điều kiện.
3. **Scope:** dịch vụ, dữ liệu, hệ thống, pháp nhân hoặc hoạt động áp dụng.
4. **Limit/tolerance:** ngưỡng định lượng hoặc tiêu chí định tính.
5. **Measurement:** cách đo, nguồn dữ liệu và tần suất.
6. **Owner:** người chịu trách nhiệm theo dõi và báo cáo.
7. **Escalation:** điều kiện và cấp phải nhận thông báo.
8. **Response:** hành động hoặc quyết định cần xem xét khi vượt ngưỡng.

### 5.1. Ví dụ tuyên bố

| Lĩnh vực | Tuyên bố minh họa | Cách giám sát |
|---|---|---|
| Bảo mật dữ liệu khách hàng | Không chấp nhận truy cập trái phép đã được xác nhận vào dữ liệu khách hàng | Incident, DLP, access review và điều tra |
| Tài khoản đặc quyền | Chỉ chấp nhận tài khoản đặc quyền có owner, xác thực phù hợp và giám sát | KRI về tài khoản thiếu owner, MFA và log |
| Lỗ hổng trọng yếu | Không chấp nhận lỗ hổng Critical quá thời hạn xử lý được phê duyệt trên tài sản trọng yếu nếu không có ngoại lệ hợp lệ | Vulnerability dashboard và exception register |
| Khả năng sẵn sàng | Dịch vụ quan trọng không được vượt impact tolerance đã phê duyệt | Service availability, transaction success và backlog |
| Nhà cung cấp | Không chấp nhận vendor trọng yếu xử lý dữ liệu nhạy cảm khi chưa hoàn tất điều kiện thẩm định bắt buộc | Vendor register, evidence status và approval gate |
| Tuân thủ | Không chấp nhận hành vi vi phạm nghĩa vụ bắt buộc đã xác định áp dụng | Compliance monitoring, legal review và audit findings |

Các ví dụ cần được điều chỉnh theo bối cảnh, nghĩa vụ và năng lực của tổ chức. Không nên sao chép thành giới hạn chính thức nếu chưa được phân tích và phê duyệt.

## 6. Thiết kế ngưỡng cảnh báo và ngưỡng breach

Một chỉ số có thể có nhiều mức để hỗ trợ hành động sớm:

- **Normal:** nằm trong mức hoạt động bình thường.
- **Early warning:** có xu hướng tiến gần giới hạn; cần điều tra hoặc tăng giám sát.
- **Threshold breach:** vượt giới hạn đã được phê duyệt; cần chuyển cấp và quyết định xử lý.
- **Critical breach:** mức vượt ngưỡng có thể gây tác động nghiêm trọng hoặc cần hành động tức thời.

Ví dụ, tổ chức đặt giới hạn số finding High quá hạn trên hệ thống trọng yếu. Khi số lượng tăng gần giới hạn, nhóm quản trị rủi ro cảnh báo owner và theo dõi xu hướng. Khi vượt giới hạn, breach được ghi nhận và chuyển cấp. Nếu finding liên quan dữ liệu đang bị phơi lộ, phải xử lý ngay theo incident process, không chờ báo cáo định kỳ.

### 6.1. Nguyên tắc thiết kế ngưỡng

- Có liên hệ với mục tiêu và khẩu vị đã được phê duyệt.
- Đo được và có nguồn dữ liệu đáng tin cậy.
- Có định nghĩa rõ tử số, mẫu số, phạm vi và cửa sổ thời gian.
- Phân biệt ngưỡng cảnh báo với ngưỡng breach.
- Có owner, tần suất theo dõi và thời hạn phản hồi.
- Tính đến mùa vụ, xu hướng, mức độ trọng yếu và khả năng đo.
- Không che khuất sự kiện nghiêm trọng bằng trung bình hoặc tổng hợp.
- Có quy tắc xử lý dữ liệu thiếu, chậm hoặc không chính xác.
- Được rà soát khi mô hình kinh doanh, dịch vụ hoặc rủi ro thay đổi.

### 6.2. Ngưỡng định lượng và định tính

Ngưỡng định lượng phù hợp với chỉ số có thể đo, ví dụ thời gian gián đoạn, số finding hoặc tỷ lệ bao phủ. Ngưỡng định tính phù hợp với sự kiện mà một lần xảy ra đã không thể chấp nhận, ví dụ truy cập trái phép đã xác nhận vào dữ liệu được bảo vệ hoặc bỏ qua một nghĩa vụ bắt buộc.

Không nên ép mọi tuyên bố khẩu vị thành một con số. Một số điều kiện cần được diễn đạt bằng sự kiện, trạng thái hoặc quyết định có thẩm quyền.

## 7. KRI và cơ chế cảnh báo sớm

**Key Risk Indicator (KRI)** là chỉ số giúp theo dõi mức phơi nhiễm, xu hướng hoặc điều kiện có thể làm tăng rủi ro. KRI có thể là chỉ số dẫn dắt (leading) hoặc chỉ số phản ánh kết quả đã xảy ra (lagging).

Ví dụ:

| KRI | Loại | Ý nghĩa |
|---|---|---|
| Số tài khoản đặc quyền chưa có owner | Leading | Cho thấy nguy cơ quản lý danh tính chưa đầy đủ |
| Tỷ lệ finding High quá hạn | Leading | Cho thấy năng lực xử lý hoặc ưu tiên chưa đáp ứng |
| Số lần dịch vụ vượt impact tolerance | Lagging | Phản ánh tác động đã xảy ra |
| Tỷ lệ vendor trọng yếu thiếu evidence còn hiệu lực | Leading | Cho thấy khoảng trống assurance bên thứ ba |
| Số sự cố dữ liệu đã xác nhận | Lagging | Phản ánh sự kiện gây ảnh hưởng |
| Tỷ lệ log từ hệ thống trọng yếu bị gián đoạn | Leading | Cho thấy khả năng phát hiện có thể suy giảm |

KRI cần có định nghĩa, nguồn, tần suất, owner, ngưỡng và hành động. Một chỉ số chỉ có giá trị nếu tổ chức biết phải làm gì khi nó thay đổi.

### 7.1. Phân biệt KRI, KPI và KCI

| Chỉ số | Tập trung | Ví dụ |
|---|---|---|
| KRI | Mức phơi nhiễm hoặc xu hướng rủi ro | Số finding nghiêm trọng quá hạn |
| KPI | Hiệu quả thực hiện mục tiêu hoặc hoạt động | Tỷ lệ yêu cầu hỗ trợ xử lý đúng SLA |
| KCI – Key Control Indicator | Trạng thái hoặc hiệu lực của kiểm soát | Tỷ lệ tài khoản đặc quyền được rà soát đúng kỳ |

Một chỉ số có thể cung cấp thông tin cho nhiều mục tiêu, nhưng cần xác định cách diễn giải. Tỷ lệ hoàn thành đào tạo cao là KPI hoặc KCI; nó không tự chứng minh rủi ro phishing đã giảm.

### 7.2. Tránh thao túng chỉ số

Không nên cải thiện KRI bằng cách đổi mẫu số, loại tài sản khó đo hoặc hạ mức độ finding mà không có căn cứ. Mọi thay đổi định nghĩa, nguồn và ngưỡng phải được kiểm soát phiên bản. Báo cáo nên thể hiện dữ liệu thiếu và giới hạn đo lường thay vì bỏ qua.

## 8. Nhận diện và xác minh breach

Một tín hiệu vượt ngưỡng cần được xác minh trước khi kết luận chính thức, trừ trường hợp cần hành động khẩn cấp để ngăn thiệt hại. Quy trình xác minh gồm:

1. Kiểm tra nguồn dữ liệu, thời điểm và độ đầy đủ.
2. Xác nhận chỉ số được tính đúng theo định nghĩa đã phê duyệt.
3. Xác định phạm vi tài sản, dịch vụ, đơn vị và thời kỳ.
4. Phân biệt sự kiện thực tế, dự báo, false positive và dữ liệu chưa xác minh.
5. Liên kết với risk scenario, control và nghĩa vụ liên quan.
6. Xác định breach ở cấp đơn vị, danh mục hay toàn tổ chức.
7. Ghi mức độ, thời điểm bắt đầu và thời gian tồn tại.
8. Xác định người có trách nhiệm xác nhận và chuyển cấp.

Không nên chờ xác minh hoàn tất mới kích hoạt hành động bảo vệ nếu dấu hiệu cho thấy nguy cơ nghiêm trọng. Có thể ghi trạng thái “suspected breach” hoặc “under assessment”, thực hiện biện pháp tạm thời và cập nhật kết luận khi có bằng chứng.

### 8.1. Phân biệt breach thật, false positive và unknown

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Confirmed breach | Dữ liệu và tiêu chí xác nhận đã vượt ngưỡng | Mở breach record, chuyển cấp và quản lý hành động |
| Suspected breach | Có dấu hiệu đáng tin nhưng chưa đủ xác minh | Tăng giám sát, bảo vệ và xác minh khẩn trương |
| False positive | Kết quả sai do rule, dữ liệu hoặc cách tính, có bằng chứng | Ghi lý do, sửa nguồn/rule và giữ lịch sử |
| Unknown | Thiếu dữ liệu hoặc nguồn không hoạt động nên chưa kết luận được | Xử lý khoảng trống dữ liệu; không coi là đạt |
| Forecast breach | Dự báo sẽ vượt ngưỡng trong thời gian tới | Báo sớm, xây phương án và quyết định trước khi vượt |

Unknown không đồng nghĩa compliant. Nếu dữ liệu không được thu thập, tổ chức có thể đang mất khả năng quan sát một rủi ro quan trọng.

## 9. Đánh giá mức độ và phạm vi breach

Sau khi nhận diện, cần xác định mức độ vượt ngưỡng và hậu quả. Có thể đánh giá:

- Khoảng cách giữa giá trị thực tế và ngưỡng.
- Thời gian vượt ngưỡng và tốc độ thay đổi.
- Số dịch vụ, tài sản, khách hàng hoặc đơn vị bị ảnh hưởng.
- Mức nhạy cảm của dữ liệu và tính trọng yếu của dịch vụ.
- Khả năng xảy ra và tác động của risk scenario.
- Control đang hoạt động và phần kiểm soát bị suy giảm.
- Nghĩa vụ pháp lý, hợp đồng và thời hạn cần đáp ứng.
- Khả năng khắc phục và thời gian đưa rủi ro về trong khẩu vị.
- Mức độ lặp lại và nguyên nhân hệ thống.

### 9.1. Không chỉ đo độ lớn của breach

Một chỉ số vượt ngưỡng ít nhưng liên quan đến một nghĩa vụ bắt buộc hoặc tài sản cực kỳ trọng yếu có thể cần ưu tiên cao hơn một chỉ số vượt nhiều nhưng tác động thấp. Cần kết hợp mức vượt, hậu quả, tốc độ, khả năng kiểm soát và nghĩa vụ.

### 9.2. Breach đơn lẻ và breach tích lũy

Một breach đơn lẻ có thể được xử lý tại đơn vị sở hữu. Breach tích lũy có thể cho thấy vấn đề quản trị toàn tổ chức, chẳng hạn nhiều đơn vị thiếu nhân lực xử lý lỗ hổng hoặc nhiều vendor trọng yếu không đáp ứng điều kiện evidence. Cần tổng hợp và chuyển cấp theo quy mô tác động.

## 10. Quy trình ứng phó khi vượt khẩu vị

### Bước 1. Ghi nhận breach

Tạo mã định danh, ghi thời điểm phát hiện, nguồn, chỉ số hoặc sự kiện, ngưỡng liên quan và trạng thái xác minh. Lưu dữ liệu gốc và phiên bản định nghĩa.

### Bước 2. Xác minh và phân loại

Kiểm tra dữ liệu, phạm vi, thời gian, severity và loại breach. Nếu có nguy cơ đang diễn ra, thực hiện biện pháp bảo vệ theo playbook trong thẩm quyền.

### Bước 3. Thông báo và chuyển cấp

Thông báo risk owner, control owner, quản lý đơn vị và chức năng quản trị rủi ro theo thời hạn. Nếu vượt ngưỡng nghiêm trọng, có thể phải báo ngay cho lãnh đạo hoặc hội đồng theo escalation policy.

### Bước 4. Đánh giá tác động và nguyên nhân

Xác định risk scenario, tài sản, khách hàng, dịch vụ, nghĩa vụ và control liên quan. Phân tích nguyên nhân trực tiếp và nguyên nhân hệ thống.

### Bước 5. Xác định biện pháp tức thời

Giảm phơi lộ, giới hạn chức năng, thu hồi quyền, tăng giám sát, chuyển sang phương án dự phòng hoặc dừng hoạt động có rủi ro theo thẩm quyền. Không chờ kế hoạch dài hạn nếu nguy cơ đang diễn ra.

### Bước 6. Xây dựng phương án xử lý

So sánh giảm thiểu, tránh, chuyển giao hoặc chấp nhận có điều kiện. Xác định nguồn lực, thời hạn, phụ thuộc và tác động đến mục tiêu.

### Bước 7. Phê duyệt quyết định

Trình đúng cấp theo mức độ, loại rủi ro, khẩu vị và ma trận thẩm quyền. Người phê duyệt cần hiểu breach, residual risk, điều kiện và thời hạn.

### Bước 8. Triển khai và theo dõi

Giao action owner, theo dõi tiến độ, KRI, biện pháp tạm thời và điều kiện chuyển cấp. Nếu tình hình xấu đi, nâng mức và báo cáo lại.

### Bước 9. Xác minh đưa rủi ro về trong khẩu vị

Kiểm tra kết quả bằng evidence, cập nhật risk assessment và xác nhận chỉ số đã trở lại mức chấp nhận. Không đóng chỉ vì action đã triển khai.

### Bước 10. Đóng breach và rút kinh nghiệm

Ghi kết luận, người xác nhận, thời điểm, hành động còn mở và bài học. Nếu nguyên nhân có tính hệ thống, tạo chương trình cải thiện hoặc thay đổi chính sách.

~~~mermaid
flowchart TD
    A[Chỉ số hoặc sự kiện vượt ngưỡng] --> B[Ghi nhận và xác minh]
    B --> C{Breach được xác nhận?}
    C -- Chưa --> D[Suspected hoặc Unknown; bảo vệ và xác minh tiếp]
    D --> B
    C -- Có --> E[Đánh giá mức độ và phạm vi]
    E --> F[Chuyển cấp risk owner và quản lý]
    F --> G[Biện pháp tức thời]
    G --> H[Phân tích nguyên nhân và phương án]
    H --> I[Phê duyệt quyết định]
    I --> J[Triển khai và theo dõi]
    J --> K{Rủi ro đã về trong khẩu vị?}
    K -- Chưa --> H
    K -- Có --> L[Xác minh evidence và đóng breach]
    L --> M[Báo cáo và bài học]
~~~

## 11. Các phương án xử lý breach

Khi rủi ro vượt khẩu vị, tổ chức cần chọn phương án phù hợp với nghĩa vụ, mục tiêu và khả năng kiểm soát:

| Phương án | Ý nghĩa | Ví dụ |
|---|---|---|
| Reduce/Mitigate | Giảm likelihood hoặc impact bằng kiểm soát | Bổ sung MFA, phân đoạn mạng, tăng giám sát hoặc khắc phục lỗ hổng |
| Avoid | Dừng hoặc thay đổi hoạt động tạo ra rủi ro | Không đưa chức năng có rủi ro cao vào production |
| Transfer/Share | Chuyển giao hoặc chia sẻ một phần tác động theo hợp đồng/bảo hiểm | Bảo hiểm rủi ro mạng hoặc điều khoản trách nhiệm vendor |
| Accept | Chấp nhận residual risk theo thẩm quyền và trong giới hạn được phép | Chấp nhận rủi ro còn lại có thời hạn kèm biện pháp bù trừ |
| Restrict | Thu hẹp phạm vi, người dùng, dữ liệu hoặc chức năng | Giới hạn truy cập API trong thời gian khắc phục |
| Suspend | Tạm dừng hoạt động hoặc tích hợp | Ngắt kết nối vendor khi có nguy cơ nghiêm trọng |

Chấp nhận rủi ro không phải cách mặc định để xử lý breach. Người có thẩm quyền phải cân nhắc nghĩa vụ, capacity, tác động và khả năng giảm thiểu. Không thể dùng phê duyệt nội bộ để hợp thức hóa vi phạm pháp luật, điều khoản bắt buộc hoặc yêu cầu an toàn mà tổ chức không có quyền miễn trừ.

### 11.1. Biện pháp tức thời và biện pháp dài hạn

Biện pháp tức thời giúp giảm thiệt hại trong khi phương án đầy đủ đang được xây dựng. Ví dụ, khóa tài khoản không cần thiết, hạn chế truy cập, tăng tần suất giám sát hoặc chuyển sang dịch vụ dự phòng. Biện pháp dài hạn có thể gồm thay đổi kiến trúc, bổ sung năng lực, sửa quy trình, thay nhà cung cấp hoặc đầu tư công nghệ.

Hai loại cần có owner, thời hạn và tiêu chí xác minh. Biện pháp tạm thời cần ngày hết hạn và kế hoạch thay thế; không để ngoại lệ tạm thời trở thành cấu hình lâu dài mà không được đánh giá lại.

## 12. Quản lý risk acceptance và exception

Khi tổ chức quyết định chấp nhận residual risk đang vượt hoặc có khả năng vượt khẩu vị, cần áp dụng cơ chế ngoại lệ theo thẩm quyền. Hồ sơ nên có:

- Risk ID và breach ID.
- Mô tả tình huống, nguyên nhân và phạm vi.
- Giá trị thực tế, ngưỡng và thời gian vượt.
- Tác động, likelihood và residual risk.
- Lý do chưa thể giảm thiểu ngay.
- Phương án thay thế và biện pháp bù trừ.
- Người chịu trách nhiệm và cấp phê duyệt.
- Thời hạn, điều kiện, KRI và ngày rà soát.
- Kế hoạch đưa rủi ro về trong khẩu vị.

Ngoại lệ phải có giới hạn và không được dùng để che giấu breach. Báo cáo quản trị cần hiển thị riêng số breach đang mở, số ngoại lệ đã được duyệt, thời gian tồn tại và ngoại lệ sắp hết hạn.

### 12.1. Gia hạn ngoại lệ

Gia hạn cần đánh giá lại rủi ro, bằng chứng, tiến độ remediation, thay đổi bối cảnh và biện pháp bù trừ. Không tự động gia hạn vì action chưa hoàn thành. Người phê duyệt cần xem xét lý do chậm, hậu quả và phương án thay thế.

## 13. Trách nhiệm và thẩm quyền quyết định

| Vai trò | Trách nhiệm |
|---|---|
| Board/Risk committee | Phê duyệt khẩu vị, xem xét breach trọng yếu và quyết định theo thẩm quyền được giao |
| Executive management | Điều phối nguồn lực, quyết định ưu tiên và xử lý breach vượt quyền đơn vị |
| Chief risk officer/Risk function | Duy trì phương pháp, tổng hợp breach, thách thức đánh giá và báo cáo xu hướng |
| Risk owner | Chịu trách nhiệm về risk scenario, phương án xử lý và residual risk |
| Control owner | Xác minh trạng thái kiểm soát, evidence và hành động khắc phục |
| Business/service owner | Đánh giá tác động đến mục tiêu, khách hàng và dịch vụ |
| Security team | Phân tích rủi ro an toàn thông tin, sự cố và biện pháp kỹ thuật |
| Legal/Compliance/Privacy | Xác minh nghĩa vụ, giới hạn chấp nhận và yêu cầu thông báo |
| Finance | Đánh giá tác động tài chính, ngân sách và khả năng chịu đựng |
| Internal audit/assurance | Đánh giá độc lập theo phạm vi, không thay thế trách nhiệm quản lý |

Ma trận thẩm quyền cần xác định loại breach nào risk owner được xử lý, trường hợp nào cần executive management và trường hợp nào phải trình hội đồng hoặc ủy ban rủi ro. Không nên để người sở hữu rủi ro tự phê duyệt mọi ngoại lệ nếu mức độ vượt quá quyền hạn của họ.

## 14. Thời hạn thông báo và escalation

Thời hạn cần được xác định theo mức độ và nghĩa vụ. Có thể thiết kế các mốc:

- **Immediate:** nguy cơ nghiêm trọng đang diễn ra, ảnh hưởng dữ liệu nhạy cảm hoặc dịch vụ trọng yếu.
- **Expedited:** breach High hoặc dự kiến vượt ngưỡng trong thời gian ngắn.
- **Routine:** breach mức thấp hơn, được kiểm soát nhưng vẫn cần kế hoạch và theo dõi.

Tổ chức cần định nghĩa thời hạn cụ thể trong chính sách, phân biệt giờ làm việc và thời gian liên tục, đồng thời quy định kênh chính và dự phòng. Các mốc minh họa không thay thế thời hạn pháp lý hoặc hợp đồng.

Nếu người nhận không phản hồi, cần chuyển cấp đến người thay thế hoặc cấp quản lý. Không để breach nghiêm trọng chờ báo cáo định kỳ hàng tháng.

## 15. Báo cáo breach cho lãnh đạo

Báo cáo quản trị cần trả lời:

1. Điều gì đã vượt ngưỡng và ngưỡng nào bị vượt?
2. Breach được xác nhận khi nào, kéo dài bao lâu?
3. Dịch vụ, dữ liệu, khách hàng hoặc đơn vị nào bị ảnh hưởng?
4. Mức độ và xu hướng đang tăng hay giảm?
5. Nguyên nhân và control gap là gì?
6. Biện pháp tức thời nào đã được thực hiện?
7. Residual risk hiện tại là gì?
8. Ai là owner, thời hạn và tiến độ xử lý?
9. Có ngoại lệ hoặc quyết định chấp nhận nào đang hiệu lực?
10. Lãnh đạo cần quyết định, hỗ trợ hoặc phân bổ nguồn lực gì?

Không nên chỉ báo cáo một màu đỏ hoặc một điểm số. Báo cáo cần nêu mức vượt, tác động, độ tin cậy của dữ liệu, quyết định và hành động cụ thể.

### 15.1. Cấu trúc báo cáo một breach

| Trường | Nội dung |
|---|---|
| Breach ID | Mã định danh |
| Risk ID | Rủi ro liên quan |
| Appetite/limit reference | Tuyên bố và ngưỡng đã phê duyệt |
| Actual value | Giá trị thực tế và thời điểm |
| Breach magnitude | Mức vượt ngưỡng |
| Duration | Thời gian tồn tại |
| Scope and impact | Dịch vụ, dữ liệu, đơn vị, khách hàng và tác động |
| Cause | Nguyên nhân trực tiếp và nguyên nhân hệ thống |
| Current controls | Kiểm soát đang hoạt động và gap |
| Immediate action | Biện pháp tức thời |
| Residual risk | Mức rủi ro còn lại |
| Decision required | Quyết định cần lãnh đạo đưa ra |
| Owner and due date | Người chịu trách nhiệm và thời hạn |
| Status | Trạng thái xử lý và ngày cập nhật |

## 16. Báo cáo danh mục và xu hướng breach

Ngoài báo cáo từng trường hợp, cần có báo cáo tổng hợp để lãnh đạo hiểu mức phơi nhiễm toàn tổ chức.

Các chiều tổng hợp có thể gồm:

- Breach theo lĩnh vực: dữ liệu, IAM, cloud, vendor, vận hành, tuân thủ.
- Breach theo severity và cấp phê duyệt.
- Breach theo đơn vị, dịch vụ, pháp nhân hoặc khu vực.
- Số breach mới, đang mở, đã đóng và tái diễn.
- Thời gian trung bình vượt ngưỡng.
- Số breach có ngoại lệ và thời gian ngoại lệ.
- Số action quá hạn và nguyên nhân.
- Tỷ lệ breach được đưa về trong khẩu vị đúng hạn.
- Mức tập trung breach theo control owner hoặc vendor.
- Xu hướng KRI và forecast breach.

### 16.1. Ví dụ dashboard

| Chỉ số | Kỳ này (minh họa) | Kỳ trước (minh họa) | Ý nghĩa |
|---|---:|---:|---|
| Breach đang mở | 8 | 5 | Mức phơi nhiễm đang cần xử lý |
| Breach Critical/High | 3 | 2 | Các trường hợp cần giám sát lãnh đạo |
| Breach quá hạn xử lý | 2 | 1 | Năng lực remediation hoặc quản trị thời hạn |
| Breach lặp lại | 2 | 1 | Dấu hiệu nguyên nhân hệ thống chưa được giải quyết |
| Ngoại lệ còn hiệu lực | 6 | 7 | Rủi ro được chấp nhận có điều kiện |
| Breach đã đưa về trong khẩu vị | 4 | 3 | Kết quả xử lý trong kỳ |

Các con số chỉ minh họa. Cần nêu kỳ đo, phạm vi, định nghĩa, mẫu số và nguồn. Một breach có thể liên quan nhiều risk hoặc nhiều đơn vị; tránh cộng trùng khi tổng hợp.

### 16.2. Phân tích xu hướng

Nếu số breach tăng, cần phân tích liệu nguyên nhân là rủi ro thực tế tăng, phạm vi giám sát mở rộng, định nghĩa được cải thiện hay dữ liệu trước đây thiếu. Nếu số breach giảm, cần kiểm tra có thực sự giảm phơi nhiễm hay do ngưỡng bị thay đổi, finding bị đóng sớm hoặc nguồn dữ liệu bị gián đoạn.

## 17. Liên kết breach với risk register và treatment plan

Mỗi breach cần được liên kết với risk record để bảo đảm tổ chức quản lý nguyên nhân và hậu quả ở cùng một nơi.

Quy trình liên kết:

1. Xác định risk scenario hiện hữu hoặc tạo risk mới nếu chưa có.
2. Liên kết breach ID với risk ID, KRI, control và requirement liên quan.
3. Cập nhật likelihood, impact và residual risk dựa trên evidence.
4. Tạo treatment action và biện pháp tạm thời.
5. Ghi quyết định chấp nhận hoặc exception nếu có.
6. Theo dõi action, KRI và thời gian vượt ngưỡng.
7. Xác minh rủi ro đã trở về trong khẩu vị trước khi đóng.

Không nên tạo một risk record mới cho mọi breach nếu nhiều breach cùng thuộc một risk scenario. Có thể dùng một risk với nhiều breach event, miễn là truy vết được thời gian, phạm vi và hành động của từng trường hợp.

## 18. Ví dụ thực tế: vượt khẩu vị về tài khoản đặc quyền

### 18.1. Tuyên bố và ngưỡng

Một tổ chức đã phê duyệt tuyên bố: tài khoản đặc quyền trên hệ thống production phải có owner, xác thực tăng cường và log hoạt động được gửi về hệ thống giám sát. Tổ chức đặt ngưỡng nội bộ là không có tài khoản quản trị trọng yếu nào thiếu giám sát quá thời hạn xử lý được phê duyệt.

### 18.2. Tín hiệu vượt ngưỡng

Dashboard phát hiện 14 tài khoản đặc quyền trên một số hệ thống production không gửi log trong nhiều giờ. Trong đó có tài khoản của nhà cung cấp hỗ trợ và tài khoản dịch vụ dùng cho tác vụ tự động. Dữ liệu thu thập cho thấy một phần account chưa có owner rõ ràng.

### 18.3. Xác minh và đánh giá

Nhóm cloud/IAM xác minh luồng log bị gián đoạn do thay đổi cấu hình collector. Một số tài khoản vẫn có quyền quản trị và có thể thực hiện thay đổi production. Chưa có bằng chứng xác nhận lạm dụng quyền, nhưng tổ chức không thể truy vết đầy đủ hoạt động trong khoảng trống.

Đây là breach đối với ngưỡng giám sát tài khoản đặc quyền. Mức độ cần đánh giá theo quyền, hệ thống, dữ liệu và thời gian thiếu log; không kết luận rằng đã có xâm nhập khi chưa có bằng chứng.

### 18.4. Hành động tức thời

- Khôi phục luồng log và xác minh dữ liệu được gửi về đầy đủ.
- Hạn chế hoặc tạm khóa tài khoản không có owner nếu không ảnh hưởng an toàn vận hành.
- Xác minh phiên và thay đổi quyền trong khoảng thời gian thiếu log bằng nguồn thay thế.
- Yêu cầu vendor xác nhận tài khoản hỗ trợ và thời gian truy cập.
- Tăng giám sát đối với các tài khoản còn quyền quản trị.

### 18.5. Hành động dài hạn

| Hành động | Owner | Tiêu chí hoàn thành minh họa |
|---|---|---|
| Chuẩn hóa danh mục tài khoản đặc quyền | IAM owner | Mọi tài khoản trong phạm vi có owner, mục đích và hệ thống |
| Kiểm tra độ bao phủ log | Logging/platform owner | Nguồn log trọng yếu được xác minh và cảnh báo khi mất luồng |
| Rà soát quyền vendor | Vendor manager và system owner | Tài khoản có phê duyệt, thời hạn và cơ chế thu hồi |
| Thiết lập KRI cho log ingestion | SOC manager | KRI có ngưỡng, owner, cảnh báo và escalation |
| Kiểm thử lại control | Control owner/assurance | Có kết quả kiểm tra và bằng chứng đạt tiêu chí |

### 18.6. Quyết định và đóng breach

Risk owner đánh giá residual risk sau khi log được khôi phục và quyền được rà soát. Nếu vẫn còn tài khoản không thể thu hồi ngay, cần exception có thời hạn, biện pháp bù trừ và phê duyệt đúng thẩm quyền. Breach chỉ được đóng khi bằng chứng xác nhận trạng thái đã trở về trong ngưỡng hoặc quyết định xử lý còn lại được ghi nhận hợp lệ theo chính sách. Việc chấp nhận exception không được báo cáo như đã loại bỏ rủi ro.

## 19. Quản lý forecast breach và xu hướng xấu

Forecast breach là dự báo mức rủi ro sẽ vượt giới hạn nếu xu hướng hiện tại tiếp diễn. Ví dụ:

- Backlog lỗ hổng tăng nhanh hơn năng lực xử lý.
- Tỷ lệ vendor thiếu evidence tăng trước kỳ gia hạn hợp đồng.
- Dung lượng hoặc năng lực dự phòng đang tiến gần giới hạn.
- Tỷ lệ cảnh báo chưa xử lý tăng và có thể vượt SLA.
- Thời gian khôi phục dự kiến dài hơn impact tolerance.

Tổ chức nên báo cáo forecast breach như một cảnh báo quản trị. Phân tích dự báo cần nêu giả định, dữ liệu, khoảng tin cậy và điều kiện có thể làm thay đổi kết quả. Không trình bày dự báo như một sự kiện đã xảy ra.

Khi dự báo vượt ngưỡng, có thể tăng nguồn lực, thay đổi ưu tiên, giảm phạm vi hoạt động, kích hoạt nhà cung cấp dự phòng hoặc trình lãnh đạo quyết định trước khi breach chính thức xuất hiện.

## 20. Bằng chứng và hồ sơ quản lý breach

Hồ sơ cần đủ để tái dựng điều gì đã xảy ra, ai biết khi nào, quyết định nào được đưa ra và hành động có hiệu quả hay không. Có thể lưu:

- Risk appetite statement và phiên bản ngưỡng áp dụng.
- Định nghĩa KRI, nguồn dữ liệu và kết quả đo.
- Bản ghi phát hiện, timestamp và dữ liệu gốc.
- Phân loại suspected/confirmed/false positive/unknown.
- Phân tích phạm vi, tác động và nguyên nhân.
- Thông báo chuyển cấp và xác nhận tiếp nhận.
- Quyết định, người phê duyệt và lý do.
- Biện pháp tức thời, treatment action và trạng thái.
- Hồ sơ exception, điều kiện và ngày hết hạn.
- Bằng chứng xác minh sau khắc phục.
- Kết luận đóng breach và bài học.

Evidence cần có nguồn, thời điểm, phạm vi, người xác nhận và kiểm soát truy cập. Dữ liệu nhạy cảm, thông tin xác thực và log có dữ liệu cá nhân phải được bảo vệ theo chính sách lưu trữ và phân loại thông tin.

## 21. Mẫu hồ sơ risk appetite breach

YAML dưới đây minh họa cấu trúc ghi nhận một breach. Mã, ngày, giá trị và ngưỡng là dữ liệu giả định phục vụ học tập.

~~~yaml
breach:
  breach_id: RAB-2026-014
  title: Vượt ngưỡng giám sát tài khoản đặc quyền
  status: Confirmed
  detected_at: 2026-12-03T09:15:00+07:00
  confirmed_at: 2026-12-03T10:00:00+07:00
  source: Cloud logging monitoring

appetite_reference:
  statement_id: RA-IAM-PRIV-01
  description: Tài khoản đặc quyền trọng yếu phải được giám sát và truy vết
  limit_name: Tài khoản production thiếu log ingestion
  threshold: 0 beyond approved exception
  actual_value: 14
  unit: accounts
  breach_magnitude: 14 accounts

scope:
  systems:
    - Production cloud account A
    - Production cloud account B
  account_types:
    - Administrator
    - Vendor support
    - Service account
  data_classification:
    - Confidential
  time_window:
    start: 2026-12-03T01:00:00+07:00
    end: 2026-12-03T09:15:00+07:00

risk:
  risk_id: RSK-PRIV-ACCESS-01
  scenario: Không thể phát hiện hoặc truy vết hoạt động đặc quyền trái phép
  risk_owner: Cloud service owner
  residual_risk: High pending remediation

assessment:
  impact: High
  likelihood: Pending reassessment
  cause:
    - Thay đổi cấu hình log collector
    - Danh mục tài khoản chưa đầy đủ
  confirmed_data_exfiltration: Not established
  uncertainty:
    - Một phần log trong khoảng trống chưa thể thu thập từ nguồn chính

actions:
  - action_id: RAB-A-01
    description: Khôi phục log ingestion và xác minh độ bao phủ
    owner: Logging platform owner
    due_date: 2026-12-03
    status: In progress
    evidence:
      - Log delivery test
      - Coverage report
  - action_id: RAB-A-02
    description: Rà soát owner và quyền của tài khoản đặc quyền
    owner: IAM owner
    due_date: 2026-12-05
    status: Planned
    evidence:
      - Privileged account inventory
      - Access review record

immediate_measures:
  - Tăng giám sát tài khoản còn quyền quản trị
  - Xác minh thay đổi trong khoảng trống log bằng nguồn thay thế
  - Giới hạn tài khoản không có nhu cầu hợp lệ

escalation:
  notified:
    - Risk owner
    - Security manager
    - Cloud service owner
  executive_escalation_required: According to severity assessment
  notification_time: 2026-12-03T10:10:00+07:00

decision:
  treatment: Reduce
  exception_status: Pending
  approver: Authorized risk authority
  approval_date: null
  conditions: []

closure:
  criteria:
    - Log coverage được xác minh
    - Tài khoản đặc quyền có owner và quyền hợp lệ
    - Residual risk được đánh giá lại
    - Evidence được lưu và người có thẩm quyền xác nhận
  verified_at: null
  closed_at: null

reporting:
  last_update: 2026-12-03
  next_update: 2026-12-04
  report_owner: Risk management
~~~

Trong hồ sơ thực tế, cần dùng mã, ngưỡng và thời hạn được phê duyệt. Không sao chép giá trị minh họa thành kết luận hoặc cam kết. Nếu có thông tin chưa xác minh, ghi rõ trạng thái và kế hoạch xác minh.

## 22. Sai lầm thường gặp khi quản lý risk appetite breach

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Khẩu vị chỉ là tuyên bố chung | Đơn vị không biết khi nào phải chuyển cấp | Cụ thể hóa thành tolerance, limit, KRI và trigger |
| Đồng nhất cảnh báo với breach | Chuyển cấp quá mức hoặc bỏ qua ý nghĩa cảnh báo | Định nghĩa riêng early warning và breach |
| Chỉ dựa vào điểm rủi ro | Bỏ qua sự kiện định tính hoặc nghĩa vụ | Kết hợp chỉ số, sự kiện và đánh giá chuyên môn |
| Chờ đủ dữ liệu mới hành động | Tăng thời gian phơi lộ | Dùng trạng thái suspected, bảo vệ và xác minh song song |
| Chấp nhận breach không có thẩm quyền | Quyết định không hợp lệ và thiếu trách nhiệm | Áp dụng ma trận phê duyệt |
| Gia hạn exception tự động | Rủi ro tồn tại không được xem xét lại | Đánh giá lại evidence, residual risk và điều kiện |
| Coi action đã triển khai là đã đóng | Chưa chứng minh rủi ro đã giảm | Yêu cầu xác minh và evidence trước khi đóng |
| Chỉ báo cáo số lượng breach | Không thấy mức độ, thời gian và tác động | Báo cáo magnitude, duration, severity, owner và trend |
| Thay đổi ngưỡng để giảm breach | Che giấu mức phơi nhiễm | Quản lý version, phê duyệt và phân tích tác động |
| Không xem breach tích lũy | Bỏ sót rủi ro mang tính hệ thống | Tổng hợp theo danh mục và cấp doanh nghiệp |
| Không theo dõi forecast breach | Chỉ phản ứng sau khi vượt ngưỡng | Dùng KRI dẫn dắt và dự báo có giả định rõ |
| Đánh đồng exception với tuân thủ | Làm sai lệch báo cáo | Hiển thị ngoại lệ riêng và ghi residual risk |

## 23. Bài tập thực hành

Một tổ chức đã phê duyệt khẩu vị rủi ro thấp đối với việc gián đoạn dịch vụ khách hàng và mất khả năng giám sát hệ thống trọng yếu. Dashboard quản trị trong tháng ghi nhận:

- Thời gian gián đoạn của một dịch vụ quan trọng vượt ngưỡng nội bộ.
- Tỷ lệ finding High quá hạn tăng liên tiếp trong ba kỳ.
- Một vendor trọng yếu chưa cung cấp báo cáo assurance cập nhật.
- Một số nguồn log cloud không gửi dữ liệu trong khoảng thời gian chưa xác định.
- Risk owner đề nghị gia hạn ngoại lệ cho một control chưa khắc phục.

Hãy thực hiện:

1. Phân biệt tín hiệu cảnh báo, forecast breach và confirmed breach trong từng trường hợp.
2. Xác định risk appetite statement, tolerance và limit liên quan.
3. Đề xuất cách xác minh dữ liệu, phạm vi và thời gian vượt ngưỡng.
4. Đánh giá mức độ, tác động, nguyên nhân và residual risk.
5. Xác định trường hợp nào cần chuyển cấp ngay và người nhận.
6. Đề xuất biện pháp tức thời và phương án xử lý dài hạn.
7. Đánh giá đề nghị gia hạn exception và điều kiện phê duyệt.
8. Thiết kế nội dung báo cáo cho lãnh đạo, gồm quyết định cần xin.
9. Xác định evidence và điều kiện đóng từng breach.

**Gợi ý phân tích:** Thời gian gián đoạn đã vượt ngưỡng là breach nếu dữ liệu và định nghĩa được xác minh. Finding High tăng liên tiếp có thể là forecast breach hoặc breach tùy giới hạn đã phê duyệt. Vendor thiếu báo cáo assurance có thể là breach nếu điều kiện evidence là bắt buộc trước hoặc trong thời gian cung cấp dịch vụ; cần kiểm tra hợp đồng và trạng thái dịch vụ. Nguồn log không gửi dữ liệu tạo trạng thái unknown về khả năng giám sát, cần khôi phục và xác minh khoảng trống. Đề nghị gia hạn exception cần đánh giá lại residual risk, tiến độ, biện pháp bù trừ và thẩm quyền; không gia hạn tự động. Báo cáo lãnh đạo cần nêu mức vượt, thời gian, dịch vụ, owner, hành động, rủi ro còn lại và quyết định cần phê duyệt.

## 24. Checklist trước khi đóng risk appetite breach

- [ ] Risk appetite statement và ngưỡng áp dụng có phiên bản, phạm vi và owner.
- [ ] Dữ liệu, nguồn, thời điểm và cách tính được xác minh.
- [ ] Breach được phân loại confirmed, suspected, forecast, false positive hoặc unknown.
- [ ] Mức vượt, thời gian tồn tại và phạm vi ảnh hưởng được ghi nhận.
- [ ] Risk scenario, control và nghĩa vụ liên quan được liên kết.
- [ ] Risk owner và cấp nhận escalation được xác định.
- [ ] Biện pháp tức thời đã được đánh giá và thực hiện khi cần.
- [ ] Nguyên nhân trực tiếp và nguyên nhân hệ thống được xem xét.
- [ ] Treatment action có owner, due date và acceptance criteria.
- [ ] Residual risk được đánh giá lại bằng evidence.
- [ ] Exception có thẩm quyền, giới hạn, biện pháp bù trừ và ngày hết hạn.
- [ ] Quyết định và thông báo được lưu dấu vết.
- [ ] Chỉ số đã trở lại trong ngưỡng hoặc có quyết định xử lý hợp lệ.
- [ ] Bằng chứng sau remediation được xác minh.
- [ ] Bài học, xu hướng và hành động cải tiến được ghi nhận.

## 25. Kết luận

Risk appetite breach là trường hợp mức rủi ro thực tế hoặc dự kiến vượt giới hạn mà tổ chức đã phê duyệt. Để quản lý hiệu quả, tổ chức cần cụ thể hóa khẩu vị thành tolerance, limit và KRI; phân biệt cảnh báo, breach xác nhận, breach dự kiến và trạng thái chưa đủ dữ liệu; xác minh phạm vi và tác động; chuyển cấp đúng thời hạn; đồng thời quyết định biện pháp giảm thiểu, tránh, giới hạn hoặc chấp nhận có điều kiện theo thẩm quyền. Breach chỉ được đóng khi rủi ro đã được đưa về trong ngưỡng hoặc có quyết định còn hiệu lực, residual risk được đánh giá và bằng chứng được xác minh. Báo cáo minh bạch cùng hành động có owner giúp lãnh đạo kiểm soát mức phơi nhiễm và cải thiện kỷ luật quản trị rủi ro.
