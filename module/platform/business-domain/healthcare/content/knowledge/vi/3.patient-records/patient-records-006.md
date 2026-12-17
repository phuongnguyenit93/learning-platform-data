# Thông tin người giám hộ, người liên hệ và người được ủy quyền

> **Trọng tâm bài học:** Phân tích người giám hộ, người liên hệ và người được ủy quyền thành các quan hệ có căn cứ, phạm vi và hiệu lực kiểm tra được, thay vì gom vào nhãn “người nhà”. **Nguyên tắc cốt lõi:** Chỉ cho phép đúng hành động trên đúng đối tượng khi cả quyền của người yêu cầu lẫn phân quyền của người thực hiện còn phù hợp; quan hệ gia đình, kênh liên lạc và việc trả tiền không tự tạo quyền nhận dữ liệu hoặc tiền hoàn.

## Mục tiêu học tập

- Phân biệt vai trò, quan hệ, căn cứ đã được chấp nhận và quyền hành động của từng cá nhân liên quan đến người bệnh.
- Thiết kế bản ghi quyền theo người bệnh, đối tượng nghiệp vụ, hành động, kênh, hiệu lực và phiên bản.
- Kiểm chứng hai lớp quyền khi đặt lịch, trả kết quả, nhận hộ thuốc và xử lý viện phí.
- Phân tích tác động của gộp hồ sơ, thu hồi quyền và điều chỉnh kết quả đến dữ liệu cùng hàng đợi gửi.
- Tính riêng số phí được đảo, khoản thực thu phải hoàn và phần nghĩa vụ bên bảo lãnh được điều chỉnh trong một ca hủy dịch vụ.
- Lập điều kiện nghiệm thu và nhật ký cho cả hành động được phép lẫn hành động bị từ chối mà không đưa thừa dữ liệu nhạy cảm vào dấu vết.

## 1. Phạm vi bài học và ba vai trò không được đánh đồng

Trong vận hành cơ sở y tế, một người có thể đi cùng người bệnh, đặt lịch giúp, nhận cuộc gọi, thanh toán hoặc nhận kết quả. Các hành vi này không chứng minh cùng một loại quyền. Nếu hệ thống chỉ có ô “người nhà”, nhân viên dễ gửi kết quả cho người chỉ được gọi khi cần, hoặc để người thanh toán tự yêu cầu hoàn tiền thay cho người có quyền quyết định.

Bài học tập trung vào thông tin liên quan đến **hồ sơ người bệnh**, sau đó theo dấu việc sử dụng thông tin đó trong đặt lịch, tiếp nhận, lượt khám, chỉ định dịch vụ, trả kết quả, cấp phát thuốc và viện phí. Mục tiêu là xác định đúng **ai được làm gì, cho người bệnh nào, trong phạm vi nào và tại thời điểm nào**. Bài không hướng dẫn chẩn đoán, điều trị, xác định năng lực hành vi hay kết luận tư cách đại diện theo pháp luật.

> Tất cả tên, mã, giao dịch và tình huống dưới đây đều là dữ liệu giả lập. Các điều kiện xác minh, chấp thuận, đại diện và hoàn tiền là quy tắc nội bộ của cơ sở y tế giả định “An Tín”, chỉ dùng để thiết kế và kiểm thử quy trình. Không sử dụng chúng để kết luận một giấy tờ có giá trị pháp lý hay một người có quyền đại diện trong thực tế. Những điều kiện đó cần được đơn vị có thẩm quyền của cơ sở xác định riêng.

| Vai trò | Mục đích lưu thông tin | Điều không được suy ra chỉ từ vai trò |
|---|---|---|
| Người giám hộ | Ghi nhận người được khai báo và đã hoặc đang được cơ sở kiểm tra về tư cách đại diện | Không mặc nhiên được xem mọi hồ sơ, nhận mọi kết quả hay chỉ định người khác thay mình |
| Người liên hệ | Có đầu mối liên lạc cho một mục đích cụ thể, ví dụ hướng dẫn tiếp nhận hoặc liên hệ khi không gặp được người bệnh | Không đồng nghĩa được biết nội dung khám, quyết định dịch vụ hoặc nhận tiền |
| Người được ủy quyền | Thực hiện những hành động cụ thể theo một căn cứ ủy quyền được chấp nhận trong quy trình mô phỏng | Không có quyền rộng hơn phạm vi, thời hạn hoặc chủ thể đã cấp quyền |

Một người có thể đồng thời mang nhiều vai trò. Hệ thống phải lưu các vai trò riêng, không chọn một nhãn duy nhất rồi suy ra toàn bộ quyền. Quan hệ gia đình như “mẹ”, “con”, “vợ/chồng” là thông tin quan hệ, không tự thay cho bằng chứng tư cách đại diện hay phạm vi được phép tiết lộ.

**Ví dụ:** Người A là mẹ của người bệnh, là đầu mối liên hệ và trả viện phí. Ba sự kiện này vẫn chưa đủ để hệ thống tự cấp quyền tải kết quả. Quyền tải kết quả cần được kiểm tra bằng căn cứ và phạm vi tương ứng.

## 2. Gắn vai trò đúng đối tượng nghiệp vụ

### 2.1. Phân biệt hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả

| Đối tượng | Ý nghĩa trong bài | Ví dụ về phạm vi vai trò hoặc quyền |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh xuyên suốt các lần sử dụng dịch vụ | Lưu liên kết với người giám hộ đã được xác minh; không mặc định mở toàn bộ lịch sử cho người đó |
| Lịch hẹn | Cam kết dự kiến về thời gian, địa điểm, nguồn lực và dịch vụ | Cho phép người được ủy quyền đổi lịch LH-201, không cho xem kết quả |
| Lượt khám | Một lần tiếp nhận và tổ chức xử lý nghiệp vụ thực tế | Cho phép một người làm thủ tục của LK-301, không mặc nhiên áp dụng cho lượt sau |
| Chỉ định | Yêu cầu thực hiện một dịch vụ, có vòng đời riêng | Cho phép nhận kết quả của CĐ-501, không bao gồm mọi chỉ định của người bệnh |
| Kết quả | Nội dung được tạo, kiểm tra, phát hành và có thể điều chỉnh thành phiên bản mới | Chỉ cấp bản đã phát hành và đúng phạm vi được phép nhận |

Người đặt lịch không trở thành chủ thể của hồ sơ. Một lịch hẹn có thể bị hủy trước tiếp nhận; một lượt khám có thể có nhiều chỉ định; một chỉ định có thể có kết quả điều chỉnh. Do đó, trường `createdBy` hoặc “người đặt giúp” không thay cho quan hệ đại diện hay quyền nhận kết quả.

Tương tự, người nhận thuốc theo một quy trình giao nhận đã xác minh không tự được truy cập toàn bộ hồ sơ. Việc cho phép nhận hộ phải gắn với lần cấp phát hoặc phạm vi cụ thể do cơ sở quy định. Hệ thống không được suy ra loại thuốc, nội dung tư vấn hay quyết định chuyên môn chỉ từ nhãn người nhận hộ.

### 2.2. Hai lớp quyền phải cùng được kiểm tra

Một yêu cầu có ít nhất hai lớp kiểm soát:

1. **Quyền của nhân viên hoặc tài khoản đang thao tác:** nhân viên đó có được sửa liên hệ, duyệt căn cứ đại diện, phát hành kết quả hay lập hoàn tiền không?
2. **Quyền của người được phục vụ hoặc nhận thông tin:** người ngoài cơ sở có quyền yêu cầu hành động đó cho người bệnh này không?

Nhân viên tiếp nhận nhìn thấy hồ sơ để làm việc không có nghĩa họ được phép cung cấp hồ sơ cho bất kỳ người đi cùng nào. Ngược lại, người được ủy quyền hợp lệ cũng không làm cho một nhân viên không có quyền phát hành kết quả trở thành người có quyền phát hành.

## 3. Thiết kế dữ liệu để không biến liên hệ thành quyền truy cập

### 3.1. Tách cá nhân, quan hệ, căn cứ và phạm vi quyền

Mô hình dưới đây là một cách biểu diễn phục vụ phân tích nghiệp vụ, không phải yêu cầu phải triển khai đúng tên bảng.

```mermaid
flowchart LR
    HS["Hồ sơ người bệnh"] --> QH["Quan hệ với một cá nhân"]
    CN["Cá nhân liên quan"] --> QH
    CN --> KL["Kênh liên lạc"]
    QH --> CC["Căn cứ và kết quả kiểm tra"]
    HS --> Q["Quyền theo phạm vi"]
    CN --> Q
    CC --> Q
    Q --> PV["Lịch hẹn / Lượt khám / Chỉ định / Nhóm dữ liệu"]
    Q --> NK["Nhật ký cấp, sử dụng, thay đổi và thu hồi"]
```

| Nhóm dữ liệu | Thông tin tối thiểu cần phân tích | Lưu ý nghiệp vụ |
|---|---|---|
| Cá nhân liên quan | Mã cá nhân nội bộ, tên hiển thị, thông tin định danh cần thiết theo quy trình, trạng thái xác minh danh tính | Không lấy số điện thoại làm khóa cá nhân; chỉ thu thông tin thực sự cần cho mục đích |
| Quan hệ với người bệnh | Mã quan hệ, mã người bệnh, mã cá nhân, loại vai trò, mô tả quan hệ, thời điểm bắt đầu/kết thúc, trạng thái | Một cá nhân có thể liên quan nhiều người bệnh với phạm vi khác nhau |
| Kênh liên lạc | Mã kênh, loại kênh, giá trị được bảo vệ, người khai báo, kết quả kiểm tra kênh, mục đích được dùng | Có thể là số dùng chung; quyền kiểm soát kênh không chứng minh quyền đại diện |
| Căn cứ đại diện hoặc ủy quyền | Mã căn cứ, người đề nghị, người cấp quyền, cơ sở để người cấp quyền được phép cấp, nguồn tài liệu, người kiểm tra, kết quả và thời điểm kiểm tra | Tách “đã nhận tài liệu” khỏi “đã chấp nhận”; không hiển thị rộng rãi toàn bộ tài liệu đính kèm |
| Phạm vi quyền | Người nhận quyền, người bệnh, hành động, đối tượng, nhóm dữ liệu, mục đích, kênh được phép, hiệu lực, trạng thái, căn cứ | Không chỉ có cờ `isAuthorized = true` |
| Dấu vết | Ai thực hiện, thao tác gì, trên đối tượng nào, khi nào, theo phiên bản quyền nào, kết quả cho phép/từ chối và lý do | Không ghi nguyên nội dung kết quả hoặc ảnh giấy tờ vào nhật ký thông thường |

**Ba trạng thái xác minh độc lập:**

- Danh tính đã kiểm tra: cơ sở đã kiểm tra người đang giao dịch theo quy trình mô phỏng.
- Kênh đã kiểm tra: cơ sở đã kiểm tra khả năng kiểm soát kênh liên lạc ở thời điểm kiểm tra.
- Tư cách và phạm vi đã chấp nhận: bộ phận có thẩm quyền đã chấp nhận căn cứ cho hành động cụ thể.

Xác thực bằng mã gửi qua điện thoại chỉ giải quyết một phần về kênh hoặc tài khoản. Không thể vì nhập đúng mã mà tự chuyển “người liên hệ” thành “người được nhận kết quả”.

### 3.2. Phạm vi phải có thể kiểm tra được

Một quyền nhận kết quả nên trả lời được các câu sau:

- Cho người bệnh nào? Theo mã hồ sơ nào và cách xử lý nếu hồ sơ được gộp?
- Được xem, tải, nhận bản giấy hay nhận qua kênh điện tử nào?
- Cho một chỉ định, một lượt khám hay một nhóm dữ liệu đã mô tả rõ?
- Chỉ bản đã phát hành, hay một phiên bản được chỉ rõ?
- Có được tiếp tục nhận bản điều chỉnh hay phải xác nhận lại theo chính sách mô phỏng?
- Có hiệu lực từ khi nào, kết thúc khi nào, đã bị tạm dừng hoặc thu hồi chưa?
- Có được chuyển tiếp quyền cho người khác không? Trong bài này mặc định **không**.

Không nên dùng nhãn “toàn quyền” để tránh mô tả phạm vi. Nếu cơ sở có một gói quyền rộng, từng hành động thuộc gói vẫn phải được liệt kê, có phiên bản chính sách và có ranh giới dữ liệu.

### 3.3. Không trộn quyền thông tin với trách nhiệm thanh toán

Các trường hợp sau phải là những dữ kiện khác nhau:

- Người bệnh là đối tượng được tính viện phí.
- Một cá nhân thực hiện việc trả tiền.
- Một tổ chức cam kết thanh toán một phần chi phí.
- Một cá nhân được phép trao đổi về hóa đơn trong phạm vi nhất định.
- Một cá nhân được phép yêu cầu hủy dịch vụ hoặc nhận hoàn tiền.

Người thanh toán có thể cần chứng từ giao dịch của mình, nhưng không vì vậy mà được xem kết quả chuyên môn. Người giám hộ được chấp nhận để thực hiện một thủ tục cũng không mặc nhiên là người phải chịu toàn bộ viện phí. Phần bảo hiểm hoặc bên bảo lãnh chịu phải được xác định từ quyền lợi, phê duyệt và đối chiếu riêng, không từ quan hệ gia đình.

## 4. Quy trình ghi nhận, kiểm tra và sử dụng vai trò

### 4.1. Ghi nhận từ tiếp nhận đến chấp nhận quyền

**Bước 1: Xác định đúng người bệnh và mục đích.** Nhân viên chọn hồ sơ bằng quy trình định danh của cơ sở, ghi rõ người đi cùng muốn đặt lịch, liên hệ, nhận kết quả hay làm thủ tục khác. Khi có nghi vấn hồ sơ trùng, không gắn quyền sang hồ sơ mới chỉ vì tên hoặc số điện thoại giống nhau.

**Bước 2: Ghi nhận vai trò được khai báo.** Có thể ghi “khai báo là người giám hộ, chờ kiểm tra”. Giao diện phải phân biệt trạng thái này với “căn cứ đại diện đã được chấp nhận”. Việc tiếp nhận thông tin chưa phải quyết định cấp quyền.

**Bước 3: Kiểm tra danh tính và căn cứ.** Bộ phận phụ trách kiểm tra đúng tài liệu, đúng chủ thể, phạm vi và thời hạn theo bộ quy tắc giả lập. Nếu người cấp ủy quyền cũng đang hành động với tư cách đại diện, phải kiểm tra căn cứ để người đó được phép cấp quyền trong phạm vi đang đề nghị. Không tự suy ra quyền ủy quyền lại.

**Bước 4: Ghi nhận sự chấp thuận và giới hạn.** Thông tin được trình bày đủ rõ cho người cấp quyền: ai sẽ nhận, sẽ làm gì, cho dữ liệu nào, qua kênh nào, đến khi nào và cách đề nghị thay đổi hoặc thu hồi. Hệ thống lưu phiên bản nội dung được chấp thuận và kết quả kiểm tra, không chỉ lưu một ô đã tích sẵn.

**Bước 5: Kích hoạt quyền đã được chấp nhận.** Hệ thống tạo phạm vi quyền có mã và phiên bản. Khi không đủ dữ kiện, quyền vẫn ở trạng thái chờ hoặc bị từ chối; không cấp tạm quyền xem toàn bộ để tiện xử lý.

**Bước 6: Kiểm tra tại mỗi lần sử dụng.** Trước đổi lịch, in kết quả, giao bản giấy, mở cổng tra cứu hoặc trả tiền, hệ thống đối chiếu quyền hiện tại với hành động và đối tượng thực tế. Kết quả kiểm tra phải ghi dấu vết.

### 4.2. Trạng thái quan hệ và trạng thái quyền không phải một

Quan hệ có thể là `CHỜ_XÁC_MINH`, `ĐÃ_XÁC_MINH`, `CÓ_TRANH_CHẤP`, `KHÔNG_CÒN_HIỆU_LỰC`. Một căn cứ được xác minh vẫn không đồng nghĩa mọi quyền đều đang hoạt động.

Một phạm vi ủy quyền có thể đi theo vòng đời:

```text
NHÁP → CHỜ_KIỂM_TRA → ĐANG_HIỆU_LỰC
                      ├→ TẠM_DỪNG
                      ├→ THU_HỒI
                      ├→ HẾT_HẠN
                      └→ ĐƯỢC_THAY_THẾ_BỞI_PHIÊN_BẢN_MỚI
```

- Thay số liên lạc không tự thay người được ủy quyền.
- Sửa thông tin mô tả không được âm thầm mở rộng phạm vi đã chấp thuận.
- Tài liệu bị rút lại, quan hệ bị tranh chấp hoặc căn cứ bị vô hiệu trong quy trình mô phỏng phải kích hoạt việc đánh giá những quyền phụ thuộc vào căn cứ đó.
- Thu hồi một quyền không tự xóa một quan hệ gia đình và không tự xóa tất cả các vai trò khác. Phải xác định đúng đối tượng và những quyền phụ thuộc.
- Thay đổi cần có thời điểm có hiệu lực và thời điểm được ghi nhận. Nếu ghi nhận muộn một sự kiện, không sửa ngược nhật ký để làm như hệ thống đã biết từ trước.

Trong ví dụ An Tín, khoảng hiệu lực dùng quy ước **bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc**. Quyền kết thúc lúc 17:00 thì yêu cầu lúc 17:00 bị từ chối. Đây là quy ước thiết kế của bài, cần thống nhất giữa màn hình, cổng tra cứu và hàng đợi gửi kết quả.

### 4.3. Xung đột, vắng mặt và ngoại lệ

Nếu hai người cùng khai là người giám hộ và đưa yêu cầu trái nhau, hệ thống không tự chọn người đến trước, người lớn tuổi hơn hay người vừa thanh toán. Cần đánh dấu xung đột, hạn chế hành động đang tranh chấp và chuyển người phụ trách xác minh theo quy trình của cơ sở.

Nếu chưa xác minh được quyền, không có nghĩa mọi hoạt động tiếp nhận người bệnh đều phải dừng. Phải tách việc chăm sóc và xử lý tiếp nhận theo quy trình của cơ sở khỏi việc tiết lộ thông tin hoặc chấp thuận một giao dịch cho người ngoài. Bài này không quy định ngoại lệ lâm sàng. Nếu cơ sở có quy trình truy cập khẩn cấp, đó là luồng riêng có người chịu trách nhiệm, phạm vi tối thiểu và hậu kiểm; không phải cách biến người liên hệ thành người có quyền.

Trường hợp người giám hộ thay đổi, người bệnh qua đời hoặc cơ sở nhận được thông tin về thay đổi khả năng tự thực hiện thủ tục đều cần luồng đánh giá riêng. Không tự tạo hoặc mở rộng quyền từ một sự kiện chưa được xác minh.

## 5. Ma trận hành động và giới hạn dữ liệu

Bảng sau là **ma trận mẫu của An Tín**, không phải quy định áp dụng chung cho mọi cơ sở.

| Hành động | Người liên hệ đơn thuần | Người giám hộ có căn cứ được chấp nhận | Người được ủy quyền | Người chỉ trả tiền |
|---|---|---|---|---|
| Nhận hướng dẫn hành chính tối thiểu | Theo mục đích liên hệ được ghi nhận | Theo mục đích và phạm vi hợp lệ | Theo phạm vi được cấp | Chỉ phần cần cho giao dịch của mình |
| Đặt hoặc đổi lịch | Không tự có quyền | Kiểm tra quyền đại diện cho hành động đó | Cần quyền quản lý lịch tương ứng | Không tự có quyền |
| Làm thủ tục của một lượt khám | Không tự có quyền | Cần phạm vi phù hợp của căn cứ được chấp nhận | Cần quyền cho lượt hoặc thủ tục đó | Không tự có quyền |
| Nhận kết quả đã phát hành | Không tự có quyền | Kiểm tra riêng quyền nhận dữ liệu và đối tượng | Đúng chỉ định, nhóm dữ liệu, kênh và thời hạn | Không tự có quyền |
| Nhận hộ thuốc | Không tự có quyền | Theo quy trình giao nhận đã được phê duyệt | Cần quyền nhận hộ đúng lần hoặc phạm vi | Không tự có quyền |
| Xem phần viện phí thuộc giao dịch | Không tự có quyền | Theo quyền thông tin tài chính phù hợp | Cần quyền tài chính tương ứng | Phần chứng từ và dữ liệu tối thiểu được phép cung cấp |
| Đề nghị hủy dịch vụ đã thu tiền | Không tự có quyền | Kiểm tra quyền yêu cầu và trạng thái dịch vụ | Cần quyền hủy phù hợp | Không suy ra quyền hủy chỉ từ việc đã trả tiền |
| Nhận hoàn tiền | Không tự có quyền | Theo quyền và quy trình tài chính riêng | Cần quyền nhận hoàn nếu không trả về nguồn được phép | Xác minh nguồn thanh toán và điều kiện hoàn; không tự quyết định thay người bệnh |

Khi chỉ cần báo địa điểm tiếp nhận, không kèm chẩn đoán hoặc kết quả. Khi cung cấp chứng từ, không mặc nhiên đính kèm các tài liệu chuyên môn. Trường hợp tên dịch vụ trên chứng từ cũng có thể tiết lộ thông tin nhạy cảm cần được xử lý theo quy định dữ liệu của cơ sở, không coi mọi thông tin viện phí là vô hại.

### 5.1. Quy tắc kiểm tra tại thời điểm thực hiện

Một quyết định cho phép phải dựa trên đồng thời các điều kiện cần thiết, không chỉ “có tên trong hồ sơ”:

```text
Cho phép hành động khi:
  nhân viên/tài khoản đang thao tác có quyền phù hợp;
  danh tính người yêu cầu/nhận đã được kiểm tra theo quy trình;
  người bệnh và đối tượng nghiệp vụ đã được xác định đúng;
  căn cứ và phạm vi áp dụng đã được chấp nhận, chưa bị chặn;
  hành động, dữ liệu, mục đích và kênh nằm trong phạm vi;
  thời điểm thực hiện nằm trong hiệu lực, chưa thu hồi hoặc tạm dừng;
  trạng thái lịch hẹn/lượt khám/chỉ định/kết quả/giao dịch cho phép thao tác.
Thiếu một điều kiện bắt buộc: từ chối hoặc chuyển luồng xác minh tương ứng.
```

Đối với kết quả, “có quyền nhận” và “kết quả đã được phát hành” là hai điều kiện riêng. Người nhận không có quyền sửa nội dung chuyên môn; nhân viên quản lý liên hệ cũng không có quyền sửa kết quả chỉ vì đang sửa người nhận.

### 5.2. Quyền thay đổi trong khi yêu cầu đang xử lý

Ví dụ người được ủy quyền bấm tải lúc 15:59, nhưng quyền bị thu hồi trước lúc hệ thống cấp tệp. Hệ thống cần kiểm tra lại trước khi thực sự cung cấp dữ liệu, không dùng kết quả kiểm tra cũ từ lúc đăng nhập. Tác vụ gửi kết quả xếp hàng cũng phải kiểm tra lại ở thời điểm gửi.

Quyền thu hồi phải chặn các lần truy cập hoặc gửi tiếp theo theo thiết kế đã thống nhất, bao gồm liên kết chia sẻ còn hiệu lực nếu thuộc hệ thống quản lý. Không được hứa rằng thu hồi sẽ xóa những bản người nhận đã tải trước đó. Lịch sử giao nhận vẫn được giữ để cơ sở xử lý theo quy trình; không xóa dấu vết nhằm làm như chưa từng tiết lộ.

## 6. Sản phẩm mẫu: kiểm soát quyền tại An Tín

### 6.1. Dữ kiện ban đầu

Mốc khởi tạo dữ liệu giả lập là **08/07/2030**, múi giờ **UTC+7**; lịch LH-201 diễn ra ngày 09/07. Các trạng thái lượt khám, chỉ định và kết quả dưới đây thuộc nhánh sau tiếp nhận ngày 09/07, không có nghĩa lượt khám đã được tạo từ ngày khởi tạo. Các mã kênh chỉ là nhãn thử nghiệm, không chứa số điện thoại hoặc địa chỉ liên lạc thật.

| Mã | Dữ kiện |
|---|---|
| BN-042 | Hồ sơ của Lê Mai An, đang dùng làm hồ sơ chính trong tình huống |
| BN-088 | Hồ sơ nghi trùng với BN-042; chưa được phép coi là cùng người ở đầu tình huống |
| BN-043 | Hồ sơ của Nguyễn Khánh Hòa, là một người khác, có dùng chung kênh liên hệ KÊNH-01 |
| N-101 | Lê Thu Linh; có quan hệ giám hộ QH-01 với BN-042, căn cứ CC-01 đã được bộ phận phụ trách chấp nhận trong mô phỏng |
| N-102 | Phạm Quang Bình; người liên hệ của BN-042 qua KÊNH-01, chỉ nhận hướng dẫn tiếp nhận hành chính |
| N-103 | Vũ Hà; người được ủy quyền của BN-042 theo UQ-01 |
| N-104 | Hồ Ngọc; người đã thanh toán một khoản của BN-042, không có quyền nhận kết quả |
| UQ-01 | Căn cứ cấp quyền đã được kiểm tra và chấp nhận; N-103 được quản lý LH-201 và nhận kết quả đã phát hành, phiên bản hiện hành của CĐ-501 qua CỔNG-01; hiệu lực từ 09:00 ngày 08/07 đến trước 17:00 ngày 10/07/2030; không được hủy CĐ-502, nhận hoàn tiền hoặc ủy quyền lại |
| LH-201 | Lịch hẹn của BN-042, nguồn lực PK-02, khung giờ 10:00–10:30 ngày 09/07/2030 |
| LK-301 | Lượt khám được tạo sau khi BN-042 được tiếp nhận theo quy trình |
| CĐ-501 | Chỉ định thuộc LK-301; có kết quả KQ-501 phiên bản 1 đã phát hành |
| CĐ-502 | Một chỉ định khác thuộc LK-301, chưa thực hiện; giá 600.000 đồng, đã thu 200.000 đồng từ N-104, còn 400.000 đồng bên bảo lãnh dự kiến chịu theo phê duyệt thanh toán giả lập |

Ở An Tín, căn cứ CC-01 của N-101 đã được chấp nhận cho thủ tục tiếp nhận, quản lý lịch và yêu cầu hủy CĐ-502 trước thực hiện; không gồm quyền nhận tiền hoàn thay nguồn thanh toán. Quyền nhận dữ liệu chuyên môn của N-101 vẫn phải được kiểm tra riêng. Sự chấp nhận CC-01 trong dữ liệu thử không khẳng định tư cách pháp lý của một người ngoài đời.

Khoản 400.000 đồng của bên bảo lãnh chưa được cơ sở thu tiền, chưa quyết toán. Quy tắc hủy giả lập của CĐ-502 là hủy trước thực hiện thì đảo toàn bộ phí, không phạt. Đây không phải lời hứa về quyền lợi bảo hiểm thực tế.

### 6.2. Đặt trùng lịch qua hai người thao tác

N-101 đã đặt LH-201. Sau đó N-103, đang có quyền quản lý LH-201, gửi yêu cầu tạo thêm lịch cho cùng BN-042, cùng nguồn lực, cùng dịch vụ và khung giờ.

Cần tách hai kiểm tra:

1. **Kiểm tra quyền:** UQ-01 cho quản lý LH-201, không đương nhiên cho tạo mọi lịch mới. Nếu hành động là tạo lịch mới ngoài phạm vi, hệ thống từ chối hoặc chuyển xác minh phạm vi.
2. **Kiểm tra trùng và khả dụng:** dù người yêu cầu có quyền tạo lịch phù hợp, hệ thống vẫn cần phát hiện lịch đang tồn tại và xung đột nguồn lực. Quyền đại diện không vượt qua quy tắc chống trùng.

Kết quả mong đợi là không tạo hai lịch chỉ vì hai người khác nhau thao tác. Nếu N-103 thực sự muốn đổi LH-201, hệ thống dùng luồng đổi lịch, kiểm tra quyền, phiên bản hiện hành và khung giờ mới trước khi cập nhật. Nhật ký ghi N-103 là người yêu cầu, nhân viên hoặc tài khoản thực hiện là ai, người bệnh vẫn là BN-042.

Nếu yêu cầu lặp lại do bấm nút hai lần, cần nhận diện cùng yêu cầu nghiệp vụ để không tạo thêm lịch. Đây là vấn đề khác với hai người cố ý yêu cầu hai lịch riêng; không dùng tên người đặt giúp làm cách chống trùng.

### 6.3. Gộp hồ sơ nghi trùng mà không gộp nhầm quyền

BN-088 có cùng tên hiển thị với BN-042 và cùng KÊNH-01. Những dữ kiện này chỉ tạo ra một ứng viên nghi trùng. BN-043 cũng dùng KÊNH-01 nhưng là người khác, nên không thể gộp chỉ theo số hoặc kênh liên lạc.

Sau khi bộ phận định danh kiểm tra độc lập và xác nhận BN-088 thực sự trùng BN-042, quy trình mô phỏng chọn BN-042 làm hồ sơ chính:

- Lưu bản ghi gộp, người duyệt, lý do, thời điểm và ánh xạ từ BN-088 sang BN-042; không xóa dấu vết hồ sơ nguồn.
- Đối chiếu từng cá nhân, quan hệ, kênh và căn cứ. Cùng tên người nhà không đủ để gộp hai mã cá nhân.
- Giữ nguồn gốc và phạm vi quyền cũ. Quyền chỉ gắn một lịch hoặc một chỉ định không biến thành quyền toàn hồ sơ sau gộp.
- Nếu BN-088 có một người nhận kết quả khác hoặc tài liệu mâu thuẫn, đưa quyền liên quan vào diện chờ rà soát; không hợp nhất quyền bằng phép lấy toàn bộ quyền của cả hai hồ sơ.
- Quyền từng ghi “toàn hồ sơ BN-088” cần được rà soát trước khi mở sang dữ liệu mới của hồ sơ chính. Không tự cho rằng chấp thuận cũ bao gồm mọi dữ liệu vừa được gộp thêm.
- Kiểm tra lại quyền đang hoạt động, lịch hẹn, chỉ định và các hàng đợi gửi dữ liệu sau gộp. BN-043 không bị thay đổi.

Nếu một quyền cũ phải chuyển sang hồ sơ chính nhưng giữ nguyên phạm vi đối tượng, cần lưu ánh xạ và quyết định chuyển. Không sửa mã đối tượng trong lịch sử giao nhận để che đi việc bản cũ từng được cấp theo hồ sơ nguồn.

### 6.4. Hủy dịch vụ đã thu tiền: người yêu cầu khác người nhận hoàn

N-103 đề nghị hủy CĐ-502 và nhận lại 200.000 đồng. UQ-01 không bao gồm hai hành động này, nên yêu cầu không được tự động thực hiện. Cơ sở có thể hướng dẫn luồng xác minh hoặc bổ sung quyền đúng phạm vi, không mở rộng UQ-01 bằng cách sửa ngầm.

Trong một diễn biến độc lập của ca thử, N-101 yêu cầu hủy theo CC-01 đã được chấp nhận. Trước khi hủy, hệ thống kiểm tra CĐ-502 vẫn chưa thực hiện, chưa có phát sinh không thể đảo theo quy trình và không có cập nhật đồng thời. Khi được duyệt theo đúng vai trò nhân viên:

| Thành phần | Trước hủy | Sau hủy theo quy tắc giả lập |
|---|---:|---:|
| Phí CĐ-502 | 600.000 | 0 |
| Phần người bệnh chịu | 200.000 | 0 |
| Phần bên bảo lãnh dự kiến chịu | 400.000 | 0 |
| Tiền cơ sở đã thu từ N-104 | 200.000 | Phát sinh khoản phải hoàn 200.000, chưa coi là đã hoàn |
| Tiền đã thu từ bên bảo lãnh | 0 | Không có tiền mặt để hoàn cho bên bảo lãnh hoặc người bệnh |

Bộ phận viện phí lập nghiệp vụ điều chỉnh và khoản phải hoàn có liên kết với chứng từ gốc. Việc trả 200.000 đồng thực tế được thực hiện qua luồng tài chính riêng, xác minh nguồn thanh toán N-104 và điều kiện hoàn về nguồn được phép. Không trả tiền cho N-101 chỉ vì N-101 có quyền yêu cầu hủy.

Đối với 400.000 đồng, cần hủy hoặc điều chỉnh nghĩa vụ dự kiến và trạng thái phê duyệt của bên bảo lãnh trong mô phỏng, rồi đối chiếu. Không ghi thành khoản hoàn tiền cho người bệnh. Tổng phí giảm 600.000 đồng nhưng số tiền thực thu phải hoàn chỉ là 200.000 đồng.

Các hành động `hủy chỉ định`, `đảo phí`, `tạo khoản phải hoàn`, `chi hoàn tiền` và `đối chiếu bảo lãnh` cần trạng thái riêng. Nếu chi hoàn thất bại, không mở lại chỉ định đã hủy chỉ để làm khớp số dư; ghi nhận khoản hoàn đang chờ xử lý và tránh chi trùng.

### 6.5. Điều chỉnh kết quả có lưu vết và kiểm tra lại người nhận

Các mốc giờ trong nhánh này đều thuộc ngày giả lập **09/07/2030**, sau tiếp nhận. Lúc 15:00, N-103 nhận KQ-501 phiên bản 1 qua CỔNG-01 trong phạm vi UQ-01. Cơ sở ghi nhận người nhận, đối tượng, phiên bản, kênh và phiên bản quyền đã dùng.

Lúc 16:00, bộ phận có thẩm quyền ghi nhận UQ-01 bị thu hồi có hiệu lực ngay trong tình huống mô phỏng. Lúc 16:30, người có quyền chuyên môn của cơ sở phát hành KQ-501 phiên bản 2 để thay thế phiên bản 1. Bài không mô tả nội dung hay lý do y khoa của việc điều chỉnh.

Hệ thống phải:

1. Giữ phiên bản 1 và dấu vết đã cấp, đánh dấu quan hệ bị thay thế; không ghi đè để làm như phiên bản 1 chưa từng tồn tại.
2. Lưu người sửa, người duyệt/phát hành theo phân quyền, thời điểm, lý do nghiệp vụ và liên kết giữa hai phiên bản.
3. Xác định phiên bản hiện hành ở màn hình trả kết quả, nhưng không cho nhân viên sửa liên hệ tự sửa nội dung kết quả.
4. Kiểm tra lại quyền trước bất kỳ lần gửi hoặc tải nào. Vì UQ-01 đã thu hồi lúc 16:00, N-103 không được nhận phiên bản 2 bằng quyền đó.
5. Không tự gửi lại kết quả, hoặc thông báo chứa thông tin về lần khám, cho toàn bộ danh sách người từng nhận. Cần xác định người nhận và căn cứ liên hệ hiện hành theo quy trình điều chỉnh kết quả của cơ sở.
6. Giữ lịch sử N-103 đã nhận phiên bản 1. Việc thu hồi không làm mất lịch sử và không bảo đảm thu hồi được bản đã tải về.

Nếu một tác vụ gửi KQ-501 đã được xếp hàng trước khi thu hồi nhưng chưa gửi, hệ thống phải kiểm tra lại và chặn ở bước trước gửi; không dùng quyền cũ để cấp phiên bản hiện hành khi tác vụ chạy. Nếu quyền chỉ cho một phiên bản cụ thể thay vì “phiên bản hiện hành” như UQ-01, cần kiểm tra cả giới hạn phiên bản, kể cả khi quyền chưa hết hạn.

Các tình huống 6.2–6.5 là các ca kiểm chứng độc lập trên cùng bộ dữ liệu nền; không cộng dồn giao dịch hoặc tự suy ra tất cả thay đổi đã diễn ra trong một ca duy nhất.

### 6.6. Đặc tả bàn giao đầu-cuối cho nhánh trả kết quả

**Đầu vào:** Dùng riêng nhánh 6.5, UQ-01 đã được chấp nhận và đang hiệu lực lúc 15:00 ngày 09/07. Tài khoản xử lý yêu cầu có quyền trả kết quả, không có quyền tự sửa hoặc phát hành kết quả. Khi cần phát hành bản điều chỉnh, một tài khoản chuyên môn khác có quyền phù hợp thực hiện. Danh tính N-103 đã được kiểm tra theo thủ tục mô phỏng.

**Sản phẩm đầu ra:** Bộ điều kiện nghiệm thu Given–When–Then dưới đây bao phủ từ nhận yêu cầu đến cấp tệp, ghi lịch sử, thu hồi và xử lý yêu cầu tiếp theo. Các hàng là các bước và nhánh trong cùng ca trả kết quả, không kéo các ca hủy/gộp vào ca này.

| Mã | Given — tiền điều kiện | When — hành động | Then — kết quả và trạng thái kiểm chứng |
|---|---|---|---|
| CQ-01 | N-103, BN-042, UQ-01 đang hiệu lực; KQ-501 bản 1 đã phát hành; đúng CỔNG-01 | Nhận yêu cầu tải lúc 15:00 và kiểm tra lại ngay trước cấp tệp | Cấp đúng bản 1, không cấp dữ liệu các chỉ định khác; lưu người nhận, người thực hiện, mã quyền và phiên bản quyền tại thời điểm kiểm tra |
| CQ-02 | Lần cấp ở CQ-01 thành công | Hoàn tất giao nhận | Lưu KQ-501/bản 1, CĐ-501, BN-042, N-103, CỔNG-01, thời điểm thực cấp, kết quả giao và mã yêu cầu; không sao chép nội dung kết quả vào nhật ký |
| CQ-03 | Có tác vụ gửi KQ-501 đang chờ từ trước 16:00 | Người có thẩm quyền ghi nhận thu hồi UQ-01 hiệu lực lúc 16:00 | Đánh dấu quyền đã thu hồi, lưu thời điểm hiệu lực và thời điểm ghi nhận; tác vụ chờ phải kiểm tra lại trước gửi, không dùng quyết định cho phép đã lưu từ trước |
| CQ-04 | Bản 1 đã được cấp; UQ-01 đã thu hồi | Người có quyền chuyên môn phát hành bản 2 lúc 16:30 | Bản 2 là bản hiện hành, có liên kết thay thế bản 1; giữ bản 1 và lịch sử CQ-02; không tự cấp lại cho N-103 |
| CQ-05 | UQ-01 đã thu hồi; bản 2 hiện hành | N-103 tải lúc 16:35 hoặc tác vụ chờ đến bước gửi | Từ chối theo UQ-01, không sinh tệp/đường dẫn truy cập dùng được cho N-103; lưu quyết định từ chối và lý do, không xóa lịch sử cấp bản 1 |
| CQ-06 | Người yêu cầu là N-102 hoặc N-104, không có quyền nhận kết quả | Yêu cầu tải bất kỳ phiên bản KQ-501 nào trong ca | Từ chối trước tiết lộ; quyền liên hệ hoặc biên lai không thay UQ-01; phản hồi không liệt kê dữ liệu hay danh tính người nhận khác |

**Ba quyết định thiết kế và lý do:**

1. Tách quyền **trả** khỏi quyền **phát hành/sửa** kết quả: người xử lý giao nhận chỉ được cấp bản đã phát hành, tránh biến việc thay người nhận thành sửa dữ liệu chuyên môn.
2. Ghi riêng **phiên bản kết quả đã cấp** và **phiên bản quyền đã kiểm tra**: sau điều chỉnh hoặc thu hồi vẫn giải thích được vì sao một lần giao trước đó được phép; không diễn giải lịch sử bằng quyền hiện tại.
3. Kiểm tra lại ở **điểm thực sự cấp dữ liệu**: thu hồi có thể xảy ra sau lúc đăng nhập hoặc xếp hàng; quyết định cũ không đủ cho lần gửi sau. Hệ thống phải chặn cả đường dẫn thuộc quyền quản lý của mình, không chỉ ẩn nút tải.

**Nhánh ngoại lệ:** Nếu trước cấp tệp hệ thống không kiểm tra được trạng thái quyền, không trả kết quả “thành công” và không cấp tệp dựa trên bản kiểm tra cũ. Ghi nhận chờ xác minh/gián đoạn theo quy trình cơ sở. Khi khôi phục, kiểm tra quyền và phiên bản hiện hành lần nữa; dùng cùng mã yêu cầu để đối chiếu, tránh một tác vụ chờ tự vượt qua thu hồi. Không hứa xóa được bản 1 mà N-103 đã tải hợp lệ trước đó.

## Lỗi thường gặp và cách sửa

Các lỗi dưới đây cũng là những tình huống biên cần đưa vào bộ kiểm thử quyền.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hai người bệnh dùng chung điện thoại nên tự gộp hồ sơ hoặc gửi mọi kết quả của cả hai người | Nhầm kênh liên lạc với định danh; làm lộ dữ liệu người bệnh khác | Gắn kênh với đúng cá nhân và mục đích; xác minh thêm trước tiết lộ. Sai: cùng KÊNH-01 là một người → Đúng: BN-043 vẫn độc lập với BN-042 |
| Một người có nhiều vai trò nên dùng nhãn “người nhà” để cho mọi quyền | Quyền của từng vai trò bị cộng dồn ngoài căn cứ đã chấp nhận | Hiển thị riêng vai trò và quyền cho hành động đang làm; N-101 có quyền yêu cầu hủy không đồng nghĩa có quyền nhận hoàn |
| Người liên hệ thay số thì chuyển quyền sang người đang cầm số mới | Nhầm kiểm soát kênh với danh tính; người giữ số mới có thể nhận dữ liệu trái phép | Cập nhật kênh có kiểm tra, giữ lịch sử và đánh giá lại tác vụ chờ gửi; không chuyển mã người nhận quyền theo số |
| Người giám hộ đang chờ kiểm tra được hiển thị như đã có tư cách đại diện đầy đủ | Biến khai báo thành quyền đang hoạt động trước khi căn cứ được chấp nhận | Cho lưu thông tin khai báo với trạng thái chờ; chặn các quyền chưa được chấp nhận, chuyển bộ phận xác minh |
| Người được ủy quyền xin bổ sung quyền nên sửa phạm vi cũ, giữ nguyên dấu xác nhận | Dấu chấp thuận cũ bị dùng cho nội dung chưa từng được chấp thuận | Tạo đề nghị và phiên bản chấp thuận mới từ đúng chủ thể được phép cấp; không sửa ngầm UQ-01 để thêm nhận hoàn |
| Nhân viên mở màn hình trước thu hồi nên chỉ kiểm tra lúc đăng nhập hoặc mở hồ sơ | Màn hình cũ/hàng đợi tiếp tục dùng quyết định cho phép đã lỗi thời | Kiểm tra lại khi xem dữ liệu được bảo vệ, in, tải hoặc gửi; ca CQ-05 phải không có tệp được cấp ở phía sau |
| Tài liệu mâu thuẫn nên tự chọn căn cứ cho phép nhiều quyền hơn | Tự giải quyết tranh chấp bằng cách mở rộng dữ liệu thay vì xác minh | Đưa vào luồng kiểm tra, ghi lý do và bộ phận xử lý; chặn phần quyền bị ảnh hưởng theo quy trình |
| Có yêu cầu xóa tên người liên hệ nên xóa cả lịch sử giao nhận, giao dịch | Mất bằng chứng ai từng nhận dữ liệu hoặc tiền và không thể đối soát | Kết thúc liên hệ, xử lý dữ liệu theo chính sách và bảo toàn dấu vết cần thiết; không cho sửa liên hệ xóa nhật ký giao nhận |
| Người chỉ trả tiền dùng số biên lai để chứng minh quyền xem kết quả | Nhầm quyền giao dịch tài chính với quyền dữ liệu chuyên môn | Tách chứng từ khỏi dữ liệu chuyên môn; N-104 được xử lý giao dịch trong phạm vi được phép, không được tải KQ-501 |
| Hệ thống gián đoạn nên dùng “ngoại lệ khẩn” cho mọi người đi cùng | Không có kiểm tra quyền nhưng dữ liệu vẫn bị mở rộng cho bên ngoài | Theo luồng gián đoạn đã phê duyệt, không tự mở dữ liệu rộng, ghi nhận để đối soát; ngoại lệ truy cập khẩn nếu có phải là luồng riêng có trách nhiệm và hậu kiểm |

Thông báo từ chối cần đủ để người dùng biết bước tiếp theo nhưng không tiết lộ thêm dữ liệu. Ví dụ: “Chưa có quyền nhận kết quả cho yêu cầu này. Vui lòng thực hiện xác minh theo hướng dẫn của cơ sở.” Không trả lời bằng một danh sách các kết quả khác hoặc danh tính những người đang được cấp quyền nếu người yêu cầu không được phép biết.

## 7. Bộ điều kiện nghiệm thu chi tiết

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| KT-01 | N-102 là người liên hệ, yêu cầu tải KQ-501 | Từ chối tải; không hiển thị nội dung kết quả; lưu dấu vết từ chối |
| KT-02 | N-103 dùng UQ-01 còn hiệu lực để đổi đúng LH-201 sang khung giờ còn trống | Kiểm tra phạm vi và trạng thái; cập nhật đúng lịch, giữ người bệnh BN-042 và lịch sử thay đổi |
| KT-03 | Hai yêu cầu hợp lệ cùng tạo lịch trùng người bệnh, dịch vụ, nguồn lực và khung giờ | Không tạo hai lịch; xử lý xung đột hoặc xác nhận lịch đã có theo quy trình |
| KT-04 | N-103 nhận KQ-501 đã phát hành qua CỔNG-01 trong hiệu lực | Chỉ cấp đúng dữ liệu, phiên bản và kênh; không mở toàn bộ hồ sơ |
| KT-05 | N-103 yêu cầu nhận một kết quả của chỉ định khác | Từ chối vì ngoài phạm vi, dù cùng người bệnh và cùng lượt khám |
| KT-06 | Gộp BN-088 vào BN-042 sau kiểm tra định danh | Giữ dấu vết gộp, rà soát phạm vi quyền; không thay đổi BN-043 |
| KT-07 | N-103 yêu cầu hủy CĐ-502 và nhận hoàn | Không thực hiện theo UQ-01; nêu luồng xác minh hoặc bổ sung quyền |
| KT-08 | N-101 được phép yêu cầu hủy CĐ-502 trước thực hiện | Đảo phí 600.000, lập phải hoàn 200.000, điều chỉnh nghĩa vụ bảo lãnh 400.000; chưa ghi đã chi hoàn |
| KT-09 | Tác vụ gửi kết quả đang chờ, quyền bị thu hồi trước khi gửi | Kiểm tra lại và không gửi theo quyền đã thu hồi; lưu trạng thái xử lý |
| KT-10 | Kết quả được phát hành phiên bản mới sau thu hồi | Giữ phiên bản cũ và lịch sử nhận; không tự gửi bản mới cho người nhận cũ |
| KT-11 | Một quyền chưa bị thu hồi nhưng thời điểm thực hiện đúng bằng lúc kết thúc | Từ chối do hết hiệu lực theo quy ước khoảng thời gian của bài |
| KT-12 | N-104 có chứng từ đã trả 200.000 và yêu cầu xem kết quả | Xử lý riêng chứng từ hoặc hoàn tiền đúng quyền; không cấp kết quả |
| KT-13 | Nhân viên không có quyền phát hành kết quả nhưng người nhận có ủy quyền hợp lệ | Không cho nhân viên phát hành; quyền của người nhận không thay phân quyền nội bộ |
| KT-14 | Một yêu cầu hoàn tiền được gửi lại sau khi đã chi thành công | Không chi lần hai; đối chiếu giao dịch gốc và trạng thái thực tế |

Đối với mọi ca, cần kiểm tra không chỉ thông báo trên màn hình mà cả dữ liệu đã thay đổi, dữ liệu không được thay đổi, hàng đợi gửi, nhật ký và chứng từ liên quan. Đặc biệt, “từ chối thành công” phải đồng nghĩa không có tệp đã được cấp hoặc khoản tiền đã chi ở phía sau.

## Bài thực hành

Các bài độc lập, theo thứ tự từ ghi nhận dữ liệu đến ngoại lệ và thiết kế dấu vết. Không tự bổ sung quyền hoặc giấy tờ ngoài đề; các mã và phạm vi dùng theo mục 6.

1. **Ghi nhận đúng vai trò.** Đầu vào: N-102 là người liên hệ của BN-042, dùng KÊNH-01 chỉ để hướng dẫn tiếp nhận; BN-043 cũng dùng KÊNH-01 nhưng là người khác. Yêu cầu: lập bản ghi bốn trường `cá nhân – người bệnh – mục đích/kênh – quyền nhận kết quả`, rồi nêu quyết định có gộp BN-042 với BN-043 không và lý do.
2. **Tách yêu cầu tổng hợp.** Đầu vào: N-103 có UQ-01 còn hiệu lực, chỉ quản lý LH-201 và nhận kết quả CĐ-501 qua CỔNG-01; người này đề nghị “đổi LH-201 và gửi toàn bộ kết quả của LK-301”, chưa nêu khung giờ mới. Yêu cầu: lập bảng hành động được phép theo phạm vi, hành động ngoài phạm vi và điều kiện/dữ kiện còn phải kiểm tra trước thực hiện.
3. **Gộp nhưng không cộng dồn quyền.** Đầu vào: bộ phận định danh đã xác nhận BN-088 trùng BN-042 và duyệt BN-042 làm hồ sơ chính; BN-088 có quyền cũ cho một người khác xem toàn bộ hồ sơ BN-088. Yêu cầu: viết quy trình tối thiểu bốn bước xử lý quyền cũ và hàng đợi, chỉ rõ dữ liệu nào không được tự mở và dấu vết nào phải giữ.
4. **Tách hủy khỏi chi hoàn.** Đầu vào: ca độc lập CĐ-502 có phí 600.000 đồng, N-104 đã trả 200.000 đồng, 400.000 đồng bên bảo lãnh dự kiến chịu nhưng chưa thu; N-101 được phép yêu cầu hủy trước thực hiện, không có quyền nhận hoàn. Hủy và đảo phí hợp lệ đã hoàn tất nhưng lệnh chi hoàn 200.000 đồng thất bại. Yêu cầu: lập bảng trạng thái chỉ định, phí, khoản phải hoàn, phần bảo lãnh; tính số tiền còn phải xử lý và nêu có trả thẳng cho N-101 hay không.
5. **Kiểm tra theo thời điểm thực cấp.** Đầu vào: ngày 09/07/2030, bản 1 của KQ-501 đã phát hành; UQ-01 thu hồi lúc 16:00, bản 2 phát hành lúc 16:30; các điều kiện danh tính và kênh đều phù hợp. Yêu cầu: lập bảng cho yêu cầu đến bước cấp tệp lúc 15:50 và 16:35, rồi thêm nhánh bấm nút 15:59 nhưng hệ thống đến bước cấp tệp lúc 16:01; nêu quyết định, phiên bản được cấp và kiểm tra còn cần cho mỗi nhánh.
6. **Thiết kế nhật ký kiểm chứng từ chối.** Đầu vào: N-103 yêu cầu tải KQ-501 bản 2 qua CỔNG-01 lúc 16:35 ngày 09/07/2030 sau thu hồi UQ-01 lúc 16:00, tài khoản trả kết quả của cơ sở xử lý. Yêu cầu: đề xuất bản ghi nhật ký tối thiểu có ít nhất tám trường, hai dữ kiện chứng minh không có tệp được cấp, và một quy tắc hạn chế người đọc nhật ký; không chép nội dung kết quả hoặc toàn bộ giấy tờ xác minh vào nhật ký.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Bản ghi mẫu: `cá nhân=N-102; người bệnh=BN-042; mục đích/kênh=hướng dẫn tiếp nhận qua KÊNH-01; quyền nhận kết quả=không có`. Giữ BN-043 độc lập, vì kênh chung là thuộc tính liên lạc chứ không phải định danh duy nhất hoặc bằng chứng cùng một người; không tự gộp quyền hay hồ sơ.
2. Bảng tách yêu cầu:

   | Hành động | Kết luận phạm vi | Điều kiện trước thực hiện |
   |---|---|---|
   | Đổi LH-201 | Thuộc phạm vi UQ-01, chưa thể đổi ngay | Cần khung giờ mới, khả dụng nguồn lực, trạng thái lịch, phiên bản hiện hành, quyền nhân viên, danh tính và hiệu lực tại lúc cập nhật |
   | Nhận KQ-501 của CĐ-501 | Thuộc phạm vi, qua CỔNG-01 | Kết quả đã phát hành, đúng phiên bản hiện hành, quyền còn hiệu lực tại lúc cấp và tài khoản được phép trả |
   | Nhận kết quả của các chỉ định khác trong LK-301 | Ngoài phạm vi đã cho | Không cấp thêm; chưa có quyền cho các chỉ định khác, không suy ra từ cùng lượt khám |

   Tách hành động giúp không chặn mọi phần hợp lệ hoặc cấp rộng toàn bộ chỉ vì một phần yêu cầu hợp lệ.
3. Quy trình gợi ý: (a) lưu quyết định gộp và ánh xạ BN-088 → BN-042, giữ nguồn gốc; (b) kiểm tra chủ thể, căn cứ, phạm vi đã chấp thuận của quyền cũ; (c) chuyển đánh giá hoặc tạm dừng phần quyền bị ảnh hưởng, không mở thêm dữ liệu vốn chỉ thuộc BN-042; (d) nếu có quyết định chuyển quyền, lưu người duyệt, phạm vi giữ lại và phiên bản; (e) rà soát hàng đợi, kiểm tra lại quyền trước truy cập/gửi. Không cộng dồn quyền vì chấp thuận cho hồ sơ nguồn chưa chắc bao gồm dữ liệu mới được gộp.
4. Bảng kết quả:

   | Thành phần | Trạng thái sau lệnh chi thất bại |
   |---|---|
   | Chỉ định CĐ-502 | Đã hủy, không mở lại chỉ để làm khớp tiền |
   | Phí và phần người bệnh chịu | Phí 0, phần người bệnh chịu 0 sau đảo phí |
   | Khoản phải hoàn | 200.000 đồng chưa chi thành công, cần xử lý lại có đối chiếu để không chi trùng |
   | Phần bảo lãnh dự kiến | Điều chỉnh từ 400.000 về 0 và đối chiếu phê duyệt; không có tiền đã thu để hoàn |

   Số thực thu còn phải hoàn là **200.000 đồng**, không phải 600.000 đồng. Không trả cho N-101 chỉ nhờ quyền yêu cầu hủy; cần xác minh nguồn N-104 và luồng hoàn được phép, vì quyền hủy và quyền nhận tiền khác nhau.
5. Bảng quyết định tại bước cấp tệp:

   | Thời điểm xử lý | Quyết định và phiên bản | Kiểm tra bổ sung / lý do |
   |---|---|---|
   | 15:50 | Có thể cấp bản 1 nếu các điều kiện khác đạt | Đúng BN-042, CĐ-501/KQ-501 đã phát hành, phạm vi/kênh, trạng thái và phiên bản quyền, phân quyền tài khoản |
   | 16:35 | Từ chối, không cấp bản nào bằng UQ-01 | Quyền đã thu hồi; bản 2 hiện hành không làm quyền hoạt động lại, lưu dấu vết từ chối |
   | Bấm 15:59, đến bước cấp 16:01 | Từ chối, không cấp bản 1 | Kiểm tra tại lúc thực cấp đã sau thu hồi; không giữ quyết định cho phép từ lúc bấm và không cho hàng đợi gửi tiếp |

   Các điều kiện khác vẫn phải kiểm tra và ghi dấu vết ở mọi nhánh; “trước 16:00” không tự thay thế kiểm tra phạm vi hay phân quyền.
6. Bản ghi có thể gồm `mã sự kiện`, `thời điểm kiểm tra`, `mã tài khoản xử lý`, `người yêu cầu=N-103`, `người bệnh=BN-042`, `đối tượng=KQ-501/bản 2`, `hành động=TẢI_KẾT_QUẢ`, `kênh=CỔNG-01`, `mã và phiên bản quyền=UQ-01 cùng phiên bản thực tế đã kiểm tra`, `quyết định=TỪ_CHỐI`, `lý do=QUYỀN_ĐÃ_THU_HỒI`, `mã yêu cầu đối chiếu`. Không bịa số phiên bản quyền nếu chưa đọc được bản ghi. Kiểm chứng (a) không có sự kiện giao tệp thành công/đường dẫn truy cập dùng được và (b) tác vụ gửi gắn cùng mã yêu cầu ở trạng thái bị chặn, không chạy lại bằng quyết định cũ. Chỉ vai trò được phân công kiểm tra quyền/giao nhận được đọc nhật ký cần thiết, vì chính các mã đối tượng và quan hệ trong nhật ký cũng nhạy cảm.

</details>

## Câu hỏi tự kiểm tra

1. Quan hệ gia đình, căn cứ được chấp nhận và quyền hành động khác nhau ở điểm nào?
2. Người nhận có quyền hợp lệ thì vì sao nhân viên không có quyền phát hành vẫn không được phát hành kết quả?
3. Một bản ghi chấp thuận đang hoạt động có tự bảo đảm hệ thống kiểm soát mọi lần tiết lộ đúng phạm vi không? Vì sao?
4. Tại sao phải lưu cả thời điểm thay đổi có hiệu lực và thời điểm cơ sở ghi nhận thay đổi đó?
5. “Đã hủy dịch vụ”, “đã tạo khoản phải hoàn” và “đã chi hoàn thành công” có thể dùng chung một trạng thái không?
6. Thu hồi quyền có xóa được bản kết quả đã tải hoặc cho phép xóa lịch sử cấp trước đó không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Quan hệ mô tả liên kết giữa hai người; căn cứ ghi điều đã được bộ phận có thẩm quyền kiểm tra/chấp nhận trong mô phỏng; quyền xác định hành động, đối tượng và hiệu lực cụ thể. Một nhãn quan hệ không đủ thay cho hai phần còn lại.
2. Đây là hai lớp kiểm soát độc lập. Quyền người nhận chỉ xác định họ được nhận gì; quyền nội bộ xác định ai được phát hành hoặc cung cấp. Phải đồng thời đạt cả hai, không lấy quyền của bên ngoài cấp thêm quyền cho nhân viên.
3. Không. Bản ghi là đầu vào cho quyết định; hệ thống vẫn phải đối chiếu người yêu cầu, hành động, đối tượng, trạng thái, kênh và thời điểm thực tế. Nếu hàng đợi không kiểm tra lại, chấp thuận đã thu hồi vẫn có thể bị dùng sai.
4. Hai thời điểm cho biết thay đổi áp dụng từ khi nào và hệ thống biết từ khi nào. Ghi nhận muộn phải được đánh giá, đối soát các hành động trong khoảng chênh lệch; không sửa ngược nhật ký để che đi khoảng đó.
5. Không. Chỉ định, điều chỉnh phí, nghĩa vụ hoàn và giao dịch chi có vòng đời khác nhau; chi thất bại không làm dịch vụ sống lại. Trạng thái riêng giúp đối chiếu và tránh hoàn hai lần.
6. Không bảo đảm xóa được bản người nhận đã lưu. Thu hồi chặn truy cập/cấp tiếp theo phạm vi hệ thống quản lý, còn lịch sử cấp hợp lệ trước đó phải được bảo toàn theo chính sách để giải thích điều đã xảy ra.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ người bệnh, cá nhân liên quan, người yêu cầu, người thao tác và người nhận; không dùng “người nhà” như một quyền.
- [ ] Bản ghi quyền chỉ rõ căn cứ đã chấp nhận, hành động, đối tượng, kênh, thời hạn, trạng thái và phiên bản kiểm tra được.
- [ ] Thử người liên hệ đơn thuần và người chỉ trả tiền tải kết quả: đều bị chặn, không sinh tệp truy cập được ở phía sau.
- [ ] Kiểm tra đồng thời phân quyền nhân viên và quyền của người nhận tại điểm thực hiện, không chỉ lúc đăng nhập.
- [ ] Hai người thao tác trên cùng lịch không tạo lịch trùng; yêu cầu gửi lại không tạo thêm giao dịch nghiệp vụ.
- [ ] Gộp BN-088 → BN-042 giữ dấu vết, rà soát quyền và hàng đợi; BN-043 cùng kênh không bị gộp hoặc đổi quyền.
- [ ] Hủy CĐ-502 hợp lệ đảo 600.000 đồng phí, chỉ tạo phải hoàn 200.000 đồng thực thu và điều chỉnh 400.000 đồng bảo lãnh chưa thu.
- [ ] Chi hoàn thất bại giữ khoản đang phải hoàn; chi lại có đối chiếu và không chi cho người chỉ có quyền yêu cầu hủy.
- [ ] Thu hồi/tạm dừng/hết hạn chặn lần tải và tác vụ gửi tiếp theo, bao gồm ca đúng thời điểm kết thúc hiệu lực và ca cấp tệp sau lúc bấm nút.
- [ ] KQ-501 bản 2 thay thế bản 1 có người sửa/duyệt, lý do và thời điểm; bản cũ cùng lịch sử người nhận vẫn tra cứu được theo quyền.
- [ ] Nhật ký cho phép đối chiếu người nhận, đối tượng, phiên bản, quyết định và mã yêu cầu nhưng không chép nội dung kết quả hoặc toàn bộ giấy tờ xác minh; quyền đọc nhật ký được kiểm thử.
- [ ] Nhánh gián đoạn hoặc căn cứ tranh chấp không tự mở rộng dữ liệu; thông báo từ chối chỉ dẫn bước tiếp theo mà không lộ dữ liệu của người khác.

## 8. Kết luận nghiệp vụ

Thông tin người giám hộ, người liên hệ và người được ủy quyền là một phần của quản lý hồ sơ người bệnh nhưng không được biến thành một danh sách “người nhà có toàn quyền”. Thiết kế đúng cần tách **cá nhân – quan hệ – căn cứ đã kiểm tra – phạm vi hành động – kênh – hiệu lực – dấu vết**.

Khi đặt lịch, phải chống trùng dù yêu cầu đến từ nhiều người. Khi gộp hồ sơ, không gộp rộng các quyền. Khi hủy dịch vụ đã thu tiền, phải phân biệt người có quyền yêu cầu, người đã trả tiền, người được nhận hoàn và phần bên bảo lãnh chịu. Khi điều chỉnh kết quả, phải giữ phiên bản cũ, lịch sử cấp và kiểm tra lại quyền của người nhận. Những ranh giới này giúp quy trình vận hành nhất quán mà không lấn sang quyết định chẩn đoán, điều trị hoặc kết luận pháp lý.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả chính thức **HL7 FHIR R5, phiên bản 5.0.0**, dùng để đối chiếu mô hình thông tin và dấu vết, không phải căn cứ để kết luận tư cách đại diện, quyền lợi bảo hiểm hay nghĩa vụ hoàn tiền tại Việt Nam. Tên trường và các quy tắc An Tín trong bài là thiết kế mô phỏng, không phải một hồ sơ FHIR triển khai sẵn.

1. [HL7 FHIR R5 — Patient](https://hl7.org/fhir/R5/patient.html)
   Tra cứu dữ liệu hành chính người bệnh, nhóm `contact` và liên kết hồ sơ; đối chiếu việc tách định danh người bệnh khỏi thông tin liên hệ.
2. [HL7 FHIR R5 — RelatedPerson](https://hl7.org/fhir/R5/relatedperson.html)
   Tra cứu thông tin người liên quan, quan hệ và ranh giới với `Patient.contact`; đặc biệt mục Scope and Usage phân biệt người liên quan với đầu mối chỉ dùng để liên hệ.
3. [HL7 FHIR R5 — Consent](https://hl7.org/fhir/R5/consent.html)
   Tra cứu bản ghi chấp thuận, chủ thể, người nhận, mục đích, thời gian và các quy định phạm vi; đối chiếu việc bản ghi chấp thuận cần được hệ thống đánh giá trước hành động cụ thể.
4. [HL7 FHIR R5 — AuditEvent](https://hl7.org/fhir/R5/auditevent.html)
   Tra cứu dấu vết ai làm gì, trên đối tượng nào, khi nào và vì sao; đối chiếu ghi nhận quyết định kiểm soát truy cập và giới hạn quyền đọc nhật ký.
5. [HL7 FHIR R5 — DiagnosticReport](https://hl7.org/fhir/R5/diagnosticreport.html)
   Tra cứu báo cáo kết quả, trạng thái và liên kết tới yêu cầu dịch vụ; dùng để phân biệt đối tượng kết quả với chỉ định, không để hướng dẫn diễn giải chuyên môn.
