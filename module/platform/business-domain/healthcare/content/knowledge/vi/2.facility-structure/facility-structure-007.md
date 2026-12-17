# Chuyển trách nhiệm xử lý khi nhân sự đổi ca hoặc nghỉ đột xuất

> **Trọng tâm bài học:** Bàn giao là chuyển trách nhiệm theo dõi từng công việc y tế đang mở, có đối tượng nguồn, điểm dừng và người nhận hợp lệ. **Nguyên tắc cốt lõi:** Việc đổi người phải duy trì chuỗi trách nhiệm và lưu vết, không tự hoàn tất dịch vụ, kế thừa quyền, thay đổi kết quả hoặc làm phát sinh thu/hoàn tiền.

## Mục tiêu học tập

- Phân biệt trạng thái bàn giao với trạng thái của hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và khoản viện phí liên quan.
- Thiết kế mốc chuyển có hiệu lực và phương án phân công tạm khi nhân sự nghỉ đột xuất hoặc người nhận từ chối.
- Lập dòng bàn giao đủ mã nguồn, phiên bản, chủ thể trước/sau, bước tiếp theo, hạn gốc và vai trò được thực hiện.
- Kiểm chứng bằng dữ liệu giả lập các nhánh trùng lịch, hồ sơ nghi trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả qua ca.
- Đối chiếu quyền truy cập và phần phí từng bên chịu mà không nhầm trách nhiệm điều phối với quyền duyệt hoặc thực hiện nghiệp vụ.

Trong một cơ sở y tế, công việc thường kéo dài hơn ca làm việc của người đang xử lý: người bệnh đã có lịch nhưng chưa đến, một lượt khám đang chờ dịch vụ, yêu cầu hoàn tiền chưa được duyệt hoặc kết quả đã phát hành đang cần điều chỉnh. Đổi ca không được làm những việc này biến mất, tạo thêm dịch vụ hay mất dấu người chịu trách nhiệm.

Bài học tập trung vào **bàn giao trách nhiệm vận hành** giữa nhân sự, hàng chờ và đơn vị của cơ sở y tế. Đây không phải hướng dẫn bàn giao chuyên môn lâm sàng, chẩn đoán hoặc điều trị. Quy trình bàn giao chuyên môn, nếu có, phải được cơ sở thiết kế và phê duyệt riêng. Các tên, mã, số tiền và thời hạn trong ví dụ đều là dữ liệu giả lập, không phải quy định pháp luật, chính sách bảo hiểm hay chuẩn xử lý áp dụng chung.

## 1. Bàn giao cái gì, không bàn giao cái gì?

Đối tượng được bàn giao là **trách nhiệm xử lý một công việc xác định**, không phải toàn bộ dữ liệu của một người bệnh và cũng không phải mật khẩu hay tài khoản của nhân sự cũ.

Ví dụ: nhân viên điều phối A đang theo dõi yêu cầu hủy một chỉ định đã thu tiền. Khi A hết ca, B có thể nhận trách nhiệm theo dõi để yêu cầu không bị bỏ quên. Điều đó không có nghĩa B được tự hủy chỉ định, tự duyệt khoản hoàn, nhận tiền mặt từ A hoặc sửa kết quả của chỉ định ấy.

Cần phân biệt ít nhất bốn thay đổi:

| Thay đổi | Bản chất | Điều không được suy diễn |
|---|---|---|
| Đổi người điều phối công việc | Chuyển người theo dõi và bảo đảm công việc được đưa đến đúng nơi xử lý | Không tự đổi bác sĩ, phòng phục vụ hay người ký kết quả |
| Đổi người thực hiện dịch vụ | Thay nhân sự thực hiện trong phạm vi được phép | Không mặc nhiên được nhận mọi dịch vụ; còn phụ thuộc lịch, vai trò và điều kiện của đơn vị |
| Chuyển hàng chờ hoặc đơn vị chịu trách nhiệm | Đưa công việc sang bộ phận có thẩm quyền | Không đồng nghĩa đã hoàn thành dịch vụ hoặc đã chuyển người bệnh sang cơ sở khác |
| Chuyển ca quỹ, vật tư hoặc thuốc | Bàn giao tài sản, chứng từ và số lượng theo quy trình riêng | Không được coi là đã hoàn tất chỉ vì danh sách công việc đã có người mới |

**Bàn giao thành công không đồng nghĩa công việc đã hoàn tất.** Một yêu cầu hoàn tiền có thể đã được B nhận đúng quy trình nhưng vẫn đang chờ thu ngân duyệt và chi trả. Hai trạng thái này phải hiển thị riêng.

## 2. Giữ đúng danh tính của từng đối tượng nghiệp vụ

Nếu hệ thống chỉ có một nút “chuyển người bệnh cho B”, người sử dụng khó biết đang chuyển lịch, lượt khám hay quyền xem hồ sơ. Phân tích phải xuống đến đối tượng và công việc cụ thể.

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ trạng thái hoặc liên kết cần giữ |
|---|---|---|
| Hồ sơ người bệnh | Danh tính và thông tin hành chính của người bệnh trong phạm vi quản lý | Mã hồ sơ gốc, mã thay thế sau gộp, dấu vết sửa thông tin |
| Lịch hẹn | Cam kết hoặc dự kiến một khung phục vụ cho người bệnh với nguồn lực cụ thể | Giờ hẹn, nhân sự/phòng, trạng thái xác nhận, yêu cầu đổi lịch |
| Lượt khám | Một lần tiếp nhận và chuỗi xử lý liên quan | Mã lượt, đơn vị tiếp nhận, các dịch vụ đang chờ; không tự kết thúc khi người phụ trách hết ca |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ gắn với lượt khám | Trạng thái thực hiện, đơn vị phục vụ, yêu cầu hủy, khoản phí liên quan |
| Kết quả | Bản ghi đầu ra của một dịch vụ, có trạng thái và phiên bản | Chỉ định nguồn, phiên bản đang có hiệu lực, người phát hành, yêu cầu điều chỉnh |
| Khoản viện phí và thanh toán | Nghĩa vụ phí, phân bổ bên chi trả, số thực thu, khoản hoàn hoặc đối chiếu | Tiền người bệnh đã nộp, phần bảo hiểm dự kiến/chốt, chứng từ thu và hoàn |
| Công việc vận hành | Đơn vị theo dõi có người chịu trách nhiệm và bước tiếp theo | “Kiểm tra trùng lịch”, “chờ xác minh hồ sơ”, “theo dõi hoàn tiền”, “theo dõi điều chỉnh kết quả” |

Một người bệnh có thể có nhiều lịch hẹn và nhiều lượt khám. Một lượt khám có nhiều chỉ định; một chỉ định có thể có kết quả qua nhiều phiên bản. Vì vậy, cần giữ **mã công việc và mã đối tượng nguồn**, không dùng tên người bệnh làm khóa bàn giao.

Khi bàn giao công việc gắn với hồ sơ nghi trùng, vẫn giữ cả hai mã nguồn cùng trạng thái “chưa xác minh”. Không tự gộp hồ sơ để làm danh sách bàn giao ngắn hơn. Khi bàn giao một yêu cầu điều chỉnh kết quả, phải biết kết quả nào và phiên bản nào, không chỉ ghi “sửa kết quả của người bệnh X”.

## 3. Mô hình trách nhiệm và quyền truy cập

### 3.1. Tách người chịu trách nhiệm theo dõi khỏi người được thực hiện

Với mỗi công việc đang mở, nên xác định:

- **Người hoặc hàng chờ chịu trách nhiệm hiện tại:** phải bảo đảm có bước tiếp theo hoặc báo cấp xử lý khi bị chặn.
- **Người được thực hiện thao tác:** có quyền và điều kiện để đổi lịch, gộp hồ sơ, hủy dịch vụ, duyệt hoàn hoặc phát hành bản điều chỉnh.
- **Người phê duyệt:** quyết định những thao tác cần kiểm soát độc lập theo chính sách của cơ sở.
- **Người được thông báo:** biết diễn biến nhưng không được tính là đã nhận trách nhiệm.

Một công việc có một chủ thể chịu trách nhiệm điều phối tại một thời điểm. Chủ thể này có thể là hàng chờ của đơn vị nếu hàng chờ có người trực, thời gian theo dõi và cơ chế báo quá hạn rõ ràng. “Đã gửi vào nhóm chung” mà không có đơn vị trực chịu trách nhiệm không phải là một phương án bàn giao đầy đủ.

Nếu một công việc cần nhiều chuyên môn, tách thành các đầu việc liên kết. Ví dụ “xử lý hủy dịch vụ” gồm việc quyết định hủy, tính lại phần các bên chịu và thực hiện hoàn tiền. Không gán một trạng thái chung khiến người điều phối được hiểu là đã phê duyệt cả ba việc.

### 3.2. Ma trận trách nhiệm mẫu

Ma trận dưới đây là mẫu phân tích, phải xác nhận với cơ sở trước khi áp dụng:

| Hoạt động | Người bàn giao | Người nhận điều phối | Trưởng đơn vị/người trực được ủy quyền | Vai trò nghiệp vụ chuyên trách |
|---|---|---|---|---|
| Lập danh sách và ghi bước đang chờ | Chuẩn bị khi còn làm việc được | Kiểm tra nội dung được nhận | Bổ sung khi người cũ vắng mặt | Cung cấp trạng thái phần mình phụ trách |
| Chấp nhận trách nhiệm theo dõi | Không xác nhận thay người nhận | Chấp nhận trong phạm vi được phép | Nhận tạm hoặc phân công thay thế có lưu lý do | Nhận đầu việc chuyên môn thuộc quyền |
| Quyết định ngoại lệ phân công | Nêu vấn đề | Báo chặn | Quyết định trong phạm vi ủy quyền | Xác nhận điều kiện thực hiện liên quan |
| Gộp hồ sơ, duyệt hoàn, phát hành điều chỉnh kết quả | Không được làm chỉ vì đang bàn giao | Không được làm chỉ vì đã nhận | Không mặc nhiên có mọi quyền nghiệp vụ | Thực hiện/phê duyệt theo quyền riêng của từng thao tác |
| Kiểm tra còn việc bị bỏ sót | Đối chiếu phần đã chuyển | Theo dõi danh sách đã nhận | Chịu trách nhiệm xử lý khoảng trống | Đối chiếu đầu việc thuộc đơn vị mình |

### 3.3. Không kế thừa quyền của người cũ

Quyền nhận phải được kiểm tra theo vai trò, đơn vị, cơ sở, phạm vi dữ liệu và hiệu lực phân công. Người nhận không kế thừa quyền cao hơn chỉ vì người cũ từng có quyền đó.

Các giới hạn cần làm rõ:

- Điều phối được thấy mã công việc, trạng thái và đơn vị cần phối hợp; không nhất thiết được xem toàn bộ nội dung kết quả hoặc thông tin bảo hiểm chi tiết.
- Quyền sửa lịch không bao gồm quyền sửa hồ sơ định danh hay ký thay người thực hiện.
- Quyền xem số tiền không bao gồm quyền duyệt, chi hoàn hoặc thay đổi bên chi trả.
- Quyền điều chỉnh kết quả phải gắn với quy trình và vai trò được cơ sở cho phép. Không dùng tài khoản của người nghỉ để phát hành bản mới.
- Quyền tạm thời, nếu chính sách cho phép, cần phạm vi, người phê duyệt, thời điểm hết hiệu lực và nhật ký riêng. Không cấp quyền rộng chỉ để làm hết hàng chờ.

Bản bàn giao không nên chứa bản sao toàn bộ bệnh án, giấy tờ định danh hoặc ảnh chụp kết quả trong tin nhắn nhóm. Dùng liên kết hoặc mã đối tượng được kiểm soát truy cập, kèm thông tin tối thiểu đủ xử lý. Người không đủ quyền chỉ nhận thông báo về đầu việc hoặc đường chuyển đến bộ phận phù hợp, không nhận dữ liệu nhạy cảm để “xem hộ”.

## 4. Xác định phạm vi theo tình huống đổi ca

### Đổi ca đã có kế hoạch

Có thể chuẩn bị trước danh sách việc mở và người nhận dự kiến. Người nhận vẫn phải kiểm tra và xác nhận; lịch phân ca chỉ cho biết ai dự kiến trực, không chứng minh người đó đã nhận từng việc.

Các công việc phát sinh sát giờ đổi ca cần có quy tắc: tiếp tục thuộc ca cũ đến thời điểm chuyển có hiệu lực hay đi vào hàng chờ ca mới. Mốc cắt phải rõ ở cấp hệ thống, không dựa vào việc ai mở màn hình trước.

### Nghỉ đột xuất hoặc không thể đăng nhập

Không yêu cầu chữ ký của người nghỉ như điều kiện duy nhất để chuyển. Người trực được ủy quyền có thể phân công tạm theo quy trình ngoại lệ và ghi rõ mình là người thực hiện phân công, không ghi giả rằng người cũ đã xác nhận.

Phải bao phủ cả việc người cũ đang giữ lẫn việc mới tiếp tục đi vào tài khoản hoặc hàng chờ của người đó. Chỉ chuyển danh sách cũ nhưng vẫn đẩy việc mới cho nhân sự vắng mặt sẽ tái tạo khoảng trống ngay sau bàn giao.

### Nghỉ giữa chừng khi một thao tác đang thực hiện

Phân biệt việc “đang mở trên màn hình” với giao dịch đã lưu thành công. Trước khi người mới xử lý tiếp, kiểm tra trạng thái thực tế và dấu vết giao dịch. Không thực hiện lại thu tiền, hủy dịch vụ hoặc phát hành kết quả chỉ vì người cũ chưa đánh dấu xong đầu việc.

### Thay người thực hiện gắn với lịch phục vụ

Bàn giao xử lý hành chính có thể không làm thay đổi lịch. Nếu phải đổi người thực hiện hoặc phòng phục vụ vì nhân sự vắng mặt, đó là một thay đổi nghiệp vụ riêng: kiểm tra lịch, điều kiện phục vụ, ảnh hưởng đến người bệnh và thủ tục thông báo/xác nhận theo chính sách. Nhận việc không được coi là đã nhận một khung lịch còn trống.

## 5. Luồng bàn giao có kiểm soát

Một bản bàn giao có thể chứa nhiều công việc, nhưng trạng thái chuyển phải được theo dõi tới từng dòng.

```mermaid
flowchart TD
    A["Phát sinh đổi ca hoặc vắng mặt"] --> B["Xác định phạm vi việc mở và đường nhận việc mới"]
    B --> C["Chụp trạng thái nguồn, bước chờ, thời hạn và ràng buộc"]
    C --> D["Chọn người hoặc hàng chờ đủ điều kiện"]
    D --> E{"Có thể nhận hợp lệ?"}
    E -- Có --> F["Xác nhận nhận từng công việc"]
    E -- Không --> G["Phân công tạm hoặc báo trưởng đơn vị"]
    G --> D
    F --> H["Đổi chủ thể chịu trách nhiệm có kiểm tra phiên bản"]
    H --> I["Đối chiếu việc mới, việc thay đổi và việc bị từ chối"]
    I --> J["Đóng bản bàn giao khi không còn dòng mất trách nhiệm"]
```

### Bước 1. Xác nhận sự kiện và người điều phối bàn giao

Ghi loại sự kiện, nhân sự liên quan, đơn vị, thời điểm dự kiến hoặc thực tế vắng mặt và người có thẩm quyền phân công. Chỉ ghi lý do vận hành đủ dùng như “vắng mặt đột xuất”; không cần đưa thông tin sức khỏe riêng của nhân viên vào danh sách bàn giao.

### Bước 2. Lấy danh sách từ nguồn công việc thực tế

Không chỉ dựa vào ghi nhớ hoặc danh sách riêng của người cũ. Xem các nhóm việc đang mở trong phạm vi được giao, chẳng hạn:

- Lịch hẹn chờ xác nhận, chờ đổi hoặc chờ liên hệ lại.
- Lượt khám đang tiếp nhận, chờ chuyển quầy hoặc còn bước hành chính.
- Chỉ định đang chờ phục vụ, yêu cầu hủy và các việc trả kết quả chưa xong.
- Thuốc hoặc vật tư đã có giao dịch nghiệp vụ nhưng còn đầu việc đối chiếu/cấp phát theo trạng thái hệ thống; bàn giao theo đầu việc và quyền của đơn vị, không hướng dẫn chuyên môn dùng thuốc.
- Khoản viện phí chưa đối chiếu, yêu cầu hoàn và phần quyền lợi bảo hiểm chưa xác nhận.

Việc đã hoàn tất chỉ đưa vào để tham chiếu khi cần hiểu một việc mở. Không mở lại dịch vụ đã hoàn tất chỉ để đưa cho người mới.

### Bước 3. Ghi đúng điểm dừng

Mỗi dòng cần trả lời: đã làm gì, còn chờ điều gì, ai phải hành động tiếp và thời hạn nào còn áp dụng. “Hồ sơ đang xử lý” không đủ. “Yêu cầu hủy CD303 đã được ghi nhận, chưa quyết định hủy; người bệnh đã nộp 240.000 đồng, chưa tạo chứng từ hoàn” hữu ích hơn và tránh chi tiền lần hai.

Thời hạn gốc phải đi theo công việc. Chuyển lúc 14:00 không được đặt lại hạn 14:10 thành 14:30 chỉ vì người nhận vừa bắt đầu ca. Nếu cơ sở cho phép thay hạn thì phải là một thao tác riêng, có lý do và thẩm quyền.

### Bước 4. Kiểm tra người nhận

Kiểm tra đang có mặt, ca còn hiệu lực, đúng đơn vị/phạm vi, quyền truy cập và khả năng tiếp nhận khối lượng. Nếu không đủ quyền thực hiện bước tiếp, có thể nhận vai trò điều phối với đầu việc chuyên trách đã phân công rõ; không thể coi việc gửi cho người không đủ quyền là đã hoàn tất bước nghiệp vụ.

### Bước 5. Xác nhận và chuyển có hiệu lực

Quy tắc nên bảo đảm một công việc không đồng thời được hai người hiểu là mình có toàn quyền xử lý:

1. Tạo đề nghị chuyển nhưng vẫn giữ người chịu trách nhiệm hiện tại.
2. Người nhận kiểm tra nội dung và chấp nhận hoặc từ chối có lý do.
3. Tại thời điểm có hiệu lực, hệ thống đổi chủ thể chịu trách nhiệm và lưu sự kiện chuyển trong cùng một giao dịch nghiệp vụ.
4. Nếu việc đã thay đổi từ lúc lập danh sách, yêu cầu xem lại phiên bản mới trước khi chuyển; không ghi đè trạng thái cũ lên trạng thái mới.

Cơ sở có thể dùng phân công trực tiếp bởi người có thẩm quyền trong tình huống khẩn về vận hành. Khi đó phải tách sự kiện “phân công có hiệu lực” khỏi “người nhận đã đọc”, có cơ chế nhắc/báo chậm và người trực chịu trách nhiệm cho đến khi xác minh tiếp nhận. Không ngụy tạo hành động chấp nhận của nhân sự.

### Bước 6. Đối chiếu sau chuyển

Đối chiếu ba nhóm: việc đã nhận, việc chưa chuyển và việc mới phát sinh sau mốc lấy danh sách. Những dòng bị từ chối phải có người/hàng chờ chịu trách nhiệm hiện tại và bước xử lý chặn. Không để bản bàn giao báo “hoàn tất” trong khi còn một dòng không ai theo dõi.

Đối chiếu cả chứng từ và trạng thái thực tế đối với giao dịch nhạy cảm. Một thông báo “đã gửi đề nghị hoàn” không phải bằng chứng đã hoàn tiền; một bản kết quả mới ở trạng thái nháp không phải bản đã phát hành.

## 6. Trạng thái và dữ liệu cần đặc tả

### 6.1. Vòng đời một dòng bàn giao

| Trạng thái bàn giao | Ai chịu trách nhiệm lúc này? | Điều kiện chuyển tiếp |
|---|---|---|
| Chuẩn bị | Chủ thể hiện tại | Có đủ thông tin nguồn và người nhận đề xuất |
| Chờ nhận | Chủ thể hiện tại hoặc chủ thể tạm đã được phân công hợp lệ | Người nhận xác nhận, hoặc người có thẩm quyền xử lý ngoại lệ |
| Bị từ chối/bị chặn | Không tự mất người chịu trách nhiệm hiện tại | Có lý do, người giải quyết chặn và hạn theo dõi |
| Đã chuyển có hiệu lực | Chủ thể mới | Có sự kiện chuyển thành công và mốc hiệu lực |
| Rút đề nghị | Chủ thể hiện tại không đổi | Đề nghị chưa có hiệu lực; ghi lý do rút |

Nếu đã chuyển có hiệu lực mà cần chuyển ngược, tạo một lần chuyển mới. Không xóa lần chuyển cũ để làm như chưa từng bàn giao.

Trạng thái của công việc có thể là “chờ duyệt hoàn”, “chờ xác minh hồ sơ” hoặc “chờ người có quyền phát hành”. Nó độc lập với trạng thái bàn giao. Một dòng đã chuyển có hiệu lực vẫn có thể đang quá hạn hoặc bị chặn về nghiệp vụ.

### 6.2. Bộ dữ liệu tối thiểu cho một dòng

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Định danh | Mã lần bàn giao, mã dòng, mã công việc, loại đối tượng, mã đối tượng nguồn; mã lượt khám/chỉ định/kết quả khi liên quan |
| Phạm vi | Cơ sở, đơn vị, hàng chờ và phạm vi được phép nhận |
| Trách nhiệm | Chủ thể cũ, chủ thể nhận đề xuất, chủ thể hiện tại, người phân công và người phê duyệt nếu cần |
| Điểm dừng | Trạng thái nguồn, phiên bản nguồn, hành động cuối đã xác nhận, bước tiếp theo, bộ phận đang chờ |
| Thời gian | Lúc tạo công việc, hạn gốc, lúc lập danh sách, lúc đề nghị, lúc chấp nhận và lúc có hiệu lực |
| Ràng buộc | Chưa xác minh danh tính, chưa đủ quyền, đang có giao dịch khác, đã thu tiền, có yêu cầu điều chỉnh kết quả |
| Tài chính | Khoản phí liên quan, phần từng bên dự kiến/chốt, số đã thu/đã chi, mã chứng từ; không thay bằng một số “còn tiền” mơ hồ |
| Bằng chứng | Lý do chuyển, người thao tác thật, kết quả chấp nhận/từ chối, mã sự kiện liên quan và lịch sử thay đổi |

Không phải màn hình nào cũng hiển thị hết các nhóm dữ liệu. Đặc tả cần tách dữ liệu phải lưu khỏi dữ liệu từng vai trò được xem.

Khi đối chiếu với chuẩn dữ liệu, có thể tham khảo `Task.owner`, `Task.focus`, `Task.businessStatus` và `Task.relevantHistory` của [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html) để tách chủ thể, đối tượng công việc và lịch sử. Đây là gợi ý ánh xạ, không phải yêu cầu dùng FHIR hay khẳng định chuẩn đã quy định quy trình bàn giao của cơ sở. Cơ chế nhận từng dòng, mốc cắt và thẩm quyền phân công vẫn phải được đặc tả riêng.

### 6.3. Chống thao tác lặp và xung đột

- Một yêu cầu chuyển được gửi lại do mất mạng không được tạo hai chủ thể nhận hoặc hai giao dịch thu/hoàn. Có thể sử dụng mã yêu cầu duy nhất và trả lại kết quả lần xử lý trước.
- Khi công việc đã được người khác xử lý xong, bản bàn giao cũ phải báo nguồn đã đổi; không chuyển nó như vẫn đang chờ.
- Khi hồ sơ được gộp trong thời gian chờ nhận, dùng liên kết đối chiếu mã cũ sang mã hiện hành và giữ tham chiếu lịch sử. Không tự xóa dòng vì mã cũ không còn là mã chính.
- Một đợt bàn giao nhận thành công 8/10 dòng phải hiển thị chính xác 8 dòng thành công và 2 dòng còn chặn. Không coi cả đợt thành công hoặc phát lại toàn bộ các thao tác đã thành công.

## 7. Bốn điểm dễ sai khi công việc đi qua nhiều ca

### 7.1. Đổi người xử lý không được tạo trùng lịch

Người nhận trách nhiệm xác nhận lịch không tự trở thành nguồn lực thực hiện lịch ấy. Nếu sau bàn giao có thao tác đổi nguồn lực, phải kiểm tra xung đột theo nhân sự, phòng, thiết bị và giới hạn đồng thời do cơ sở cấu hình.

Trong ví dụ giả lập không cho phục vụ chồng khung trên cùng nguồn lực, dùng khoảng thời gian nửa mở `[bắt đầu, kết thúc)`. Hai lịch giao nhau khi `bắt đầu_1 < kết thúc_2` và `bắt đầu_2 < kết thúc_1`. Không chỉ so giờ bắt đầu bằng nhau. Đổi sang lịch mới cần kiểm tra lại tại thời điểm lưu để hai nhân viên không cùng lấy một chỗ trống.

Giữ lịch cũ còn hiệu lực cho đến khi quy trình đổi lịch xác nhận thành công, trừ khi lịch cũ đã được hủy bằng một quyết định riêng. Không thông báo lịch mới như đã chắc chắn khi mới là phương án đề xuất.

### 7.2. Không gộp hồ sơ chỉ để dọn hàng chờ

Hồ sơ nghi trùng là một việc cần xác minh. Tên giống nhau không đủ để gộp. Khi người cũ nghỉ, người mới nhận phải biết những dữ kiện nào đã được xác minh, bởi ai và còn điều gì chưa rõ.

Chỉ vai trò được phép mới thực hiện gộp theo quy tắc của cơ sở. Kết quả gộp cần bảo toàn mã cũ, mã chính, liên kết lịch/lượt/chỉ định/kết quả/chứng từ và nhật ký. Nếu hai hồ sơ có thông tin mâu thuẫn hoặc có công việc đang khóa, chuyển xử lý ngoại lệ, không tự chọn thông tin “trông hợp lý hơn”. Không để thao tác gộp làm biến mất một nghĩa vụ thanh toán hoặc biến hai công việc khác nhau thành một việc đã hoàn tất.

### 7.3. Hủy chỉ định đã thu tiền không đồng nghĩa hoàn ngay toàn bộ lượt khám

Tách ít nhất các quyết định: có được hủy chỉ định không, dịch vụ đã thực hiện đến đâu, phần phí sau xử lý là bao nhiêu, các bên chịu thế nào, khoản đã thu nào được hoàn và ai được duyệt/chi.

Danh sách bàn giao phải chỉ rõ tiền **đã thực thu** khác với quyền lợi bảo hiểm **dự kiến**. Không hoàn cho người bệnh phần bảo hiểm chưa hề thanh toán; không thu lại tiền chỉ vì nhân viên cũ hết ca. Nếu bảo hiểm đã thanh toán hoặc hồ sơ đã gửi đối chiếu, cần đầu việc điều chỉnh/thu hồi/đối chiếu tương ứng theo hợp đồng và quy trình, không xóa dấu vết cũ.

Khi một chỉ định bị hủy, các chỉ định khác trong cùng lượt và chứng từ của chúng không tự bị hủy theo. Bàn giao sang ca mới không thay đổi quyền lợi bảo hiểm, phần đồng chi trả hay phần người bệnh tự chi trả.

### 7.4. Điều chỉnh kết quả không phải sửa đè bản đã phát hành

Người nhận phải biết bản nào đang có hiệu lực và yêu cầu sửa đã ở bước nào. Bản gốc đã phát hành được giữ để truy vết; bản điều chỉnh có liên kết với bản trước, lý do, người thực hiện, người duyệt nếu cần và thời điểm phát hành.

Việc phát hành bản điều chỉnh và việc thông báo lại là hai đầu việc liên quan. Phải xác định đơn vị/người nhận hợp lệ cần được báo theo chính sách, trạng thái gửi và xác nhận nếu quy trình yêu cầu. Người điều phối không được mở rộng danh sách người nhận chỉ vì muốn chắc rằng “mọi người đều biết”.

Bàn giao điều phối không cho phép B ký tên A, sửa nội dung chuyên môn hoặc xóa bản cũ. B có thể theo dõi yêu cầu và chuyển tới vai trò có thẩm quyền; nội dung điều chỉnh vẫn đi qua quy trình nghiệp vụ riêng.

## 8. Sản phẩm mẫu: điều phối viên vắng mặt sát giờ đổi ca

### 8.1. Bối cảnh và dữ kiện đầu vào

Tại cơ sở giả lập CS-01, điều phối viên DP-A có ca 08:00–14:00. DP-B trực ca 14:00–22:00. DP-A vắng mặt đột xuất từ 13:50, không thể xác nhận bàn giao. Trưởng trực TT-01 có quyền phân công tạm và nhận trách nhiệm điều phối từ 13:51. Việc mới từ thời điểm đó được đưa vào hàng chờ do TT-01 giám sát; không tiếp tục giao riêng cho DP-A.

DP-B được tiếp nhận điều phối trong CS-01 từ 14:00, được xem mã và trạng thái cần thiết, không được gộp hồ sơ, duyệt/chi hoàn tiền hoặc sửa/phát hành kết quả. Các thao tác này lần lượt thuộc vai trò quản lý hồ sơ, tài chính và bộ phận phát hành kết quả được phân quyền. Khi cần, DP-B giao đầu việc đến các hàng chờ chuyên trách và vẫn theo dõi tiến độ điều phối.

Dữ liệu dưới đây chỉ thuộc tình huống học tập này. Bốn công việc là các trường hợp riêng; không cộng số tiền hoặc gộp người bệnh giữa các dòng.

| Công việc | Đối tượng nguồn và điểm dừng lúc 13:52 | Việc cần làm tiếp |
|---|---|---|
| CV-01 | Lịch LH-301 của NB-101 đã xác nhận 15:00–15:20 với NL-01, phòng P-01. Có yêu cầu đổi sang 14:20–14:40 với NL-02, phòng P-02, chưa xác nhận. LH-250 đang có hiệu lực 14:10–14:30 với NL-02, P-02. | Kiểm tra phương án đổi lịch trước khi trả lời người bệnh |
| CV-02 | Hai hồ sơ NB-102 và NB-902 bị đánh dấu nghi trùng. Các trường định danh giả lập được báo là giống nhau nhưng chưa hoàn tất xác minh. LH-302 gắn NB-102; lượt LK-202 gắn NB-902. | Chuyển vai trò quản lý hồ sơ xác minh và xử lý; giữ liên kết các công việc đang mở |
| CV-03 | Chỉ định CD-303 của LK-203, NB-103 chưa thực hiện, có yêu cầu hủy. Giá phí 600.000 đồng; người bệnh đã nộp 240.000 đồng theo PT-303; phần bảo hiểm giả lập dự kiến 360.000 đồng chưa gửi yêu cầu thanh toán, chưa nhận tiền. Chưa có quyết định hủy hay chứng từ hoàn. | Xác nhận điều kiện hủy, duyệt tính phí và chuyển hoàn khoản thực thu phù hợp |
| CV-04 | Kết quả KQ-404 của CD-404, LK-204, NB-104 có phiên bản v1 đã phát hành. Yêu cầu điều chỉnh một thông tin hành chính được tạo lúc 13:48; chưa tạo phiên bản mới. | Chuyển bộ phận có quyền đánh giá và phát hành bản điều chỉnh; theo dõi thông báo lại nếu được duyệt |

Dữ kiện bổ sung cho CV-03: trong cùng lượt LK-203 còn CD-304 đã thực hiện, phí 100.000 đồng do người bệnh tự trả, đã thu theo PT-304. CD-304 không nằm trong yêu cầu hủy. Theo **quy tắc giả lập của bài tập**, nếu CD-303 được duyệt hủy trước khi thực hiện thì phí hợp lệ của riêng CD-303 về 0, không có phí hủy. Việc duyệt và chi hoàn là hai bước độc lập. Không dùng quy tắc này để suy luận chính sách thực tế của bất kỳ cơ sở nào.

Hạn gốc của CV-03 là 14:10; hạn theo dõi hành chính của CV-04 là 14:18. Đây là tham số giả lập để kiểm tra việc giữ hạn, không phải mức ưu tiên lâm sàng.

### 8.2. Sản phẩm bàn giao hoàn chỉnh

Đầu ra mẫu gồm bốn dòng nhận điều phối dưới đây và bộ quy tắc chấp nhận đi kèm. Giả định DP-B đã kiểm tra nguồn mới nhất và chấp nhận hợp lệ từng dòng lúc 14:00; nếu điều kiện này không đạt thì áp dụng nhánh chặn, không dùng bảng như bằng chứng đã chuyển thực tế.

| Dòng / đối tượng nguồn | Chủ thể trước → sau | Điểm dừng giữ nguyên sau nhận | Bước tiếp theo và vai trò thực hiện | Hạn cần giữ |
|---|---|---|---|---|
| CV-01 / LH-301, NB-101; đối chiếu LH-250 | TT-01 → DP-B | LH-301 còn xác nhận 15:00–15:20; yêu cầu đổi chưa xác nhận | DP-B theo dõi; vai trò sửa lịch kiểm tra xung đột và đề xuất khung hợp lệ | Chưa được cung cấp; phải chốt hạn theo dõi riêng, không ghi đã quá hạn hoặc tự đặt từ dữ kiện thiếu |
| CV-02 / NB-102, NB-902; LH-302, LK-202 | TT-01 → DP-B | Nghi trùng, chưa gộp; giữ hai mã và các liên kết hiện tại | Quản lý hồ sơ xác minh, quyết định mã chính nếu đủ căn cứ; DP-B theo dõi | Chưa được cung cấp; ghi nhận cần xác lập theo chính sách |
| CV-03 / CD-303, LK-203, NB-103, PT-303 | TT-01 → DP-B | Chờ quyết định hủy; thực thu 240.000 đồng, bảo hiểm dự kiến 360.000 đồng; chưa hoàn | Vai trò có quyền quyết định hủy, tài chính duyệt rồi chi hoàn; DP-B chỉ điều phối | 14:10 |
| CV-04 / KQ-404 v1, CD-404, LK-204, NB-104 | TT-01 → DP-B | v1 đã phát hành; yêu cầu sửa hành chính chưa có v2 | Bộ phận có quyền đánh giá và phát hành bản điều chỉnh; DP-B theo dõi thông báo lại | 14:18 |

**Bộ quy tắc chấp nhận đầu ra:**

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | DP-A không thể xác nhận; TT-01 đã nhận tạm từ 13:51 | DP-B nhận một dòng lúc 14:00 với quyền và phiên bản hợp lệ | Lưu TT-01 là chủ thể trước, DP-B là chủ thể sau, tác nhân thật và mốc hiệu lực; không ghi DP-A đã ký |
| AC-02 | Một dòng bị từ chối hoặc nguồn đã đổi | Đối chiếu cuối đợt | Dòng vẫn do TT-01/hàng chờ tạm có người trực chịu trách nhiệm, có lý do chặn và bước xử lý; chỉ các dòng chuyển thành công mới đổi chủ thể |
| AC-03 | CV-03 đã thu PT-303 nhưng chưa quyết định hủy | Nhận CV-03 | Không tự hủy CD-303, không chi tiền, không sửa phần chi trả; hạn 14:10 giữ nguyên |
| AC-04 | Có việc mới đến sau bản chụp 13:52 | Đối chiếu đường nhận việc mới | Việc đó vào hàng chờ TT-01 đang giám sát rồi được phân công rõ; không tiếp tục về DP-A |

**Kết thúc đợt mẫu:** sau khi đối chiếu đủ 4/4 dòng đã nhận và không còn việc mới bị bỏ ngoài hàng chờ, có thể đóng bản bàn giao về trách nhiệm. DP-B tiếp tục theo dõi bốn công việc chưa hoàn tất, bao gồm việc làm rõ hạn còn thiếu của CV-01/CV-02; không ghi chúng đã được đổi lịch, gộp hồ sơ, hoàn tiền hoặc phát hành kết quả chỉ vì đợt bàn giao đã đóng.

### 8.3. Đối chiếu sản phẩm và các quyết định nghiệp vụ

**Trách nhiệm:** từ 13:51 đến trước lúc chuyển có hiệu lực, TT-01 là chủ thể điều phối tạm. DP-A vẫn xuất hiện trong lịch sử là người phụ trách trước khi vắng mặt, không bị ghi là đã ký bàn giao. Lúc 14:00, từng dòng được DP-B nhận hợp lệ thì chủ thể điều phối chuyển sang DP-B. Dòng nào bị chặn vẫn do TT-01 hoặc hàng chờ tạm có người trực giữ trách nhiệm, không tự chuyển tất cả chỉ vì DP-B đã vào ca.

**CV-01:** chưa được xác nhận lịch mới. Khung đề xuất 14:20–14:40 giao với LH-250 trong khoảng 14:20–14:30 trên cả NL-02 và P-02. DP-B nhận nhiệm vụ kiểm tra/đề xuất phương án khác; lịch LH-301 vẫn là 15:00–15:20 với NL-01, P-01 nếu chưa có thay đổi hợp lệ khác. Không tạo lịch mới song song rồi quên hủy lịch cũ.

**CV-02:** DP-B không tự gộp. Vai trò quản lý hồ sơ cần hoàn tất xác minh theo chính sách, quyết định mã chính và thực hiện bằng quyền phù hợp. Sau khi gộp, LH-302 và LK-202 phải được truy cập theo liên kết hợp lệ đến mã chính; mã cũ và lịch sử vẫn tra cứu được theo quyền. Các chỉ định, kết quả và chứng từ liên quan, nếu có, không bị mất hoặc nhân đôi. Chưa đủ bằng chứng thì giữ trạng thái nghi trùng cùng đầu việc đang chờ.

**CV-03:** nhận điều phối không chứng minh đã hủy hay đã hoàn. Nếu việc hủy được duyệt theo quy tắc giả lập, phân bổ của riêng CD-303 là:

| Thành phần của CD-303 | Trước quyết định hủy | Sau khi duyệt hủy, trước khi chi hoàn |
|---|---:|---:|
| Phí hợp lệ | 600.000 đồng | 0 đồng |
| Phần người bệnh chịu | 240.000 đồng theo phân bổ giả lập | 0 đồng |
| Phần bảo hiểm dự kiến chịu | 360.000 đồng, chưa gửi/chưa thanh toán | 0 đồng dự kiến, không tạo yêu cầu thanh toán mới |
| Tiền đã thực thu từ người bệnh | 240.000 đồng, PT-303 | Vẫn ghi nhận giao dịch thu lịch sử 240.000 đồng |
| Tiền bảo hiểm đã thực nhận | 0 đồng | 0 đồng |
| Khoản cần hoàn người bệnh | Chưa xác định trước quyết định | 240.000 đồng chờ duyệt/chi theo quy trình |
| Tiền đã chi hoàn | 0 đồng | 0 đồng cho đến khi có giao dịch chi thành công |

Khi chi hoàn thành công mới ghi thêm chứng từ hoàn 240.000 đồng gắn PT-303 và CD-303. Không xóa PT-303. Phần bảo hiểm 360.000 đồng không phải tiền đã nhận để hoàn. CD-304 giữ nguyên đã thực hiện, phí người bệnh chịu 100.000 đồng, PT-304 vẫn hợp lệ. Do đó không hoàn cả 340.000 đồng đã thu của lượt LK-203. Hạn CV-03 vẫn là 14:10; nếu không kịp phải báo chậm và xử lý theo cơ chế quá hạn, không tự làm mới hạn.

**CV-04:** DP-B chuyển và theo dõi yêu cầu ở bộ phận có quyền; không sửa v1 hoặc ký thay DP-A. Nếu được duyệt, cần bản v2 liên kết v1, lý do và nội dung thay đổi được lưu theo quyền, người thực hiện/phê duyệt/phát hành, thời điểm hiệu lực và trạng thái thông báo lại cho đối tượng nhận hợp lệ. v1 được giữ và đánh dấu quan hệ với bản điều chỉnh, không biến mất. Hạn theo dõi vẫn là 14:18.

**Dữ liệu thay đổi lúc 13:59:** phải lấy lại phiên bản CV-03 và các trạng thái nguồn liên quan trước khi chuyển hoặc thực hiện tiếp. Nếu đã hủy nhưng chưa chi hoàn, chỉ theo dõi phần hoàn; nếu đã chi thành công, đối chiếu chứng từ trước khi kết thúc đầu việc. Không hủy hay chi lần hai từ danh sách cũ.

### 8.4. Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Tách dòng theo công việc thay vì theo tên người bệnh:** CV-01 đến CV-04 có đối tượng và thẩm quyền khác nhau; nhờ đó nhận điều phối không biến thành nhận toàn quyền đối với hồ sơ, kết quả hay tiền.
2. **Lưu chủ thể trước/sau cùng phiên bản và mốc hiệu lực:** phân biệt đề nghị với chuyển thành công, ngăn hai người xử lý từ hai bản chụp khác nhau. Hạn gốc không bị làm mới khi ca thay đổi.
3. **Tách quyết định hủy, phân bổ phí và giao dịch chi hoàn:** CD-303 có bảo hiểm mới dự kiến và CD-304 không bị hủy, nên một nút “xong bàn giao” không được thực hiện cả chuỗi tài chính.
4. **Giữ phiên bản kết quả và theo dõi thông báo riêng:** giúp truy được nội dung nào có hiệu lực, do ai phát hành, ai đã được báo; không nhầm “đã tạo bản nháp” với “đã phát hành và báo lại”. Việc lưu nguồn gốc phiên bản có thể đối chiếu với [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html).

**Ngoại lệ có kiểm soát:** nếu lúc 14:00 DP-B chỉ nhận được CV-01 và CV-02, còn CV-03 đã đổi trạng thái và CV-04 không mở được do thiếu quyền, hệ thống ghi 2/4 dòng chuyển thành công. TT-01 giữ trách nhiệm hai dòng chặn, yêu cầu đọc lại nguồn CV-03 và chuyển CV-04 đến đầu mối đủ quyền; không cấp toàn quyền cho DP-B. Khi chặn được giải quyết mới chuyển từng dòng còn lại, giữ các hạn 14:10 và 14:18 và báo chậm nếu cần.

## 9. Tiêu chí kiểm chứng nghiệp vụ

Các kiểm chứng dưới đây dùng môi trường thử với dữ liệu giả lập, không dùng hồ sơ thật làm dữ liệu huấn luyện hoặc chia sẻ ngoài phạm vi được phép.

| Tình huống thử | Kết quả cần quan sát |
|---|---|
| Người nhận chưa xác nhận khi ca cũ kết thúc | Công việc vẫn có chủ thể chịu trách nhiệm hợp lệ; cảnh báo và cơ chế phân công tạm hoạt động |
| Người cũ nghỉ đột xuất, không thể xác nhận | Người có thẩm quyền phân công được, lưu tác nhân thật và lý do; không giả chữ ký của người cũ |
| Có việc mới đến sau mốc chụp danh sách | Việc mới vào đường tiếp nhận đang có người trực, xuất hiện trong đối chiếu; không rơi vào tài khoản vắng mặt |
| Người nhận thiếu quyền xem hoặc sửa đối tượng nguồn | Chặn đúng thao tác/phạm vi, không lộ dữ liệu vượt quyền; vẫn có đầu mối xử lý chặn |
| Hai người nhận cùng xác nhận một dòng hoặc có lần chuyển đồng thời | Chỉ một chuyển giao có hiệu lực ở một phiên bản; bên còn lại thấy trạng thái mới, không ghi đè |
| Gửi lại yêu cầu chuyển sau lỗi kết nối | Không tạo bản bàn giao trùng có hiệu lực hoặc lặp thao tác tài chính |
| Đề xuất đổi lịch có giờ bắt đầu khác nhưng thời lượng chồng nhau | Phát hiện xung đột nguồn lực theo khoảng thời gian và chặn xác nhận không hợp lệ |
| Hồ sơ nghi trùng được chuyển ca rồi gộp bởi người có quyền | Giữ xác minh, mã trước/sau, nhật ký và liên kết lịch/lượt/chứng từ; không mất hoặc nhân đôi công việc |
| Hủy một chỉ định đã thu tiền trong lượt có nhiều chỉ định | Tính lại đúng khoản bị hủy và phần từng bên; không hủy cả lượt, không hoàn phần bảo hiểm chưa nhận hoặc phí dịch vụ khác |
| Kết quả đã phát hành có yêu cầu sửa đi qua hai ca | Bản gốc còn truy vết, bản mới có quan hệ phiên bản và thẩm quyền; thông báo lại được theo dõi riêng |
| Công việc quá hạn trước hoặc trong lúc chuyển | Giữ thời điểm phát sinh và hạn gốc; không làm mất cờ quá hạn khi đổi người |
| Một đợt chỉ nhận thành công một phần | Hiển thị trạng thái từng dòng, có người chịu trách nhiệm cho phần còn chặn; không báo hoàn tất sai |

Có thể đặc tả một tiêu chí chấp nhận trọng yếu như sau:

> Với CV-03 đã có PT-303 thu 240.000 đồng và bảo hiểm mới ở mức dự kiến, khi DP-B nhận trách nhiệm theo dõi, hệ thống chỉ đổi chủ thể điều phối và lưu lịch sử chuyển; không phát sinh quyết định hủy, chứng từ hoàn hoặc thay đổi phân bổ thanh toán chỉ từ thao tác nhận việc.

Tiêu chí này ngăn một lỗi thiết kế phổ biến: gắn các hành động hoàn tất nghiệp vụ vào nút “nhận bàn giao” để giảm số thao tác nhưng làm mất kiểm soát.

## 10. Những quyết định BA cần chốt với cơ sở

Không dừng ở việc mô tả màn hình bàn giao. Cần có câu trả lời thống nhất giữa điều phối, tiếp nhận, đơn vị dịch vụ, quản lý hồ sơ, tài chính và quản trị quyền cho các điểm sau:

1. **Đơn vị công việc:** những loại việc nào được chuyển riêng, việc nào buộc đi cùng và lý do. Nếu tách, quan hệ phụ thuộc và trách nhiệm của từng phần là gì?
2. **Mốc trách nhiệm:** đề nghị, chấp nhận, hiệu lực và xác nhận đã đọc khác nhau thế nào? Ai chịu trách nhiệm trong từng khoảng trống?
3. **Vắng mặt đột xuất:** ai được phân công tạm, giới hạn ủy quyền, cách xử lý nếu người nhận chưa đến hoặc từ chối?
4. **Phạm vi dữ liệu:** từng vai trò được nhìn thấy gì, được thao tác gì, có cần quyền tạm và khi nào quyền tạm hết hiệu lực?
5. **Xử lý đồng thời:** khi lịch đổi, hồ sơ gộp, khoản hoàn được chi hoặc kết quả phát hành trong lúc bàn giao thì nguồn nào là chuẩn và cách đối chiếu ra sao?
6. **Tài chính và bảo hiểm:** đâu là phần dự kiến, phần được chốt, phần thực thu và phần đã hoàn? Ai chịu trách nhiệm đối chiếu, không chỉ ai cầm danh sách?
7. **Liên hệ người bệnh:** khi nào cần báo thay đổi, ai được liên hệ, dùng kênh nào và làm sao tránh gửi trùng hoặc công bố một phương án chưa xác nhận?
8. **Hết ca nhưng còn việc:** điều kiện nào đóng bản bàn giao, điều kiện nào đóng công việc, và bằng chứng nào chứng minh từng điều kiện?

Các chỉ số phù hợp gồm số việc chưa có chủ thể hợp lệ tại mốc kiểm tra, thời gian chờ nhận, số việc quá hạn qua ca, số lần nhận bị chặn vì quyền và số lần đối chiếu phát hiện trạng thái nguồn đã thay đổi. Tách thời gian chờ bàn giao khỏi thời gian chờ nghiệp vụ để không quy mọi chậm trễ cho người mới. Báo cáo tổng hợp chỉ dùng dữ liệu cần thiết và theo quyền; không biến báo cáo đổi ca thành danh sách thông tin nhạy cảm mở cho toàn cơ sở.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hết ca thì tự bỏ người phụ trách ở mọi dòng đang mở | Nhầm kết thúc ca với kết thúc trách nhiệm; việc chờ hoàn hoặc trả kết quả không còn đầu mối | Sai: chủ thể rỗng từ 14:00. Đúng: giữ chủ thể hợp lệ hoặc phân công tạm có tác nhân, lý do và mốc hiệu lực; theo dõi từng dòng chưa được nhận |
| Gửi danh sách vào nhóm rồi đánh dấu cả đợt đã nhận | Nhầm người được thông báo với người đã nhận; không phát hiện một phần bị từ chối | Chỉ chuyển dòng được chấp nhận hợp lệ; hiển thị số dòng thành công/chặn, người giữ phần còn lại và bước giải quyết chặn |
| Dùng nút nhận bàn giao để đổi cả người thực hiện và khung lịch | Trộn điều phối với nguồn lực phục vụ; sinh lịch chồng nhau hoặc mất lịch cũ | Nhận việc chỉ đổi chủ thể theo dõi; thay lịch là thao tác riêng kiểm tra nhân sự/phòng và giao nhau theo khoảng thời gian lúc lưu |
| Cho người nhận dùng tài khoản người nghỉ hoặc cấp toàn quyền | Muốn xử lý nhanh nhưng làm sai dấu vết và mở quyền xem/sửa không cần thiết | Dùng danh tính riêng; kiểm tra phạm vi tại lúc nhận và lúc thao tác. Chuyển phần vượt quyền tới vai trò chuyên trách, không ký hoặc duyệt thay |
| Đọc bản chụp cũ rồi hủy hoặc hoàn lại lần nữa | Không đối chiếu nguồn và chứng từ mới nhất; thao tác tài chính có thể bị lặp sau mất mạng | Kiểm tra phiên bản, mã yêu cầu và chứng từ đã thành công; khi nguồn đổi phải đọc lại và chỉ làm bước còn mở, không phát lại cả chuỗi |
| Gộp hồ sơ hoặc ghi đè kết quả để danh sách trông “sạch” | Đánh đồng dọn việc với quyền sửa dữ liệu; mất mã lịch sử, phiên bản và nghĩa vụ liên quan | Hồ sơ nghi trùng giữ trạng thái chờ xác minh; kết quả đã phát hành có bản điều chỉnh liên kết bản cũ, người có quyền phát hành và nhật ký |
| Ghi “hoàn 600.000 đồng” cho CD-303 rồi đặt lại hạn từ giờ nhận | Nhầm phí với thực thu và coi đổi ca là bắt đầu công việc mới; hoàn thừa, che thời gian chậm | Đúng với dữ kiện mẫu: hoàn người bệnh tối đa khoản thực thu được duyệt 240.000 đồng; bảo hiểm 360.000 đồng mới dự kiến không phải tiền hoàn. Giữ hạn 14:10, báo chậm thay vì xóa cờ quá hạn |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với sản phẩm mẫu. Mọi mã, giờ, số tiền và quyền nêu trong đề đều giả lập; chỉ phân tích quy trình vận hành, không suy luận chuyên môn y tế.

### Bài 1. Chốt chủ thể cho từng dòng khi đổi ca

**Đầu vào:** CS-11 đổi ca lúc 16:00 từ A-11 sang B-11. T-11 theo dõi xác nhận lịch LH-11 lúc 16:30, hạn xử lý 16:15. T-12 theo dõi khoản hoàn đã được duyệt nhưng chưa chi, hạn 16:10. B-11 chỉ có quyền nhận việc lịch hẹn, chấp nhận T-11 lúc 16:00 và từ chối T-12 vì ngoài phạm vi. Trưởng trực TT-11 được phép giữ điều phối tạm, nhận T-12 lúc 16:00; hàng chờ tài chính Q-TC11 có người trực và quyền chi theo quy trình, nhận T-12 lúc 16:05. Không có giao dịch chi nào trong khoảng này.

**Đầu ra:** Lập bảng chủ thể hiện tại của hai việc tại 16:00 và 16:05, trạng thái chuyển và hạn giữ lại. Nêu vì sao không được ghi khoản hoàn đã chi hoặc giả rằng A-11 đã ký nhận thay B-11.

### Bài 2. Nghỉ đột xuất và phương án đổi lịch bị chồng

**Đầu vào:** A-21 nghỉ lúc 11:50; TT-21 nhận điều phối tạm và giám sát hàng chờ Q-21 từ 11:50. B-21 nhận công việc T-21 lúc 12:00, được phép kiểm tra/đề xuất đổi lịch. LH-21 đang xác nhận 13:00–13:20 trên NL-1/P-1; phương án đổi là 12:20–12:40 trên NL-8/P-8. LH-22 đã xác nhận 12:10–12:30 trên chính NL-8/P-8. Chính sách giả lập cấm chồng khung trên cùng nguồn lực. Một việc mới T-22 phát sinh lúc 11:55 nhưng bộ định tuyến vẫn đưa vào tài khoản A-21.

**Đầu ra:** Xác định khoảng chồng, trạng thái LH-21 sau khi B-21 nhận việc và hai hành động đối chiếu/sửa đường nhận việc cho T-22. Không tự chọn một lịch thay thế chưa được xác nhận.

### Bài 3. Hồ sơ nghi trùng đi qua ca

**Đầu vào:** T-31 liên quan NB-31 và NB-91 có cùng tên, ngày sinh nhưng một trường định danh đang mâu thuẫn. LH-31 gắn NB-31; LK-91 và PT-91 gắn NB-91. B-31 nhận điều phối, không có quyền gộp. Đề chia hai nhánh độc lập: (a) chưa có kết luận xác minh; (b) vai trò quản lý hồ sơ đã xác minh theo quy trình và phê duyệt NB-31 làm mã chính, có quyền thực hiện gộp.

**Đầu ra:** Với mỗi nhánh, ghi quyết định được phép, chủ thể thực hiện và các liên kết/dấu vết phải giữ. Nêu ít nhất ba kiểm chứng sau gộp, không biến việc nhận điều phối thành xác minh danh tính.

### Bài 4. Bàn giao yêu cầu hủy có nhiều bên chi trả

**Đầu vào:** T-41 theo dõi hủy CD-41 chưa thực hiện, phí 800.000 đồng: người bệnh chịu 300.000 đồng đã nộp theo PT-41; bảo hiểm dự kiến chịu 500.000 đồng, chưa gửi yêu cầu và chưa thanh toán. Cùng lượt có CD-42 đã thực hiện, phí 150.000 đồng người bệnh tự trả, đã thu PT-42 và không thuộc yêu cầu hủy. Quy tắc giả lập: sau khi hủy CD-41 được duyệt, phí riêng dịch vụ này về 0, không có phí hủy. B-41 chỉ nhận điều phối, không có quyền hủy, duyệt hoặc chi hoàn; hạn gốc 18:10, nhận việc 18:00.

**Đầu ra:** Lập bảng cho riêng CD-41 ở ba mốc: trước hủy, đã duyệt hủy nhưng chưa hoàn, đã chi hoàn thành công. Tách phí hợp lệ, phần người bệnh/bảo hiểm chịu, thực thu lịch sử và thực chi hoàn. Nêu khoản phải hoàn, trạng thái CD-42 và ai xử lý các bước vượt quyền B-41.

### Bài 5. Nguồn đổi phiên bản khi bàn giao điều chỉnh kết quả

**Đầu vào:** T-51 phiên bản công việc 7 lúc 20:00 ghi KQ-51 v3 đã phát hành, đang chờ sửa một thông tin hành chính. Lúc 20:02, bộ phận có quyền đã phát hành v4 liên kết v3, ghi lý do và tác nhân thật; T-51 lên phiên bản 8, còn chờ thông báo lại. Đơn vị ĐV-5 là nơi được phép nhận thông báo theo quy tắc giả lập. B-51 nhận đề nghị bàn giao lúc 20:05 từ bản chụp phiên bản 7, không có quyền sửa/ký kết quả. Hạn gốc theo dõi là 20:10. Người trực TT-51 đang giữ điều phối cho đến khi chuyển hợp lệ.

**Đầu ra:** Viết ba tiêu chí chấp nhận dạng Cho trước–Khi–Thì cho: chặn nguồn cũ; nhận đúng bước còn mở sau khi đọc phiên bản mới; hoàn tất thông báo và đóng công việc đúng bằng chứng. Ghi rõ ai chịu trách nhiệm khi bị chặn, v3/v4 được giữ thế nào và việc đổi ca có thay hạn hay không.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Bảng đối chiếu:

| Việc | Chủ thể lúc 16:00 | Chủ thể lúc 16:05 | Trạng thái nghiệp vụ và hạn |
|---|---|---|---|
| T-11 | B-11, đã nhận hợp lệ từ A-11 | B-11 | Còn chờ xác nhận LH-11; hạn 16:15 |
| T-12 | TT-11 giữ điều phối tạm; đề nghị sang B-11 bị từ chối | Q-TC11 có người trực, đã nhận từ TT-11 | Đã duyệt hoàn, chưa chi; hạn 16:10 |

Lưu lần từ chối T-12 và hai sự kiện phân công thực tế; không coi cả đợt đã được B-11 nhận. Không có chứng từ chi nên không thể báo đã hoàn, và mỗi hành động phải gắn người thao tác thật, không ký nhận thay.

**Bài 2.** Khoảng chồng là 12:20–12:30, nên chưa được xác nhận phương án trên NL-8/P-8. LH-21 vẫn là 13:00–13:20 trên NL-1/P-1 vì nhận điều phối không phải đổi lịch. TT-21 phải (1) đối chiếu T-22 và các việc khác phát sinh từ 11:50, chuyển chúng có lưu vết sang Q-21 do mình giám sát rồi phân công người đủ điều kiện; (2) sửa đường nhận việc mới, kiểm thử không còn giao vào A-21. Chỉ sửa bộ định tuyến mà không tìm lại T-22 sẽ bỏ sót việc đã rơi vào tài khoản vắng mặt.

**Bài 3.** Nhánh (a): giữ hai hồ sơ và trạng thái nghi trùng; B-31 chuyển yêu cầu xác minh đến quản lý hồ sơ, không tự chọn mã chính vì thông tin mâu thuẫn chưa được giải quyết. Nhánh (b): chỉ vai trò có quyền thực hiện quyết định gộp đã được phê duyệt. Kiểm chứng ít nhất: LH-31 tra được dưới NB-31; LK-91 và PT-91 liên kết đúng mã chính nhưng còn truy vết NB-91; T-31 không biến mất hoặc nhân đôi; lịch sử lưu mã trước/sau, căn cứ và người thực hiện. Gộp không tạo thêm thu/hoàn hay đánh dấu lượt khám đã kết thúc, vì đó là các trạng thái khác.

**Bài 4.** Bảng của CD-41:

| Thành phần | Trước quyết định hủy | Duyệt hủy, chưa hoàn | Đã chi hoàn thành công |
|---|---:|---:|---:|
| Phí hợp lệ | 800.000 | 0 | 0 |
| Người bệnh chịu | 300.000 | 0 | 0 |
| Bảo hiểm dự kiến chịu | 500.000 | 0 | 0 |
| Thực thu lịch sử từ người bệnh theo PT-41 | 300.000 | 300.000 | 300.000 |
| Thực nhận từ bảo hiểm | 0 | 0 | 0 |
| Thực chi hoàn cho người bệnh | 0 | 0 | 300.000 |
| Khoản hoàn còn chờ xử lý | Chưa xác định trước quyết định | 300.000 | 0 |

Đơn vị tiền: đồng. Khoản phải hoàn theo giả định là 300.000 đồng, không phải 800.000 hay 450.000 đồng, vì 500.000 đồng bảo hiểm chưa được nhận và 150.000 đồng CD-42 vẫn hợp lệ. Giữ PT-41, thêm chứng từ hoàn liên kết CD-41/PT-41; CD-42 vẫn đã thực hiện và PT-42 không đổi. B-41 giữ điều phối, vai trò được cơ sở cho phép quyết định hủy, tài chính duyệt và người được phân quyền thực hiện chi; không suy rằng người nhận được làm cả ba. Hạn vẫn 18:10.

**Bài 5.** Ba tiêu chí mẫu:

1. **Cho trước** T-51 hiện là phiên bản 8 nhưng đề nghị dùng bản 7, **khi** B-51 xác nhận nhận, **thì** chặn chuyển theo nguồn cũ, yêu cầu đọc lại và ghi lý do; TT-51 vẫn giữ điều phối. Như vậy không làm lại thao tác đã phát hành v4.
2. **Cho trước** B-51 đã đọc bản 8 và có quyền nhận điều phối tối thiểu, **khi** chuyển hợp lệ, **thì** đổi chủ thể sang B-51 và lưu bước còn mở là thông báo ĐV-5; không mở lại bước sửa/ký, không đổi hạn 20:10. v3 vẫn truy vết được, v4 là bản điều chỉnh đã phát hành có liên kết v3 và tác nhân thật.
3. **Cho trước** đơn vị có quyền đã gửi thông báo v4 tới ĐV-5, **khi** đối chiếu điều kiện đóng, **thì** phải có bằng chứng gửi thành công và xác nhận nếu chính sách yêu cầu, không còn bước mở; mới đóng T-51. Chỉ ghi “đã gửi yêu cầu thông báo” chưa đủ, vì đó không chứng minh thông báo đã đến đúng nơi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã chuyển bàn giao” và “đã hoàn tất công việc” phải là hai trạng thái riêng?
2. Nhận trách nhiệm theo dõi yêu cầu điều chỉnh kết quả có cho phép dùng quyền hoặc chữ ký của người cũ không? Vì sao?
3. Bàn giao theo tên người bệnh thay vì mã công việc và mã nguồn dễ gây nhầm những đối tượng nào?
4. Khi nhân viên nghỉ đột xuất không thể xác nhận, điều gì thay thế cho việc buộc lấy chữ ký của họ mà vẫn giữ dấu vết đúng?
5. Vì sao phần bảo hiểm dự kiến không được cộng vào số tiền phải hoàn cho người bệnh chỉ từ thao tác nhận việc?
6. Điều gì xảy ra nếu chỉ bàn giao danh sách chụp trước đổi ca mà không đối chiếu đường nhận việc mới và hạn gốc?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chuyển bàn giao chỉ đổi chủ thể điều phối**, còn công việc có thể vẫn chờ duyệt, chi hoàn hoặc thông báo lại. Gộp hai trạng thái sẽ che việc chưa làm và có thể gây báo đã hoàn tất sai.
2. **Không.** Mỗi người chỉ được thao tác trong quyền của danh tính mình; nhận theo dõi không cấp quyền phát hành kết quả hay ký thay. Nếu vượt quyền, chuyển bước đó đến vai trò có thẩm quyền và tiếp tục theo dõi.
3. Có thể nhầm **hồ sơ định danh, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ** của cùng người hoặc hai người trùng tên. Mã công việc chỉ ra việc nào đang mở; mã nguồn và phiên bản xác định đúng đối tượng cần xử lý.
4. **Phân công tạm bởi người được ủy quyền**, có lý do, tác nhân thật, phạm vi và mốc hiệu lực; người trực giữ trách nhiệm cho tới chuyển hợp lệ. Không giả rằng người nghỉ đã ký, vì như vậy làm sai lịch sử.
5. **Dự kiến chi trả không phải thực thu.** Khoản hoàn phụ thuộc quyết định nghiệp vụ hợp lệ và giao dịch đã nhận/đã hoàn; cộng dự kiến bảo hiểm sẽ hoàn tiền chưa từng nhận và làm sai đối chiếu các bên.
6. Việc phát sinh sau bản chụp có thể vẫn đi vào tài khoản vắng mặt; việc đã đổi trạng thái có thể bị làm lại. Nếu đồng thời đặt lại hạn theo giờ nhận, hệ thống còn che quá hạn. Cần đối chiếu việc mới/việc thay đổi, chủ thể hiện tại và giữ hạn gốc để phát hiện đầy đủ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng mở có mã công việc và mã đối tượng nguồn; phân biệt được lịch hẹn, lượt khám, chỉ định và phiên bản kết quả liên quan.
- [ ] Với từng mốc đề nghị, chờ nhận, bị từ chối và chuyển có hiệu lực, chỉ ra được chủ thể điều phối hợp lệ; không có dòng bị bỏ trống trách nhiệm.
- [ ] Nhánh nghỉ đột xuất dùng tác nhân phân công thật và phạm vi ủy quyền; không yêu cầu giả chữ ký hoặc dùng tài khoản người vắng mặt.
- [ ] Kiểm thử nhận một phần cho ra số dòng thành công/chặn chính xác, kèm người giữ trách nhiệm và bước tiếp theo của từng dòng chặn.
- [ ] Đối chiếu cả việc mới sau bản chụp; kiểm thử bộ định tuyến không tiếp tục giao việc cho người đã nghỉ.
- [ ] Kiểm tra quyền riêng cho nhận điều phối, xem dữ liệu và thực hiện nghiệp vụ; bản bàn giao không lộ nội dung hồ sơ/kết quả ngoài phạm vi cần thiết.
- [ ] Kiểm thử nguồn đổi phiên bản hoặc yêu cầu gửi lại không ghi đè dữ liệu, không tạo lần chuyển có hiệu lực trùng và không lặp thu/hoàn.
- [ ] Thay nguồn lực hoặc giờ hẹn được kiểm tra chồng khoảng tại lúc xác nhận; nhận điều phối không tự thay lịch đang còn hiệu lực.
- [ ] Hồ sơ nghi trùng chưa đủ căn cứ không bị gộp; nhánh gộp hợp lệ giữ mã cũ/mã chính, liên kết lịch/lượt/chứng từ và nhật ký.
- [ ] Nhánh hủy đã thu tiền tách phí hợp lệ, phần từng bên chịu, thực thu và thực chi hoàn; dịch vụ khác trong cùng lượt không bị hủy/hoàn theo.
- [ ] Nhánh điều chỉnh kết quả giữ bản đã phát hành, quan hệ bản mới/bản cũ, thẩm quyền và bằng chứng thông báo riêng.
- [ ] Hạn gốc và cờ quá hạn đi theo công việc; điều kiện đóng bản bàn giao khác điều kiện đóng từng công việc và đều có bằng chứng kiểm chứng.

## Kết luận

Bàn giao tốt duy trì một chuỗi trách nhiệm liên tục nhưng không làm thay đổi trái phép trạng thái dịch vụ, danh tính hồ sơ, giá trị kết quả hay nghĩa vụ thanh toán. Mỗi công việc cần có đối tượng nguồn rõ ràng, chủ thể hiện tại, bước tiếp theo, hạn gốc, quyền phù hợp và lịch sử chuyển có thể kiểm chứng.

Phép thử ngắn nhất cho thiết kế là: **sau khi nhân sự cũ không còn làm việc, cơ sở có biết ai đang chịu trách nhiệm cho từng việc mở, người đó được phép làm đến đâu và điều gì thực sự đã xảy ra hay chưa?** Nếu câu trả lời chỉ là “đã gửi danh sách cho ca sau”, quy trình vẫn còn thiếu.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của HL7, bản FHIR R4 v4.0.1 được chọn cố định để tra cứu mô hình. Chúng không thay thế quy trình của cơ sở hoặc quy định pháp luật áp dụng tại Việt Nam, cũng không quy định các mức phí, hạn xử lý và phân quyền giả lập trong bài.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html). Tra cứu Scope and Usage, Boundaries and Relationships, cùng các trường `owner`, `focus`, `businessStatus`, `relevantHistory` để phân biệt công việc điều phối với đối tượng nghiệp vụ và theo dõi trách nhiệm qua nhiều bước.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu cách ghi nguồn gốc của phiên bản, tác nhân, hoạt động và thời điểm để thiết kế dấu vết khi phân công lại hoặc phát hành bản điều chỉnh; không đồng nhất dấu vết với quyền ký thay.
3. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html). Tra cứu Authorization/Access Control và Audit để phân tích quyền theo vai trò, thuộc tính và bối cảnh. FHIR không tự cấp quyền nghiệp vụ; chính sách nhận bàn giao và giới hạn xem/sửa phải do cơ sở xác định.
