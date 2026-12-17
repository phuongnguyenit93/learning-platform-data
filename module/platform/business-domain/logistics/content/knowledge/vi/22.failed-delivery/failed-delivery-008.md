# Quyết định giao lại, chuyển điểm giữ hay đề nghị chuyển hoàn

> **Trọng tâm bài học:** Chọn giao lại, chuyển điểm giữ hay đề nghị chuyển hoàn trên đúng phần hàng chưa giao, dựa vào bằng chứng và thẩm quyền đã xác minh. **Nguyên tắc cốt lõi:** Quyết định xử lý không thay thế bàn giao vật lý hay kết quả thu tiền; mỗi bước phải giữ được dấu vết về kiện, nhiệm vụ còn hiệu lực và bên chịu trách nhiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định phạm vi xử lý sau giao thất bại.
2. Lập bảng quyết định có thứ tự ưu tiên để chọn giao lại, chuyển điểm giữ hoặc đề nghị chuyển hoàn theo điều kiện dịch vụ.
3. Đặc tả riêng phương án xử lý, giai đoạn phê duyệt và trách nhiệm giữ hàng bằng sự kiện có bằng chứng.
4. Kiểm chứng quy tắc chống quét trùng, cập nhật sai thứ tự và đổi phương án khi thiết bị mất kết nối.
5. Tính COD còn phải thu theo phần hàng và tách khoản lệch đối soát khỏi nhiệm vụ giao tiếp theo.
6. Viết tiêu chí nghiệm thu cho luồng bình thường và các ngoại lệ trước khi bàn giao đặc tả cho vận hành.

Một lần giao thất bại chỉ xác nhận rằng một lần tiếp cận người nhận chưa hoàn tất việc giao. Nó chưa đủ để kết luận kiện phải hoàn, chưa chứng minh kiện đang ở kho và cũng không cho phép tự đổi địa chỉ giao. Sau thất bại, đơn vị vận hành phải chọn bước tiếp theo cho đúng kiện, đúng thẩm quyền, trong khi vẫn biết ai đang giữ hàng và còn khoản thu hộ nào chưa phát sinh.

Bài này tập trung vào cách phân tích ba hướng xử lý: **giao lại**, **chuyển điểm giữ để chờ nhận hoặc chờ quyết định**, và **đề nghị chuyển hoàn**. Các mã, số tiền và ngưỡng dưới đây là dữ liệu minh họa cho hàng hóa thông thường, không phải quy định chung của mọi hãng vận chuyển. Khi áp dụng thực tế, BA cần xác nhận chính sách theo dịch vụ, hợp đồng và địa bàn.

## 1. Chốt đối tượng trước khi chốt hướng xử lý

Trong giao nhận, bốn đối tượng thường bị gộp vào một nhãn “đơn” nhưng có vòng đời khác nhau:

| Đối tượng | Ý nghĩa trong quyết định sau giao thất bại | Ví dụ |
|---|---|---|
| Đơn hàng | Cam kết mua bán của bên bán và người mua; có thể chứa nhiều mặt hàng, kiện và lượt vận chuyển | `DH-108` gồm hai phần hàng |
| Kiện hàng | Đơn vị vật lý được quét mã, giữ tại một vị trí và bàn giao trách nhiệm | `K-108-A`, `K-108-B` |
| Vận đơn | Hồ sơ vận chuyển theo dịch vụ; trong mô hình minh họa, một vận đơn đi có thể quản lý nhiều kiện | `VD-108-DI` liên kết hai kiện |
| Lần giao | Một lần thực hiện nhiệm vụ giao cho một hoặc nhiều kiện cụ thể, có kết quả và bằng chứng riêng | `LG-108-B-01` của kiện B |

Tùy hệ thống, một vận đơn có thể chỉ có một kiện. Không lấy mô hình nhiều kiện của ví dụ làm điều kiện mặc định. Điều cần giữ là quan hệ định danh rõ ràng và khả năng quyết định trên phạm vi hàng thực sự chưa giao.

**Ví dụ xuyên suốt:** Đơn hàng `DH-108` có tổng COD 720.000 đồng, được phân bổ theo thỏa thuận thành kiện A: 420.000 đồng và kiện B: 300.000 đồng. Dịch vụ cho phép giao một phần và thu riêng theo phân bổ đó. Kiện A đã giao thành công, có bằng chứng giao hàng, số tiền thực thu là 420.000 đồng. Kiện B giao lần đầu không thành công, chưa thu tiền.

Quyết định sau thất bại chỉ áp dụng cho **kiện B**. Không được:

- Chuyển hoàn cả hai kiện vì trạng thái tổng của vận đơn còn “chưa hoàn tất”.
- Tạo nhiệm vụ giao lại kiện A đã giao thành công.
- Tiếp tục yêu cầu thu 720.000 đồng khi giao lại hoặc nhận tại điểm giữ kiện B.
- Ghi rằng đã thu thêm 300.000 đồng chỉ vì có lịch hẹn giao lại.

BA cần hỏi ngay: “Một quyết định bao phủ những mã kiện nào?” thay vì chỉ hỏi “Đơn này xử lý thế nào?”.

## 2. Ba hướng xử lý khác nhau ở cam kết và trách nhiệm

### 2.1. Giao lại

Giao lại là mở một nhiệm vụ giao mới cho phần hàng chưa giao, theo điều kiện đã được xác nhận. Đây không phải thao tác đổi kết quả của lần giao trước từ thất bại thành đang giao.

Điều kiện thường cần kiểm tra gồm:

- Kiện chưa giao thành công, chưa bàn giao cho luồng hoàn và không có nhiệm vụ giao khác đang hiệu lực.
- Lý do thất bại có khả năng khắc phục: người nhận hẹn lại, địa chỉ thiếu đã được xác minh, hoặc lần trước có trở ngại vận hành đã hết.
- Còn quyền giao lại theo chính sách và thời hạn của dịch vụ.
- Có địa chỉ, khung giờ hoặc chỉ dẫn đủ rõ để tổ chức tuyến; thay đổi ngoài phạm vi cho phép phải được duyệt riêng.
- Bộ phận giao nhận có khả năng nhận nhiệm vụ, hoặc lịch dự kiến được ghi nhận trung thực là chưa xác nhận.
- COD còn phải thu và người chịu phí phát sinh, nếu có, đã rõ theo thỏa thuận.

Khi chấp nhận giao lại, hệ thống tạo mã lần giao mới, giữ nguyên kết quả và bằng chứng của lần thất bại cũ. “Đã hẹn giao lại” không đồng nghĩa “đã xuất kho” hay “đang trên tuyến giao”.

### 2.2. Chuyển điểm giữ

Chuyển điểm giữ là đưa kiện đến một điểm có trách nhiệm quản lý hàng trong thời gian chờ. Mục đích có thể là chờ người nhận đến lấy hoặc chờ bên có thẩm quyền quyết định bước tiếp theo.

Cần phân biệt hai tình huống:

1. **Giữ nội bộ tại kho/bưu cục:** hàng được đưa về nơi quản lý sau ca giao, chưa có nghĩa người nhận được phép đến lấy.
2. **Chuyển sang điểm nhận hàng:** thay đổi cách hoàn tất giao hàng sang người nhận đến nhận tại điểm đủ điều kiện.

Một điểm giữ phù hợp cần có năng lực nhận loại hàng đó, khả năng kiểm soát tồn, thời gian giữ được xác nhận và phương thức thu COD nếu cho phép người nhận tới lấy. Trường hợp chuyển điểm nhận còn cần căn cứ xác nhận của người có quyền yêu cầu và điều kiện nhận hàng theo dịch vụ.

Hai mốc phải tách riêng:

- **Đã chọn điểm giữ:** quyết định và điểm đích đã được ghi nhận.
- **Đã nhận tại điểm giữ:** điểm đích đã kiểm đếm, quét nhận và chấp nhận trách nhiệm.

Trong khoảng giữa hai mốc, hàng vẫn có thể nằm trên xe hoặc ở nơi bàn giao trước đó. Không được hiển thị “sẵn sàng nhận tại điểm” chỉ dựa vào quyết định điều chuyển.

### 2.3. Đề nghị chuyển hoàn

Đề nghị chuyển hoàn là lập yêu cầu xem xét đưa phần hàng chưa giao về bên gửi hoặc điểm hoàn được chỉ định. Nó khác với quyết định cho phép hoàn và càng khác với việc hàng đã di chuyển trên tuyến hoàn.

Các căn cứ minh họa gồm: người nhận từ chối nhận, không thể hoàn thiện địa chỉ, hết khả năng giao lại theo chính sách, hết hạn giữ mà chưa nhận, hoặc bên gửi có yêu cầu hợp lệ. Căn cứ cần được đối chiếu với hợp đồng và quyền quyết định, không chỉ với lựa chọn lý do trên ứng dụng.

Một chuỗi xử lý có thể là:

> Đề nghị hoàn → chờ duyệt → được duyệt → khóa nhiệm vụ giao còn mở → tạo lệnh/vận đơn hoàn → bàn giao vật lý vào luồng hoàn.

Đây là các mốc khác nhau. Nếu bên gửi chưa phê duyệt trong một dịch vụ yêu cầu phê duyệt, kiện phải ở trạng thái chờ xử lý với vị trí và người giữ rõ ràng. Không đánh dấu “đang hoàn” để làm sạch danh sách hàng tồn.

## 3. Hồ sơ quyết định tối thiểu

Quyết định cần dựa trên dữ kiện có thể truy lại, không dựa riêng vào một mã lý do thất bại.

| Nhóm thông tin | Dữ liệu cần có | Tác dụng nghiệp vụ |
|---|---|---|
| Định danh và phạm vi | Đơn hàng, vận đơn, danh sách kiện, mã lần giao thất bại | Tránh quyết định nhầm phần hàng đã giao |
| Tình trạng vật lý | Người/đơn vị giữ hiện tại, vị trí có căn cứ, tình trạng bao bì, số lượng | Biết có thể bàn giao và tổ chức bước tiếp theo hay không |
| Diễn biến lần giao | Thời điểm thực hiện, kết quả, lý do, bằng chứng liên hệ hoặc bằng chứng tiếp cận phù hợp | Xác định có phải lần giao hợp lệ và lý do có thể khắc phục |
| Mong muốn đã xác minh | Ai yêu cầu, yêu cầu gì, thời điểm, kênh và căn cứ xác minh | Phân biệt yêu cầu của người nhận với ghi chú chưa kiểm chứng |
| Ràng buộc dịch vụ | Số lần giao tính phí/tính quyền còn lại, hạn xử lý, vùng phục vụ, quyền đổi điểm | Loại phương án không đủ điều kiện |
| Khả năng thực hiện | Tuyến giao khả dụng, điểm giữ có thể nhận, hạn nhận/giữ, người nhận bàn giao | Tránh chọn phương án không thể tổ chức |
| Tiền và phí | COD còn phải thu theo kiện, tiền đã thực thu, phí phát sinh và bên chịu phí | Không thu trùng hoặc đẩy khoản lệch sang lần giao sau |
| Thẩm quyền và lịch sử | Người đề xuất, người duyệt nếu cần, phiên bản chính sách, quyết định trước | Giải quyết thay đổi và tranh chấp |

Không phải bằng chứng nào cũng phải là ảnh. Mỗi lý do cần có loại bằng chứng tương ứng, phù hợp với quy trình và mức dữ liệu cần thiết. Ảnh kiện tại kho không tự chứng minh người nhận đã từ chối; ghi chú “khách đồng ý” không thay được xác nhận hợp lệ nếu chính sách yêu cầu có xác nhận.

Nếu vị trí thực tế, người giữ hoặc số kiện bàn giao chưa rõ, BA nên mô hình hóa một **ngoại lệ cần xác minh**. Không ép chọn một trong ba phương án chỉ để màn hình có giá trị cuối cùng. Vẫn phải có chủ xử lý và hạn xử lý ngoại lệ.

## 4. Lập bảng quyết định có thứ tự ưu tiên

Bảng sau minh họa thứ tự kiểm tra, không thay thế chính sách từng dịch vụ. Các dòng được xét từ trên xuống; gặp điều kiện chặn thì xử lý điều kiện chặn trước.

| Ưu tiên | Dữ kiện đã xác minh | Kết quả nghiệp vụ |
|---|---|---|
| 1 | Kiện đã giao thành công hoặc đã bàn giao vào luồng hoàn | Không mở luồng giao lại/giữ mới theo thao tác thường; chuyển xử lý xung đột nếu có yêu cầu khác |
| 2 | Không rõ ai giữ hàng, thiếu kiện, hư hỏng hoặc chứng cứ mâu thuẫn | Lập ngoại lệ, giao người xác minh; bảo toàn trạng thái thực tế cuối cùng đã xác nhận |
| 3 | Người nhận yêu cầu nhận tại điểm; điểm đủ điều kiện; chính sách và quyền yêu cầu cho phép | Chọn chuyển điểm giữ để nhận tại điểm; chỉ công bố sẵn sàng nhận sau khi điểm nhận hàng thực tế |
| 4 | Có hẹn giao lại khả thi, còn quyền giao, chưa có quyết định độc quyền khác | Chấp nhận kế hoạch giao lại; chỉ tạo lần giao mới khi đủ điều kiện tổ chức |
| 5 | Cần chờ liên hệ/xác minh/duyệt và có điểm giữ nội bộ phù hợp | Giữ chờ có hạn, ghi rõ người xử lý và mốc rà soát |
| 6 | Có căn cứ hoàn theo chính sách, như từ chối đã xác minh hoặc hết hạn giữ | Lập đề nghị chuyển hoàn, gửi đúng vai trò phê duyệt |
| 7 | Không có phương án nào đủ điều kiện hoặc nhiều yêu cầu hợp lệ xung đột | Chuyển điều phối có thẩm quyền, không tự chọn ngẫu nhiên |

Cần bổ sung quy tắc phân xử nếu đồng thời có nhiều phương án hợp lệ. Ví dụ, người nhận hẹn giao lại nhưng bên gửi có yêu cầu hoàn: không lấy “yêu cầu đến sau thắng” làm quy tắc chung. BA cần làm rõ quyền thay đổi của mỗi bên, thời điểm còn được đổi và việc hoàn đã thực hiện tới bước nào.

Số lần giao cũng không được suy ra từ số bản ghi “thất bại”. Phải xác định:

- Thế nào là một lần giao được công nhận theo dịch vụ?
- Hủy nhiệm vụ trước khi xuất tuyến có tính lần giao không?
- Quét cùng kết quả hai lần có tạo thêm lần giao không?
- Lần giao không thực hiện được do lỗi tổ chức có tiêu hao quyền giao của người nhận không?

Ví dụ chính sách học tập có thể cho phép tối đa hai lần giao hợp lệ, nhưng đây là tham số có phiên bản. Nếu chính sách chưa xác định thế nào là “hợp lệ”, một điều kiện `so_lan_that_bai >= 2` vẫn chưa đủ để yêu cầu hoàn.

### Sơ đồ chọn hướng xử lý và xác nhận thực hiện

```mermaid
flowchart TD
    A["Tiếp nhận kết quả giao thất bại theo kiện"] --> B{"Định danh, người giữ và bằng chứng nhất quán?"}
    B -->|Không| X["Mở ngoại lệ, giữ mốc đã xác nhận và giao chủ xử lý"]
    B -->|Có| C{"Có luồng độc quyền đang hiệu lực hoặc kết quả cuối?"}
    C -->|Có| Y["Chặn tạo luồng xung đột, đánh giá lại thẩm quyền đổi"]
    C -->|Không| D{"Yêu cầu nhận tại điểm hợp lệ và điểm đáp ứng?"}
    D -->|Có| E["Duyệt phương án, tạo điều chuyển tới điểm"]
    E --> F{"Điểm đã kiểm đếm và xác nhận nhận kiện?"}
    F -->|Chưa| G["Giữ trách nhiệm ở bên đang giữ đã xác nhận"]
    F -->|Rồi| H["Công bố sẵn sàng nhận, giữ COD còn phải thu"]
    D -->|Không| I{"Có hẹn giao lại khả thi và còn quyền giao?"}
    I -->|Có| J["Tạo lần giao mới khi đủ điều kiện tổ chức"]
    I -->|Không| O{"Cần chờ xác minh hoặc liên hệ và có điểm giữ phù hợp?"}
    O -->|Có| M["Giữ chờ có hạn, giao chủ xử lý và mốc rà soát"]
    O -->|Không| K{"Có căn cứ đề nghị hoàn theo chính sách?"}
    K -->|Có| L["Lập đề nghị hoàn, chờ duyệt và giữ hàng có trách nhiệm"]
    K -->|Chưa| X
    L --> N["Chỉ tổ chức hoàn sau duyệt và kiểm tra xung đột"]
```

Sơ đồ rút gọn bảng quyết định, không thay quy tắc phân quyền hoặc giới hạn dịch vụ. Nhánh giữ chờ chỉ được chọn khi còn việc liên hệ/xác minh phải làm và có điểm phù hợp; nếu đủ căn cứ đề nghị hoàn thì đi theo quyền duyệt, nếu không đủ phương án thì chuyển ngoại lệ có chủ xử lý. Hộp “công bố sẵn sàng nhận” vẫn chưa phải “đã giao cho người nhận”, và hộp “tổ chức hoàn” vẫn cần bàn giao vật lý để xác nhận bước thực hiện.

## 5. Không dùng một trạng thái để mô tả mọi thứ

Một nhãn “chờ xử lý” không cho biết hàng đang ở đâu, đã chọn hướng gì hoặc đã được duyệt chưa. Có thể phân tích theo bốn chiều độc lập nhưng có ràng buộc:

| Chiều | Giá trị minh họa | Câu hỏi được trả lời |
|---|---|---|
| Kết quả lần giao | Thất bại, thành công, hủy chưa thực hiện | Lần giao này kết thúc ra sao? |
| Phương án xử lý còn hiệu lực | Chưa chọn, giao lại, giữ chờ, nhận tại điểm, đề nghị hoàn | Sẽ làm gì tiếp theo? |
| Giai đoạn phê duyệt/thực hiện | Chờ xác nhận, đã duyệt, đã tạo nhiệm vụ, đã hoàn tất, đã hủy | Quyết định đã đi tới đâu? |
| Trách nhiệm vật lý | Nhân viên giao giữ, đang bàn giao, điểm giữ đã nhận, đơn vị hoàn đã nhận | Ai phải giải trình về kiện lúc này? |

Trong ví dụ kiện B, việc chọn nhận tại điểm không sửa kết quả `LG-108-B-01`: lần đó vẫn thất bại. Việc điểm giữ quét nhận không đồng nghĩa người nhận cuối đã nhận hàng. Bằng chứng bàn giao nội bộ và bằng chứng giao hàng cuối cùng là hai loại khác nhau.

Các bất biến BA cần chuyển thành tiêu chí kiểm tra:

1. Một kiện không có hai nhiệm vụ thực hiện xung đột đang hiệu lực, như vừa xuất tuyến giao lại vừa chờ bàn giao hoàn.
2. Không khẳng định điểm đích đang giữ hàng khi chưa có xác nhận nhận hàng hợp lệ.
3. Hàng đã giao thành công không bị đưa lại vào xử lý sau thất bại bằng cập nhật thông thường.
4. Mỗi thay đổi phương án phải lưu dấu ai đổi, căn cứ gì và phương án nào bị thay thế.
5. Không tạo tiền thực thu từ sự kiện hẹn, giữ, yêu cầu hoàn hoặc quét bàn giao nội bộ.
6. Trạng thái tổng của vận đơn không được xóa kết quả ở từng kiện. Với ví dụ, có thể hiển thị “giao một phần, kiện B chờ nhận tại điểm”, không phải “toàn bộ giao thất bại”.

## 6. Từ quyết định đến bàn giao thực tế

### Bước 1: Kết thúc lần giao và xác nhận đầu vào

Nhân viên giao ghi kết quả lần giao, lý do và bằng chứng theo quy trình. Hệ thống kiểm tra mã kiện thuộc nhiệm vụ đó, không có kết quả cuối cùng mâu thuẫn và sự kiện không phải bản lặp. Nếu chưa đồng bộ đủ dữ liệu, cần hiển thị rõ dữ liệu nào còn chờ, tránh tạo cảm giác rằng mọi dữ kiện đã hoàn chỉnh.

### Bước 2: Tiếp nhận yêu cầu và chọn phương án

Bộ phận chăm sóc/điều phối xác minh yêu cầu, đối chiếu điều kiện dịch vụ và ghi quyết định trên danh sách kiện cụ thể. Người chỉ nhập đề xuất không mặc nhiên có quyền duyệt hoàn hoặc miễn phí giao lại.

Một bản quyết định nên có: mã quyết định, mã kiện, lần giao làm căn cứ, phương án, lý do, chủ xử lý, người duyệt nếu cần, thời điểm hiệu lực, phiên bản, hạn cần phản hồi, tác vụ kế tiếp và quyết định bị thay thế nếu có.

### Bước 3: Tổ chức nhiệm vụ tương ứng

- **Giao lại:** phân tuyến, tạo lần giao mới và khóa kế hoạch trước đó theo quy tắc; ghi COD còn phải thu trên nhiệm vụ mới.
- **Chuyển điểm giữ:** xác nhận điểm đích chấp nhận, tạo nhiệm vụ điều chuyển, ghi người giao và người nhận bàn giao. Nếu chỉ giữ nội bộ, không phát thông báo mời người nhận tới lấy.
- **Đề nghị hoàn:** giao yêu cầu cho đúng người duyệt; trong khi chờ, hàng được giữ tại nơi có trách nhiệm rõ. Chỉ sau phê duyệt và các điều kiện còn lại mới tạo luồng hoàn.

Không dùng nút “Lưu” vừa chọn phương án vừa âm thầm xác nhận hàng đã bàn giao. Nếu một thao tác tạo nhiều hồ sơ, phải chỉ rõ thành phần nào thành công và thành phần nào cần xử lý tiếp khi lỗi.

### Bước 4: Ghi nhận bàn giao, tiền và kết quả

Bảng kê bàn giao cần đối chiếu số kiện dự kiến và thực nhận. Nếu xe mang tới hai kiện nhưng điểm chỉ nhận một, chỉ kiện được nhận mới đổi chủ trách nhiệm. Kiện còn lại giữ trạng thái ngoại lệ với bên giao, không đóng cả bảng kê như đã khớp.

Nếu người nhận đến lấy kiện B tại điểm giữ và trả COD 300.000 đồng, phải có lần thực hiện giao tại điểm và bằng chứng giao hàng theo dịch vụ. Số tiền này vào bảng kê COD của người/điểm thực thu. Nó không quay về bảng kê của nhân viên đã giao kiện A hay người từng giao B thất bại.

### Bước 5: Đóng hoặc rà soát quá hạn

Mọi lựa chọn chờ phải có hạn và người chịu trách nhiệm. Hết hạn không mặc nhiên làm hàng biến thành “đã hoàn”; nó tạo căn cứ rà soát hoặc đề nghị hoàn theo chính sách. Nếu được gia hạn, lưu hạn cũ, hạn mới, người có quyền gia hạn và lý do.

## 7. Quét trùng, cập nhật sai thứ tự và mất kết nối

Đây là nơi một quy tắc đúng trên giấy dễ dẫn tới điều chuyển nhầm hàng.

### 7.1. Quét trùng không phải một lần giao mới

Thiết bị có thể gửi lại cùng sự kiện khi mạng không ổn định. Bản gửi lại có cùng định danh sự kiện phải được nhận biết là trùng và không tạo thêm lần giao, yêu cầu hoàn, thông báo nhận hàng hay bút toán thu tiền.

Trường hợp hai sự kiện khác mã nhưng cùng mã lần giao, mã kiện và kết quả, cần kiểm tra trùng nghiệp vụ. Không thể chỉ dựa vào việc mã sự kiện khác nhau để cộng thêm lần thất bại. Ngược lại, không gộp hai lần giao thật chỉ vì chúng cùng diễn ra trong một ngày. Mã lần giao và lịch sử nhiệm vụ là căn cứ cần thiết.

### 7.2. Tách thời điểm phát sinh và thời điểm hệ thống nhận

Giả sử có diễn biến cho kiện B:

| Thời điểm phát sinh | Thời điểm hệ thống nhận | Sự kiện |
|---|---|---|
| 09:10 | 10:00 | Lần giao `LG-108-B-01` thất bại, thiết bị mất mạng nên gửi muộn |
| 09:25 | 09:25 | Điều phối ghi nhận yêu cầu nhận tại điểm đã xác minh; kết quả lần giao đang chờ bằng chứng đồng bộ |
| 09:40 | 09:40 | Sau khi xác nhận trực tiếp với nhân viên giao, phương án chuyển điểm được duyệt, chưa bàn giao vật lý |
| 10:15 | 10:15 | Điểm giữ quét nhận kiện B theo nhiệm vụ điều chuyển |

Sự kiện thất bại đến lúc 10:00 phải bổ sung bằng chứng cho lần giao cũ. Nó không được ghi đè phương án đã duyệt thành “chưa chọn” hoặc tự mở một lần giao lại. Cũng không nên xóa sự kiện gửi muộn vì nó là bằng chứng quan trọng. Nếu nội dung gửi muộn mâu thuẫn với căn cứ đã dùng, mở ngoại lệ cho người có trách nhiệm xử lý.

Trước 10:15, thông tin chính xác là “đã có phương án chuyển điểm, chưa xác nhận điểm giữ đã nhận”. Nếu việc xác nhận trực tiếp ở 09:40 không được quy trình cho phép, hồ sơ phải tiếp tục chờ xác minh thay vì duyệt bằng dữ liệu thiếu.

### 7.3. Chặn quyết định dựa trên bản dữ liệu cũ

Hai nhân viên có thể cùng mở kiện B: một người chọn giao lại, người kia đề nghị hoàn. Khi lưu, cần kiểm tra phiên bản quyết định và điều kiện hiện hành. Người lưu sau không được âm thầm ghi đè người lưu trước; hệ thống trả về dữ kiện vừa thay đổi và yêu cầu đánh giá lại.

Nếu nhiệm vụ đã được tải xuống thiết bị ngoại tuyến rồi bị hủy ở trung tâm, không thể giả định thông điệp hủy đã đến nhân viên. Phải thể hiện tình trạng chưa xác nhận hủy và có cách điều phối liên hệ theo quy trình. Trước khi bàn giao luồng khác, cần chặn xung đột hoặc chuyển xử lý có thẩm quyền; không chỉ đổi màu trạng thái trên màn hình.

## 8. COD: chỉ mang khoản còn phải thu sang phương án mới

Với dữ liệu minh họa:

| Hạng mục | Kiện A | Kiện B | Tổng |
|---|---:|---:|---:|
| COD được phân bổ ban đầu | 420.000 | 300.000 | 720.000 |
| COD đã thực thu sau lần giao đầu | 420.000 | 0 | 420.000 |
| COD còn phải thu nếu hoàn tất giao | 0 | 300.000 | 300.000 |

Lưu ý ba điều:

- Chuyển kiện B sang điểm giữ chỉ chuyển trách nhiệm giữ hàng, không chuyển tiền đã thu ở kiện A thành tiền của điểm giữ.
- Nếu B được hoàn trước khi giao, 300.000 đồng là khoản **không thực thu của phần hàng hoàn**, không phải tiền mặt bị thiếu. Hồ sơ phải phân loại được điều đó khi kết thúc luồng; không để nó mãi là nhiệm vụ thu đang mở.
- Phí giao lại, phí giữ hoặc phí hoàn, nếu có theo thỏa thuận, là khoản riêng. Không tự cộng vào COD của tiền hàng hoặc trừ vào tiền đã thu mà không có quy tắc và căn cứ tương ứng.

**Biến thể độc lập:** nếu bảng kê thu hộ của A chỉ ghi 400.000 đồng trong khi bằng chứng thu xác nhận 420.000 đồng, khoản chênh là 20.000 đồng cần đối soát. Không đưa 20.000 đồng đó vào nhiệm vụ thu của B để “cân tổng”. Hướng xử lý B có thể tiếp tục hoặc bị chặn tùy chính sách, nhưng hồ sơ lệch tiền phải có chủ xử lý riêng, không bị che bởi quyết định giao lại/chuyển điểm/hoàn.

Khi phân tích, cần tách: số tiền phải thu của phần hàng chưa giao, số tiền đã thu, số tiền nhân viên đã nộp và số tiền đã đối soát. Bốn số này không luôn bằng nhau ở cùng một thời điểm.

## 9. Các tình huống cần đưa ra thảo luận với vận hành

| Tình huống | Điểm phải làm rõ | Hướng đặc tả cần tránh |
|---|---|---|
| Người nhận hẹn lại nhưng tuyến ngày đó đầy | Chỉ ghi yêu cầu hay đã cam kết lịch? Ai xác nhận lịch mới? | Hiển thị giờ giao chắc chắn khi chưa có năng lực thực hiện |
| Người nhận muốn lấy tại điểm không thu được COD | Có phương án thanh toán hợp lệ hay phải chọn điểm khác? | Chuyển hàng rồi mới phát hiện không thể hoàn tất thu hộ |
| Hết thời hạn giữ, chưa liên hệ được bên gửi | Ai có quyền xử lý, tiếp tục giữ ở đâu, hạn tiếp theo là gì? | Tự đóng là đã hoàn chỉ vì hết hạn |
| Bên gửi đổi ý sau khi đã duyệt hoàn | Hàng đã bàn giao luồng hoàn chưa? Có quyền hủy và thu hồi nhiệm vụ không? | Dùng cùng thao tác hủy cho cả trước và sau bàn giao |
| Một phần kiện đã giao, phần còn lại bị từ chối | Quyết định và chứng từ hoàn chỉ bao phủ những kiện nào? | Chuyển trạng thái toàn đơn sang hoàn toàn bộ |
| Nhân viên chọn nhầm lý do thất bại | Ai được sửa, sửa bằng sự kiện điều chỉnh nào, có phải xét lại quyết định không? | Xóa lịch sử để số lần giao hoặc căn cứ hoàn thay đổi không dấu vết |
| Điểm giữ từ chối nhận do hết chỗ | Ai còn giữ hàng, chọn điểm khác hay giữ nội bộ, ai cập nhật người nhận? | Đánh dấu điểm giữ đã nhận theo kế hoạch ban đầu |

## 10. Tiêu chí nghiệm thu theo hành vi quan sát được

Các tiêu chí sau cần được cụ thể hóa bằng mã dữ liệu và chính sách đã được duyệt của đơn vị triển khai.

### AC1. Chỉ xử lý phần hàng chưa giao

**Cho trước:** kiện A đã giao thành công và thu 420.000 đồng; kiện B chưa giao, còn COD 300.000 đồng.  
**Khi:** điều phối chọn giao lại cho B.  
**Thì:** chỉ B xuất hiện trong nhiệm vụ mới; kết quả A không đổi; nhiệm vụ mới của B yêu cầu thu 300.000 đồng; lần giao thất bại cũ được giữ nguyên.

### AC2. Không công bố hàng sẵn sàng nhận trước bàn giao

**Cho trước:** yêu cầu nhận tại điểm của B đã được duyệt nhưng điểm chưa quét nhận.  
**Khi:** người dùng xem trạng thái.  
**Thì:** trạng thái cho thấy đang chờ chuyển/nhận tại điểm, không phải sẵn sàng nhận; trách nhiệm vẫn theo bên đang giữ đã được xác nhận. Chỉ sau sự kiện điểm nhận hợp lệ mới mở mốc sẵn sàng nhận và thông báo tương ứng.

### AC3. Đề nghị hoàn chưa phải đang hoàn

**Cho trước:** chính sách yêu cầu bên có thẩm quyền duyệt hoàn.  
**Khi:** điều phối lập đề nghị hoàn cho B.  
**Thì:** B ở giai đoạn chờ duyệt với vị trí giữ rõ ràng; không tự tạo bằng chứng bàn giao hoàn; không làm A bị hoàn; hệ thống biết ai đang chờ phản hồi và hạn xử lý.

### AC4. Không nhân đôi tác động từ sự kiện lặp

**Cho trước:** kết quả thất bại của `LG-108-B-01` đã được tiếp nhận.  
**Khi:** thiết bị gửi lại cùng sự kiện nhiều lần.  
**Thì:** số lần giao được công nhận không tăng, không tạo thêm quyết định/nhiệm vụ hay thông báo; bản gửi lại được nhận biết và truy lại được để hỗ trợ vận hành.

### AC5. Sự kiện cũ không làm lùi phương án mới

**Cho trước:** B đã có quyết định chuyển điểm hợp lệ, phiên bản 3.  
**Khi:** kết quả thất bại của lần giao trước được gửi muộn.  
**Thì:** lịch sử lần giao được bổ sung, phương án phiên bản 3 và trách nhiệm hiện tại không bị ghi đè; nếu bằng chứng mâu thuẫn thì có ngoại lệ, không sửa thầm.

### AC6. Hai người không tạo hai luồng xung đột

**Cho trước:** người thứ nhất đã lưu phương án giao lại và tạo nhiệm vụ hiệu lực.  
**Khi:** người thứ hai lưu đề nghị hoàn từ bản dữ liệu trước thay đổi đó.  
**Thì:** hệ thống không âm thầm ghi đè hoặc tạo luồng hoàn song song; yêu cầu được đánh giá lại trên dữ liệu hiện hành. Nếu cho phép đổi phương án, phải hoàn thành quy trình hủy/thu hồi nhiệm vụ cũ trước mốc bàn giao xung đột.

### AC7. Nhận tại điểm ghi nhận đúng người thu COD

**Cho trước:** B có COD còn phải thu 300.000 đồng và đã được điểm giữ nhận.  
**Khi:** người nhận hoàn tất nhận hàng và trả đủ tiền tại điểm theo quy trình.  
**Thì:** có bằng chứng giao cuối cùng cho B, kết quả thu 300.000 đồng liên kết đúng lần giao tại điểm và bảng kê của điểm thực thu; không có bút toán trùng trên lần giao thất bại hoặc của kiện A.

### AC8. Hết hạn giữ tạo bước xử lý chứ không tạo kết quả giả

**Cho trước:** B chưa được nhận khi hết hạn giữ, không có gia hạn hiệu lực.  
**Khi:** quy trình rà soát đến hạn chạy.  
**Thì:** tạo đúng yêu cầu xử lý theo chính sách, có người phụ trách và hạn phản hồi; B vẫn được ghi nhận ở nơi đang giữ đến khi có bàn giao thật. Chạy lại rà soát không tạo yêu cầu trùng.

## 11. Sản phẩm mẫu: hồ sơ chọn nhận tại điểm cho kiện B

### Bối cảnh và dữ kiện đầu vào

Tiếp tục đúng ví dụ `DH-108`: vận đơn đi `VD-108-DI` gồm A và B; A đã giao, có bằng chứng giao hàng và thực thu 420.000 đồng; B thất bại lần đầu, chưa thu 300.000 đồng. Trong kịch bản mẫu, chính sách minh họa `CS-GN-108-v1` cho phép người nhận yêu cầu nhận tại điểm sau xác minh; điều phối được duyệt thay đổi này nhưng chuyển hoàn vẫn cần phê duyệt riêng. Điểm H có chỗ, có quyền giao cho người nhận và thu COD. Hạn giữ trên hồ sơ minh họa là 17:00 ngày 14/06; đây không phải thời hạn mặc định của hãng. Các mốc dưới đây thuộc cùng ngày 12/06, trừ hạn giữ đã nêu.

| Mốc | Dữ kiện / sự kiện được xác minh | Kết quả lưu, trách nhiệm và tác vụ kế tiếp |
|---|---|---|
| 09:10 | `LG-108-B-01` thất bại, nhân viên NV-07 còn giữ B; thiết bị đang ngoại tuyến | Kết quả phát sinh tại hiện trường; chưa giả định trung tâm đã nhận đủ chứng cứ |
| 09:25 | Người nhận yêu cầu nhận B tại H qua kênh được dịch vụ chấp nhận; H xác nhận đáp ứng | Lập yêu cầu `YC-108-B-01`; phương án còn chờ kiểm chứng đầu vào, chưa mời đến lấy |
| 09:40 | Điều phối xác minh trực tiếp theo quy trình được phép với NV-07 và kiểm tra không có nhiệm vụ xung đột | Duyệt `QD-108-B-03`, tạo nhiệm vụ điều chuyển `DC-108-B-H`; NV-07 vẫn chịu trách nhiệm giữ B |
| 10:00 | Trung tâm nhận sự kiện thất bại phát sinh 09:10, định danh `EV-108-B-01` | Bổ sung bằng chứng cho lần giao cũ, không đặt lại phương án phiên bản 3 |
| 10:15 | H đối chiếu B với bảng kê `BK-108-H`, quét nhận đủ và chấp nhận trách nhiệm | B chuyển sang H giữ; mở sẵn sàng nhận với hạn 17:00 ngày 14/06; chưa ghi tiền thực thu |
| 15:00 | Người nhận được kiểm tra điều kiện nhận hàng, nhận B và trả đủ 300.000 đồng tại H | Tạo lần giao tại điểm `LG-108-B-H-01`, bằng chứng giao cuối `POD-108-B-H` và dòng thu của H; đóng nhiệm vụ nhận tại điểm |

### Sản phẩm đầu ra: hồ sơ quyết định và quy tắc thực hiện

Đây là bộ dữ liệu và quy tắc đủ để kiểm tra một hồ sơ từ đề xuất đến kết thúc, không phải chỉ một lựa chọn trên màn hình.

| Trường hồ sơ `QD-108-B-03` | Giá trị / ràng buộc được chốt |
|---|---|
| Phạm vi | `DH-108`, `VD-108-DI`, chỉ `K-108-B`; lần giao căn cứ `LG-108-B-01` |
| Phương án và phiên bản | Nhận tại điểm H, phiên bản 3, hiệu lực từ 09:40; lưu liên kết bản trước bị thay thế nếu có |
| Căn cứ và quyền duyệt | `YC-108-B-01`, xác nhận khả năng H đáp ứng, hồ sơ xác minh NV-07; điều phối có quyền theo chính sách minh họa `CS-GN-108-v1` |
| Nhiệm vụ hiệu lực | `DC-108-B-H` trước khi H nhận; sau đó nhiệm vụ nhận tại điểm, không đồng thời mở giao lại hoặc bàn giao hoàn |
| Mốc giữ hàng | NV-07 trước 10:15; H từ sự kiện nhận hợp lệ trên `BK-108-H`; mỗi mốc có người xác nhận và thời điểm phát sinh / thời điểm tiếp nhận |
| Hạn và chủ xử lý | Hạn nhận 17:00 ngày 14/06; điều phối theo dõi quá hạn; chỉ khởi động rà soát theo chính sách, không tự kết luận đã hoàn |
| Tiền của B | Phải thu 300.000 đồng; trước 15:00 thực thu bằng 0; từ 15:00 thực thu 300.000 đồng gắn `LG-108-B-H-01` và bảng kê COD của H |
| Phần A | Giữ nguyên kết quả giao thành công, bằng chứng giao và khoản thực thu 420.000 đồng; không đưa A vào bảng kê điều chuyển B |
| Dấu vết | Người đề xuất/duyệt, phiên bản chính sách, sự kiện nguồn, quyết định thay thế, kết quả gửi thông báo và tác vụ lỗi cần xử lý được truy lại |

| Quy tắc kiểm tra | Cho trước / Khi / Thì |
|---|---|
| Mẫu AC-01: chuyển trách nhiệm | **Cho trước** B đang do NV-07 giữ và H chưa xác nhận nhận. **Khi** lưu quyết định nhận tại H. **Thì** không đổi người giữ sang H, không phát thông báo sẵn sàng nhận; chỉ tạo nhiệm vụ điều chuyển. |
| Mẫu AC-02: hoàn tất nhận tại điểm | **Cho trước** H đã nhận B, nhiệm vụ tại điểm còn hiệu lực, COD B là 300.000 đồng. **Khi** giao đúng người nhận theo điều kiện dịch vụ, thu đủ và lưu bằng chứng. **Thì** chỉ B hoàn tất giao, tiền được ghi một lần vào bảng kê của H; A không đổi. |
| Mẫu AC-03: gửi lại dữ liệu | **Cho trước** `EV-108-B-01` đã được tiếp nhận. **Khi** thiết bị gửi lại hoặc sự kiện cũ đến sau phương án phiên bản 3. **Thì** không tăng số lần giao, không đặt lại phương án và không tạo thêm tiền/thông báo; mâu thuẫn thực chất được chuyển ngoại lệ. |
| Mẫu AC-04: quá hạn | **Cho trước** B vẫn ở H lúc hết hạn và chưa có gia hạn hợp lệ. **Khi** rà soát đến hạn. **Thì** tạo đúng một yêu cầu xử lý có chủ phụ trách; nếu cần hoàn thì chờ đúng quyền duyệt, chưa đổi thành đang hoàn. |

**Bốn điểm phân tích thiết kế:**

1. Quyết định gắn với B và lần giao cụ thể để tránh hoàn hoặc giao lại A khi vận đơn tổng vẫn chưa hoàn tất. Khoản 300.000 đồng đi theo phần hàng B, không mang theo toàn bộ COD đơn hàng.
2. Quyết định, bàn giao và giao cuối là ba mốc khác nhau: điều phối duyệt không chứng minh H đang giữ, H quét nhận không chứng minh người nhận đã nhận. Nhờ đó màn hình và thông báo phản ánh điều thực sự đã xảy ra.
3. Lưu phiên bản cùng hai thời điểm của sự kiện giúp tiếp nhận chứng cứ ngoại tuyến mà không làm lùi phương án; kiểm soát hiệu lực nhiệm vụ bảo vệ thao tác ở hiện trường, không chỉ bảo vệ dữ liệu trên màn hình.
4. Lưu thu thực tế theo lần giao tại điểm và bảng kê của bên thu giúp đối soát được trách nhiệm tiền, tách biệt với người từng giao thất bại và người giao A.

**Nhánh ngoại lệ độc lập của mẫu:** Nếu H từ chối B lúc 10:15 vì hết chỗ, không ghi nhận hàng đã ở H và không mời người nhận tới lấy. NV-07 tiếp tục là bên giữ cuối cùng đã xác nhận; điều phối mở ngoại lệ cho `DC-108-B-H`, xác minh vị trí thực tế và chọn điểm thay thế hoặc giữ nội bộ có hạn theo quyền. Chỉ thay phương án khi nhiệm vụ cũ đã được hủy/thu hồi theo quy trình; không phát hành thêm luồng xung đột. Nhánh này thay cho chuỗi nhận thành công từ 10:15, không cộng thêm một lần thu 300.000 đồng vào kết quả mẫu.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|---|
| 1 | Hoàn cả vận đơn vì B thất bại | Gộp đơn hàng với kiện làm A đã giao bị đưa vào chứng từ hoàn hoặc nhiệm vụ mới | Sai: hoàn `VD-108-DI` toàn bộ → Đúng: chọn rõ B, kiểm tra A nằm ngoài phạm vi và giữ nguyên bằng chứng giao A. |
| 2 | Bấm chuyển điểm là hiển thị sẵn sàng nhận | Nhầm phê duyệt kế hoạch với bàn giao khiến người nhận đến khi hàng chưa tới | Sai: lưu phương án là đổi bên giữ → Đúng: chờ quét nhận, kiểm đếm và chấp nhận của H rồi mới đổi trách nhiệm và phát thông báo. |
| 3 | Đếm hai bản gửi thất bại là hai lần giao | Không phân biệt bản tin và nhiệm vụ thực hiện, làm cạn quyền giao hoặc đề nghị hoàn sớm | Sai: đếm số dòng thất bại → Đúng: nhận diện sự kiện trùng, đối chiếu mã lần giao và định nghĩa lần giao hợp lệ của dịch vụ. |
| 4 | Sự kiện ngoại tuyến đến muộn ghi đè phương án mới | Dùng thứ tự hệ thống nhận làm thứ tự nghiệp vụ, làm mất quyết định đã duyệt | Sai: nhận lúc nào áp trạng thái lúc đó → Đúng: gắn sự kiện vào lần giao nguồn, kiểm tra phiên bản, giữ phương án hiện hành và mở ngoại lệ nếu có mâu thuẫn. |
| 5 | Đánh dấu đang hoàn ngay khi tạo đề nghị | Nhầm quyền đề xuất với quyền duyệt, tạo bảng kê hoàn trong khi nhiệm vụ giao còn mở | Sai: đề nghị = đang hoàn → Đúng: chờ duyệt có người giữ rõ, hủy/thu hồi nhiệm vụ xung đột rồi tổ chức bàn giao hoàn. |
| 6 | Thu lại 720.000 đồng hoặc cộng lệch tiền A vào B | Chỉ nhìn tổng COD đơn, trộn nghĩa vụ thu với lệch đối soát khiến người nhận bị thu trùng | Sai: B thu cả đơn hoặc thu thêm 20.000 đồng lệch A → Đúng: B chỉ còn 300.000 đồng; lệch A lập hồ sơ đối soát riêng có chủ xử lý. |
| 7 | Đổi giao lại sang điểm giữ dù thiết bị chưa nhận hủy | Tưởng đổi trạng thái trung tâm đã dừng việc ngoài tuyến, dẫn đến hai nơi cùng chờ hàng | Sai: ghi đè bản cũ rồi cấp luồng mới → Đúng: kiểm tra phiên bản, trạng thái thực hiện, xác nhận thu hồi nhiệm vụ và chặn bàn giao xung đột. |

## Bài thực hành

Các bài 1–3 dùng riêng dữ liệu `DH-108` ở đầu bài và **độc lập với nhau**. Chính sách học tập cho các bài này: tối đa hai lần giao hợp lệ; nhận tại điểm cần yêu cầu đã xác minh; chuyển hoàn cần duyệt; hạn giữ tính từ lúc điểm xác nhận nhận hàng và ghi trực tiếp trên hồ sơ. Không tự suy ra thời hạn cố định khi chưa có dữ liệu. Bài 4 có bộ dữ liệu riêng, không cộng tiền hay lịch sử với `DH-108`.

### Bài 1. Chọn hướng và phân biệt kế hoạch với thực tế

**Đầu vào:** B mới thất bại lần đầu vì người nhận vắng mặt. Người nhận yêu cầu nhận ở H; yêu cầu đã xác minh, H có chỗ và thu được COD. Nhân viên giao vẫn giữ kiện, chưa bàn giao.

**Yêu cầu đầu ra:** Lập một bản quyết định ngắn gồm phạm vi kiện, phương án, căn cứ, người giữ hiện tại, tác vụ tiếp theo và COD; trả lời có được thông báo “B sẵn sàng nhận tại H” chưa. Nêu sự kiện nào sẽ mở quyền phát thông báo đó.

### Bài 2. Đề nghị hoàn và quét trùng

**Đầu vào:** B có hai lần giao hợp lệ thất bại, chưa có yêu cầu nhận tại điểm được xác nhận. Điều phối lập đề nghị hoàn, người có thẩm quyền chưa duyệt. Ứng dụng gửi lại đúng sự kiện kết quả của lần giao thứ hai; B vẫn ở điểm giữ nội bộ đã được xác nhận.

**Yêu cầu đầu ra:** Ghi giai đoạn xử lý B và khả năng đưa B vào bảng kê đang chuyển hoàn; tính số lần giao hợp lệ sau gửi trùng; xác định ảnh hưởng đến A và 420.000 đồng thực thu. Viết một tiêu chí nghiệm thu chống tác động lặp.

### Bài 3. Đổi phương án từ bản dữ liệu cũ khi thiết bị mất mạng

**Đầu vào:** B có quyết định giao lại phiên bản 4 và nhiệm vụ hiệu lực đã tải xuống thiết bị đang mất mạng. Một người khác còn mở phiên bản 3, bấm chuyển điểm giữ; chưa có xác nhận hủy nhiệm vụ phiên bản 4 từ hiện trường.

**Yêu cầu đầu ra:** Viết phản hồi nghiệp vụ khi lưu bản 3; liệt kê ít nhất bốn thông tin/mốc cần kiểm tra để đổi an toàn. Nêu rõ trách nhiệm giữ hàng và cách xử lý trong lúc chưa thu hồi được nhiệm vụ cũ, thay vì chỉ đổi nhãn trên màn hình.

### Bài 4. Thiết kế hồ sơ tổng hợp từ sự kiện và bảng kê

**Đầu vào độc lập:** `DH-209` có `VD-209-DI` gồm A: COD 260.000 đồng, B: COD 140.000 đồng, cho phép giao/thu từng phần. A đã giao, bằng chứng xác nhận thu 260.000 đồng nhưng bảng kê COD mới ghi 250.000 đồng. B do NV-09 giữ, lần giao `LG-209-B-01` thất bại lúc 08:40, chưa thu tiền; sự kiện `EV-209-B-01` chỉ đến trung tâm lúc 09:10. Lúc 09:00, điều phối có quyền đã xác minh thất bại theo kênh dự phòng được phép, xác minh yêu cầu nhận B tại H2 và H2 đáp ứng, duyệt phương án phiên bản 5; không có nhiệm vụ xung đột. H2 quét nhận đủ B theo bảng kê lúc 09:30; chính sự kiện nhận này được gửi lại lúc 09:31. Hạn nhận ghi trên hồ sơ là 17:00 ngày hôm sau; tới 17:00 ngày hôm sau B vẫn chưa được nhận, chưa gia hạn. Dịch vụ yêu cầu duyệt trước khi hoàn.

**Yêu cầu đầu ra:** (a) Lập bảng diễn biến cho các mốc 08:40, 09:00, 09:10, 09:30, 09:31 và hết hạn, nêu phương án, bên giữ đã xác nhận, tác động tiền/thông báo; (b) tính COD còn phải thu của B và lệch tiền cần đối soát của A; (c) viết bốn tiêu chí Cho trước–Khi–Thì phủ sự kiện muộn, quét lặp, quá hạn giữ và tách lệch COD. Không tự kết luận tiền đã nộp hay thất thoát khi đầu vào chỉ cho chênh bảng kê.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Quyết định chỉ bao phủ `K-108-B`, căn cứ `LG-108-B-01`, yêu cầu đã xác minh và khả năng H đáp ứng; chọn nhận tại H, ghi điều phối phụ trách, nhân viên giao vẫn giữ B, tạo nhiệm vụ điều chuyển và hạn xử lý cần được xác nhận theo chính sách. COD còn phải thu là **300.000 đồng**, vì 420.000 đồng của A đã được thu riêng. Chưa được báo sẵn sàng nhận; chỉ sau khi H kiểm đếm, quét nhận và chấp nhận trách nhiệm theo nhiệm vụ hợp lệ mới mở mốc đó. Quyết định không phải bằng chứng hàng đã đến H.

**Bài 2.** B đang **chờ duyệt hoàn**, vẫn tại điểm giữ nội bộ đã xác nhận; chưa được mô tả như đã bàn giao vào luồng hoàn. Số lần giao hợp lệ vẫn là **hai** vì bản gửi lại không phải lần giao mới. A vẫn giao thành công; 420.000 đồng tiếp tục theo luồng đối soát riêng, không đảo/thu lại vì B chưa hoàn tất. Tiêu chí mẫu: **Cho trước** sự kiện lần giao thứ hai đã được nhận và có một đề nghị hoàn chờ duyệt, **Khi** cùng sự kiện được gửi lại, **Thì** không tăng số lần giao, không nhân đề nghị hoàn, không thêm thông báo hay dòng thu tiền; bản trùng truy được về sự kiện nguồn.

**Bài 3.** Từ chối ghi đè từ phiên bản 3, trả dữ kiện phiên bản 4 để đánh giá lại, không âm thầm tạo nhiệm vụ chuyển điểm song song. Cần kiểm tra: (1) nhiệm vụ phiên bản 4 đã thực hiện tới đâu; (2) người/vị trí giữ B có căn cứ; (3) quyền và điều kiện hủy/đổi; (4) lệnh hủy đã được thiết bị/nhân viên xác nhận chưa; (5) đã có bàn giao nào xảy ra chưa. Trong lúc mất mạng, tiếp tục ghi nhận người giữ cuối cùng đã xác nhận và giao điều phối xử lý xung đột, liên hệ theo quy trình; không suy ra nhân viên đã dừng chỉ vì trung tâm lưu hủy. Chỉ cho luồng mới hiệu lực khi điều kiện hủy/thu hồi và ngăn bàn giao xung đột đã đáp ứng.

**Bài 4.** Bảng kết quả cần phân biệt lịch sử sự kiện với mức dữ liệu trung tâm đã biết:

| Mốc | Phương án / trách nhiệm | Tiền và thông báo |
|---|---|---|
| 08:40 | Lần giao thất bại tại hiện trường; NV-09 giữ B; trung tâm chưa nhận sự kiện này | B thực thu 0; không thông báo sẵn sàng nhận |
| 09:00 | Phương án nhận H2 phiên bản 5 được duyệt bằng căn cứ dự phòng hợp lệ; NV-09 vẫn giữ | B còn phải thu 140.000 đồng; chỉ tổ chức điều chuyển, chưa mời nhận |
| 09:10 | Bổ sung sự kiện cho `LG-209-B-01`, giữ phương án phiên bản 5 và trách nhiệm NV-09 | Không thu tiền, không tạo lần giao lại hoặc thông báo nhận tại điểm |
| 09:30 | H2 nhận đủ theo bảng kê, chuyển trách nhiệm giữ sang H2 | Mở sẵn sàng nhận và thông báo một lần theo quy trình; thực thu B vẫn 0 |
| 09:31 | Bản gửi lặp liên kết sự kiện 09:30, không tạo lần nhận mới | Không lặp thông báo và không tạo dòng thu |
| Hết hạn | B còn ở H2, tạo rà soát/đề nghị xử lý theo chính sách có chủ phụ trách; nếu đề nghị hoàn thì chờ duyệt | Không kết luận đã hoàn, không tạo tiền thu hoặc xóa nghĩa vụ thu chỉ do hết hạn |

B còn phải thu **140.000 đồng nếu hoàn tất giao**. A có **10.000 đồng chênh giữa bằng chứng thu và bảng kê** (260.000 − 250.000); cần hồ sơ đối soát riêng, chưa đủ dữ liệu để kết luận thiếu nộp hay thất thoát. Không cộng chênh này thành 150.000 đồng phải thu B. Bốn tiêu chí mẫu:

1. **Cho trước** phương án B phiên bản 5 đã được duyệt, **Khi** sự kiện 08:40 đến lúc 09:10, **Thì** bổ sung lịch sử lần giao nguồn, không lùi phương án hay đổi người giữ không có bàn giao; nếu phát hiện mâu thuẫn thì mở ngoại lệ. Điều này giữ bằng chứng muộn mà không phá kế hoạch hợp lệ.
2. **Cho trước** H2 đã nhận B bằng sự kiện 09:30, **Khi** cùng sự kiện đến lại 09:31, **Thì** chỉ một lần nhận và một tác động thông báo, không phát sinh thu tiền. Bản gửi lại không phải hành vi nhận hàng mới.
3. **Cho trước** B chưa nhận khi hết hạn, không có gia hạn, **Khi** rà soát đến hạn chạy, **Thì** tạo một hồ sơ xử lý có chủ và hạn phản hồi; H2 vẫn giữ B đến bàn giao thật, hoàn phải qua duyệt. Quá hạn tạo việc cần làm, không tạo kết quả giả.
4. **Cho trước** A có chênh bảng kê 10.000 đồng và B chưa thu, **Khi** tạo nhiệm vụ nhận B, **Thì** COD nhiệm vụ là 140.000 đồng, chênh A được liên kết hồ sơ đối soát riêng, không biến thành tiền phải thu B. Hai khoản có nguồn phát sinh và trách nhiệm khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn có trạng thái tổng “chưa hoàn tất” chưa đủ để chọn toàn bộ kiện cho phương án hoàn?
2. Ghi nhận “đã chọn điểm giữ”, “điểm giữ đã nhận” và “người nhận đã lấy hàng” cần ba căn cứ khác nhau như thế nào?
3. Vì sao đếm bản ghi thất bại không thể thay cho đếm lần giao hợp lệ theo dịch vụ?
4. Nếu cùng lúc người nhận yêu cầu giao lại và bên gửi yêu cầu hoàn, có nên áp dụng “yêu cầu đến sau thắng” không? Cần dựa vào gì?
5. Khi kết quả thất bại gửi muộn khác với căn cứ đã dùng để duyệt chuyển điểm, có nên xóa bản gửi muộn hoặc tự ghi đè quyết định hiện hành không?
6. Khoản COD chưa thu vì hàng được hoàn khác gì với chênh lệch giữa bằng chứng thu và bảng kê COD?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Trạng thái tổng chỉ là kết quả tổng hợp, không chứng minh mọi kiện đều chưa giao. Phải kiểm tra từng kiện và bằng chứng giao tương ứng; nếu đã giao một phần thì chỉ phần chưa giao mới vào phạm vi xử lý thường, tránh làm mất kết quả và tiền của phần đã giao.
2. “Đã chọn” cần quyết định hợp lệ và điểm đích; “đã nhận tại điểm” cần kiểm đếm, quét nhận/chấp nhận bàn giao; “đã lấy hàng” cần kiểm tra điều kiện người nhận, lần giao tại điểm và bằng chứng giao cuối kèm kết quả thu nếu có. Mỗi căn cứ xác nhận một hành vi khác nhau nên không suy diễn mốc sau từ mốc trước.
3. Một lần giao có thể sinh nhiều bản tin do gửi lại, và một nhiệm vụ bị hủy trước khi thực hiện có thể không được tính theo chính sách. Cần định danh lần giao, loại bỏ tác động trùng và áp định nghĩa lần giao hợp lệ có phiên bản, thay vì tiêu hao quyền giao theo số dòng dữ liệu.
4. Không mặc định như vậy. Cần đối chiếu quyền yêu cầu/duyệt của từng bên, chính sách dịch vụ và mốc thực hiện như nhiệm vụ đã xuất tuyến hay đã bàn giao hoàn. Thứ tự thời gian tự nó không tạo ra thẩm quyền thay đổi.
5. Không chọn cả hai cách đó. Giữ sự kiện nguồn để truy vết, xác định lần giao và thời điểm phát sinh, mở ngoại lệ có chủ xử lý để đánh giá căn cứ và quyền thay đổi. Xóa làm mất bằng chứng; ghi đè thầm có thể phát hành luồng xung đột.
6. COD chưa thu của phần hàng hoàn là khoản không phát sinh thực thu, cần kết thúc nghĩa vụ thu theo hồ sơ hoàn hợp lệ. Chênh giữa bằng chứng thu và bảng kê là vấn đề cần đối soát khoản đã ghi nhận thu, chưa mặc nhiên là mất tiền; phải xác minh và xử lý riêng, không chuyển sang lần giao khác để cân tổng.

</details>

## Checklist nghiệm thu

- [ ] Quyết định lưu rõ mã đơn hàng, vận đơn, từng kiện trong phạm vi và lần giao làm căn cứ; kiện đã giao không lọt vào nhiệm vụ mới.
- [ ] Chính sách có phiên bản xác định lần giao hợp lệ, số lần còn lại, quyền đổi điểm/duyệt hoàn và điều kiện khắc phục lý do thất bại.
- [ ] Bằng chứng yêu cầu của người nhận/bên gửi được xác minh theo kênh và thẩm quyền, không dùng ghi chú chưa kiểm chứng để duyệt.
- [ ] Phương án xử lý, giai đoạn phê duyệt và trách nhiệm giữ hàng được thể hiện riêng; không nhầm đề nghị hoàn với đang hoàn.
- [ ] Mỗi bàn giao đối chiếu kiện dự kiến/thực nhận, chỉ chuyển trách nhiệm cho kiện được xác nhận nhận; thiếu/hỏng hoặc điểm từ chối có ngoại lệ và chủ xử lý.
- [ ] Luồng nhận tại điểm chỉ mở sẵn sàng nhận và thông báo sau nhận hàng thực tế; giao cuối có bằng chứng riêng với bàn giao nội bộ.
- [ ] Kiểm thử gửi lại cùng sự kiện không tăng số lần giao, không tạo quyết định/nhiệm vụ, dòng thu hoặc thông báo trùng.
- [ ] Kiểm thử sự kiện muộn bổ sung đúng lần giao, không làm lùi quyết định hiện hành; mâu thuẫn có người xác minh và giữ lịch sử.
- [ ] Lưu từ phiên bản cũ bị kiểm tra lại; nhiệm vụ ngoại tuyến chưa xác nhận hủy không được xem như đã thu hồi để tạo luồng xung đột.
- [ ] COD nhiệm vụ mới bằng khoản còn phải thu của đúng phần hàng; bảng kê gắn đúng bên thực thu, lệch đối soát không được cộng sang kiện khác.
- [ ] Mọi giữ chờ có hạn và chủ phụ trách; hết hạn tạo bước xử lý kiểm soát tác động lặp, không tự xác nhận đã hoàn hoặc đã thu tiền.
- [ ] Hồ sơ thay đổi, phê duyệt và bằng chứng chỉ hiển thị cho vai trò cần thiết; thông báo cho người nhận không lộ thông tin/tiền của kiện ngoài phạm vi.

## 12. Kết luận

Chọn giao lại, chuyển điểm giữ hay đề nghị chuyển hoàn là một quyết định có điều kiện, không phải đổi nhãn sau mỗi lần thất bại. Đặc tả tốt phải trả lời được: **kiện nào, dựa vào bằng chứng nào, ai có quyền quyết định, ai đang giữ hàng, nhiệm vụ nào còn hiệu lực, còn phải thu bao nhiêu và bước nào thực sự đã xảy ra**.

Nhật ký quét mã xác nhận diễn biến và bàn giao; bằng chứng giao hàng xác nhận kết quả giao cuối; bảng kê COD xác nhận tiền do ai thực thu và nộp. Kết hợp ba nguồn này giúp BA không biến kế hoạch thành kết quả, không làm mất trách nhiệm giữ hàng và không thu trùng khi phần hàng chưa giao chuyển sang một hướng xử lý khác.

## Tài liệu tham khảo

1. [GS1 – EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis): Tra cứu cách mô tả sự kiện truy xuất hàng hóa, thời điểm, địa điểm và ngữ cảnh nghiệp vụ để phân biệt ghi nhận sự kiện với kết luận trạng thái vận hành.
2. [GS1 – Các tiêu chuẩn logistics và mã định danh đơn vị logistics](https://www.gs1.org/standards): Tra cứu GS1 General Specifications và GS1 Logistic Label Guideline về nhận diện đơn vị logistics, quét mã và liên kết dữ liệu bàn giao; không đồng nhất mã đơn vị vật lý với đơn hàng hoặc lần giao.
3. [UPU – Các văn kiện của Liên minh Bưu chính Thế giới](https://www.upu.int): Tra cứu Universal Postal Convention và Convention Regulations, các nội dung về phát, hàng không phát được và hoàn gửi trong phạm vi bưu chính áp dụng. Dùng để xác định câu hỏi nghiệp vụ và căn cứ dịch vụ, không áp máy móc chính sách bưu chính quốc tế cho mọi hợp đồng logistics nội địa.

Các nguồn trên hỗ trợ mô hình sự kiện, định danh và quy tắc ngành; số lần giao, hạn giữ, quyền đổi phương án và phí cụ thể vẫn phải đối chiếu hợp đồng/chính sách dịch vụ đã được đơn vị triển khai phê duyệt. Khi đường dẫn tài liệu con thay đổi, tra cứu đúng tên tài liệu tại trang chính thức đã dẫn.
