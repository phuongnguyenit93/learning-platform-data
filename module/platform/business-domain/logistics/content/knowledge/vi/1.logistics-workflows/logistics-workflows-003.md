# Vai trò của chủ hàng, đơn vị vận chuyển, nhà thầu và người nhận

> **Trọng tâm:** xác định ai được quyết định, ai đang giữ từng kiện và ai đang giữ tiền thu hộ trong mỗi chặng logistics. **Nguyên tắc cốt lõi:** chỉ chuyển trách nhiệm theo đúng phạm vi đối tượng và bằng chứng đã được chấp nhận; một người báo kết quả không mặc nhiên có quyền phê duyệt kết quả đó.

## Mục tiêu học tập

- Phân biệt vai trò chủ hàng, đơn vị vận chuyển, nhà thầu và người nhận với tên tổ chức hoặc tài khoản thao tác.
- Lập ma trận quyền quyết định, thực hiện, giữ hàng và giữ tiền cho từng kiện, chặng và lần giao.
- Xác định bằng chứng cần có để chấp nhận bàn giao, giao một phần, nhận thay và thay đổi chỉ dẫn.
- Thiết kế quy tắc xử lý quét trùng, sự kiện sai thứ tự và mất kết nối mà không ghi đè lịch sử.
- Đối chiếu COD thực thu với tiền đã nộp và xác định đúng bên xử lý chênh lệch, không đóng sớm kết quả đối soát.

## Bối cảnh và phạm vi

Trong một đơn giao hàng, bên ký hợp đồng vận chuyển, bên đang giữ kiện và người trực tiếp thu tiền có thể là ba tổ chức hoặc cá nhân khác nhau. Phân tích nghiệp vụ logistics phải chỉ ra **ai được quyết định việc gì, đang chịu trách nhiệm vận hành đối với đối tượng nào và cần bằng chứng gì để kết thúc trách nhiệm đó**. Chỉ ghi một trường “đối tác” hoặc “người phụ trách” sẽ không đủ để xử lý giao một phần, chuyển giao cho nhà thầu hay lệch tiền thu hộ.

Bài học tập trung vào việc mô hình hóa các bên trong luồng tiếp nhận đơn, kho, trung chuyển, giao nhận, COD và hoàn hàng. Các quy tắc minh họa là chính sách giả định của một dịch vụ học tập, không phải kết luận về trách nhiệm pháp lý hoặc bồi thường của mọi doanh nghiệp.

## 1. Nhận diện đúng bên tham gia trước khi gán trách nhiệm

Bốn nhóm tên gọi trong bài là **vai trò nghiệp vụ**, không phải bốn loại tài khoản loại trừ nhau. Một tổ chức có thể mang nhiều vai trò trong các giao dịch khác nhau. Cũng không được suy vai trò chỉ từ việc tổ chức đó có xuất hiện trên nhãn kiện.

| Vai trò | Câu hỏi cần trả lời | Trách nhiệm vận hành thường gặp | Điều không được mặc định |
|---|---|---|---|
| Chủ hàng | Bên nào yêu cầu dịch vụ, xác nhận thông tin hàng và có quyền chỉ dẫn theo thỏa thuận? | Cung cấp thông tin đơn/kiện, đóng gói hoặc giao cho bên đóng gói, xác nhận yêu cầu giao/hoàn và dữ liệu COD | Chủ hàng luôn là người trực tiếp đưa kiện cho tài xế |
| Đơn vị vận chuyển | Bên nào cung cấp dịch vụ vận chuyển cho chủ hàng và điều phối hành trình? | Tiếp nhận yêu cầu, tổ chức các chặng, kiểm soát bàn giao, xử lý ngoại lệ, tổng hợp kết quả và đối soát dịch vụ | Người đang cầm kiện luôn là nhân viên của đơn vị này |
| Nhà thầu | Bên nào được giao một phần công việc trong phạm vi đã xác định? | Thực hiện chặng, vận hành điểm hoặc giao cuối; cung cấp bằng chứng công việc và bàn giao hàng/tiền | Được giao một chặng đồng nghĩa được sửa mọi thông tin của toàn đơn |
| Người nhận | Ai được chỉ định nhận hàng, hoặc được ủy quyền nhận trong phạm vi cho phép? | Xác nhận nhận/từ chối, xác nhận số lượng/tình trạng theo chính sách và thanh toán COD nếu có | Số điện thoại liên hệ tự nó chứng minh người có quyền nhận |

“Chủ hàng” cần được định nghĩa trong từ điển nghiệp vụ của chính dịch vụ. Với một sàn hoặc kho hoàn tất đơn, có thể tồn tại người bán, khách hàng hợp đồng, đơn vị gửi vật lý và bên được nhận tiền COD. Những bên này có thể trùng nhau nhưng không được gộp bằng giả định.

Ví dụ, cửa hàng S đặt vận chuyển, kho W trao kiện, hãng vận chuyển V nhận yêu cầu, nhà thầu N giao chặng cuối và người R nhận hàng. Dữ liệu nên ghi rõ S là khách hàng hợp đồng, W là điểm/bên giao vật lý, N là bên thực hiện chặng cuối. Không đổi chủ hàng từ S thành W chỉ vì nhân viên kho W ký biên bản bàn giao.

### Các vai trò phụ cần làm rõ

- **Người giao vật lý:** người trao kiện tại điểm lấy hàng; có thể thuộc kho thuê ngoài.
- **Bên thực hiện chặng:** tổ chức nhận nhiệm vụ cho một đoạn hành trình cụ thể.
- **Người nhận được chỉ định:** đối tượng trên yêu cầu giao còn hiệu lực.
- **Người nhận thực tế:** người xuất hiện và cung cấp bằng chứng nhận; chỉ hợp lệ khi đáp ứng chính sách nhận thay.
- **Bên hưởng COD:** bên được nhận khoản thu hộ sau đối soát; không tự động là người giao vật lý.
- **Người xử lý ngoại lệ:** vai trò được phân quyền ra quyết định hoặc chuyển cấp, không nhất thiết là người báo sự cố đầu tiên.

Một nhân viên giao hàng báo “khách yêu cầu đổi địa chỉ” chỉ mới tạo ra **yêu cầu thay đổi**. Quyền phê duyệt đổi địa chỉ thuộc vai trò được thỏa thuận và cấu hình, không thuộc bất kỳ ai có thể nhập ghi chú.

## 2. Trách nhiệm phải bám đúng đối tượng logistics

Trước khi hỏi ai chịu trách nhiệm, phải xác định trách nhiệm với **đơn hàng, kiện hàng, vận đơn hay lần giao**. Nếu bỏ qua cấp đối tượng, một kết quả ở cấp thấp có thể vô tình đóng toàn bộ giao dịch.

| Đối tượng | Ý nghĩa trong mô hình minh họa | Trách nhiệm cần theo dõi | Ví dụ sai nếu gộp |
|---|---|---|---|
| Đơn hàng | Nhu cầu mua/giao gồm một hoặc nhiều dòng hàng | Xác nhận nội dung yêu cầu, quy tắc giao một phần, người có quyền sửa yêu cầu | Một kiện giao xong làm toàn đơn “hoàn tất” |
| Kiện hàng | Đơn vị vật lý có mã nhận diện riêng | Bên đang giữ, tình trạng, lịch sử bàn giao, kết quả giao/hoàn | Không biết kiện thứ hai đang ở nhà thầu nào |
| Vận đơn | Hồ sơ dịch vụ vận chuyển theo mô hình doanh nghiệp đã chọn | Đơn vị điều phối, phạm vi dịch vụ, hành trình, tổng hợp kết quả | Mọi lần quét của một kiện làm đổi kết quả của cả vận đơn |
| Lần giao | Một lần thực hiện giao tại địa điểm/thời điểm xác định | Người thực hiện, các kiện được mang theo, kết quả từng kiện, bằng chứng và số tiền thực thu | Lần giao lại ghi đè bằng chứng của lần giao trước |

Quan hệ giữa các đối tượng phải được xác nhận theo sản phẩm dịch vụ. Trong ví dụ của bài, một đơn có hai kiện và cùng một vận đơn; vận đơn có thể cần nhiều lần giao. Doanh nghiệp khác có thể tách vận đơn theo kiện hoặc theo chặng. Không lấy quan hệ của ví dụ làm quy luật bắt buộc cho mọi hệ thống.

**Ba dòng trách nhiệm cần tách riêng:**

1. **Dòng thực hiện:** ai được giao nhiệm vụ vận hành ở thời điểm này?
2. **Dòng giữ hàng:** ai là bên giữ kiện được xác nhận gần nhất?
3. **Dòng tiền:** ai đã thu, đang giữ, đã nộp và đã nhận xác nhận đối với COD?

Nhà thầu có thể đã nộp hàng hoàn cho kho nhưng chưa nộp tiền thu hộ của các kiện khác. Một biên bản nhận hàng không phải bằng chứng hoàn thành nghĩa vụ nộp tiền. Ngược lại, nộp đủ COD không chứng minh tất cả kiện của vận đơn đã được giao.

## 3. Chủ hàng: nguồn yêu cầu và quyền chỉ dẫn có giới hạn

Chủ hàng cung cấp dữ liệu để dịch vụ có thể vận hành: danh sách kiện, nơi lấy/giao, thông tin liên hệ, dịch vụ được chọn, yêu cầu đặc biệt và COD. Phân tích không nên chỉ dừng ở màn hình tạo đơn; phải mô tả cả **chất lượng dữ liệu đầu vào, thời điểm chốt và cách thay đổi sau khi hàng đã di chuyển**.

Các trách nhiệm nên được biểu diễn thành quy tắc kiểm chứng được:

- Danh sách kiện bàn giao phải đối chiếu được với yêu cầu vận chuyển. Tạo vận đơn chưa đồng nghĩa nhà vận chuyển đã thực nhận đủ kiện.
- Chính sách giao một phần phải được xác định trước khi nhân viên giao quyết định tách kết quả. Nếu cho phép, phải có cách xác định COD tương ứng phần giao.
- Yêu cầu đổi địa chỉ, đổi người nhận, sửa COD hoặc hoàn sớm cần có người yêu cầu, phạm vi, thời điểm hiệu lực và kết quả phê duyệt.
- Thông tin đã dùng cho một lần giao đã kết thúc không được sửa lặng lẽ để làm thay đổi lịch sử. Thay đổi tiếp theo cần phiên bản hoặc bản ghi điều chỉnh có liên kết.
- Chỉ dẫn mới không được làm mất sự kiện hàng đang nằm ở kho/nhà thầu cũ. Điều phối phải chuyển chỉ dẫn đến bên thực hiện và ghi nhận việc tiếp nhận.

Ví dụ, chủ hàng muốn giảm COD sau khi nhà thầu đã nhận nhiệm vụ. Hệ thống cần phân biệt “đã yêu cầu giảm”, “đã được duyệt” và “nhân viên giao đã nhận mức mới”. Nếu thiết bị đang mất kết nối, không được giả định bản yêu cầu mới đã đến nơi. Chính sách phải chọn rõ: tạm dừng giao, liên hệ xác nhận theo kênh cho phép hoặc tiếp tục theo phiên bản chỉ dẫn đã chốt. Lựa chọn nào cũng cần dấu vết, không được tùy ý giảm tiền rồi ghi lý do sau.

## 4. Đơn vị vận chuyển: tổ chức chuỗi dịch vụ và giữ tính nhất quán

Đơn vị vận chuyển không chỉ thực hiện việc chở hàng. Trong mô hình thuê nhà thầu, bên này còn duy trì cái nhìn xuyên suốt giữa các chặng và là đầu mối xử lý dịch vụ theo hợp đồng với chủ hàng.

Những trách nhiệm vận hành cần được phân rã:

| Nhóm công việc | Quyết định hoặc đầu ra cần có | Bằng chứng đầu vào |
|---|---|---|
| Tiếp nhận | Chấp nhận/từ chối dịch vụ; xác định điều kiện còn thiếu | Yêu cầu, danh sách kiện, điều kiện dịch vụ |
| Gán chặng/nhà thầu | Giao đúng phạm vi, kiện và khoảng hiệu lực | Kế hoạch chặng, năng lực nhà thầu, điểm bàn giao |
| Nhận và bàn giao | Xác định đã nhận kiện nào, có chênh lệch gì | Quét mã, bảng kê, xác nhận hai phía hoặc quy trình xác nhận thay thế |
| Theo dõi | Suy ra trạng thái hợp lệ từ sự kiện | Nhật ký sự kiện và quan hệ chặng/lần giao |
| Ngoại lệ | Phê duyệt xử lý hoặc chuyển cấp | Sự cố, bằng chứng, chính sách và quyền người quyết định |
| COD | Đối chiếu số phải thu, thực thu, nộp và xác nhận nhận | Kết quả giao từng kiện, chứng từ thu, bảng kê nộp tiền |
| Kết thúc | Xác nhận kết quả hàng hóa và trạng thái đối soát riêng | Bằng chứng giao/hoàn, các chênh lệch đã xử lý |

Trạng thái hiển thị cho chủ hàng là kết quả được suy ra theo quy tắc, không phải bản sao vô điều kiện của trạng thái mới nhất nhà thầu gửi đến. Một sự kiện “đã nhận tại bưu cục” gửi muộn không nên kéo kiện đã giao hợp lệ quay về “đang lưu kho”. Tuy vậy, sự kiện muộn vẫn có giá trị để hoàn thiện lịch sử, đối chiếu thời lượng và điều tra sai lệch.

**Điều phối không đồng nghĩa tự nhận mọi kết luận:** hệ thống có thể xác định “nhà thầu N là bên giữ hàng được xác nhận gần nhất”. Đây chưa phải kết luận rằng N phải bồi thường trong mọi tranh chấp. Trách nhiệm thương mại/pháp lý còn phụ thuộc thỏa thuận, điều kiện và quy trình xem xét; bài học chỉ mô hình hóa dữ kiện vận hành để việc xem xét có căn cứ.

## 5. Nhà thầu: thực hiện trong phạm vi được giao

Nhà thầu có thể đảm nhận tuyến trung chuyển, điểm khai thác, đội giao cuối hoặc công việc kho. Cần gán phạm vi theo **chặng, điểm, danh sách kiện và thời gian**, thay vì cấp một quyền chung cho toàn vận đơn.

Một nhiệm vụ chặng nên thể hiện được:

| Thuộc tính | Mục đích |
|---|---|
| Mã nhiệm vụ và mã chặng | Phân biệt những lần giao việc khác nhau |
| Bên giao nhiệm vụ, nhà thầu nhận | Xác định quan hệ điều phối |
| Danh sách mã kiện | Chặn thao tác với kiện không thuộc phạm vi |
| Điểm nhận và điểm giao tiếp theo | Xác định nơi trách nhiệm thực hiện bắt đầu/kết thúc |
| Điều kiện nhận nhiệm vụ | Kiện thực nhận, sai lệch, khả năng từ chối nhận |
| Quyền cho phép | Báo nhận, báo giao, thu COD, nộp COD hoặc yêu cầu xử lý |
| Phiên bản chỉ dẫn | Biết nhân viên đang thực hiện theo dữ liệu nào |
| Quy tắc kết thúc | Bằng chứng cần có trước khi đóng nhiệm vụ |

Không nên cho nhà thầu tự sửa bên hưởng COD, tự đổi số tiền phải thu hoặc tự gán người nhận thay chỉ vì nhà thầu là người trực tiếp giao hàng. Nhà thầu có thể **báo dữ kiện** và **đề nghị xử lý**, còn quyền quyết định phải được mô tả riêng.

Khi một nhà thầu sử dụng đội khác, quan hệ ủy quyền phải được xác nhận theo chính sách dịch vụ. Ghi nhận bên thực hiện thực tế không đồng nghĩa tự động chấp nhận việc chuyển giao đó. Nếu một nhân viên chưa thuộc nhiệm vụ quét kiện, hệ thống có thể giữ sự kiện ở diện cần kiểm tra, không dùng ngay để chuyển quyền giữ hàng.

**Nhận nhiệm vụ khác nhận hàng:** nhà thầu bấm nhận tuyến lúc 08:00 nhưng đến 08:25 mới xác nhận nhận đủ hai kiện. Nếu mất một kiện trong khoảng đó, lịch sử phải thể hiện ai đang giữ hàng thực tế được xác nhận, thay vì coi nhấp nhận nhiệm vụ là bàn giao vật lý.

## 6. Người nhận: xác nhận kết quả và cung cấp căn cứ chấp nhận

Người nhận có thể nhận đủ, nhận một phần nếu dịch vụ cho phép, từ chối hoặc chưa thể nhận. Mỗi kết quả cần gắn với kiện/lần giao tương ứng và có lý do đủ để xử lý tiếp.

Những câu hỏi cần chốt khi thiết kế:

- Ai được nhận thay? Điều kiện xác nhận nhận thay là gì, ai kiểm chứng và lưu bằng chứng nào?
- Người nhận được kiểm tra nội dung hay chỉ kiểm tra số lượng kiện/tình trạng bao bì theo dịch vụ đã chọn?
- Khi nhận một phần, người nhận chọn theo kiện hay theo dòng hàng? Có cho phép mở và tách hàng trong kiện không?
- COD của phần nhận được xác định bằng dữ liệu nào? Nhân viên có được tự phân bổ lại không?
- Nếu người nhận nói đã chuyển khoản nhưng bên thu chưa xác nhận, kết quả giao và kết quả thanh toán được xử lý thế nào?
- Khi từ chối, kiện quay lại điểm giữ nào và ai được quyết định giao lại/hoàn?

Không được dùng một ảnh bất kỳ hoặc một ghi chú “khách đã nhận” để thay thế mọi loại bằng chứng. **Bằng chứng giao hàng (POD)** cần liên kết được tới đúng kiện, đúng lần giao, người thực hiện và kết quả. Loại bằng chứng cụ thể tùy chính sách; dữ liệu định danh và hình ảnh chỉ nên thu thập trong phạm vi cần thiết, với quyền truy cập phù hợp.

Người nhận không nhất thiết là bên có quyền sửa hợp đồng vận chuyển. Ví dụ, yêu cầu “gửi sang tỉnh khác cho người quen” là một đề nghị thay đổi dịch vụ, không đơn thuần là xác nhận một lần giao thất bại.

## 7. Dùng ma trận quyết định thay vì một cột “phụ trách”

Ma trận dưới đây là chính sách minh họa cho dịch vụ có đơn vị vận chuyển điều phối và cho thuê nhà thầu giao cuối. Nó không thay thế việc xác nhận chính sách thực tế với doanh nghiệp.

| Tình huống | Ai ghi nhận dữ kiện? | Ai có quyền quyết định trong ví dụ? | Ai thực hiện tiếp? | Điều kiện kết thúc |
|---|---|---|---|---|
| Kho trao đủ kiện cho nhà thầu | Kho và nhà thầu | Quy tắc bàn giao do đơn vị vận chuyển quản lý | Nhà thầu nhận chặng | Mã kiện, hai bên, thời điểm và chênh lệch được xác nhận |
| Người nhận xin đổi địa chỉ | Nhân viên giao | Đơn vị vận chuyển phê duyệt theo quyền chủ hàng đã cấp; ngoài phạm vi thì xin chủ hàng | Bên được gán nhiệm vụ mới | Chỉ dẫn mới có hiệu lực và bên thực hiện đã tiếp nhận |
| Một kiện giao được, một kiện bị từ chối | Nhân viên giao và người nhận | Quy tắc giao một phần đã được chủ hàng chấp thuận | Nhà thầu giao/giữ kiện còn lại | Kết quả và COD được ghi riêng cho từng kiện |
| Nhà thầu báo thiếu kiện khi nhận | Nhà thầu, bên giao hàng | Đầu mối điều phối xử lý chênh lệch | Bên được phân công kiểm tra | Không xác nhận nhận đủ khi chưa có căn cứ |
| Thực thu COD khác số phải thu | Người thu, bên nhận tiền đối soát | Bộ phận có quyền xử lý chênh lệch | Nhà thầu nộp bổ sung hoặc cung cấp chứng từ | Có kết quả xử lý được duyệt và chứng từ liên kết |
| Người nhận yêu cầu hoàn tiền | Người tiếp nhận yêu cầu | Vai trò được phân quyền theo chính sách bán hàng/thu hộ | Bộ phận được giao xử lý | Không tự trừ khoản hoàn vào bảng kê nộp COD nếu chưa được duyệt |

Điểm quan trọng là **người phát hiện, người quyết định và người thực hiện** có thể khác nhau. Ma trận tốt phải giúp trả lời cả câu hỏi “đang chờ ai?”, không chỉ “ai liên quan?”.

## 8. Nhật ký bằng chứng nối các bên và các lần bàn giao

Mỗi sự kiện cần đủ dữ liệu để kiểm tra ai đã khẳng định điều gì. Một mô hình tối thiểu cho bài này gồm:

| Trường | Ý nghĩa nghiệp vụ |
|---|---|
| `eventId` | Mã sự kiện duy nhất để nhận biết gửi lại cùng sự kiện |
| `eventType` | Nhận kiện, bàn giao, kết quả giao, thu COD, nộp COD hoặc điều chỉnh |
| `packageIds` | Các kiện thực sự chịu tác động; không suy từ toàn vận đơn |
| `waybillId`, `deliveryAttemptId` | Liên kết hồ sơ dịch vụ và lần giao khi thích hợp |
| `actorId`, `partyId`, `actingRole` | Người thao tác, tổ chức và vai trò trong sự kiện |
| `assignmentId` | Nhiệm vụ/chặng làm căn cứ xác định phạm vi quyền |
| `occurredAt`, `receivedAt` | Lúc sự việc xảy ra và lúc hệ thống nhận được báo cáo |
| `evidenceRefs` | Tham chiếu POD, bảng kê hoặc xác nhận bàn giao |
| `supersedesEventId` hoặc liên kết điều chỉnh | Chỉ ra dữ kiện nào được sửa, không xóa mất lịch sử |

Tên trường là gợi ý mô hình nghiệp vụ, không phải schema bắt buộc của mọi sản phẩm. Giá trị tiền cần kèm đơn vị tiền tệ; kết quả giao và khoản thu phải liên kết đủ để không thu lặp hoặc đối soát nhầm.

### Ba quy tắc không được bỏ qua

**Quét trùng:** cùng `eventId` gửi lại do thiết bị thử đồng bộ không tạo lần bàn giao hay khoản thu thứ hai. Hai sự kiện khác mã nhưng giống kiện, thời điểm và nội dung cũng cần được kiểm tra theo chính sách chống trùng. Không thể chỉ xóa một trong hai mà không lưu lý do khi chưa chắc đó là bản trùng.

**Đến sai thứ tự:** kiểm tra quan hệ nghiệp vụ và thời điểm xảy ra. Ghi nhận sự kiện muộn vào lịch sử, nhưng không dùng thứ tự nhận mạng làm quy tắc duy nhất cho trạng thái hiện tại. Khi sự kiện mâu thuẫn bằng chứng đã chấp nhận, chuyển xử lý ngoại lệ thay vì tự đoán.

**Mất kết nối:** phân biệt kết quả đang lưu ở thiết bị với kết quả đã được hệ thống xác nhận. Nhân viên phải biết bằng chứng nào chưa đồng bộ; bộ phận điều phối không được thấy “đã xác nhận đầy đủ” khi bằng chứng còn thiếu. Đồng bộ lại cần giữ mã sự kiện và lịch sử lần giao, không tạo lần giao mới chỉ vì gửi lại.

## 9. Sản phẩm mẫu: hai kiện, hai lần giao và một khoản nộp thiếu

### Bối cảnh và chính sách đã chốt

Dịch vụ giả định có các bên:

- **CH-S:** cửa hàng, vừa là chủ hàng trong hợp đồng dịch vụ vừa là bên hưởng COD.
- **KHO-W:** kho thuê ngoài của CH-S, thực hiện bàn giao vật lý.
- **VT-A:** đơn vị vận chuyển nhận yêu cầu và điều phối toàn vận đơn.
- **NT-B:** nhà thầu được VT-A giao chặng cuối và thu/nộp COD.
- **R:** người nhận được chỉ định; việc nhận thay không phát sinh trong tình huống.

Đơn `DH-4102` có hai kiện: `K-01` tương ứng COD 500.000 VND và `K-02` tương ứng COD 300.000 VND. Hai kiện thuộc vận đơn `VD-4102`, tổng COD 800.000 VND. CH-S cho phép giao một phần **theo kiện**, không mở kiện để tách hàng. COD chỉ ghi phải thu cho kiện được giao chấp nhận; kiện từ chối chưa phát sinh khoản đã thu.

Trong ví dụ, trách nhiệm giữ hàng đổi sau khi bên nhận xác nhận từng kiện tại bàn giao; chỉ gửi danh sách giao việc chưa đủ. Kết quả dịch vụ và việc hoàn tất đối soát COD được theo dõi riêng.

### Chuỗi vận hành và bằng chứng

| Mốc sự việc | Dữ kiện | Bên giữ hàng sau mốc | Hệ quả cần thể hiện |
|---|---|---|---|
| Kho bàn giao lấy hàng | KHO-W và nhân viên VT-A xác nhận đủ K-01, K-02, không ghi nhận bất thường | VT-A | Chủ hàng đã gửi hàng vật lý; vận đơn chưa giao thành công |
| Bàn giao chặng cuối | VT-A giao, NT-B xác nhận nhận đúng hai kiện trong nhiệm vụ `CG-07` | NT-B | Phạm vi nhà thầu chỉ là hai kiện/chặng được giao |
| Lần giao `LG-01` | R nhận K-01, từ chối K-02; nhân viên lập kết quả riêng và thu 500.000 VND | R giữ K-01; NT-B giữ K-02 | K-01 giao thành công; K-02 chờ quyết định tiếp; vận đơn mới giao một phần |
| Đồng bộ sau mất mạng | Thiết bị gửi lại cùng sự kiện giao K-01 hai lần | Không đổi | Chỉ một kết quả giao và một khoản thu 500.000 VND |
| Xin giao lại K-02 | CH-S đồng ý một lần giao lại, VT-A phê duyệt nhiệm vụ tiếp theo | NT-B vẫn giữ K-02 | Có chỉ dẫn mới, chưa có bằng chứng giao K-02 |
| Lần giao `LG-02` | R nhận K-02 và nộp 300.000 VND; POD gắn đúng LG-02 | R giữ cả hai kiện | Hai kiện đã giao; thực thu cộng dồn 800.000 VND |
| Nộp COD | NT-B nộp 790.000 VND, bộ phận nhận tiền xác nhận đúng 790.000 VND | Không còn kiện trong chặng | Chênh lệch chưa giải thích 10.000 VND; không được coi đối soát xong |

Các thời điểm, mã và số tiền trên là dữ liệu giả định để học. Khoản 10.000 VND không tự động được gọi là phí, tiền tip hay gian lận. Khi chưa có chứng từ và quy tắc được duyệt, chỉ được ghi là **chênh lệch cần xử lý**.

```mermaid
sequenceDiagram
    participant CH as Chủ hàng CH-S
    participant VT as Vận chuyển VT-A
    participant NT as Nhà thầu NT-B
    participant R as Người nhận R
    participant DS as Bộ phận đối soát
    CH->>VT: Yêu cầu VD-4102 và chính sách giao một phần
    VT->>NT: Giao nhiệm vụ CG-07 cho K-01, K-02
    NT->>VT: Xác nhận nhận đủ hai kiện
    NT->>R: Thực hiện LG-01
    R-->>NT: Nhận K-01, từ chối K-02, trả 500.000 VND
    NT->>VT: POD và kết quả từng kiện của LG-01
    VT->>CH: Xin chỉ dẫn cho K-02
    CH-->>VT: Đồng ý giao lại K-02
    VT->>NT: Chỉ dẫn giao lại đã duyệt
    NT->>R: Thực hiện LG-02
    R-->>NT: Nhận K-02, trả 300.000 VND
    NT->>VT: POD và khoản thu của LG-02
    NT->>DS: Nộp 790.000 VND
    DS->>VT: Chênh lệch 10.000 VND, chờ xử lý
```

### Sản phẩm phân tích: quy tắc trạng thái và trách nhiệm

| Quy tắc | Đầu vào/điều kiện | Kết quả được phép | Kết quả bị chặn |
|---|---|---|---|
| R1 — Nhận chặng | NT-B xác nhận từng kiện và không có chênh lệch chưa giải quyết | NT-B là bên giữ được xác nhận của K-01, K-02 | Gán trách nhiệm giữ chỉ từ việc tạo CG-07 |
| R2 — Giao một phần | LG-01 có POD cho K-01 và kết quả từ chối K-02 | K-01 đã giao; K-02 còn ở NT-B; VD-4102 giao một phần | Đánh dấu cả hai kiện đã giao |
| R3 — Đồng bộ lặp | Gửi lại cùng mã sự kiện giao/thu | Giữ nguyên một kết quả và một khoản thu | Cộng COD LG-01 thành 1.000.000 VND |
| R4 — Giao lại | LG-02 có nhiệm vụ hợp lệ và POD cho K-02 | K-02 đã giao; bảo toàn LG-01 | Sửa LG-01 từ từ chối thành nhận hàng |
| R5 — Đối soát | Thực thu 800.000 VND, xác nhận nộp 790.000 VND | Mở chênh lệch 10.000 VND; trạng thái tiền chưa đối soát xong | Tự giảm phải nộp xuống 790.000 VND để khớp |

Ba điểm thiết kế cần giải thích được:

1. **Tách giữ hàng khỏi quyết định điều phối:** NT-B giữ K-02 sau LG-01, nhưng VT-A vẫn điều phối hướng xử lý theo quyền được chủ hàng giao. Không tự chuyển kiện thành hàng hoàn ngay khi khách từ chối lần đầu.
2. **Tách kết quả giao khỏi tiền:** sau LG-02, hàng đã giao đủ nhưng đối soát tiền chưa xong. Nhờ đó bộ phận điều phối không báo giao thất bại chỉ vì tiền nộp thiếu, còn bộ phận tiền không mất dấu chênh lệch.
3. **Tách báo cáo khỏi bằng chứng được chấp nhận:** lần gửi lại hoặc sự kiện đến muộn không tạo thêm trách nhiệm/tiền. VT-A cần quy tắc kiểm tra, không chỉ tin vào giá trị “thành công” của một thông điệp.

Ngoại lệ quan trọng: nếu K-02 bị thất lạc trước LG-02, hệ thống giữ bằng chứng nhận chặng gần nhất và mở xử lý sự cố. Không lập POD giả để đóng chặng, không tự thu thêm 300.000 VND và không kết luận nghĩa vụ bồi thường chỉ dựa vào một trạng thái “mất”.

### Tiêu chí nghiệm thu điển hình

- **Given** hai kiện thuộc CG-07 đã được NT-B nhận, **When** LG-01 ghi nhận nhận K-01 và từ chối K-02 với bằng chứng hợp lệ, **Then** hệ thống lưu kết quả từng kiện, giữ K-02 ở NT-B và không đặt vận đơn thành giao đủ.
- **Given** kết quả và khoản thu của LG-01 đã được ghi nhận, **When** thiết bị gửi lại cùng `eventId`, **Then** không tạo thêm khoản thu hoặc lần giao mới; thông tin đồng bộ phải cho thấy sự kiện đã tồn tại.
- **Given** K-01 đã giao, **When** một sự kiện nhận kho có thời điểm xảy ra trước LG-01 nhưng gửi đến sau, **Then** sự kiện được kiểm tra để bổ sung lịch sử, không tự đưa K-01 về trạng thái đang ở kho.
- **Given** dữ liệu thu của hai lần giao tổng cộng 800.000 VND, **When** bên nhận tiền xác nhận NT-B chỉ nộp 790.000 VND, **Then** tạo chênh lệch 10.000 VND và chặn hoàn tất đối soát; kết quả hàng hóa vẫn phản ánh đủ hai kiện đã giao.
- **Given** NT-B chưa có quyền sửa COD, **When** nhân viên NT-B đề nghị giảm COD của K-02, **Then** ghi nhận yêu cầu chờ phê duyệt, không sửa âm thầm số tiền đã chốt hoặc số đã thu ở LG-01.

## Lỗi thường gặp và cách sửa

| Cách mô tả chưa đủ | Vấn đề vận hành | Cách sửa |
|---|---|---|
| “Đối tác chịu trách nhiệm giao hàng” | Không biết là đối tác hợp đồng, nhà thầu chặng hay nhân viên trực tiếp | Nêu vai trò, phạm vi kiện/chặng, quyền quyết định và điểm kết thúc |
| “Người nhận ký là hoàn tất đơn” | Có thể chỉ ký một kiện hoặc chỉ xác nhận một lần giao | Gắn POD với từng kiện và suy trạng thái tổng theo chính sách |
| “Nhà thầu nhận tuyến là nhận hàng” | Mất dấu khoảng thời gian trước bàn giao vật lý | Tách nhận nhiệm vụ với xác nhận nhận từng kiện |
| “Quét mới nhất thắng” | Sự kiện đến muộn kéo lùi trạng thái, báo sai bên đang giữ | Tách thời điểm xảy ra/tiếp nhận, kiểm tra chuyển trạng thái và quan hệ bằng chứng |
| “COD khớp vận đơn là xong” | Không đối chiếu được ai thu, ai nộp, ai xác nhận, có thu trùng không | Đối chiếu theo khoản thu/lần giao/kiện và bảng kê nộp; tách chênh lệch |
| “Khách từ chối thì tự hoàn” | Bỏ qua chính sách giao lại, thay đổi chỉ dẫn hoặc quyền chủ hàng | Định nghĩa nhánh chờ quyết định, người có quyền duyệt và bên giữ kiện |

## Bài thực hành

### Bài 1 — Tách vai trò khỏi tên tổ chức

Cửa hàng A đặt dịch vụ, kho thuê B bàn giao hàng, hãng C điều phối và thuê đội D giao cuối. Người E nhận thay cho người F có tên trên đơn. COD được chuyển về A sau đối soát.

Hãy lập bảng vai trò cho sáu bên; chỉ rõ dữ kiện nào còn thiếu để chấp nhận E nhận thay. Không suy việc nhận thay hợp lệ chỉ từ việc E có mặt đúng địa chỉ.

### Bài 2 — Kiện từ chối còn do ai giữ?

Nhà thầu nhận đủ K-A và K-B thuộc cùng đơn DH-B, vận đơn VD-B và lần giao LG-B. Người nhận chấp nhận K-A, từ chối K-B. Chính sách cho phép giao một phần nhưng chỉ chủ hàng được yêu cầu hoàn; đơn vị vận chuyển duyệt kế hoạch thực hiện.

Hãy mô tả kết quả của đơn, từng kiện và lần giao; xác định bên giữ K-B, người quyết định hướng xử lý và bằng chứng cần có khi chuyển K-B về kho. Nêu vì sao “khách từ chối” chưa đủ để đánh dấu đã hoàn hàng.

### Bài 3 — Đối chiếu dòng tiền với dòng hàng

Một lần giao ghi nhận COD thực thu 420.000 VND cho một kiện đã giao. Bảng kê nộp ghi 400.000 VND, có ghi chú “trừ phí 20.000” nhưng chưa có phê duyệt hoặc quy tắc bù trừ được cung cấp.

Hãy tính chênh lệch, xác định ai cần cung cấp chứng từ và trạng thái nào chưa được đóng. Không mặc định ghi chú là căn cứ được phép khấu trừ.

### Bài 4 — Chỉ dẫn đổi COD trong lúc thiết bị mất kết nối

Kiện K-X đã được nhà thầu D nhận trong nhiệm vụ CG-X. Chỉ dẫn phiên bản v1 yêu cầu thu 600.000 VND. Lúc 09:10, chủ hàng A đề nghị giảm còn 550.000 VND; hãng C phê duyệt v2 lúc 09:12. Thiết bị D mất kết nối từ 09:00, chưa xác nhận nhận v2. Chính sách bài tập quy định: chỉ dẫn mới chỉ có hiệu lực đối với lần giao sau khi bên thực hiện xác nhận đã nhận; trước thời điểm đó, tiếp tục dùng phiên bản đã xác nhận. D giao và thu 600.000 VND lúc 09:15 theo v1, có POD hợp lệ và sự kiện E-X. Lúc 09:30, thiết bị gửi E-X hai lần rồi nhận v2. Hãng C quy định mọi điều chỉnh sau giao phải mở hồ sơ riêng, không sửa khoản thu gốc.

Hãy xuất một bảng gồm: phiên bản áp dụng cho lần giao; bên giữ hàng và tiền sau giao; số lần ghi nhận E-X; số thực thu; người được quyết định đề nghị điều chỉnh 50.000 VND. Viết hai tiêu chí Given–When–Then cho gửi trùng và nhận v2 muộn. Không tự kết luận phải hoàn 50.000 VND khi đề bài chỉ cho biết có đề nghị giảm trước giao.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1:** A là khách hàng hợp đồng và bên hưởng COD; B là bên giao vật lý; C điều phối dịch vụ; D thực hiện chặng cuối; F là người nhận được chỉ định; E là người nhận thực tế đang đề nghị nhận thay. Cần chính sách nhận thay, căn cứ ủy quyền/xác nhận theo chính sách và bằng chứng đã kiểm tra. Không chấp nhận E chỉ vì có mặt tại địa chỉ, vì điều đó chưa chứng minh quyền nhận.
2. **Bài 2:** K-A đã giao, K-B còn do nhà thầu giữ cho tới một bàn giao tiếp theo được xác nhận; đơn mới giao một phần và lần giao lưu hai kết quả theo kiện. Chủ hàng quyết định yêu cầu hoàn, đơn vị vận chuyển duyệt kế hoạch; nhà thầu thực hiện theo nhiệm vụ được giao. Để ghi đã hoàn cần chỉ dẫn hợp lệ, nhiệm vụ hoàn, danh sách K-B và bằng chứng kho thực nhận. Việc khách từ chối chỉ mô tả kết quả lần giao, chưa chứng minh hàng đã về kho.
3. **Bài 3:** chênh lệch chưa được giải thích là 420.000 − 400.000 = **20.000 VND**. Bên nộp cung cấp căn cứ khấu trừ; bộ phận có quyền kiểm tra quy tắc/phê duyệt và xác nhận xử lý. Kiện có thể đã giao, nhưng đối soát COD vẫn mở vì ghi chú tự nhập chưa phải chứng từ cho phép bù trừ; không giảm thực thu gốc để làm khớp bảng kê.
4. **Bài 4:** bảng kết quả phải giữ được các dữ kiện sau:

   | Nội dung | Kết quả theo chính sách bài tập |
   |---|---|
   | Phiên bản áp dụng lúc giao | v1, vì D chưa xác nhận nhận v2 trước 09:15 |
   | Bên giữ hàng sau giao | Người nhận; D không còn giữ K-X sau POD hợp lệ |
   | Bên đang giữ tiền | D giữ 600.000 VND cho tới khi có chứng từ nộp và xác nhận nhận tiền |
   | Số lần ghi nhận E-X | Một sự kiện nghiệp vụ, hai lần gửi không tạo hai khoản thu |
   | COD thực thu | 600.000 VND; không sửa xuống 550.000 VND sau khi nhận v2 |
   | Đề nghị điều chỉnh 50.000 VND | C chuyển hồ sơ cho vai trò có quyền xử lý theo chính sách; đề bài chưa định danh vai trò đó nên cần xác nhận, không tự giao quyền cho D |

   **Tiêu chí 1:** Given E-X đã được chấp nhận và tạo khoản thu 600.000 VND, When thiết bị gửi lại đúng E-X, Then trả kết quả đã tồn tại, giữ một lần giao và một khoản thu. Cách này tránh nhân đôi tiền do đồng bộ lại.

   **Tiêu chí 2:** Given lần giao đã kết thúc theo v1, When D nhận v2 lúc 09:30, Then lưu thời điểm tiếp nhận và không áp dụng hồi tố cho lần giao 09:15; mở hồ sơ điều chỉnh riêng nếu được yêu cầu. Chỉ dẫn mới không được dùng để xóa bằng chứng lịch sử. Muốn quyết định hoàn tiền cần thêm thẩm quyền, chính sách và phê duyệt tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kho ký bàn giao hàng không tự động trở thành chủ hàng trong hợp đồng vận chuyển?
2. Cần phân biệt hai thời điểm nào để không coi nhà thầu đã nhận hàng ngay khi bấm nhận tuyến?
3. Khi nhà thầu giữ một kiện bị khách từ chối, bên giữ hàng có nhất thiết là bên được quyết định hoàn kiện không?
4. POD của một kiện đã giao có chứng minh toàn bộ vận đơn và đối soát COD đều đã hoàn tất không? Vì sao?
5. Một sự kiện nhận kho xảy ra trước khi giao nhưng gửi đến sau POD cần được xử lý thế nào?
6. Người nhận nói đã chuyển khoản đủ COD. Vì sao nhân viên không nên tự đánh dấu cả khoản thu và bảng kê nộp tiền đã hoàn tất chỉ từ lời nói đó?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Kho đang thể hiện vai trò giao vật lý; khách hàng hợp đồng và quyền chỉ dẫn được xác định bằng thỏa thuận dịch vụ. Gộp hai vai trò sẽ làm sai người được phê duyệt đổi địa chỉ, COD hoặc hoàn hàng.
2. Phân biệt thời điểm **nhận nhiệm vụ** với thời điểm **xác nhận thực nhận từng kiện**. Chỉ thời điểm thứ hai cùng bằng chứng tương ứng mới cho phép chuyển trách nhiệm giữ hàng theo chính sách minh họa.
3. Không nhất thiết. Bên giữ kiện phải bảo quản và báo dữ kiện, còn quyền quyết định hoàn thuộc vai trò được phân quyền. Cần ghi cả bên đang giữ, người quyết định và bên thực hiện bước tiếp theo để không mất dấu kiện trong lúc chờ.
4. Không. POD chỉ chứng minh phạm vi kiện/lần giao mà nó liên kết; kiện khác có thể chưa giao, tiền có thể chưa được nộp hoặc còn chênh lệch. Phải tổng hợp kết quả hàng và đối soát tiền theo hai quy tắc riêng.
5. Kiểm tra mã kiện, thời điểm xảy ra, chặng và bằng chứng; bổ sung lịch sử nếu hợp lệ nhưng không tự kéo kiện từ đã giao về đang ở kho chỉ vì thông điệp đến sau. Nếu mâu thuẫn, mở ngoại lệ có người xử lý thay vì tự chọn một trạng thái thắng.
6. Lời báo chưa phải xác nhận tiền đã vào đúng tài khoản, đúng giao dịch. Cần kiểm tra bằng chứng thanh toán theo chính sách và tránh ghi nhận thu trùng; bảng kê nộp còn là nghiệp vụ riêng nên không suy ra đã hoàn tất chỉ từ kết quả giao hoặc lời của người nhận.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt khách hàng hợp đồng, bên giao vật lý, bên hưởng COD và người nhận thực tế, kể cả khi một tổ chức mang nhiều vai trò.
- [ ] Mỗi nhiệm vụ nhà thầu có danh sách kiện, chặng, khoảng hiệu lực và quyền thao tác rõ ràng.
- [ ] Thời điểm nhận nhiệm vụ không được dùng thay cho xác nhận thực nhận hàng.
- [ ] Mỗi bàn giao xác định được bên giao, bên nhận, mã kiện, thời điểm và chênh lệch còn mở.
- [ ] Quyền phê duyệt đổi địa chỉ, COD, giao lại và hoàn hàng được tách khỏi quyền nhập yêu cầu.
- [ ] Kết quả giao một phần và POD được lưu theo từng kiện/lần giao, không đóng toàn vận đơn từ một POD.
- [ ] Gửi lại cùng sự kiện không tạo thêm lần giao, lần bàn giao hoặc khoản thu.
- [ ] Sự kiện đến muộn được kiểm tra theo thời điểm xảy ra và bằng chứng, không mặc định ghi đè trạng thái hiện tại.
- [ ] Chỉ dẫn đang chờ đồng bộ có phiên bản và thời điểm tiếp nhận; không giả định thiết bị đã nhận bản mới.
- [ ] Thực thu, số nộp, xác nhận nhận tiền và chênh lệch COD có chứng từ liên kết; không dùng kết quả giao để đóng đối soát.

## Kết luận

Vai trò logistics có giá trị khi gắn với **đối tượng, phạm vi quyền, thời điểm và bằng chứng**, không chỉ với tên tổ chức. Chủ hàng xác lập yêu cầu và chỉ dẫn trong phạm vi thỏa thuận; đơn vị vận chuyển tổ chức chuỗi dịch vụ; nhà thầu thực hiện phần việc được giao; người nhận xác nhận kết quả và thanh toán theo điều kiện giao.

Khi phân tích một tình huống mới, hãy lần theo ba dòng: **ai thực hiện, ai giữ kiện, ai giữ tiền**. Sau đó xác định ai được quyết định, dữ kiện nào chứng minh sự chuyển giao và ngoại lệ đang chờ ai xử lý. Cách tiếp cận này giữ được lịch sử khi giao một phần, gửi trùng, sai thứ tự hoặc mất mạng, đồng thời tránh kết luận vội rằng hàng giao xong thì mọi nghĩa vụ đã xong.

## Tài liệu tham khảo

1. [FIATA — About Freight Forwarding](https://fiata.org/about-freight-forwarding/): tra cứu phạm vi dịch vụ giao nhận và việc tổ chức chuỗi dịch vụ cùng các bên cung cấp vận tải; không đồng nhất nhà giao nhận với mọi đơn vị vận chuyển hoặc mặc định trách nhiệm theo pháp luật Việt Nam.
2. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tra cứu ngữ cảnh sự kiện và các bên/địa điểm nguồn–đích trong chuyển giao; hữu ích khi phân biệt giữ hàng, sở hữu và vị trí. Các bảng dữ liệu trong bài là mô hình minh họa nghiệp vụ, không phải bản triển khai schema EPCIS.
3. [UNECE/UN/CEFACT — Multi Modal Transport Reference Data Model BRS](https://unece.org/trade/documents/2018/01/standards/multi-modal-transport-reference-data-model-brs): tra cứu mô hình tham chiếu về quy trình vận tải, các bên chính và dữ liệu liên quan; dùng để rà tính nhất quán của thuật ngữ/vai trò, không thay cho hợp đồng hoặc chính sách COD của doanh nghiệp.
