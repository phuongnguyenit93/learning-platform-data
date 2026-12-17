# Xử lý người gửi từ chối nhận hàng hoàn hoặc không còn liên hệ được

> **Trọng tâm bài học:** Thiết kế luồng xử lý từng kiện không bàn giao hoàn được, từ bằng chứng lần giao, xác nhận lưu giữ đến phương án được duyệt và đối soát COD. **Nguyên tắc cốt lõi:** Người gửi từ chối hoặc im lặng không làm chấm dứt trách nhiệm giữ hàng; chỉ kết thúc đúng phạm vi đã có bằng chứng hợp lệ, đồng thời giữ riêng các nghĩa vụ hàng hóa, tranh chấp và tài chính.

## Mục tiêu học tập

- Phân biệt kết quả từ chối, không liên hệ được và nhận hoàn một phần dựa trên bằng chứng của từng kiện, từng lần giao.
- Thiết kế điều kiện chuyển trạng thái và chuỗi bàn giao để luôn xác định được bên đang chịu trách nhiệm giữ kiện.
- Xác định phạm vi ủy quyền, quyết định giao lại và điều kiện chặn xuất hàng khi hướng dẫn chưa hợp lệ hoặc bị thu hồi.
- Kiểm chứng nhật ký quét khi có bản tin trùng, đồng bộ sai thứ tự hoặc mất kết nối mà không tăng tồn hay lùi trách nhiệm giữ hàng.
- Tính COD thực thu hợp lệ, chênh lệch tiền nộp và phí riêng biệt; viết tiêu chí nghiệm thu cho kết quả hoàn một phần.

Một kiện hàng đi hết luồng chuyển hoàn chưa chắc đã được bàn giao lại cho người gửi. Người gửi có thể từ chối vì cho rằng hàng bị hư hỏng, không đúng hàng, phí hoàn không đúng thỏa thuận hoặc vì người đến nhận không có thẩm quyền. Cũng có trường hợp số điện thoại không còn hoạt động, địa chỉ đã chuyển đi hoặc không ai phản hồi dù hàng đã về điểm hoàn.

Bài toán nghiệp vụ không phải là tìm một trạng thái để “đóng đơn”. Cần giữ được ba điều cùng lúc: biết chính xác ai đang giữ từng kiện, có căn cứ cho quyết định xử lý tiếp theo và không làm sai nghĩa vụ tiền hàng, phí hoặc bồi thường. Bài này chỉ xét hàng thông thường, không nguy hại, trong luồng xử lý đã được doanh nghiệp cho phép. Các thời hạn, mức phí và thẩm quyền nêu dưới đây là tham số phải xác nhận theo hợp đồng, chính sách áp dụng và phê duyệt có hiệu lực; không phải quy định mặc định cho mọi đơn vị vận chuyển.

## 1. Phạm vi tình huống và nguyên tắc không được phá vỡ

Điểm bắt đầu là kiện đã được quyết định chuyển hoàn và có kế hoạch trả về người gửi, nhưng việc giao hoàn không thành công vì người gửi từ chối nhận hoặc không thể liên hệ. Điểm kết thúc không nhất thiết là “người gửi đã nhận”: có thể là giao cho người được ủy quyền, người gửi đến lấy tại điểm lưu giữ hoặc một phương án khác được phê duyệt đúng thẩm quyền.

Cần tách ba kết quả:

- **Kết quả hàng hóa:** kiện ở đâu, tình trạng ra sao, ai đang chịu trách nhiệm giữ.
- **Kết quả liên hệ và quyết định:** đã thông báo điều gì, ai phản hồi, phương án nào được phép thực hiện.
- **Kết quả tài chính:** COD đã thực thu bao nhiêu, đã nộp bao nhiêu, phí nào được chấp nhận, khoản nào còn tranh chấp.

Các nguyên tắc vận hành:

1. Người gửi từ chối nhận không làm kiện hàng biến mất khỏi tồn lưu giữ và không tự chuyển trách nhiệm sang người gửi.
2. Không liên hệ được không đồng nghĩa với từ bỏ hàng, đồng ý chịu phí hoặc cho phép tiêu hủy, thanh lý, chuyển quyền sở hữu.
3. Không ghi “giao hoàn thành công” nếu chưa có bằng chứng người có quyền nhận đã nhận đúng kiện.
4. Không đóng toàn bộ vận đơn khi mới xử lý xong một phần các kiện phải hoàn.
5. Mỗi lần bàn giao phải xác định bên giao, bên nhận, các kiện thực tế, thời điểm và bằng chứng. Chỉ quét mã hoặc tạo lệnh không đủ chứng minh đã bàn giao.
6. Không dùng việc hàng đã xử lý xong để tự xóa chênh lệch COD, phí hoặc hồ sơ khiếu nại còn mở.

## 2. Xác định đúng đối tượng và người có quyền quyết định

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao hoàn

| Đối tượng | Vai trò trong tình huống này | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Ghi nhận giao dịch thương mại; có thể liên quan nhiều kiện hoặc nhiều vận đơn | Đổi cả đơn thành “đã hoàn” vì một kiện đã được trả |
| Kiện hàng | Đơn vị vật lý có mã riêng, tình trạng riêng và chuỗi bàn giao riêng | Gộp các kiện vào một kết quả khi chỉ một kiện bị từ chối |
| Vận đơn | Chứng từ/mã theo dõi vận chuyển, liên kết tập kiện theo mô hình của doanh nghiệp | Coi một lần quét vận đơn là bằng chứng nhận đủ mọi kiện |
| Lần giao hoàn | Một lần thực hiện trả hàng có mã lần giao, người thực hiện, tập kiện và kết quả | Ghi đè lần trước khi giao lại, mất lịch sử thất bại |
| Hồ sơ ngoại lệ hoàn | Tập hợp chứng cứ, liên hệ, quyết định và công việc xử lý các kiện chưa bàn giao được | Dùng hồ sơ ngoại lệ thay cho sổ tồn kiện hoặc bảng kê tiền |

BA phải xác nhận quan hệ thực tế của đơn vị: một vận đơn chứa một kiện hay nhiều kiện; mã hoàn có khác vận đơn chiều đi không; một hồ sơ ngoại lệ có được chứa nhiều kiện không. Nếu có mã chiều hoàn riêng, vẫn phải truy ngược được vận đơn gốc và mã kiện, tránh tạo ra hai bản ghi tồn cho cùng một vật thể.

Phạm vi bàn giao được xác định bằng **danh sách mã kiện dự kiến** và **danh sách mã kiện thực nhận**, không chỉ bằng tổng số kiện. Hai danh sách cùng có hai phần tử vẫn có thể chứa nhầm hàng.

### 2.2. “Người gửi” không phải lúc nào cũng là người đang nghe máy

Cần phân biệt:

- Chủ thể gửi hàng theo hợp đồng hoặc tài khoản khách hàng.
- Địa điểm xuất hàng ban đầu, có thể là kho thuê hoặc điểm gom.
- Đầu mối được phép nhận hàng hoàn.
- Người được quyền thay đổi địa chỉ, chấp nhận phí hoặc quyết định phương án xử lý khác.
- Người được ủy quyền nhận một lô hàng cụ thể.

Một nhân viên bảo vệ nói “không nhận” chỉ chứng minh việc bàn giao tại thời điểm đó chưa thành công; chưa chắc đó là quyết định từ chối của chủ thể có thẩm quyền. Tương tự, một số điện thoại mới nhắn yêu cầu giao sang địa chỉ khác không đủ để thay đổi điểm trả hàng. Cần xác thực qua kênh và quy tắc đã được chấp thuận, chỉ thu thập thông tin nhận diện cần thiết cho việc bàn giao.

## 3. Phân loại ngoại lệ theo bằng chứng, không theo suy đoán

| Tình huống quan sát được | Cách phân loại | Bằng chứng cần giữ | Hướng tiếp theo |
|---|---|---|---|
| Đúng đầu mối nhận hoàn xác nhận không nhận vì seal rách | Từ chối nhận, có tranh chấp tình trạng | Mã kiện, kết quả lần giao, nội dung lý do, ảnh tình trạng, căn cứ xác thực đầu mối | Đưa về nơi lưu giữ có kiểm đếm; mở xử lý tranh chấp |
| Người tại địa chỉ không có quyền nhận | Chưa bàn giao được, chưa đủ căn cứ xác nhận người gửi từ chối | Vai trò người tiếp xúc, địa chỉ, thời điểm, phản hồi | Liên hệ đầu mối có quyền hoặc xin ủy quyền |
| Gọi không bắt máy | Không liên hệ được trong lần thử này | Kênh, thời điểm, số liên hệ được dùng, kết quả | Theo lịch và kênh liên hệ được phép |
| Số điện thoại lỗi, email bị trả lại | Kênh liên hệ không sử dụng được | Kết quả lỗi của từng kênh | Kiểm tra đầu mối hợp lệ khác trong hồ sơ được phép sử dụng |
| Người gửi nói sẽ nhận vào ngày khác | Hẹn lại, chưa phải từ chối dứt khoát | Người xác nhận, lịch hẹn, địa điểm, phạm vi kiện | Đặt lịch nếu đáp ứng điều kiện lưu giữ và giao lại |
| Địa điểm không còn hoạt động | Địa chỉ không còn phù hợp | Ghi nhận tại điểm, thông tin đối chiếu phù hợp | Xin hướng dẫn hợp lệ, không tự giao sang nơi khác |
| Người gửi chấp nhận một kiện, từ chối kiện còn lại | Hoàn một phần, ngoại lệ theo kiện | POD phần được nhận; mã và lý do từng kiện bị từ chối | Tách kết quả theo kiện, giữ phần chưa giao trong tồn |

“Từ chối” phải có nguồn ghi nhận. Nếu người gửi không ký xác nhận từ chối, nhân viên vẫn có thể lập biên bản hoặc ghi nhận lần giao theo chính sách, kèm bằng chứng sẵn có. Tuy nhiên, báo cáo do nhân viên lập không được trình bày thành chữ ký hay xác nhận của người gửi.

Lý do nhập tự do giúp giải thích nhưng không thay thế mã lý do có cấu trúc. Nên tách ít nhất: tranh chấp tình trạng, nghi sai hàng, tranh chấp phí, không đúng người nhận hoàn, hẹn lại, kênh lỗi, không phản hồi, địa chỉ không còn phù hợp. Việc cần xử lý và người chịu trách nhiệm sẽ khác nhau theo từng nhóm.

## 4. Luồng xử lý từ giao hoàn thất bại đến quyết định tiếp theo

```mermaid
flowchart TD
    A["Ghi kết quả từng kiện và lần giao hoàn"] --> B["Bên tuyến giữ kiện chưa bàn giao"]
    B --> C["Kho kiểm đếm, xác nhận thực nhận và vị trí"]
    C --> D["Mở hoặc cập nhật hồ sơ ngoại lệ"]
    D --> E["Liên hệ đúng đầu mối, xác thực hướng dẫn"]
    E --> F{"Có phương án hợp lệ?"}
    F -->|Chưa có| G["Tiếp tục lưu giữ, hẹn việc hoặc chuyển cấp"]
    G --> E
    F -->|Đã có| H["Kiểm tra hiệu lực và phạm vi trước xuất"]
    H --> I{"Đủ điều kiện bàn giao?"}
    I -->|Không| G
    I -->|Có| J["Bàn giao đúng kiện, lưu POD hoặc biên bản"]
    J --> K["Đối chiếu tập kiện còn lại, tranh chấp và COD"]
    K --> L["Kết thúc riêng phần đã đủ điều kiện"]
```

Sơ đồ biểu diễn trách nhiệm và điều kiện tác nghiệp, không phải quy tắc tự động xóa tồn. Với kiện chưa từng mang đi giao hoàn nhưng không liên hệ được, luồng bắt đầu từ bước kho đã xác nhận giữ kiện và hồ sơ ngoại lệ; không tạo một lần giao thất bại giả để đi qua hai nút đầu. POD là bằng chứng giao nhận, chỉ hợp lệ khi chứng minh việc thực nhận đúng phạm vi và đúng người.

### Bước 1: Ghi nhận kết quả lần giao ở cấp kiện

Nhân viên ghi nhận mã lần giao hoàn, tập kiện mang đi, kết quả từng kiện, thời điểm thực tế và lý do. Với kiện bị từ chối, ghi rõ tình trạng bên ngoài, dấu niêm phong và nội dung phản hồi. Với tình huống không liên hệ được, ghi các lần thử liên hệ thực tế; không tự sinh lịch sử gọi hoặc ghi “đã thông báo” chỉ vì hệ thống đã tạo công việc.

Nếu một chuyến có nhiều kiện nhưng chỉ mang đến một phần, chỉ những kiện thực sự tham gia lần giao mới có kết quả của lần đó. Kiện còn ở kho không được tự nhận cùng lý do thất bại.

### Bước 2: Đưa kiện về nơi lưu giữ và xác nhận trách nhiệm

Sau lần giao thất bại, kiện có thể còn trên xe trước khi nhập lại kho. Trạng thái nghiệp vụ cần phản ánh khoảng này. Không được đổi ngay thành “đang lưu tại kho” khi chưa có tiếp nhận vật lý.

Khi nhân viên giao trả lại kho:

- Đối chiếu mã kiện với bảng kê mang đi và kết quả lần giao.
- Kiểm tra số lượng, tình trạng bao gói, dấu niêm phong; lập bất thường nếu có.
- Ghi vị trí lưu và người/đơn vị nhận giữ.
- Xử lý thiếu thừa trên biên bản bàn giao, không bù bằng cách sửa số lượng dự kiến.

Kiện có tranh chấp tình trạng nên được lưu ở vị trí kiểm soát phù hợp để không lẫn với hàng sẵn sàng giao lại. Đây là phân luồng nghiệp vụ, không phải kết luận kiện nguy hiểm hay mất giá trị. Nếu phải gia cố bao gói, ghi tình trạng trước và sau, người thực hiện và lý do; không tự mở kiểm tra nội dung khi chưa có quyền và quy trình cho phép.

### Bước 3: Mở hoặc liên kết hồ sơ ngoại lệ

Một kiện đang có hồ sơ xử lý thì sự kiện mới được bổ sung vào hồ sơ phù hợp, không tạo nhiều quyết định mâu thuẫn cho cùng kiện. Hồ sơ cần có người phụ trách, hạn công việc kế tiếp, tập kiện liên quan, trạng thái liên hệ, tình trạng lưu giữ và các khoản đang tranh chấp.

Nếu nhiều kiện chung hồ sơ nhưng về sau đi theo phương án khác nhau, phải tách được phạm vi quyết định theo kiện. Việc liên kết hồ sơ không được làm mất lịch sử của kiện đã tách.

### Bước 4: Thông báo và thu thập hướng dẫn hợp lệ

Nội dung thông báo cần đủ để người gửi ra quyết định:

- Kiện nào chưa trả được và lý do đã ghi nhận.
- Nơi đang lưu giữ, cách nhận hoặc đề nghị giao lại.
- Tình trạng ghi nhận và kênh phản hồi khi có tranh chấp.
- Thời hạn cần phản hồi theo chính sách áp dụng.
- Phí có thể phát sinh, căn cứ và điều kiện áp dụng; phân biệt dự kiến với đã được xác nhận.

Theo dõi riêng “đã gửi thông báo”, “kênh báo đã chuyển đến”, “đã được phản hồi” và “đã nhận hướng dẫn hợp lệ”. Không suy ra người gửi đồng ý từ tín hiệu đã xem hoặc từ việc không trả lời. Nếu một kênh lỗi, việc thử kênh khác phải nằm trong phạm vi liên hệ được cho phép.

### Bước 5: Chọn phương án theo thẩm quyền

| Phương án | Điều kiện để thực hiện | Bằng chứng hoàn thành |
|---|---|---|
| Giao hoàn lại tại địa chỉ đã duyệt | Có lịch, đầu mối nhận phù hợp, phạm vi kiện rõ; phí giao lại được xử lý theo thỏa thuận | POD của lần giao lại và đối chiếu đúng tập kiện |
| Người gửi đến lấy tại điểm lưu giữ | Được phép nhận tại điểm đó; xác thực và hẹn nhận rõ ràng | Phiếu xuất, danh sách kiện thực giao, xác nhận nhận hàng |
| Giao cho người nhận thay | Có ủy quyền hợp lệ, còn hiệu lực, đúng người và phạm vi kiện | Tham chiếu ủy quyền và bằng chứng bàn giao |
| Đổi điểm trả hàng | Yêu cầu được xác thực và người duyệt có quyền; chi phí, trách nhiệm chặng mới được xác nhận | Lệnh điều chỉnh, bàn giao chặng mới, POD cuối |
| Tiếp tục lưu giữ để xử lý tranh chấp | Có người phụ trách, vị trí, mốc xem xét tiếp và cơ chế tính phí phù hợp | Kiểm kê tồn và lịch sử xử lý, chưa phải POD |
| Phương án kết thúc khác | Có căn cứ áp dụng và phê duyệt riêng của người có thẩm quyền theo quy trình | Quyết định, biên bản thực hiện và đối soát hàng/tiền tương ứng |

Một đề nghị xử lý khác chưa được duyệt chỉ là đề nghị. Không thiết kế nút tự động tiêu hủy, thanh lý hay giao cho bên thứ ba chỉ vì hết số lần gọi. Nếu chưa có căn cứ và phê duyệt, hệ thống phải giữ ngoại lệ mở và chuyển cấp xử lý, không giả lập hoàn tất.

### Bước 6: Thực hiện, đối chiếu rồi mới kết thúc phạm vi được phép

Trước khi xuất kiện khỏi điểm lưu giữ, kiểm tra quyết định còn hiệu lực, đúng mã kiện, không bị thu hồi và không xung đột với chỉ dẫn mới đã được xác thực. Tại bàn giao cuối, đối chiếu người nhận, số lượng và tình trạng.

Nếu người nhận ký “đã nhận, bao gói có rách”, hàng có thể đã được bàn giao vật lý nhưng tranh chấp tình trạng vẫn còn. Nếu người nhận không nhận hàng và chỉ ký biên bản từ chối, đó không phải POD giao hoàn thành công. Hai loại chứng từ phải có ý nghĩa khác nhau trong quy tắc trạng thái.

## 5. Thiết kế trạng thái để không làm mất hàng trên hệ thống

Nên mô hình hóa các chiều trạng thái riêng thay vì nhét mọi thông tin vào một nhãn “hoàn lỗi”. Tên trạng thái dưới đây là gợi ý nghiệp vụ, cần ánh xạ sang hệ thống hiện có.

| Chiều theo dõi | Ví dụ giá trị | Câu hỏi trả lời |
|---|---|---|
| Tiến trình hoàn theo kiện | Đang giao hoàn; giao hoàn thất bại; chờ phương án; được phép giao lại; đã bàn giao hoàn | Kiện đang ở bước nào? |
| Trách nhiệm giữ hàng | Nhân viên tuyến giữ; kho hoàn giữ; điểm nhận được duyệt giữ; người nhận hợp lệ đã nhận | Ai đang chịu trách nhiệm vật lý? |
| Tình trạng liên hệ | Chưa thử; không phản hồi; kênh lỗi; đã phản hồi; có hướng dẫn hợp lệ | Liên hệ đã đạt kết quả gì? |
| Tranh chấp | Không có; đang xác minh; đã có kết luận; đang thực hiện kết luận | Có vấn đề gì chưa giải quyết? |
| Tài chính | Chưa đối soát; khớp; lệch COD; phí tranh chấp; đã quyết toán | Nghĩa vụ tiền đã rõ chưa? |

Ví dụ: kiện đang “chờ phương án”, trách nhiệm là “kho hoàn giữ”, liên hệ “không phản hồi”, tài chính “lệch COD”. Khi tìm được người nhận thay hợp lệ, chiều liên hệ và tiến trình thay đổi; chênh lệch COD không tự biến mất.

### Quy tắc chuyển trạng thái cốt lõi

| Sự kiện đủ điều kiện | Chuyển trạng thái được phép | Điều không được suy diễn |
|---|---|---|
| Lần giao hoàn có kết quả từ chối, chưa bàn giao | Giao hoàn thất bại; người tuyến vẫn giữ cho đến khi bàn giao lại | Không tự chuyển trách nhiệm giữ sang người gửi |
| Kho xác nhận thực nhận kiện sau lần giao thất bại | Kho hoàn giữ; cập nhật vị trí lưu | Không kết luận đã giải quyết tranh chấp |
| Đã gửi thông báo nhưng chưa phản hồi | Cập nhật lịch sử liên hệ và công việc kế tiếp | Không ghi “đã đồng ý phương án” |
| Phương án giao lại đã được duyệt | Được phép lập lần giao mới | Chưa phải đã giao lại hoặc đã nhận |
| Người nhận hợp lệ nhận đúng kiện, POD hợp lệ | Kết thúc bàn giao vật lý của kiện | Chưa chắc tài chính hoặc khiếu nại đã đóng |
| Hết hạn chờ phản hồi theo chính sách | Quá hạn xử lý, chuyển cấp phụ trách | Không tự coi hàng vô chủ hoặc xóa khỏi tồn |

Kết quả tổng hợp của vận đơn phải giữ được số kiện phải hoàn, số đã có kết quả cuối hợp lệ và số chưa xử lý xong. Một cách kiểm tra:

`Tập kiện phải hoàn = Tập kiện đã kết thúc hợp lệ ∪ Tập kiện còn chịu trách nhiệm xử lý`

Hai tập bên phải không được giao nhau. Đối chiếu mã kiện, không chỉ đối chiếu số đếm. Kiện đã giao thành công chiều đi và không thuộc quyết định hoàn không được đưa vào mẫu số hoàn.

## 6. Thời hạn, phân công và chuyển cấp xử lý

Không có một con số ngày chờ hoặc số lần gọi phù hợp cho mọi hợp đồng. BA cần chốt với vận hành và bên quản lý chính sách:

- Mốc bắt đầu tính hạn: lần giao thất bại, lần kho nhận lại hay lần thông báo hợp lệ? Mỗi loại hạn có thể có mốc riêng.
- Cách tính ngày làm việc, ngày nghỉ và giờ giới hạn tiếp nhận.
- Khoảng cách giữa các lần liên hệ; cách phân biệt nhiều lần bấm gọi trong một phút với các lần thử hợp lệ.
- Thời gian hẹn lại tối đa và điều kiện được gia hạn.
- Tranh chấp có tạm dừng hạn xử lý hay phí lưu giữ không; ai phê duyệt và hiệu lực từ khi nào.
- Kênh nào được dùng, người phụ trách ở mỗi cấp, và việc gì phải làm khi kênh chính không còn hoạt động.
- Cách xử lý khi người gửi phản hồi sau khi đã có quyết định nhưng trước khi quyết định được thực hiện.

Mọi mốc đang chạy cần tham chiếu phiên bản chính sách và thời điểm sự kiện làm căn cứ. Khi thay đổi chính sách, không được tự áp dụng hồi tố cho hồ sơ cũ nếu chưa có quy tắc cho phép.

Một phân công tham khảo:

| Vai trò | Chịu trách nhiệm chính | Không tự được làm |
|---|---|---|
| Nhân viên giao hoàn | Ghi nhận lần giao, chứng cứ và bàn giao lại kiện | Tự kết luận người gửi từ bỏ hàng |
| Kho hoàn | Nhận kiểm đếm, lưu đúng vị trí, kiểm soát xuất và kiểm kê | Xuất hàng chỉ dựa trên lời nhắn chưa xác thực |
| Chăm sóc khách hàng/đầu mối hồ sơ | Liên hệ, xác thực hướng dẫn, theo dõi hạn và phối hợp | Tự xóa phí hoặc đóng chênh lệch tiền ngoài thẩm quyền |
| Quản lý vận hành được phân quyền | Duyệt phương án trong hạn mức, giải quyết xung đột tác nghiệp | Duyệt vượt phạm vi hoặc thay căn cứ bắt buộc bằng suy đoán |
| Đối soát/tài chính | Xác nhận COD, phí, khấu trừ và khoản còn thiếu | Dùng hàng hoàn để mặc nhiên bù khoản thiếu COD |
| Bộ phận xử lý tranh chấp theo quy trình | Xác định căn cứ, người có quyền quyết định và kết luận liên quan | Biến một đề nghị chưa duyệt thành lệnh xuất hàng |

Chuyển cấp phải tạo công việc có người nhận trách nhiệm và hạn mới; chỉ gửi một cảnh báo không làm hồ sơ được giải quyết. Hàng còn lưu giữ vẫn phải được kiểm kê trong lúc chờ quyết định.

## 7. Nhật ký quét mã, chứng từ và sự kiện đến muộn

### 7.1. Dữ liệu tối thiểu cho một sự kiện

Một sự kiện quét hoặc bàn giao cần đủ để phục dựng diễn biến, ví dụ:

```text
ma_su_kien: SK-HT-031
ma_ho_so_ngoai_le: HS-HT-208
ma_van_don_goc: VD-842
ma_kien: K-842-02
ma_lan_giao_hoan: LGH-842-01
loai_su_kien: KHO_NHAN_LAI_SAU_GIAO_HOAN_THAT_BAI
thoi_diem_thuc_te: thời điểm kho thực nhận
thoi_diem_he_thong_nhan: thời điểm đồng bộ lên hệ thống
ben_giao: nhân viên tuyến được phân công
ben_nhan: nhân viên kho được phân công
vi_tri_luu: vị trí đã kiểm đếm
ket_qua_tinh_trang: bao gói có bất thường, đã lập biên bản
tham_chieu_bang_chung: biên bản và ảnh đúng kiện
tham_chieu_su_kien_truoc: lần giao hoàn thất bại liên quan
```

Không phải mọi sự kiện đều cần toàn bộ trường này. Chẳng hạn sự kiện thử liên hệ cần kết quả kênh, không cần giả lập một bên nhận hàng. BA cần xác định trường bắt buộc theo loại sự kiện, nguồn ghi nhận và bằng chứng xác nhận thực tế.

### 7.2. Quét trùng không được tạo thêm lần giao, thêm tồn hoặc thêm phí

Phải phân biệt hai tình huống:

- Cùng một sự kiện gửi lại do mất kết nối: ghi nhận lại việc tiếp nhận dữ liệu nhưng chỉ tác động nghiệp vụ một lần.
- Một sự kiện mới thật sự, như kho nhận lại sau một lần giao hoàn khác: vẫn cần được ghi nhận dù mã kiện và loại quét giống trước.

Vì vậy, không thể chặn trùng chỉ bằng mã kiện hoặc bằng nhãn “nhận lại kho”. Khóa nhận diện sự kiện cần gắn với nguồn và mã sự kiện ổn định; kiểm tra thêm mã lần giao hoặc chứng từ bàn giao theo quy tắc của đơn vị. Một lần thử liên hệ bị gửi lại ba lần không được tính thành ba lần liên hệ hợp lệ để đẩy hồ sơ sang quá hạn.

### 7.3. Sự kiện đến sai thứ tự

Giả sử kho đã nhận lại kiện lúc 15:00, nhưng kết quả giao hoàn thất bại lúc 13:30 chỉ được đồng bộ lúc 16:00. Sự kiện đồng bộ muộn phải bổ sung lịch sử lần giao, không đẩy trạng thái hiện tại từ “kho giữ” về “nhân viên đang giao”.

Quy tắc không nên là “bản tin đến sau thắng”. Cần xét thời điểm thực tế, mã lần giao, chuỗi bàn giao, nguồn và điều kiện chuyển trạng thái. Nếu hai bằng chứng mâu thuẫn, chẳng hạn một POD nhận hàng và một biên bản kho cùng khẳng định đang giữ cùng kiện ở cùng giai đoạn, giữ cảnh báo và yêu cầu xác minh; không tự chọn bằng chứng dựa vào thời gian đồng bộ lớn hơn.

Thời gian trên thiết bị sai hoặc thiếu chứng từ liên kết phải được xem là bất thường dữ liệu. Có thể giữ sự kiện để tra soát mà chưa cho nó thay đổi trách nhiệm giữ hàng. Sửa sai phải để lại lý do, người xác nhận và liên kết bản ghi gốc, không xóa lịch sử.

### 7.4. Làm việc khi mất kết nối

Quy trình ngoại tuyến cần cho phép lưu mã kiện, mã lần giao, thời điểm thực tế, kết quả và bằng chứng theo khả năng được duyệt. Màn hình phải phân biệt dữ liệu chờ đồng bộ với dữ liệu đã được hệ thống xác nhận.

Không có mạng không làm giảm yêu cầu xác thực người nhận hoặc cho phép xuất kiện ngoài phương án đã duyệt. Nếu chưa xác minh được quyết định còn hiệu lực, cần cơ chế xác nhận thay thế đã được cho phép hoặc tạm giữ thao tác rủi ro, thay vì tự coi bộ nhớ cũ là phê duyệt hiện tại.

Sau khi đồng bộ phải có đối chiếu: sự kiện nào được chấp nhận, sự kiện nào trùng, sự kiện nào mâu thuẫn và ai xử lý. Báo cáo tồn chỉ dựa trên dữ liệu đã đồng bộ phải chỉ rõ độ trễ; kiểm kê thực tế không được bỏ qua kiện chỉ vì màn hình trung tâm chưa thấy lần nhập kho.

## 8. COD, phí hoàn và phí lưu giữ phải theo dõi độc lập

COD là khoản thu hộ thực tế, không phải giá trị mặc định nằm trong kiện. Người gửi không nhận hàng hoàn không đồng nghĩa nhân viên đang giữ lại toàn bộ số COD dự kiến ban đầu.

Cần đối chiếu tối thiểu ba nguồn:

1. **Nhật ký giao và POD chiều đi:** phần hàng nào được người nhận chấp nhận, kết quả lần giao và khoản được phép thu theo quy tắc giao một phần.
2. **Bảng kê COD:** khoản thực thu, người thu, mã giao dịch, số phải nộp và số đã nộp.
3. **Hồ sơ hoàn và bàn giao vật lý:** phần hàng không giao được, đang hoàn hoặc đã trả, không tự tạo thêm một lần thu COD.

Các quy tắc quan trọng:

- Nếu toàn bộ hàng chưa được giao và chưa thu tiền, phải xác nhận “không phát sinh thực thu”, không ghi một khoản hoàn tiền giả để triệt tiêu số dự kiến.
- Nếu giao một phần được cho phép, số COD thực thu phải dựa vào phân bổ đã duyệt và bằng chứng, không mặc định chia đều theo số kiện.
- Nếu đã thu tiền rồi phát sinh trả hàng hoặc hoàn tiền, đó là giao dịch tài chính riêng có căn cứ. Không xóa giao dịch thu ban đầu.
- Phí chuyển hoàn, giao lại và lưu giữ là các khoản khác COD. Mỗi khoản cần căn cứ, người chịu, thời điểm phát sinh, mức áp dụng và trạng thái chấp nhận/tranh chấp.
- Không tự khấu trừ phí vào COD chỉ vì cùng một người gửi; chỉ bù trừ khi có thỏa thuận và thẩm quyền phù hợp, giữ vết từng khoản.
- Một khoản thiếu tiền không được “khớp” bằng cách đổi trạng thái kiện thành thất lạc hoặc hoàn thành.

Có thể kết thúc phần công việc bàn giao vật lý nhưng để phần tài chính mở, nếu hệ thống biểu thị rõ cả hai chiều. Báo cáo “hồ sơ hoàn tất toàn bộ” chỉ được sử dụng khi mọi điều kiện kết thúc đã được đáp ứng, hoặc nghĩa vụ còn lại đã được chuyển giao có xác nhận sang một hồ sơ có chủ trách nhiệm rõ ràng.

## 9. Sản phẩm mẫu: nhận một phần, từ chối một phần, COD bị lệch

### 9.1. Dữ kiện học tập

Các mốc và mức phí sau là giả định riêng của ví dụ, không phải chính sách chung:

- Đơn `DH-842`, vận đơn `VD-842`, có ba kiện `K-842-01`, `K-842-02`, `K-842-03`.
- Thỏa thuận cho phép giao một phần và đã phân bổ COD **300.000 đồng cho mỗi kiện**, tổng dự kiến **900.000 đồng**.
- Chiều đi: người nhận đã nhận `K-842-01`, có POD hợp lệ, thực trả **300.000 đồng**. Hai kiện còn lại không giao được, chưa thu COD và được chỉ định chuyển hoàn.
- Ngày N: chỉ `K-842-02` đã về điểm hoàn và được đưa đi trả. Đầu mối có quyền nhận hoàn từ chối vì cho rằng seal rách. Nhân viên ghi nhận kết quả và hình ảnh; chưa có kết luận trách nhiệm hư hỏng.
- Cũng ngày N, kho nhận lại `K-842-02`, kiểm đếm và lập biên bản tình trạng. Bản tin kết quả giao thất bại đồng bộ sau bản tin kho nhận lại.
- Ngày N+1: `K-842-03` về điểm hoàn. Các lần thử liên hệ hợp lệ chưa nhận được phản hồi. Kiện này chưa có lần mang đi giao hoàn và không có bằng chứng bị từ chối.
- Ngày N+2: người có thẩm quyền gửi ủy quyền được xác thực để đại diện đến lấy **chỉ `K-842-03`**. Đại diện nhận đúng kiện, có phiếu xuất và xác nhận nhận hàng. `K-842-02` tiếp tục chờ xử lý tranh chấp.
- Biểu phí được chấp thuận trong ví dụ có phí hoàn **20.000 đồng/kiện**, nhưng khoản áp cho `K-842-02` đang tranh chấp, chưa có kết luận phải thu. Khoản **20.000 đồng** của `K-842-03` được xác nhận. Không có thỏa thuận tự khấu trừ phí vào COD.
- Bảng kê thực thu có giao dịch `TH-842-01` là **300.000 đồng**, nhưng dòng này bị gửi lại một lần với cùng mã. Chứng từ nộp tiền mới xác nhận **280.000 đồng**. Chưa có khoản điều chỉnh hoặc hoàn tiền hợp lệ khác.

### 9.2. Câu hỏi phân tích

1. Sau ngày N+2, có thể ghi cả vận đơn “đã hoàn cho người gửi” không?
2. Bản tin giao hoàn thất bại đến muộn có được chuyển `K-842-02` ra khỏi tồn kho không?
3. Có được gán lý do “người gửi từ chối” cho `K-842-03` trước khi đại diện đến lấy không?
4. COD thực thu hợp lệ, chênh lệch tiền nộp và phí được xác nhận là bao nhiêu?
5. Cần thêm điều kiện nào để kết thúc xử lý từng kiện và hồ sơ tổng?

### 9.3. Tự đối chiếu

1. **Hàng hóa:** Không thể ghi đã hoàn đủ. Tập phải hoàn chỉ gồm `K-842-02` và `K-842-03`. Sau ngày N+2, một kiện đã được bàn giao hợp lệ cho đại diện, một kiện vẫn do kho giữ. Kết quả là hoàn một phần, còn một ngoại lệ mở. `K-842-01` đã giao chiều đi nên không được tính vào tập phải hoàn.

2. **Sự kiện:** Không chuyển kiện ra khỏi tồn kho. Bản tin giao thất bại của `K-842-02` bổ sung kết quả lần giao thực tế trước lần kho nhận lại. Nó không làm mất biên bản tiếp nhận kho và không được đưa trách nhiệm giữ hàng trở lại nhân viên tuyến. Nếu các mốc hoặc chứng từ không khớp, mở xác minh thay vì ghi đè.

3. **Lý do ngoại lệ:** Không gán từ chối cho `K-842-03`. `K-842-02` có bằng chứng bị từ chối với tranh chấp seal. `K-842-03` trước đó chỉ có bằng chứng không liên hệ được. Hai kiện cùng vận đơn không có nghĩa cùng lý do, cùng lần giao hoặc cùng quyết định xử lý.

4. **COD và phí:** Một giao dịch `TH-842-01` chỉ có hiệu lực một lần, nên thực thu là **300.000 đồng**, không phải 600.000 đồng. Chênh lệch phải làm rõ là **300.000 − 280.000 = 20.000 đồng**. Phần COD dự kiến **600.000 đồng** của hai kiện không giao không phải khoản tiền nhân viên đã thu rồi làm thiếu.

   Phí đã được xác nhận là **20.000 đồng** của `K-842-03`. Khoản **20.000 đồng** của `K-842-02` vẫn đang tranh chấp. Không dùng khoản phí đã xác nhận để giải thích hoặc tự bù khoản thiếu COD 20.000 đồng dù hai con số bằng nhau.

5. **Kết thúc:** Công việc bàn giao vật lý của `K-842-03` có thể kết thúc khi xác minh đầy đủ ủy quyền, phiếu xuất và POD. `K-842-02` vẫn cần phương án hợp lệ và thực hiện bàn giao/xử lý theo phương án đó. Hồ sơ tổng vẫn còn tranh chấp hàng, phí và chênh lệch COD; nếu được tách sang các hồ sơ chuyên trách, phải có liên kết và xác nhận người tiếp nhận, không được báo “không còn nghĩa vụ”.

### 9.4. Đầu ra bàn giao cho đội triển khai

Tại cuối ngày N+2, BA có thể chốt bảng kết quả nghiệp vụ sau. Đây là trạng thái cuối của lát cắt dữ liệu, không bổ sung một quyết định xử lý hàng nào ngoài dữ kiện đã cho.

| Phạm vi | Kết quả được ghi nhận | Bằng chứng/căn cứ cần đối chiếu | Việc còn mở |
|---|---|---|---|
| `K-842-01` | Đã giao chiều đi; không thuộc tập phải hoàn | POD chiều đi, giao dịch thu `TH-842-01` | Chênh lệch nộp tiền theo bảng kê |
| `K-842-02` | Kho hoàn giữ; chờ phương án, tranh chấp seal | Lần giao bị từ chối, ảnh và biên bản kho nhận lại | Xác minh tình trạng, phương án tiếp theo, khoản phí tranh chấp 20.000 đồng |
| `K-842-03` | Đã bàn giao hoàn cho đại diện hợp lệ | Ủy quyền đúng mã kiện, phiếu xuất, xác nhận nhận hàng | Theo dõi khoản phí đã xác nhận 20.000 đồng; chưa có dữ kiện chứng minh đã thanh toán |
| Tập hoàn của `VD-842` | 2 kiện phải hoàn, 1 kiện đã bàn giao, 1 kiện còn giữ; hoàn một phần | Đối chiếu đúng hai mã `K-842-02`, `K-842-03` | Không đóng tổng là đã hoàn đủ |
| COD của `VD-842` | Thực thu hợp lệ 300.000 đồng; đã nộp 280.000 đồng; thiếu 20.000 đồng | Một mã `TH-842-01`, chứng từ nộp tiền | Giao đối soát xác minh; không tự bù bằng phí hoàn |

Bộ quy tắc dưới đây là đầu ra tối thiểu để kiểm thử luồng đầu-cuối:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| CASE-01 | `K-842-02` đã có biên bản kho nhận lại sau lần giao bị từ chối | Bản tin kết quả lần giao trước đồng bộ muộn | Bổ sung lịch sử đúng lần giao; giữ trách nhiệm kho và một bản ghi tồn kiện |
| CASE-02 | Quyết định nhận thay chỉ có `K-842-03`, còn hiệu lực | Đại diện được xác thực nhận đúng kiện vào N+2 | Xuất đúng `K-842-03`, lưu xác nhận bàn giao; không xuất hoặc đóng `K-842-02` |
| CASE-03 | Chỉ một trong hai kiện phải hoàn có bàn giao cuối hợp lệ | Tổng hợp kết quả vận đơn | Hiển thị hoàn một phần, một kiện chưa xử lý xong và đầu mối phụ trách |
| CASE-04 | Dòng thu `TH-842-01` được gửi hai lần, số nộp hợp lệ là 280.000 đồng | Đối soát bảng kê | Tính thu một lần bằng 300.000 đồng và thiếu nộp 20.000 đồng; giữ phí ở sổ riêng |
| CASE-05 | Mọi lần liên hệ `K-842-03` trước N+2 chỉ ghi không phản hồi | Xem lịch sử ngoại lệ | Không hiển thị người gửi đã từ chối kiện này và không tạo lần giao chưa xảy ra |

**Ba lựa chọn thiết kế và lý do:**

1. **Phạm vi theo mã kiện thay vì đóng theo vận đơn:** ủy quyền và bằng chứng của `K-842-03` không được lan sang `K-842-02`; nhờ vậy kho vẫn kiểm kê đúng kiện còn giữ.
2. **Tách lịch sử sự kiện khỏi kết quả giữ hàng hiện tại:** bản tin đến muộn vẫn có giá trị tra soát nhưng phải được đặt đúng chuỗi bàn giao; tránh báo sai rằng kiện đang ở trên tuyến.
3. **Tách thu COD, nộp COD và phí:** một giao dịch thu được gửi lại không phải thu mới, phí xác nhận không phải chứng từ nộp tiền; tránh che khoản thiếu bằng hai con số cùng bằng 20.000 đồng.

**Nhánh biên:** Nếu đại diện yêu cầu lấy cả `K-842-02`, kho không mở rộng ủy quyền từ `K-842-03`. Ghi yêu cầu, giữ nguyên kiện tranh chấp tại kho và chỉ xem xét xuất khi có quyết định đúng thẩm quyền, đúng mã kiện và còn hiệu lực. Nếu có bằng chứng mới mâu thuẫn về việc ai đang giữ kiện, tạm dừng thay đổi trách nhiệm, giao xác minh và giữ cả bản ghi gốc lẫn bản điều chỉnh có căn cứ.

## 10. Quy tắc và tiêu chí nghiệm thu cần đưa vào đặc tả

Các tiêu chí sau phải gắn với dữ liệu thực của đơn vị khi nghiệm thu. Không dùng một nhãn trạng thái để chứng minh mọi điều kiện đều đạt.

| Mã | Bối cảnh và sự kiện | Kết quả phải kiểm chứng được |
|---|---|---|
| RTS-01 | Người có quyền nhận từ chối một kiện trong lần giao hoàn | Lưu lý do, nguồn xác nhận, mã kiện và mã lần giao; không tạo POD thành công hoặc xuất trách nhiệm sang người gửi |
| RTS-02 | Người tại địa chỉ không có quyền nhận từ chối tiếp nhận | Ghi đúng người tiếp xúc và trở ngại; không tự xác nhận chủ thể gửi hàng từ chối toàn bộ lô |
| RTS-03 | Hai lần gửi lại cùng một sự kiện gọi không được | Chỉ tính một lần liên hệ nghiệp vụ; không đạt ngưỡng chuyển cấp bằng bản tin trùng |
| RTS-04 | Một lần giao mới thật sự có cùng mã kiện và cùng lý do như lần trước | Giữ được hai lần giao riêng, không loại sự kiện mới chỉ vì trùng lý do |
| RTS-05 | Kho đã nhận lại kiện; sự kiện giao thất bại trước đó đồng bộ muộn | Lịch sử bổ sung đúng lần giao; tồn kho và người chịu trách nhiệm hiện tại không bị lùi |
| RTS-06 | Thiết bị mất mạng trong lúc kho nhận lại hàng | Có bằng chứng tiếp nhận và dữ liệu chờ đồng bộ; khi đồng bộ không tăng tồn hai lần; bất thường được giao người xử lý |
| RTS-07 | Một kiện được nhận, một kiện bị từ chối trong cùng lần giao | POD chỉ cho kiện thực nhận; kiện bị từ chối tiếp tục theo dõi, tổng vận đơn là hoàn một phần |
| RTS-08 | Người gửi không phản hồi hết thời hạn chính sách | Tạo chuyển cấp có người phụ trách; hàng còn trong tồn; không tự tiêu hủy, thanh lý hay kết thúc trách nhiệm |
| RTS-09 | Yêu cầu đổi địa chỉ đến từ kênh chưa xác thực | Không phát lệnh xuất/giao đến địa chỉ mới; ghi yêu cầu chờ xác minh và công việc tiếp theo |
| RTS-10 | Đại diện đến lấy hai kiện nhưng ủy quyền chỉ có một mã kiện | Chỉ bàn giao kiện nằm trong phạm vi hợp lệ; chặn kiện còn lại và lưu lý do |
| RTS-11 | POD ghi nhận đã nhận hàng nhưng có bảo lưu về tình trạng | Có thể ghi kết quả bàn giao vật lý nếu đủ điều kiện; hồ sơ tranh chấp không tự đóng |
| RTS-12 | Có chữ ký trên biên bản từ chối, không có bàn giao hàng | Không diễn giải chữ ký đó thành POD nhận hàng; kiện vẫn thuộc bên đang giữ |
| RTS-13 | Giao dịch COD cùng mã bị gửi lại; tiền nộp ít hơn thực thu | Không cộng trùng thu; chênh lệch được tính trên giao dịch hợp lệ và chứng từ nộp; không bù bằng phí chưa có quyền khấu trừ |
| RTS-14 | Hai người đồng thời duyệt giao lại và tiếp tục giữ cùng một kiện | Chỉ có một phương án hiệu lực được thực hiện; quyết định xung đột bị giữ để xác minh, không tạo hai lệnh xuất |
| RTS-15 | Người gửi phản hồi sau khi phương án được duyệt nhưng chưa xuất hàng | Kiểm tra lại hiệu lực chỉ dẫn, xử lý thay đổi theo thẩm quyền; không giao theo lệnh cũ đã bị thu hồi |
| RTS-16 | Mọi kiện đã có kết quả vật lý nhưng COD còn lệch | Báo cáo phân biệt xong bàn giao với chưa xong tài chính; không ghi hồ sơ hoàn tất toàn bộ nếu điều kiện tổng chưa đạt |

Ngoài đường đi thuận, bộ dữ liệu nghiệm thu cần có: số điện thoại lỗi, nhiều số liên hệ, kiện đến kho khác ngày, kiện sai mã trên bảng kê, thời gian thiết bị sai, ủy quyền hết hiệu lực, chứng từ nhận hàng thiếu một kiện, và sự kiện mâu thuẫn chưa được giải quyết. Với mỗi ca, phải biết ai đang giữ kiện sau cùng và căn cứ nào cho phép bước tiếp theo.

## 11. Màn hình tác nghiệp và báo cáo phục vụ điều hành

Người phụ trách nên nhìn thấy trên một hồ sơ:

- Danh sách kiện phải hoàn, kiện đã xử lý xong, kiện còn lại và vị trí giữ từng kiện.
- Lần bàn giao gần nhất đã xác nhận, tình trạng và bằng chứng liên quan.
- Từng lần liên hệ, kết quả thật của kênh, đầu mối đã được xác thực và hạn tiếp theo.
- Phương án đang đề nghị, phương án đang có hiệu lực, người duyệt và phạm vi mã kiện.
- COD thực thu, đã nộp, chênh lệch; phí xác nhận và phí tranh chấp, không trộn chung.
- Các việc còn mở: kiểm tra tình trạng, xác minh ủy quyền, liên hệ lại, duyệt gia hạn, xử lý tiền.

Những chỉ số hữu ích cho vận hành gồm:

| Chỉ số | Cách hiểu và điều kiện đọc |
|---|---|
| Số kiện hoàn chưa bàn giao được | Đếm mã kiện còn trách nhiệm xử lý; không đếm số hồ sơ thay cho số kiện |
| Tuổi lưu giữ của kiện | Tính từ mốc tiếp nhận lưu giữ được quy định; hiển thị riêng tuổi hồ sơ nếu dùng mốc khác |
| Hồ sơ quá hạn hành động | Quá hạn công việc kế tiếp, có người phụ trách; không mặc định là quá hạn sở hữu hàng |
| Tỷ lệ từ chối trong giao hoàn | Số lần/kiện bị từ chối trên mẫu số đã xác định rõ; không trộn kiện chưa từng đem giao |
| Tỷ lệ lấy lại được liên hệ | Hồ sơ không liên hệ được đã có phản hồi hợp lệ trên tập hồ sơ tương ứng |
| Chênh lệch tồn | Khác biệt giữa kiểm kê vật lý và tồn theo các bàn giao đã xác nhận; chú thích dữ liệu chờ đồng bộ |
| Chênh lệch COD chưa xử lý | Khoản thực thu hợp lệ trừ khoản đã nộp và điều chỉnh hợp lệ; không lấy COD dự kiến của hàng chưa giao |

Không nên thưởng việc “đóng nhanh” mà bỏ qua bằng chứng hoặc số kiện chưa giải quyết. Chỉ số tốc độ cần đi cùng số lần mở lại, sai bàn giao, thiếu bằng chứng và hồ sơ bị đóng khi tài chính còn lệch.

## 12. Những quyết định nghiệp vụ phải chốt trước khi triển khai

Trước khi đưa luồng vào vận hành, cần có câu trả lời rõ cho các điểm sau:

1. Ai được xác nhận từ chối nhận, ai được thay đổi đầu mối và ai được nhận thay? Bằng chứng nào đủ cho từng quyết định?
2. Mốc tính hạn liên hệ, lưu giữ và chuyển cấp là gì? Khi tranh chấp hoặc hẹn lại thì mốc nào thay đổi?
3. Mỗi khoản phí phát sinh theo sự kiện nào, có căn cứ nào, ai chịu và ai có quyền miễn hoặc bù trừ?
4. Có được giao một phần khi hoàn không? POD và kết quả tổng hợp phải thể hiện từng kiện thế nào?
5. Nhân viên làm gì khi không có mạng, khi quét trùng, khi sự kiện đến muộn hoặc khi chứng từ mâu thuẫn?
6. Phương án nào cần phê duyệt riêng và làm sao chặn việc xuất hàng khi phê duyệt chưa hợp lệ hoặc đã bị thu hồi?
7. Điều kiện nào kết thúc bàn giao vật lý, điều kiện nào kết thúc hồ sơ ngoại lệ và điều kiện nào kết thúc tài chính?

Một đặc tả tốt phải cho phép truy ngược từ kết quả cuối về mã kiện, từng lần giao hoàn, nhật ký quét, chứng từ bàn giao, hướng dẫn của người có thẩm quyền và bảng kê COD. Khi người gửi không nhận lại hàng, giá trị của quy trình nằm ở việc bảo toàn chuỗi trách nhiệm và căn cứ xử lý, không nằm ở việc làm cho màn hình hết ngoại lệ.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Ghi cả vận đơn bị người gửi từ chối khi một kiện bị từ chối | Lấy kết quả cấp vận đơn thay cho sự kiện cấp kiện; kiện chưa giao bị gán lý do sai và có thể bị loại khỏi kế hoạch trả | Sai: mọi kiện mang lý do từ chối. Đúng: lưu kết quả theo mã kiện và mã lần giao; tổng hợp riêng số phải hoàn, đã trả, còn giữ |
| 2 | Gọi không bắt máy rồi ghi người gửi từ bỏ hàng | Đánh đồng không có phản hồi với ý chí đã xác thực; có thể phát sinh lệnh xuất không có căn cứ | Ghi kênh, thời điểm và kết quả không phản hồi; tạo hạn liên hệ/chuyển cấp theo chính sách, không tự sinh quyết định xử lý hàng |
| 3 | Giao hoàn thất bại là lập tức ghi kho đang giữ | Nhầm trạng thái kế hoạch với bàn giao thực tế; kiện còn trên xe nhưng kho bị yêu cầu chịu trách nhiệm | Giữ trách nhiệm của bên tuyến đến khi có tiếp nhận thực tế; kho đối chiếu danh sách mã kiện, tình trạng, vị trí và biên bản |
| 4 | Mỗi lần đồng bộ lại tạo một lượt liên hệ hoặc một khoản phí | Chống trùng dựa vào lần nhận bản tin thay vì sự kiện nghiệp vụ; hồ sơ bị chuyển cấp sớm, tồn hoặc phí tăng sai | Cùng nguồn và mã sự kiện ổn định chỉ tác động một lần; giữ lần tiếp nhận lại để tra soát, còn lần giao mới thật phải có mã lần giao/chứng từ mới |
| 5 | Bản tin đến sau ghi đè trách nhiệm giữ hiện tại | Dùng thời gian hệ thống nhận làm thứ tự thực tế; tồn kho bị lùi về trên tuyến | Đặt sự kiện theo thời điểm thực tế và chuỗi bàn giao đã xác nhận; dữ liệu mâu thuẫn vào hàng chờ xác minh, không tự chọn bản tin mới nhất |
| 6 | Cho đại diện nhận mọi kiện cùng vận đơn vì đã có một giấy ủy quyền | Không kiểm tra phạm vi mã kiện, người nhận hoặc hiệu lực; xuất nhầm kiện đang tranh chấp | Trước xuất, đối chiếu người, mã kiện, hiệu lực và quyết định chưa bị thu hồi; chỉ giao phần hợp lệ, lập yêu cầu bổ sung cho phần còn lại |
| 7 | Khớp thiếu COD 20.000 đồng với phí hoàn 20.000 đồng hoặc coi phí xác nhận là đã thu | Gộp nghĩa vụ khác bản chất và bỏ qua chứng từ thanh toán; che thiếu nộp và sai công nợ | Giữ ba cột thực thu, đã nộp, chênh lệch COD; sổ phí có trạng thái xác nhận/tranh chấp/thanh toán riêng; chỉ bù trừ theo căn cứ và thẩm quyền được duyệt |

## Bài thực hành

Các bài sau độc lập với nhau và với ví dụ `DH-842`. Dữ kiện, số tiền và tham số chính sách chỉ dùng cho từng bài; không cộng dồn các ca. Chỉ xét hàng thông thường trong luồng được cho phép.

1. **Phân loại đúng bằng chứng.** `VD-B1` có hai kiện phải hoàn `B1-A`, `B1-B`, đều đã được kho xác nhận giữ. Ở lần giao `LGH-B1-01`, nhân viên chỉ mang `B1-A` đến địa chỉ người gửi; bảo vệ nói không có quyền nhận. Với `B1-B`, đầu mối hợp lệ không nghe máy và kiện vẫn tại kho. `B1-A` sau đó có biên bản kho nhận lại. **Đầu ra:** lập bảng cho hai kiện gồm kết quả quan sát, lý do được phép ghi, bên đang giữ và công việc kế tiếp; chỉ ra có hay không căn cứ ghi người gửi từ chối.

2. **Phục dựng nhật ký đến muộn và quét trùng.** Với kiện `B2-A`, sự kiện `E2-FAIL` của `LGH-B2-01` xảy ra 10:00, đồng bộ 13:00; `E2-IN` là kho thực nhận lúc 11:00, đồng bộ 11:05; cùng nguồn gửi lại nguyên `E2-IN` lúc 13:10. Các mốc thiết bị đã được xác minh đúng, chứng từ liên kết đầy đủ và không có bàn giao nào sau đó. **Đầu ra:** viết thứ tự sự kiện nghiệp vụ, số lần nhập tồn hợp lệ, bên đang giữ lúc 13:10; đưa ra hai tiêu chí Given–When–Then cho bản tin muộn và bản tin trùng.

3. **Kiểm soát quyết định khi mất kết nối.** `B3-A` và `B3-B` đều do kho giữ. Quyết định `QD-B3-01` chỉ cho đại diện M nhận `B3-A`; kênh đã xác thực và thông tin M đúng. Trước khi xuất, thiết bị mất mạng; bản lưu gần nhất vẫn hiện quyết định còn hiệu lực. Chính sách của bài yêu cầu kiểm tra quyết định chưa bị thu hồi ngay trước xuất và cho phép quản lý trực xác nhận thay thế qua kênh dự phòng có ghi nhật ký. M yêu cầu lấy cả hai kiện nhưng quản lý chưa xác nhận được hiệu lực. **Đầu ra:** nêu quyết định xuất cho từng kiện ở thời điểm này, dữ liệu cần bổ sung và điều kiện tối thiểu để xuất `B3-A` sau đó. Không tự tạo một ủy quyền mới cho `B3-B`.

4. **Đối soát tiền khi hoàn một phần.** `VD-B4` có ba kiện, COD phân bổ được chấp thuận lần lượt `B4-A` 450.000 đồng, `B4-B` 250.000 đồng, `B4-C` 200.000 đồng. Chỉ `B4-A` đã giao chiều đi, POD hợp lệ và thực thu 450.000 đồng qua giao dịch `TH-B4-01`; dòng thu này gửi lại hai lần cùng mã. Hai kiện còn lại chưa thu COD, đều phải hoàn; `B4-B` đã trả hợp lệ, `B4-C` bị người gửi từ chối và kho đã nhận lại. Chứng từ nộp COD là 430.000 đồng. Phí hoàn của `B4-B` được xác nhận 15.000 đồng nhưng chưa thanh toán, khoản phí 25.000 đồng của `B4-C` đang tranh chấp; không có thỏa thuận bù trừ. **Đầu ra:** tính thực thu, thiếu nộp, COD dự kiến của phần chưa giao; tách hai khoản phí và ghi kết quả tổng hợp hàng hoàn, tài chính.

5. **Thiết kế bộ nghiệm thu cho hồ sơ quá hạn.** `VD-B5` có `B5-A`, `B5-B`, kho đã nhận đủ; mỗi kiện có vị trí và người giữ rõ. Hồ sơ liên hệ đã quá hạn hành động nội bộ, đầu mối vẫn chưa phản hồi; chính sách bài chỉ cho phép chuyển cấp, không tự phát sinh phương án xử lý hàng. Sau đó có ủy quyền hợp lệ chỉ cho `B5-A`, đại diện đã nhận đúng kiện và có POD. `B5-B` còn tại kho, chưa có phương án; tài chính xác nhận không phát sinh thực thu COD và không có phí mở trong ca này. **Đầu ra:** lập bảng kết quả cuối theo kiện và vận đơn, viết bốn tiêu chí Given–When–Then phủ quá hạn, ủy quyền một phần, bàn giao thực tế và điều kiện đóng hồ sơ tổng; chỉ định vai trò phụ trách phần còn mở và bằng chứng cần xem khi nghiệm thu.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:**

   | Kiện | Kết quả và lý do | Bên giữ sau cùng | Công việc kế tiếp |
   |---|---|---|---|
   | `B1-A` | Chưa bàn giao được ở `LGH-B1-01` vì người tiếp xúc không có quyền nhận | Kho, theo biên bản nhận lại | Liên hệ đúng đầu mối, xác thực người nhận hoặc phương án giao lại |
   | `B1-B` | Không liên hệ được trong lần thử; chưa có lần mang đi giao hoàn | Kho, theo tiếp nhận đã có | Theo lịch/kênh được phép, giao đầu mối hồ sơ theo dõi |

   Không kiện nào có căn cứ xác nhận **chủ thể gửi hàng từ chối**: bảo vệ không có thẩm quyền, còn im lặng không phải ý chí từ chối. Không tạo lần giao cho `B1-B` để hợp thức hóa lý do.

2. **Bài 2:** Thứ tự nghiệp vụ là `E2-FAIL` lúc 10:00 rồi `E2-IN` lúc 11:00. `E2-IN` chỉ làm tăng tồn kho **một lần**; lúc 13:10 kho vẫn giữ một kiện `B2-A`. Bản gửi lại chỉ là một lần tiếp nhận dữ liệu nữa, không phải một lần nhập kho mới.

   - **Tiêu chí bản tin muộn:** Given kho đã thực nhận theo `E2-IN`, When nhận `E2-FAIL` của lần giao trước lúc 13:00, Then bổ sung lịch sử thất bại đúng lần giao nhưng không lùi trách nhiệm khỏi kho. Chuỗi bàn giao thực tế đã chứng minh kho tiếp nhận sau lần giao.
   - **Tiêu chí bản tin trùng:** Given `E2-IN` đã được chấp nhận, When cùng nguồn gửi lại đúng mã sự kiện lúc 13:10, Then không tạo thêm tồn, lần bàn giao hay phí; ghi nhận xử lý trùng để tra soát. Mã ổn định giúp nhận biết đây không phải một lần nhập thật mới.

3. **Bài 3:** Chưa xuất **cả hai kiện** ở thời điểm được hỏi. `B3-A` đúng phạm vi nhưng chưa chứng minh quyết định còn hiệu lực ngay trước xuất; `B3-B` không có quyền nhận trong quyết định này. Bản lưu cũ không thay kiểm tra bắt buộc.

   Với `B3-A`, quản lý trực có thể dùng đúng kênh dự phòng đã được phép để xác nhận hiệu lực hiện tại; lưu người xác nhận, thời điểm, tham chiếu `QD-B3-01`, mã kiện và kết quả kiểm tra thu hồi. Chỉ xuất khi xác nhận còn hiệu lực, kiểm tra M và mã kiện khớp, có phiếu xuất và bằng chứng bàn giao theo quy trình; dữ liệu ngoại tuyến phải được lưu, đồng bộ và đối chiếu sau đó. Nếu vẫn không xác minh được thì tiếp tục giữ hàng và giao việc xử lý. `B3-B` tiếp tục ở kho cho đến khi có căn cứ riêng đúng thẩm quyền, không mở rộng quyền nhận từ lời yêu cầu của M.

4. **Bài 4:** Thực thu hợp lệ là **450.000 đồng**, không phải 1.350.000 đồng, vì chỉ có một giao dịch `TH-B4-01`. Thiếu nộp là **450.000 − 430.000 = 20.000 đồng**. COD dự kiến của phần chưa giao là **250.000 + 200.000 = 450.000 đồng**; đây không phải khoản đã thu rồi bị thiếu.

   Phí `B4-B` là **15.000 đồng đã xác nhận, chưa thanh toán**; phí `B4-C` là **25.000 đồng tranh chấp**, chưa chuyển thành khoản đã được chấp nhận. Không trừ 15.000 đồng vào khoản thiếu nộp 20.000 đồng. Tập phải hoàn gồm `B4-B`, `B4-C`: một kiện đã trả, một kiện kho còn giữ nên kết quả hoàn một phần. Bàn giao vật lý của `B4-B` đã xong, nhưng tổng vẫn mở vì `B4-C`, phí và COD chưa giải quyết; POD không thay chứng từ thanh toán phí.

5. **Bài 5:**

   | Phạm vi | Kết quả cuối | Căn cứ / trách nhiệm tiếp theo |
   |---|---|---|
   | `B5-A` | Đã bàn giao hoàn hợp lệ | Ủy quyền đúng kiện, kiểm tra người nhận, phiếu xuất và POD |
   | `B5-B` | Kho giữ, chờ phương án | Biên bản nhập/vị trí còn hiệu lực; kho tiếp tục kiểm kê, đầu mối hồ sơ nhận việc chuyển cấp |
   | Tập hoàn `VD-B5` | 2 kiện phải hoàn, 1 đã giao, 1 còn lại | Hoàn một phần; chưa đóng hồ sơ tổng |
   | Tài chính ca này | Không phát sinh thực thu COD, không có phí mở | Xác nhận đối soát; không tạo bút toán hoàn tiền giả |

   Bốn tiêu chí nghiệm thu:
   - **Quá hạn:** Given hồ sơ hết hạn hành động và chưa có hướng dẫn, When xử lý quá hạn, Then tạo công việc chuyển cấp có người nhận và hạn mới, vẫn giữ `B5-A`, `B5-B` trong tồn cho đến bàn giao hợp lệ; quá hạn không phải phê duyệt xử lý hàng.
   - **Ủy quyền một phần:** Given ủy quyền chỉ có `B5-A`, When chuẩn bị lệnh xuất, Then lệnh chỉ chứa `B5-A`, không kéo theo `B5-B`; kiểm tra danh sách mã kiện thay vì chỉ số đếm.
   - **Bàn giao thực tế:** Given `B5-A` xuất theo quyết định hợp lệ, When người nhận đã xác thực nhận đúng kiện và POD được xác nhận, Then kết thúc trách nhiệm giữ của kho với riêng `B5-A`, lưu liên kết phiếu xuất/POD; tạo lệnh chưa chứng minh đã giao.
   - **Đóng tổng:** Given `B5-B` vẫn trong kho dù tài chính đã rõ, When yêu cầu đóng hồ sơ hoàn tất toàn bộ, Then chặn và hiển thị kiện chưa có kết quả cuối; chỉ xét đóng khi mọi kiện đủ căn cứ và các phần việc còn lại đã được giải quyết hoặc chuyển trách nhiệm có xác nhận theo quy tắc được duyệt.

   Đầu mối hồ sơ theo dõi liên hệ và hạn; quản lý vận hành được phân quyền nhận chuyển cấp để quyết định trong thẩm quyền. Kho vẫn chịu trách nhiệm vật lý với `B5-B`. Nghiệm thu cần nhật ký liên hệ, tham chiếu chính sách/hạn, công việc chuyển cấp, ủy quyền, nhật ký quét, bảng kê xuất, POD và xác nhận đối soát. Mỗi chứng từ chứng minh một điều kiện riêng, không dùng POD của `B5-A` để đóng nghĩa vụ của `B5-B`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chữ ký trên biên bản từ chối không được tự coi là POD giao hoàn thành công?
2. Mã vận đơn có thể thay hoàn toàn mã kiện và mã lần giao hoàn trong hồ sơ ngoại lệ không? Vì sao?
3. Bằng chứng nào giúp phân biệt một bản tin gửi lại với một lần kho nhận kiện mới thật sự?
4. Nếu mọi kiện đã bàn giao hợp lệ nhưng còn tranh chấp phí, nên báo cáo “đã hoàn tất” như thế nào để không che nghĩa vụ còn mở?
5. Vì sao cần giữ cả thời điểm sự kiện thực tế và thời điểm hệ thống nhận dữ liệu? Có được luôn chọn thời điểm thực tế lớn nhất để quyết định bên giữ hàng không?
6. Một khách hàng trả lời qua số điện thoại mới, đề nghị đổi điểm trả nhưng chưa xác thực được. Hồ sơ được cập nhật gì và bước nào phải bị chặn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chữ ký đó xác nhận **nội dung từ chối**, không chứng minh người gửi đã nhận hàng. Phải đọc loại chứng từ, nội dung, đúng kiện và diễn biến bàn giao; nếu không có thực nhận hợp lệ thì trách nhiệm vẫn ở bên đang giữ.
2. Không. Một vận đơn có thể có nhiều kiện, mỗi kiện có thể tham gia nhiều lần giao với kết quả khác nhau. Mã kiện xác định vật thể và tồn; mã lần giao xác định lần tác nghiệp, giúp không gộp thất bại cũ với thành công mới hoặc đóng nhầm các kiện chưa trả.
3. Đối chiếu nguồn, mã sự kiện ổn định, mã lần giao, chứng từ và chuỗi bàn giao thực tế. Cùng nguồn gửi lại cùng sự kiện thì chỉ tác động một lần; một lần nhận mới có sự kiện/chứng từ nghiệp vụ mới phù hợp. Chỉ trùng mã kiện và loại quét không đủ để loại bỏ sự kiện mới thật.
4. Ghi “đã hoàn tất bàn giao vật lý”, đồng thời hiển thị rõ phí đang tranh chấp, đầu mối và việc tiếp theo. Không ghi hồ sơ “hoàn tất toàn bộ” nếu điều kiện tổng chưa đạt; nếu tách việc sang hồ sơ khác phải có liên kết và bên nhận trách nhiệm xác nhận, không làm nghĩa vụ biến mất.
5. Hai thời điểm giúp phát hiện độ trễ đồng bộ và dựng lại diễn biến thay vì để bản tin đến sau thắng. Không chỉ chọn thời điểm thực tế lớn nhất: đồng hồ có thể sai, chứng từ có thể mâu thuẫn hoặc không thuộc đúng lần giao. Cần kiểm tra nguồn, liên kết và chuỗi bàn giao; chưa đủ bằng chứng thì giao xác minh thay vì đổi bên giữ.
6. Có thể ghi yêu cầu chờ xác minh, kênh nhận, thời điểm và công việc kiểm tra với người có quyền qua kênh được chấp thuận. Phải chặn thay đổi địa chỉ có hiệu lực và xuất/giao đến điểm mới trước khi xác thực, duyệt phạm vi và điều kiện chi phí/trách nhiệm cần thiết. Một tin nhắn mới không tự tạo quyền định đoạt hàng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện chưa trả được có mã kiện, vận đơn liên kết, bên giữ và vị trí hoặc chặng đang giữ được chứng minh bằng bàn giao gần nhất.
- [ ] Mỗi kết quả lần giao chỉ áp cho tập kiện thực sự mang đi; kiện chưa giao không bị gán lý do từ chối hoặc sinh lần giao giả.
- [ ] Mã lý do phân biệt từ chối có nguồn, người tiếp xúc không có quyền, kênh lỗi và không phản hồi; nội dung tự do không ghi đè bằng chứng.
- [ ] Một sự kiện gửi lại không tạo thêm lần giao, tồn, lần liên hệ hợp lệ hay phí; một lần nhận mới thật không bị loại nhầm vì cùng mã kiện.
- [ ] Bản tin giao thất bại đồng bộ sau biên bản nhập kho không làm lùi trách nhiệm giữ hàng; ca mâu thuẫn có người phụ trách xác minh.
- [ ] Dữ liệu ngoại tuyến phân biệt chờ đồng bộ/đã chấp nhận; kiểm tra hiệu lực quyết định trước xuất vẫn được đáp ứng qua cơ chế đã duyệt hoặc thao tác bị giữ lại.
- [ ] Phương án xuất có người duyệt đúng thẩm quyền, đúng danh sách mã kiện, người nhận và hiệu lực; lệnh bị thu hồi hoặc vượt ủy quyền không thực hiện được.
- [ ] POD giao thành công, biên bản từ chối và POD có bảo lưu được diễn giải đúng; bàn giao không tự đóng tranh chấp tình trạng.
- [ ] Tổng vận đơn đối chiếu tập mã kiện phải hoàn với tập đã kết thúc và tập còn xử lý, không tính kiện đã giao chiều đi vào mẫu số hoàn.
- [ ] Bảng kê COD loại giao dịch trùng và đối chiếu thực thu với đã nộp; COD dự kiến của hàng chưa giao, phí xác nhận và phí tranh chấp có cột riêng.
- [ ] Quá hạn tạo việc chuyển cấp có người nhận, hạn và tham chiếu phiên bản chính sách; không tự xóa tồn hoặc phát lệnh định đoạt hàng từ sự im lặng.
- [ ] Yêu cầu đóng hồ sơ tổng bị chặn khi còn kiện hoặc nghĩa vụ mở chưa được xử lý/chuyển trách nhiệm có xác nhận; báo cáo nêu rõ phần vật lý, tài chính và tranh chấp.

## Tài liệu tham khảo

1. [Luật Bưu chính số 49/2010/QH12 – Cổng thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/default.aspx?docid=96053&pageid=27160). Tra cứu Điều 17 về bưu gửi không phát được, chuyển hoàn, không hoàn trả được và không có người nhận; khi đặc tả dịch vụ thuộc phạm vi bưu chính, phải kiểm tra hiệu lực văn bản liên quan và căn cứ áp dụng với bộ phận phụ trách, không lấy số lần gọi nội bộ thay điều kiện pháp lý.
2. [UPU – Acts of the Union, mục Convention Manual](https://www.upu.int/en/Universal-Postal-Union/About-UPU/Acts). Điểm tra cứu chính thức Công ước, quy định và các bản cập nhật để đối chiếu nghiệp vụ bưu gửi không phát được/chuyển hoàn trong dịch vụ bưu chính quốc tế; không mặc nhiên áp dụng mọi điều khoản UPU cho mọi hợp đồng logistics nội địa.
3. [GS1 – EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.0/). Tra cứu mục 7.4.1 về dữ liệu sự kiện, thời điểm xảy ra `eventTime`, thời điểm ghi nhận `recordTime` và khai báo sửa sai; dùng để tham khảo thiết kế nhật ký bàn giao, không suy ra chỉ một lần quét là đủ chứng minh người gửi đã nhận hàng.
