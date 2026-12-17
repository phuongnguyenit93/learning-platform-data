# Nhận và vận chuyển hàng thuộc nhóm hạn chế theo hồ sơ được yêu cầu

> **Trọng tâm bài học:** xác định khi nào từng kiện đủ căn cứ được nhận, bàn giao, giao một phần hoặc hoàn lại trong một dịch vụ có điều kiện hồ sơ. **Nguyên tắc cốt lõi:** mọi quyết định phải gắn đúng kiện, phiên bản hồ sơ, người có thẩm quyền và bằng chứng; trạng thái hàng không được che mất trách nhiệm giữ hàng hoặc chênh lệch COD.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để xác định đúng phạm vi hồ sơ, quyền nhận và khoản thu.
- Thiết kế cổng nhận và bàn giao theo phiên bản hồ sơ, người giữ hiện tại và thẩm quyền duyệt, kể cả khi chỉ một kiện đạt điều kiện.
- Kiểm chứng nhật ký quét mã và POD để xử lý sự kiện gửi lại, đến muộn hoặc xung đột mà không tự tạo thêm trách nhiệm hay khoản thu.
- Tính COD theo phần thực giao, tiền thực bàn giao và chênh lệch cần xử lý, không gộp nghĩa vụ chưa đến hạn của kiện chưa giao.
- Viết tiêu chí nghiệm thu cho giữ tạm, giao ngoại tuyến, từ chối và hoàn hàng có đủ căn cứ truy vết.

## Giới hạn của bài học và bài toán vận hành

Một dịch vụ có thể chỉ nhận một số hàng tiêu dùng khi khách hàng cung cấp đủ hồ sơ theo điều kiện kinh doanh của chính dịch vụ. Khi đó, câu hỏi nghiệp vụ không chỉ là “hàng này có nhận được không”, mà còn là:

- Đang nhận yêu cầu đặt dịch vụ hay đã nhận giữ kiện hàng thực tế?
- Hồ sơ nào chứng minh kiện cụ thể nằm trong phạm vi đã được duyệt?
- Ai được quyết định nhận, tạm giữ, từ chối hoặc bàn giao tiếp?
- Bằng chứng nào phải đi cùng mỗi lần thay đổi người giữ hàng?
- Nếu chỉ một kiện đủ điều kiện hoặc một phần hàng đã giao, trạng thái và tiền thu hộ được xác định thế nào?

Bài học thuộc nghiệp vụ logistics, từ tiếp nhận đơn, kiểm nhận tại kho, trung chuyển, giao nhận, thu hộ đến hoàn hàng. Trọng tâm là phân tích quy tắc vận hành và khả năng truy vết, không nhắc lại phương pháp BA cơ bản.

**Phạm vi minh họa:** dịch vụ hư cấu **Thủ Công An Tín** nhận đồ gốm trang trí thủ công trơ, không nguy hại, theo gói có khai giá và yêu cầu xác nhận phạm vi bảo hiểm. “Hạn chế” trong bài chỉ có nghĩa là bị giới hạn bởi điều khoản dịch vụ giả định. Các tên hồ sơ, ngưỡng tiền và thời hạn bên dưới là dữ kiện học tập, không phải yêu cầu pháp luật, tư vấn pháp lý hay xác nhận quyền lợi bảo hiểm thực tế. Bài không hướng dẫn cách vận chuyển, xử lý hoặc đóng gói hàng nguy hiểm.

## Tách đúng đối tượng trước khi thiết kế trạng thái

| Đối tượng | Ý nghĩa trong dịch vụ minh họa | Điều không được suy ra |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, chứa người gửi, người nhận, dịch vụ, tổng giá trị và tổng COD | Đơn được tạo không chứng minh đã nhận hàng |
| Kiện hàng | Đơn vị vật lý có mã riêng, nội dung khai báo và lịch sử giữ hàng riêng | Một kiện đạt điều kiện không làm các kiện khác tự đạt |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện trong phạm vi vận chuyển đã xác nhận | Có mã vận đơn không đồng nghĩa đã nhận giữ tất cả kiện |
| Lần giao | Một lần thực hiện giao tại một điểm nhận, có kết quả riêng cho từng kiện tham gia | Một lần giao không thành công không làm mất lịch sử những lần giao trước |
| Hồ sơ điều kiện | Tập chứng từ, dữ liệu và quyết định áp dụng cho đúng kiện, dịch vụ, phiên bản khai báo | Tệp đã tải lên chưa chắc hợp lệ hoặc được phê duyệt |
| Bàn giao | Sự kiện chuyển trách nhiệm giữ một hoặc nhiều kiện giữa hai bên xác định | Quét mã một phía chưa đủ chứng minh bên kia đã nhận |
| Khoản COD | Nghĩa vụ thu và đối soát tiền gắn với kiện hoặc dòng hàng được giao theo thỏa thuận | Giá trị khai báo không phải tiền phải thu của người nhận |

Trong ví dụ này, một đơn có một vận đơn và nhiều kiện; đó là lựa chọn mô hình của dịch vụ, không phải quan hệ bắt buộc cho mọi hãng. Nếu hệ thống khác tách một đơn thành nhiều vận đơn, các quy tắc hồ sơ và thu hộ vẫn phải chỉ rõ phạm vi từng vận đơn, từng kiện. Không dùng một nhãn trạng thái chung để che đi các kiện khác kết quả.

Ví dụ, đơn có hai kiện nhưng kho chỉ nhận giữ một kiện. Cần hiển thị “đã nhận 1/2 kiện”, thay vì “đã nhận hàng” không có số lượng. Nếu sau đó một kiện được giao thành công và kiện còn lại chờ xác minh người nhận, vận đơn là “giao một phần”, không phải “hoàn tất”.

## Hồ sơ là dữ liệu có phạm vi và phiên bản

### Bộ hồ sơ giả định của Thủ Công An Tín

Dịch vụ yêu cầu bộ hồ sơ tối thiểu trước khi nhận vận chuyển:

1. **Bản khai hàng:** tên đồ gốm trang trí, số lượng, giá trị khai báo, mã từng kiện và người khai chịu trách nhiệm về thông tin.
2. **Xác nhận điều kiện dịch vụ:** khách xác nhận thông tin khai đúng và đã chọn dịch vụ phù hợp. Đây không phải bằng chứng thay thế việc kiểm nhận.
3. **Yêu cầu khai giá và xác nhận phạm vi bảo hiểm:** có mã tham chiếu, đối tượng được áp dụng, giá trị, dịch vụ và thời hạn hiệu lực. Bản yêu cầu đang chờ xử lý không được hiển thị như đã có xác nhận bảo hiểm.
4. **Bằng chứng kiểm nhận:** ghi nhận tình trạng bên ngoài theo tiêu chí của dịch vụ, ảnh gắn mã kiện, kết quả đối chiếu số lượng kiện và người thực hiện.
5. **Chỉ định người nhận và quy tắc ủy quyền:** xác định ai có quyền nhận những kiện nào, kênh xác thực và phiên bản đang có hiệu lực.
6. **Bảng phân bổ COD nếu có thu hộ:** số phải thu theo kiện hoặc phần giao được phép; tổng phân bổ phải bằng tổng COD của đơn đã chốt.

Ảnh tình trạng bên ngoài chỉ là bằng chứng về điều đã quan sát được. Không được diễn giải thành xác nhận tuyệt đối về nội dung bên trong, tính nguyên vẹn toàn bộ hoặc quyền được bồi thường. Khi cần đối chiếu vượt quá thẩm quyền nhân viên tiếp nhận, chuyển yêu cầu xác minh thay vì đánh dấu “đã kiểm tra” cho xong.

### Thuộc tính cần lưu

| Nhóm | Dữ liệu cần có | Tác dụng vận hành |
|---|---|---|
| Định danh | Mã hồ sơ, loại, đơn, vận đơn, danh sách kiện | Tránh lấy hồ sơ của kiện này áp cho kiện khác |
| Nguồn và chủ thể | Người cung cấp, vai trò, kênh tiếp nhận, thời điểm | Biết ai khai và cần hỏi lại ai |
| Hiệu lực | Phiên bản, thời điểm hiệu lực, thời điểm hết hạn nếu có | Xác định quyết định tại từng chặng có dựa trên hồ sơ còn hiệu lực không |
| Kiểm tra | Người kiểm tra, kết quả, lý do, thời điểm | Phân biệt có tệp với đủ điều kiện |
| Liên kết khai báo | Phiên bản bản khai, danh sách và giá trị từng kiện | Phát hiện hồ sơ không còn khớp sau khi sửa đơn |
| Quyết định | Người duyệt, phạm vi cho phép, điều kiện kèm theo, mã quyết định | Không cho một phê duyệt hẹp biến thành quyền nhận toàn bộ |
| Lưu vết | Tham chiếu bản gốc, lịch sử thay đổi, quyền truy cập | Giữ được căn cứ cũ mà không phát tán hồ sơ không cần thiết |

Có thể dùng các trạng thái hồ sơ: `CHUA_CO`, `CHO_KIEM_TRA`, `CAN_BO_SUNG`, `HOP_LE`, `KHONG_HOP_LE`, `HET_HIEU_LUC`. Chúng không phải trạng thái vật lý của kiện. Một kiện vẫn đang ở kho có thể chuyển từ “đủ hồ sơ” sang “chờ xác minh lại” sau khi khách sửa thông tin quan trọng.

Không ghi đè bản khai đã dùng để nhận hàng. Bản sửa phải tạo phiên bản mới, chỉ ra trường thay đổi, người yêu cầu và tác động đến phê duyệt cũ. Ví dụ, thay mã kiện hoặc tăng giá trị khai báo làm cho xác nhận bảo hiểm không còn khớp phải đưa kiện về diện cần kiểm tra; sửa ghi chú không ảnh hưởng điều kiện có thể không cần duyệt lại nếu bảng quy tắc đã quy định rõ.

## Đặt cổng quyết định tại từng lần chuyển trách nhiệm

### Quy tắc dịch vụ dùng trong bài

Để phân tích được quyết định một cách kiểm thử được, giả định dịch vụ quy định:

- Mỗi kiện có giá trị khai báo tối đa **10.000.000 đồng** và mỗi đơn tối đa **20.000.000 đồng** trong gói này.
- Nhân viên tiếp nhận chỉ được nhận vận chuyển khi hồ sơ bắt buộc hợp lệ, đúng phiên bản khai báo và bằng chứng kiểm nhận đầy đủ.
- Giá trị vượt ngưỡng hoặc hồ sơ không khớp được chuyển cấp phụ trách dịch vụ để quyết định phương án phù hợp; nhân viên không được tự sửa giá trị để hợp thức hóa.
- Chỉ cho nhận giữ tạm để chờ hồ sơ khi khách đã được thông báo và có phiếu nhận giữ riêng. Nhận giữ tạm không phải chấp nhận vận chuyển và không cho phép xuất kho trung chuyển.
- Thời hạn bổ sung hồ sơ minh họa là 24 giờ kể từ thông báo đã được ghi nhận. Hết hạn, hệ thống tạo việc xử lý; không tự gửi hàng đi hoặc tự coi là khách đồng ý hoàn.
- Giao một phần chỉ được thực hiện nếu đơn đã cho phép và COD đã được phân bổ trước khi xuất giao.

Các ngưỡng và thời hạn phải được quản lý theo phiên bản dịch vụ. Khi thay đổi cấu hình, cần xác định áp dụng cho đơn mới hay cả đơn đang xử lý; không áp dụng hồi tố âm thầm.

### Ma trận nhận và từ chối

| Tình huống | Quyết định | Trạng thái và hành động tiếp theo | Căn cứ cần lưu |
|---|---|---|---|
| Chỉ mới tạo đơn, chưa có hàng | Chờ tiếp nhận | Không tạo sự kiện nhận giữ | Thông tin yêu cầu và lịch hẹn nếu có |
| Hồ sơ hợp lệ, hàng thực nhận khớp khai báo | Chấp nhận vận chuyển | Nhận giữ từng kiện, mở quyền xuất kho theo phạm vi duyệt | Phiên bản hồ sơ, kết quả kiểm nhận, biên nhận |
| Thiếu một ảnh bắt buộc hoặc thiếu xác nhận phạm vi bảo hiểm | Chưa đủ điều kiện | Yêu cầu bổ sung; chỉ nhận giữ tạm nếu chính sách cho phép | Mục thiếu, người đang giữ hàng, hạn xử lý |
| Hồ sơ thuộc kiện khác hoặc giá trị không khớp | Tạm dừng quyết định nhận | Xác minh lại; không sao chép phê duyệt | Điểm không khớp và phiên bản liên quan |
| Vượt giới hạn của gói dịch vụ | Chuyển cấp có thẩm quyền | Không phát hành lệnh vận chuyển trong khi chờ | Giá trị khai thực, quy tắc bị vượt, người xử lý |
| Không thể đáp ứng điều kiện dịch vụ và không có phương án được duyệt | Từ chối nhận vận chuyển | Thông báo minh bạch; nếu đang giữ tạm thì bàn giao lại theo xác nhận | Lý do từ chối, thông báo, chứng từ trả lại |
| Một kiện đạt, một kiện chưa đạt | Tách quyết định theo kiện | Chỉ nhận phần đạt nếu khách đã cho phép tách và hồ sơ thương mại được cập nhật | Phạm vi đồng ý, COD, phí và hồ sơ sau tách |

Từ chối nhận không được đồng nghĩa với xóa hồ sơ hoặc làm biến mất hàng đang giữ. Nếu đã nhận giữ tạm, phải còn người chịu trách nhiệm cho đến khi có bằng chứng bàn giao lại cho người có quyền nhận. Không để khách mang hàng đi chỉ dựa trên việc họ biết mã vận đơn.

## Luồng từ tiếp nhận đến hoàn tất trách nhiệm

```mermaid
flowchart TD
    A["Tiếp nhận khai báo theo kiện"] --> B{"Hồ sơ đúng phạm vi và còn hiệu lực?"}
    B -->|Chưa đủ| C["Chờ bổ sung hoặc chuyển cấp có thẩm quyền"]
    C --> D{"Được phép giữ tạm và đã có phiếu?"}
    D -->|Có| E["Ghi người giữ và hạn xử lý; chặn xuất"]
    D -->|Không| F["Không nhận giữ mới; hàng đã giữ chờ xử lý có thẩm quyền"]
    E -->|Bổ sung và duyệt lại| B
    B -->|Đủ| G["Kiểm nhận thực tế và quyết định nhận từng kiện"]
    G --> N{"Đã được chấp nhận vận chuyển?"}
    N -->|Chưa| C
    N -->|Có| H["Bàn giao có xác nhận hai bên và bảng kê"]
    H --> I{"Quyền nhận và căn cứ COD đáp ứng?"}
    I -->|Có| J["POD theo kiện; ghi đúng tiền thực thu"]
    I -->|Chưa| K["Ghi chưa giao; duy trì người giữ; chờ quyết định"]
    K -->|Được duyệt giao lại| I
    K -->|Có lệnh hoàn hợp lệ| L["Hoàn và xác nhận người nhận lại"]
    J --> M["Đối soát tiền và xử lý chênh lệch trước khi đóng COD"]
```

Mỗi mũi tên là một điều kiện nghiệp vụ cần kiểm chứng, không phải chỉ là thay nhãn trên màn hình. Nhánh giữ tạm chưa có quyền xuất hàng; nhánh giao không thành công vẫn phải biết ai đang giữ kiện. Sau khi giao, trách nhiệm tiền còn mở nếu đối soát chưa đủ căn cứ.

### 1. Tiếp nhận yêu cầu và khai báo

Kênh đặt đơn thu thập thông tin theo từng kiện, không chỉ cho tải một tệp chung rồi đánh dấu đủ hồ sơ. Hệ thống kiểm tra tính đầy đủ, tổng số lượng, tổng giá trị và tổng COD. Trường bắt buộc cần được giải thích bằng ngôn ngữ khách hiểu.

Nhân viên có thể hỗ trợ nhập theo thông tin khách cung cấp nhưng phải giữ dấu vết ai khai, ai nhập. Không tự suy đoán nội dung, hạ giá trị hoặc chọn loại hàng gần giống để vượt cổng nhận. Khi mô tả chưa rõ, yêu cầu khách xác nhận lại và giữ trạng thái chờ.

### 2. Kiểm nhận tại điểm gửi hoặc kho đầu

Quét mã xác định kiện thực tế, đối chiếu với danh sách đã khai và ghi nhận tình trạng theo phạm vi được phép. Cổng nhận phải kiểm tra cả hồ sơ lẫn hiện diện vật lý. Một bản khai đủ hai kiện không được tự sinh biên nhận thực tế cho cả hai nếu chỉ thấy một kiện.

Tại thời điểm nhân viên nhận giữ, cần có biên nhận chỉ rõ mã kiện, người giao, người nhận giữ, thời điểm, địa điểm, tình trạng ghi nhận và loại trách nhiệm: giữ tạm hay nhận vận chuyển. Nếu phát hiện sai lệch, thông báo cụ thể và mở vụ việc. Không dùng nhãn “hàng có điều kiện” như lý do chung chung để che nguyên nhân.

### 3. Lưu kho và xuất trung chuyển

Kiện đã được chấp nhận vẫn cần vượt cổng xuất kho: chưa có lệnh dừng, hồ sơ liên quan còn hiệu lực theo quy tắc chặng, người giữ hiện tại đúng và danh sách bàn giao khớp. Phê duyệt tại đầu vào không thay cho xác nhận bàn giao tại cửa xuất.

Bảng kê phải có danh sách mã kiện thực nhận và thực giao. Với kiện thiếu khi kiểm đếm, ghi nhận chênh lệch trên dòng kiện đó, không xác nhận đủ toàn bảng kê. Bên nhận chỉ nhận trách nhiệm với các kiện đã đối chiếu và xác nhận. Các kiện còn lại tiếp tục thuộc bên đang giữ được xác định gần nhất, kèm vụ việc xác minh nếu không tìm thấy.

### 4. Nhận tại điểm đích và phân công giao

Điểm đích đối chiếu bảng kê, quét nhận và ghi nhận tình trạng mới. Khi bằng chứng không liên tục, tạo ngoại lệ bàn giao; không lấy quét đến kho để tự tạo các lần bàn giao còn thiếu.

Trước khi xuất giao, kiểm tra quyền nhận, phạm vi giao một phần và COD. Nhân viên giao chỉ thấy thông tin cần cho phần việc được giao, chẳng hạn kết quả quyền nhận và số phải thu, không cần toàn bộ hồ sơ giá trị hoặc bản gốc mà họ không sử dụng.

### 5. Giao và bằng chứng giao hàng

Bằng chứng giao hàng (POD) phải chỉ rõ mã kiện, lần giao, người nhận thực tế, căn cứ người đó có quyền nhận, thời điểm, kết quả và số tiền thực thu được ghi nhận. Chứng từ có thể liên kết ảnh hoặc xác nhận theo chính sách của dịch vụ; một ảnh đơn lẻ không tự thay thế các thành phần còn thiếu.

Nếu người có mặt không đúng phạm vi ủy quyền, không bàn giao hàng rồi bổ sung hồ sơ sau. Ghi nhận lý do chưa giao và chuyển yêu cầu xác minh bằng kênh được phép. Nếu chỉ được nhận một kiện, POD và COD phải phản ánh đúng kiện đó.

### 6. Không giao được và hoàn hàng

Lần giao thất bại phải có mã lý do đủ cụ thể: chưa xác minh quyền nhận, người nhận đề nghị hẹn lại, hoặc điểm nhận không tiếp nhận theo điều kiện đã chốt. Không dùng một lý do duy nhất cho mọi trường hợp, vì mỗi lý do dẫn tới quyết định khác nhau.

Lệnh hoàn chỉ được phát hành khi đáp ứng chính sách và có người có quyền quyết định. Luồng hoàn cũng phải có bảng kê, người giữ hàng, trạng thái và bằng chứng bàn giao lại. Nếu một kiện đã giao còn một kiện hoàn, giữ kết quả theo từng kiện và chỉ quyết toán COD cho phần thực tế đủ căn cứ.

## Không gộp trạng thái hồ sơ, hàng, bàn giao và tiền

Một mô hình đủ dùng cần ít nhất bốn chiều độc lập:

| Chiều | Ví dụ trạng thái | Câu hỏi nó trả lời |
|---|---|---|
| Điều kiện tiếp nhận | Chờ hồ sơ, chờ duyệt, đủ điều kiện, bị từ chối | Có được xử lý theo gói dịch vụ này không? |
| Hành trình kiện | Chưa nhận, giữ tạm, tại kho, trung chuyển, đang giao, đã giao, đang hoàn, đã hoàn | Kiện đang ở bước vận hành nào? |
| Trách nhiệm giữ hàng | Bên giữ hiện tại; bàn giao đang chờ hoặc đã xác nhận | Ai đang chịu trách nhiệm cho kiện? |
| COD | Chưa phát sinh thu, đã ghi nhận thu, chờ bàn giao tiền, lệch đối soát, đã quyết toán | Tiền đã được thu và chuyển đến đâu? |

Nhờ tách các chiều, kiện có thể là “đã giao, COD lệch đối soát” mà không phải đưa trạng thái hàng về “chưa giao”. Ngược lại, hồ sơ đủ điều kiện không làm kiện đang giữ tạm tự thành “đang trung chuyển”.

### Các chuyển trạng thái tiêu biểu

| Chuyển đổi | Điều kiện bắt buộc | Bằng chứng hoặc sự kiện |
|---|---|---|
| Chưa nhận → giữ tạm | Chính sách cho phép; khách được thông báo; bên giữ được chỉ định | Phiếu giữ tạm và danh sách kiện thực tế |
| Chưa nhận/giữ tạm → tại kho, đã chấp nhận vận chuyển | Hồ sơ đúng phiên bản, kiểm nhận đạt, người có quyền xác nhận | Quyết định nhận và biên nhận theo kiện |
| Tại kho → trung chuyển | Không có lệnh dừng; bảng kê đúng; bên nhận xác nhận | Cặp xác nhận giao và nhận cùng mã bàn giao |
| Trung chuyển → kho đích | Kiện được điểm đích đối chiếu, ngoại lệ được ghi nhận | Quét nhận, tình trạng và xác nhận bên nhận |
| Kho đích → đang giao | Phân công hợp lệ; quyền nhận và COD có căn cứ | Danh sách xuất giao và mã lần giao |
| Đang giao → đã giao | POD đầy đủ, quyền nhận hợp lệ, điều kiện thu tiền của dịch vụ được đáp ứng | POD theo kiện, tham chiếu khoản thu nếu có |
| Đang giao → chưa giao của lần này | Có lý do, vị trí giữ hàng tiếp theo rõ ràng | Kết quả lần giao; không xóa các lần trước |
| Chờ xử lý → đang hoàn | Quyết định hoàn có thẩm quyền | Lệnh hoàn gắn đúng các kiện còn lại |
| Đang hoàn → đã hoàn | Người nhận lại có quyền và xác nhận nhận kiện thực tế | Bằng chứng bàn giao lại |

Với “quyền nhận hợp lệ”, phải làm rõ kiểm tra tại thời điểm giao dựa trên phiên bản nào. Nếu quyền nhận bị thu hồi trước khi giao nhưng nhân viên chưa đồng bộ, đó là ngoại lệ cần xác minh; không tự kết luận hợp lệ chỉ vì thiết bị từng thấy phiên bản cũ.

### Trạng thái tổng hợp của vận đơn

Trạng thái tổng hợp được tính từ các kiện, không cho nhân viên sửa tùy ý để đóng việc:

- 0/2 kiện thực nhận: chưa nhận hàng, dù hồ sơ đã được duyệt.
- 1/2 kiện đã nhận: nhận một phần; kiện còn lại hiển thị nguyên nhân chưa nhận.
- 1/2 kiện đã giao, 1/2 kiện chưa giao: giao một phần.
- 1/2 kiện đã giao, 1/2 kiện đã hoàn: kết thúc vận hành với kết quả hỗn hợp, không ghi “giao thành công toàn bộ”.
- 2/2 kiện đã giao: hoàn tất giao hàng; việc đóng COD vẫn phụ thuộc đối soát tiền.

Nếu dịch vụ không cho tách vận chuyển, một kiện thiếu hồ sơ có thể chặn toàn vận đơn, nhưng vẫn phải thể hiện kiện nào gây chặn. Đây là quy tắc cần quyết định trước, không để từng kho tự suy diễn.

## Dùng nhật ký sự kiện để xử lý quét trùng và cập nhật sai thứ tự

### Nhật ký tối thiểu

Một sự kiện nên mang: mã sự kiện nguồn, thiết bị hoặc hệ thống nguồn, mã kiện, mã vận đơn, loại sự kiện, người thực hiện, điểm xử lý, thời điểm xảy ra, thời điểm máy chủ nhận, mã bàn giao hoặc lần giao, phiên bản hồ sơ được sử dụng và tham chiếu bằng chứng.

Giữ riêng **thời điểm xảy ra** với **thời điểm tiếp nhận hệ thống**. Một POD ghi lúc 10:04 nhưng đồng bộ lúc 10:40 không chứng minh việc giao diễn ra lúc 10:40. Tuy nhiên, đồng hồ thiết bị cũng có thể sai; không dùng thời điểm khai báo làm căn cứ duy nhất để sắp lại trách nhiệm.

### Quy tắc xử lý sự kiện

1. **Cùng mã sự kiện nguồn được gửi lại:** trả kết quả đã xử lý, không phát sinh lần bàn giao hay khoản thu thứ hai.
2. **Khác mã sự kiện nhưng giống nội dung nghiệp vụ:** đối chiếu kiện, loại sự kiện, lần giao/bàn giao, nguồn và bằng chứng để phát hiện lặp ngữ nghĩa. Không xóa mọi lần quét cùng mã kiện, vì quét ở hai chặng khác nhau có thể đều hợp lệ.
3. **Sự kiện đến muộn nhưng phù hợp lịch sử:** bổ sung vào nhật ký và tính lại phần tổng hợp có liên quan, giữ nguyên bằng chứng và người thực hiện.
4. **Sự kiện đến muộn xung đột:** giữ sự kiện ở trạng thái cần xác minh; không làm trạng thái hiện tại lùi tự động. Ví dụ, có quét kho sau thời điểm đã giao cùng kiện thì cần xác định nhầm mã, sai đồng hồ hay ghi nhận giao sai.
5. **Sai mã kiện hoặc sai kết quả đã chốt:** tạo yêu cầu điều chỉnh có lý do và người duyệt. Không sửa âm thầm hoặc xóa sự kiện gốc.
6. **Hai cập nhật đồng thời:** cổng chuyển trạng thái phải kiểm tra phiên bản hiện tại và người giữ hàng; một kiện không được phát sinh hai bên giữ hiện tại cùng lúc. Xung đột trở thành việc cần đối chiếu, không chọn ngẫu nhiên bản đến sau.

Nhật ký cũng phải giữ sự kiện bị từ chối cùng mã lý do để vận hành giải thích được vì sao thao tác không tạo chuyển trạng thái. Giao diện phải phân biệt “đã gửi yêu cầu”, “đã ghi nhận bằng chứng” và “đã xác nhận chuyển trạng thái”.

## Mất kết nối không làm mất cổng kiểm soát

Cần quyết định cụ thể thao tác nào được ghi ngoại tuyến và thao tác nào phải dừng. Không coi khả năng quét mã ngoại tuyến là quyền giao nhận không giới hạn.

| Hoạt động | Cách xử lý trong chính sách minh họa |
|---|---|
| Ghi nhận quan sát tình trạng hoặc kết quả chưa giao | Cho lưu cục bộ với mã sự kiện duy nhất, hiện nhãn chờ đồng bộ |
| Duyệt hồ sơ mới hoặc thay người nhận | Không duyệt ngoại tuyến; chuyển chờ kết nối/xác minh |
| Bàn giao ra khỏi nơi giữ hiện tại | Chỉ thực hiện nếu có phương án ngoại tuyến đã được phê duyệt trước, đúng danh sách kiện và phạm vi hiệu lực; nếu không, dừng bàn giao |
| Giao cho người nhận | Chỉ theo phạm vi quyền nhận còn xác minh được và quy trình ngoại tuyến đã được duyệt; không đủ căn cứ thì chưa giao |
| Ghi khoản thu đã phát sinh hợp lệ | Lưu biên nhận duy nhất và gắn kiện/lần giao, không hiển thị đã quyết toán khi chưa đồng bộ |
| Đồng bộ lại | Chống trùng, kiểm tra quan hệ sự kiện và xung đột quyền trước khi chốt trạng thái |

Nếu dịch vụ cho phép bàn giao ngoại tuyến theo danh sách đã cấp trước, phải có số phiếu duy nhất, thời hạn, danh sách kiện, hai bên xác nhận và cách xử lý khi đồng bộ không khớp. Không cho nhân viên tự tạo “ngoại lệ mạng yếu” để bỏ qua hồ sơ hoặc quyền nhận. Nếu không có quy trình đã được cho phép, giữ hàng tại điểm được phân công và báo người phụ trách.

Tác động công nghệ cần được đánh giá theo vận hành: nhân viên có nhìn thấy trạng thái chờ không, có biết ai giữ hàng không, có thu lại tiền do gửi lại sự kiện không, và có khôi phục được bằng chứng khi thiết bị lỗi không. Không cần mô tả kiến trúc phức tạp nếu chưa giải quyết được những câu hỏi này.

## Sản phẩm mẫu: hai kiện, giao một phần và lệch tiền

### Dữ kiện đã chốt

Đây là tình huống tự xây dựng cho bài học, không đại diện dữ liệu khách hàng thực tế.

| Thuộc tính | K-306-1 | K-306-2 |
|---|---:|---:|
| Nội dung | Đồ gốm trang trí thủ công trơ | Đồ gốm trang trí thủ công trơ |
| Giá trị khai báo | 2.400.000 đồng | 1.600.000 đồng |
| COD được phân bổ | 1.500.000 đồng | 1.000.000 đồng |
| Đơn / vận đơn | O-306 / V-306 | O-306 / V-306 |

Tổng giá trị khai báo là **4.000.000 đồng**, tổng COD là **2.500.000 đồng**. Đơn cho phép giao một phần; không có phí thu thêm ngoài số COD trên. Hai kiện có hồ sơ riêng liên kết cùng phiên bản bản khai của đơn. Quyền nhận ban đầu chỉ cho bà Lan nhận K-306-1 và ông Minh nhận K-306-2; chưa có ủy quyền cho bà Lan nhận K-306-2. Với K-306-1, điểm đích đã cấp phiếu giao ngoại tuyến được duyệt trước, còn hiệu lực, đúng danh sách kiện và quyền nhận; nhân viên có thể ghi POD rồi đồng bộ sau theo phạm vi này.

### Từ hồ sơ thiếu đến nhận vận chuyển

Tại điểm đầu, K-306-2 thiếu ảnh kiểm nhận bắt buộc. Cả hai kiện đã có mặt nhưng khách chưa đồng ý tách vận chuyển. Nhân viên không được chọn “nhận vận chuyển toàn bộ”. Theo chính sách đã nêu, điểm đầu lập phiếu giữ tạm hai kiện, ghi rõ mục thiếu của K-306-2 và chưa xuất trung chuyển.

Sau khi bằng chứng được bổ sung, người có quyền kiểm tra xác nhận hợp lệ đúng phiên bản. Hệ thống lưu quyết định nhận vận chuyển cho từng kiện, đóng diện giữ tạm và cho phép xuất theo bảng kê có hai kiện. Việc bổ sung ảnh không được làm thời điểm bắt đầu giữ hàng biến thành thời điểm ảnh được tải lên.

### Lần giao D-306-1

- Nhân viên được phân công mang hai kiện đến cùng địa chỉ theo danh sách xuất giao. Tại nơi giao chỉ có bà Lan, không có ông Minh. K-306-2 không đủ quyền bàn giao cho bà Lan; việc xuất giao không tạo thêm quyền nhận.
- Lúc 10:04, bà Lan nhận K-306-1 theo quyền nhận đã xác nhận. POD ghi đúng kiện và biên nhận thu **1.500.000 đồng**.
- K-306-2 chưa giao vì thiếu xác nhận quyền nhận, không phải vì khách đã nhận nhưng chưa ký. Kiện được bàn giao lại về điểm đích có chứng từ.
- Do mất kết nối, POD K-306-1 đến hệ thống lúc 10:40. Quét nhận lại K-306-2 tại điểm đích lúc 10:20 đã đến hệ thống lúc 10:25.

Không có xung đột hành trình giữa hai sự kiện trên vì chúng thuộc hai kiện khác nhau. Không được để cập nhật “về kho” của K-306-2 làm K-306-1 mất trạng thái đã giao. Khi POD đủ căn cứ được đồng bộ, V-306 hiển thị giao **1/2 kiện**, COD đã ghi nhận thu **1.500.000 đồng**, COD chưa đến hạn thu theo phần chưa giao là **1.000.000 đồng**.

Thiết bị gửi lại cùng POD K-306-1 hai lần do chưa nhận được phản hồi. Máy chủ nhận diện cùng mã sự kiện và chỉ có một kết quả giao, một biên nhận thu. Không được tăng tiền đã thu lên 3.000.000 đồng.

### Đối soát cuối ca

Biên nhận người nhận xác nhận đã nộp đủ **1.500.000 đồng** cho K-306-1, nhưng nhân viên chỉ bàn giao về điểm thu **1.450.000 đồng**. Chênh lệch cần xác minh là:

```text
Tiền theo biên nhận cần bàn giao: 1.500.000 đồng
Tiền thực bàn giao được xác nhận: 1.450.000 đồng
Thiếu cần xử lý:                    50.000 đồng
COD của K-306-2 chưa giao:        1.000.000 đồng
```

Không cộng 1.000.000 đồng của kiện chưa giao vào thiếu quỹ của ca này. Không tự giảm tiền khách đã trả xuống 1.450.000 đồng và không yêu cầu người nhận nộp lại 50.000 đồng khi căn cứ hiện có xác nhận họ đã trả đủ. K-306-1 vẫn đã giao, khoản thu đã ghi nhận là 1.500.000 đồng, bàn giao tiền đang lệch 50.000 đồng. Chưa đánh dấu quyết toán đủ cho người gửi.

Người đối soát mở vụ việc gắn khoản thu, biên nhận, người thu và biên bản bàn giao tiền. Kết quả xử lý, dù là thu bù hay điều chỉnh chứng từ có căn cứ, phải có người duyệt và lịch sử riêng. Bài không giả định sẵn ai là người có lỗi.

### Lần giao D-306-2 và kết thúc

Sau khi người gửi xác nhận bổ sung quyền nhận K-306-2 qua kênh đã được dịch vụ chấp thuận, bộ phận có thẩm quyền duyệt phiên bản mới. Lần giao D-306-2 chỉ bao gồm K-306-2, POD hợp lệ và khoản thu **1.000.000 đồng**. Không thu lại phần của K-306-1.

Kết quả vận hành là đã giao 2/2 kiện. Tổng COD theo hai biên nhận là **2.500.000 đồng**. Nếu 1.000.000 đồng của lần hai đã bàn giao đủ nhưng thiếu 50.000 đồng lần đầu chưa giải quyết, tổng tiền đã bàn giao mới là **2.450.000 đồng**. Vận đơn có thể hoàn tất giao hàng nhưng chưa hoàn tất đối soát COD. Chỉ đóng trách nhiệm tiền khi có căn cứ xử lý đầy đủ theo quy trình.

### Đầu ra nghiệp vụ hoàn chỉnh để bàn giao thiết kế

Bộ đầu ra gồm ma trận cổng nhận ở trên, bảng kết quả theo mốc dưới đây và bộ AC-01 đến AC-16 ở phần nghiệm thu. Các mốc kế tiếp nhau trong cùng tình huống, không phải các khoản được cộng thêm vào tổng COD.

| Mốc đã kiểm chứng | K-306-1 | K-306-2 | Tổng hợp V-306 và tiền |
|---|---|---|---|
| Thiếu ảnh, chưa đồng ý tách | Giữ tạm tại điểm đầu | Giữ tạm tại điểm đầu; chờ ảnh | Đã giữ 2 kiện, chưa chấp nhận vận chuyển; chưa thu COD |
| Hồ sơ được bổ sung và duyệt | Đã nhận vận chuyển | Đã nhận vận chuyển | Được bàn giao đúng bảng kê; giữ lịch sử giữ tạm và phiên bản duyệt |
| POD D-306-1 đã đồng bộ, K-306-2 đã về điểm đích | Đã giao cho bà Lan; COD ghi nhận 1.500.000 đồng | Chưa giao do quyền nhận; điểm đích xác nhận giữ lại | Giao 1/2; còn 1.000.000 đồng chưa đến hạn thu theo phần chưa giao |
| Đối soát ca đầu | Giao vẫn hoàn tất; tiền bàn giao 1.450.000 đồng | Chưa phát sinh thu | Thiếu 50.000 đồng so với biên nhận; mở vụ việc, không sửa POD |
| D-306-2 hợp lệ và tiền ca hai bàn giao đủ | Giữ nguyên kết quả ca đầu | Đã giao; thu và bàn giao 1.000.000 đồng | Giao 2/2; thu 2.500.000 đồng, bàn giao 2.450.000 đồng; COD còn lệch 50.000 đồng |

Ba quyết định thiết kế cần giữ khi triển khai:

1. **Duyệt theo kiện và phiên bản:** tách phạm vi giúp ảnh bổ sung cho K-306-2 không tạo phê duyệt mới không cần thiết cho kiện khác, đồng thời giữ được căn cứ tại lúc nhận hàng. Mọi thay đổi ảnh hưởng điều kiện phải kích hoạt kiểm tra lại đúng phạm vi.
2. **Sự kiện và bằng chứng độc lập với thứ tự đến:** POD của K-306-1 đến muộn hơn quét kho K-306-2 vẫn được đánh giá theo kiện, lần giao và quyền nhận. Vì hai sự kiện không cùng đối tượng, không có lý do lùi trạng thái K-306-1; gửi lại cùng POD cũng không tạo thêm khoản thu.
3. **Đối soát theo nghĩa vụ đã phát sinh:** dùng biên nhận để xác định tiền phải bàn giao và bảng kê tiền để xác định tiền thực bàn giao. Nhờ vậy, 50.000 đồng là khoản lệch của phần đã thu, còn 1.000.000 đồng chưa thu lúc giao một phần không bị coi là thiếu quỹ.

Nhánh ngoại lệ chưa có quyền nhận K-306-2 đã kết thúc bằng việc duyệt quyền mới rồi tạo D-306-2, không sửa POD lần đầu. Nếu yêu cầu quyền mới không được duyệt, giữ kết quả chưa giao và chỉ chuyển hoàn theo quyết định có thẩm quyền; không khai khác nội dung, sao chép hồ sơ hoặc giao trước để hợp thức hóa sau.

## Giao việc đúng người, thông báo đúng nguyên nhân

| Vai trò | Được quyết định hoặc xác nhận | Không được tự làm |
|---|---|---|
| Tiếp nhận | Kiểm tra theo danh mục; ghi nhận giữ tạm; đề nghị bổ sung | Hạ giá trị khai báo, bỏ mục bắt buộc, tự nới giới hạn |
| Phụ trách dịch vụ | Duyệt trong thẩm quyền; quyết định từ chối hoặc phương án xử lý có căn cứ | Xóa dấu vết sai lệch hoặc hợp thức hóa hồ sơ không có thật |
| Kho giao/kho nhận | Xác nhận kiện thực tế trong từng bàn giao | Xác nhận nhận đủ chỉ vì bảng kê có đủ dòng |
| Nhân viên giao | Ghi kết quả theo kiện, POD và khoản thu | Đổi người nhận, đổi COD, mở quyền giao một phần ngoài thỏa thuận |
| Chăm sóc khách hàng | Thông báo thiếu gì, xin xác nhận đúng kênh, theo dõi việc cần xử lý | Cam kết hàng được nhận hoặc được bảo hiểm khi chưa có quyết định |
| Đối soát | So khớp biên nhận, bàn giao tiền, xử lý chênh lệch theo quyền | Chuyển thiếu tiền nội bộ thành nợ người nhận không có căn cứ |

Thông báo thiếu hồ sơ nên gồm mã kiện, mục thiếu cụ thể, tác động đến xử lý, người đang giữ hàng, cách bổ sung và hạn phản hồi. Ví dụ: “K-306-2 còn thiếu ảnh kiểm nhận theo yêu cầu của gói dịch vụ. Hai kiện đang được giữ tạm tại điểm tiếp nhận, chưa xuất trung chuyển. Vui lòng bổ sung qua kênh hồ sơ của đơn trước thời hạn trên phiếu; nếu cần thay đổi phương án, bộ phận phụ trách sẽ xác nhận lại.”

Thông báo từ chối cần nói rõ dịch vụ không đáp ứng điều kiện nào và phương án nhận lại hàng nếu đang giữ tạm. Không khẳng định hàng trái quy định pháp luật chỉ vì không phù hợp gói dịch vụ giả định. Mọi yêu cầu ngoại lệ phải minh bạch, ghi được người quyết định và nằm trong thẩm quyền; không hướng dẫn khách khai khác đi để được nhận.

## Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây kiểm tra đầu ra nghiệp vụ, không chỉ sự xuất hiện của nút bấm.

| Mã | Tiền đề và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Tạo đơn hai kiện, chưa giao hàng thực tế | Có mã đơn/vận đơn nhưng số kiện đã nhận bằng 0; chưa có người giữ hàng thuộc dịch vụ |
| AC-02 | Một kiện thiếu bằng chứng bắt buộc, chưa cho phép tách | Bị chặn nhận vận chuyển cả phạm vi chưa đủ điều kiện; chỉ giữ tạm nếu đủ điều kiện giữ tạm; nêu đúng kiện và mục thiếu |
| AC-03 | Bổ sung đầy đủ bằng chứng và được duyệt | Lưu người duyệt, phiên bản; nhận vận chuyển đúng kiện; lịch sử giữ tạm không bị xóa |
| AC-04 | Sửa giá trị khai báo khiến hồ sơ xác nhận không còn khớp | Chuyển chờ kiểm tra lại phạm vi bị ảnh hưởng; không tái sử dụng quyết định cũ như còn nguyên hiệu lực |
| AC-05 | Một kiện vượt ngưỡng gói dịch vụ | Không cho nhân viên tiếp nhận tự duyệt; sinh việc chuyển cấp, giữ giá trị khai thực và lý do |
| AC-06 | Bảng kê có hai kiện nhưng bên nhận chỉ thấy một | Chỉ một kiện được xác nhận nhận; kiện thiếu có ngoại lệ và trách nhiệm gần nhất để truy vết |
| AC-07 | Quét lại cùng sự kiện bàn giao đã thành công | Trả cùng kết quả, không tạo bản nhận giữ hoặc nghĩa vụ thứ hai |
| AC-08 | Hai lần quét cùng kiện nhưng thuộc hai bàn giao hợp lệ khác nhau | Giữ cả hai sự kiện, không chống trùng chỉ dựa vào mã kiện |
| AC-09 | Gửi POD ngoại tuyến hợp lệ sau sự kiện của kiện khác | Cập nhật đúng kiện và lần giao; tính lại tổng hợp không làm lùi kiện không liên quan |
| AC-10 | Một sự kiện đến muộn xung đột với POD cùng kiện | Không tự ghi đè trạng thái; mở xác minh và giữ cả căn cứ gốc |
| AC-11 | Mất mạng, cần duyệt người nhận mới | Không cho duyệt/giao chỉ bằng thao tác ngoại tuyến; hiển thị chờ và hướng xử lý có thẩm quyền |
| AC-12 | Giao một phần được phép, COD đã phân bổ | POD chỉ ghi các kiện thực giao; chỉ thu phần tương ứng; phần còn lại chưa bị coi là giao thành công |
| AC-13 | Nhân viên cố đóng giao thành công nhưng thiếu POD bắt buộc | Chặn chốt đã giao; ghi nhận thao tác và mục thiếu, không tự sinh bằng chứng |
| AC-14 | Biên nhận 1.500.000 đồng, bàn giao tiền 1.450.000 đồng | Hiển thị lệch 50.000 đồng; không thay kết quả giao và không cộng COD kiện chưa giao vào thiếu quỹ |
| AC-15 | Hết hạn bổ sung hồ sơ của kiện đang giữ tạm | Tạo việc xử lý có người phụ trách; không tự xuất đi hay bỏ trách nhiệm giữ hàng |
| AC-16 | Từ chối vận chuyển sau khi đã nhận giữ tạm | Chỉ kết thúc giữ hàng khi có bằng chứng bàn giao lại cho người có quyền, không chỉ khi bấm từ chối |

Cần kiểm thử quyền theo vai trò trên cùng các tình huống: thao tác bị chặn phải chặn ở cổng xử lý, không chỉ ẩn nút trên giao diện. Với thay đổi cấu hình dịch vụ, lưu phiên bản để giải thích vì sao hai đơn tạo ở thời điểm khác nhau có kết quả nhận khác nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Có tệp trên đơn thì đánh dấu mọi kiện đủ hồ sơ | Nhầm nơi lưu tệp với phạm vi hiệu lực; kiện không được bao phủ vẫn được xuất | Sai: phê duyệt O-306 chung chung → Đúng: lưu loại hồ sơ, phiên bản và tập mã kiện; chặn cổng nhận đối với kiện ngoài phạm vi |
| Giữ tạm được hiển thị như nhận vận chuyển | Gộp trách nhiệm giữ với quyền vận chuyển; kho xuất hàng khi hồ sơ còn thiếu | Tách loại biên nhận và quyền xuất; phiếu giữ tạm phải có người giữ, mục thiếu, hạn xử lý và cờ chặn xuất |
| Quét một mã kiện lần hai luôn bị xóa hoặc luôn tạo lần nhận mới | Khóa chống trùng chỉ dùng mã kiện hoặc không kiểm tra nguồn; mất chặng hợp lệ hoặc nhận trách nhiệm hai lần | Cùng nguồn và mã sự kiện thì trả kết quả cũ; khác sự kiện thì kiểm tra loại, lần bàn giao/lần giao và bằng chứng trước khi quyết định |
| Sự kiện đến sau luôn ghi đè trạng thái hiện tại | Nhầm giờ máy chủ nhận với thứ tự nghiệp vụ; POD hợp lệ có thể bị lùi về kho | Giữ hai thời điểm, đối chiếu theo kiện và chuỗi bàn giao; sự kiện mâu thuẫn cần xác minh, không tự chọn bản đến cuối |
| Dùng phiếu ngoại tuyến cũ để duyệt người nhận mới | Nhầm quyền ghi ngoại tuyến với quyền thay điều kiện; giao cho người chưa được xác nhận | Chỉ dùng đúng phạm vi được duyệt còn hiệu lực; thay người nhận phải chờ kết nối/xác minh qua kênh có thẩm quyền |
| Giao một kiện nhưng thu COD toàn đơn hoặc báo thiếu 1.050.000 đồng | Không phân biệt phần chưa giao với tiền đã thu chưa bàn giao; thu thừa hoặc quy trách nhiệm tiền sai | D-306-1 chỉ thu 1.500.000 đồng; so với 1.450.000 đồng bàn giao để ghi lệch 50.000 đồng; 1.000.000 đồng của kiện chưa giao theo dõi riêng |
| Bấm từ chối rồi đóng toàn bộ việc giữ hàng | Nhầm quyết định không nhận dịch vụ với bằng chứng đã trả hàng; kiện còn kho nhưng không còn người chịu trách nhiệm | Giữ vụ việc và người giữ cho đến bàn giao lại đúng người, đúng kiện có xác nhận; không xóa phiếu giữ tạm |

## Bài thực hành

### Đề bài

Dùng đúng mô hình và chính sách hư cấu trong bài. Các câu dưới đây là những biến thể độc lập, không cộng dồn vào kết quả số tiền của tình huống chính.

1. **Phạm vi hồ sơ:** một tệp xác nhận được tải lên đúng đơn O-306 nhưng chỉ ghi mã K-306-1; chưa có hồ sơ tương ứng cho K-306-2. Nhân viên muốn chọn “hợp lệ cho cả đơn”. Lập bảng hai dòng theo kiện, gồm kết quả kiểm tra, điểm chặn và lý do phải lưu; chưa phát sinh nhận giữ thực tế.
2. **Tách phạm vi nhận:** cả hai kiện đang giữ tạm, K-306-2 thiếu ảnh, khách đề nghị gửi K-306-1 trước; COD vẫn phân bổ 1.500.000 và 1.000.000 đồng. Liệt kê xác nhận cần có, hồ sơ/danh sách phải cập nhật và trạng thái hai kiện cùng vận đơn sau khi tách được duyệt. Không giả định yêu cầu miệng tự trở thành quyết định đã duyệt.
3. **Sự kiện xung đột:** K-306-1 có POD lúc 10:04, sau đó hệ thống nhận quét “nhập kho” cùng kiện với thời điểm xảy ra 10:10; chưa có bằng chứng giải thích. Viết một tiêu chí Given–When–Then nêu kết quả tạm thời, ít nhất năm dữ liệu cần đối chiếu và người có quyền xử lý điều chỉnh. Không tự kết luận sự kiện nào sai.
4. **COD của phần giao:** người nhận đề nghị trả gộp 2.500.000 đồng nhưng chỉ nhận K-306-1; chính sách chỉ thu theo phần giao. Hãy lập dòng khoản thu được phép, số chưa đến hạn thu và một điều kiện chặn khi nhân viên nhập số tiền toàn đơn. Nếu thực thu đúng phần giao nhưng bàn giao tiền 1.450.000 đồng, tính riêng chênh lệch và nêu trách nhiệm nào còn mở.
5. **Thiết kế kết thúc trách nhiệm:** đơn bị từ chối trong khi hai kiện vẫn được điểm tiếp nhận giữ tạm, chưa có bằng chứng trả lại. Viết ba tiêu chí Given–When–Then cho: bấm từ chối, thử đóng giữ hàng khi thiếu xác nhận, và bàn giao lại đầy đủ cho người có quyền nhận. Chỉ rõ bằng chứng và trạng thái giữ hàng trong từng tiêu chí.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bảng kết quả:** K-306-1: tệp đúng phạm vi, chỉ có thể ghi hợp lệ sau kiểm tra nội dung/hiệu lực và người có quyền xác nhận; không tự nhận hàng. K-306-2: chưa có hồ sơ bao phủ, chặn xác nhận hợp lệ và nhận vận chuyển với lý do “hồ sơ không bao phủ K-306-2”. Kiểm tra ở cả bước xác nhận hồ sơ và cổng nhận vận chuyển; giữ tệp gốc, phạm vi, phiên bản và kết quả, không nhân bản mã kiện trên chứng từ. Vì chưa có hàng thực tế nên cả hai chưa có biên nhận giữ hàng.
2. **Trước khi tách:** có đồng ý tách qua kênh hợp lệ và phê duyệt theo thẩm quyền, danh sách kiện được nhận, hồ sơ đủ điều kiện của K-306-1, cập nhật phạm vi vận đơn/bảng kê cùng phí nếu thay đổi. COD vẫn là 1.500.000 đồng cho K-306-1 và 1.000.000 đồng cho K-306-2; mọi thay đổi thỏa thuận cần phiên bản mới được xác nhận. Sau khi duyệt và nhận vận chuyển, K-306-1 ở kho được nhận vận chuyển; K-306-2 vẫn giữ tạm chờ ảnh với người giữ và hạn xử lý; vận đơn nhận vận chuyển 1/2 kiện, không báo đã giao. Tách đúng phạm vi tránh đưa kiện thiếu hồ sơ lên cùng bảng kê xuất.
3. **Given** POD K-306-1 đã được xác nhận; **When** nhận quét kho có thời điểm 10:10 chưa được giải thích; **Then** giữ nguyên kết quả đã xác nhận, lưu sự kiện mới ở diện cần xác minh và mở việc đối chiếu, không xóa POD hoặc tự lùi về kho. Đối chiếu mã kiện thực quét, mã sự kiện, nguồn, vị trí, người thao tác, độ tin cậy thời gian, quyền nhận, POD và bằng chứng nhập kho. Phụ trách xử lý ngoại lệ được phân quyền duyệt điều chỉnh mới được quyết định thay đổi; nhân viên quét không tự sửa lịch sử. Mâu thuẫn thời gian chưa đủ chứng minh bên nào sai.
4. **Khoản được phép:** K-306-1 / D-306-1 / phải thu và ghi nhận thực thu 1.500.000 đồng / biên nhận theo kiện; K-306-2 chưa giao nên 1.000.000 đồng chưa đến hạn thu. Chặn chốt thu 2.500.000 đồng cho phần giao này, hiển thị sai khác 1.000.000 đồng; không gắn POD cho kiện chưa giao. Nếu tiền đã ghi nhận thu là 1.500.000 đồng nhưng chỉ bàn giao 1.450.000 đồng thì lệch 50.000 đồng. K-306-1 vẫn đã giao, còn vụ việc bàn giao tiền/đối soát mở; đề nghị thay cách thu phải được duyệt trước khi thực hiện, không dùng để hợp thức hóa thao tác sai.
5. **Tiêu chí 1:** Given hai kiện đang giữ tạm; When người có quyền từ chối vận chuyển; Then lưu quyết định và lý do, tiếp tục ghi điểm tiếp nhận là bên giữ, mở việc bàn giao lại. **Tiêu chí 2:** Given chưa có xác nhận nhận lại; When yêu cầu đóng giữ hàng; Then chặn, nêu từng kiện thiếu chứng từ và không xóa phiếu giữ tạm. **Tiêu chí 3:** Given người nhận lại có quyền và hai kiện đã được đối chiếu; When hai bên xác nhận bàn giao lại; Then lưu mã kiện, danh tính/vai trò, thời điểm, tình trạng, tham chiếu bằng chứng và đóng trách nhiệm giữ đúng phạm vi. Vì từ chối dịch vụ không chứng minh kiện đã rời kho, chỉ sự kiện cuối mới cho phép kết thúc giữ hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có mã vận đơn và hồ sơ đã duyệt vẫn có thể hiển thị 0 kiện đã nhận?
2. Khác biệt giữa trạng thái hồ sơ “hợp lệ” và phiếu “giữ tạm” là gì?
3. Vì sao không được dùng riêng mã kiện làm khóa loại trùng cho mọi lần quét?
4. Giờ máy chủ nhận có đủ để quyết định hai sự kiện cùng kiện xảy ra theo thứ tự nào không? Vì sao?
5. Một phiếu giao ngoại tuyến còn hiệu lực có tự cho phép nhân viên thay người nhận không?
6. Khi đã giao đủ 2/2 kiện nhưng COD chưa đối soát đủ, nhãn hoàn tất nào được phép và nhãn nào chưa được phép?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã vận đơn và phê duyệt phản ánh hồ sơ/kế hoạch, không phản ánh hiện diện thực tế. Chỉ đếm đã nhận khi có kiện thực tế và bằng chứng nhận giữ đúng phạm vi; nếu chưa có thì số nhận vẫn bằng 0.
2. “Hợp lệ” là kết luận về một bộ hồ sơ, phiên bản và phạm vi; “giữ tạm” là trách nhiệm đối với hàng thực tế đang giữ. Kiện giữ tạm chưa tự có quyền xuất, còn hồ sơ hợp lệ cũng chưa tự chứng minh đã nhận hàng.
3. Một kiện có nhiều lần quét hợp lệ ở các chặng khác nhau. Chống trùng phải xét nguồn/mã sự kiện và ngữ cảnh bàn giao, lần giao, bằng chứng, nếu không sẽ bỏ mất chặng thật hoặc ghi hai lần cùng sự kiện.
4. Không đủ, vì thiết bị có thể mất mạng và đồng hồ có thể sai. Cần cả thời điểm xảy ra, thời điểm nhận cùng chứng từ và chuỗi trách nhiệm; sự kiện xung đột phải xác minh thay vì chỉ sắp theo một cột giờ.
5. Không. Phiếu chỉ có giá trị trong danh sách kiện, quyền nhận và điều kiện đã duyệt; đổi người nhận là thay phạm vi nên phải xác minh, phê duyệt qua kênh được phép trước khi giao.
6. Có thể xác nhận “hoàn tất giao hàng 2/2” nếu POD từng kiện hợp lệ. Chưa được xác nhận “hoàn tất đối soát COD” khi còn chênh lệch chưa có căn cứ xử lý, vì trách nhiệm hàng và tiền là hai chiều riêng.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ, quyết định và bằng chứng chỉ rõ mã kiện, vận đơn, phiên bản khai báo và người xác nhận; không phê duyệt toàn đơn bằng tệp chỉ bao phủ một kiện.
- [ ] Nhận giữ tạm có phiếu, người giữ, lý do và hạn xử lý; kiểm thử xuất trung chuyển khi còn giữ tạm phải bị chặn.
- [ ] Cổng nhận kiểm tra hồ sơ cùng hiện diện thực tế; tạo đơn hoặc duyệt hồ sơ không tự tăng số kiện đã nhận.
- [ ] Vượt giới hạn hoặc hồ sơ không khớp tạo việc chuyển cấp đúng thẩm quyền; giá trị khai thật và căn cứ gốc không bị sửa để vượt cổng.
- [ ] Bảng kê bàn giao xác nhận đúng từng kiện và hai bên; kiện thiếu có ngoại lệ, không bị đánh dấu nhận đủ toàn bảng.
- [ ] Cùng mã sự kiện nguồn gửi lại không tạo thêm bàn giao, POD hoặc biên nhận; các lần quét khác chặng vẫn được giữ.
- [ ] Sự kiện đến muộn cập nhật đúng kiện; sự kiện xung đột không tự ghi đè và có người phụ trách xác minh.
- [ ] Quy trình mất mạng phân biệt ghi chờ đồng bộ với quyết định đã duyệt; thử thay người nhận ngoại tuyến phải bị chặn.
- [ ] Giao một phần chỉ chốt POD và thu COD của phần được phép; kiểm tra tổng phân bổ khớp COD đã chốt của đơn.
- [ ] Đối soát phân biệt tiền thực thu, thực bàn giao và chưa đến hạn thu; ca mẫu hiển thị thiếu 50.000 đồng, không phải 1.050.000 đồng.
- [ ] Từ chối hoặc hết hạn bổ sung không tự đóng giữ hàng; chỉ kết thúc phạm vi đã có chứng cứ bàn giao lại hợp lệ.
- [ ] Quyền xem hồ sơ theo vai trò, lịch sử điều chỉnh còn đầy đủ và mọi nhánh ngoại lệ giữ căn cứ minh bạch; không có thao tác bỏ qua hồ sơ bắt buộc.

## Điểm chốt khi phân tích nghiệp vụ

“Đủ hồ sơ” chỉ có ý nghĩa khi biết hồ sơ nào, phiên bản nào, áp dụng cho kiện nào và ai được quyết định. “Đã quét” chỉ có ý nghĩa khi biết đó là quan sát, đề nghị bàn giao hay xác nhận nhận trách nhiệm. “Đã giao” chỉ có ý nghĩa khi có POD đúng kiện, đúng lần giao và đúng quyền nhận.

Một thiết kế tốt giữ được ba sự thật cùng lúc: hàng đang ở đâu và do ai giữ; căn cứ nào cho phép bước tiếp theo; tiền của phần đã giao đã được thu và bàn giao đến đâu. Thiếu một trong ba, cần mở ngoại lệ minh bạch thay vì dùng một trạng thái hoàn tất để che đi phần chưa được chứng minh.

## Tài liệu tham khảo

- [Liên minh Bưu chính Thế giới (UPU) – Convention và Convention Regulations](https://www.upu.int/)
  Tra cứu các văn kiện chính thức về điều kiện chấp nhận, khai báo và trách nhiệm trong mạng bưu chính quốc tế để lập danh mục câu hỏi xác minh hồ sơ; không coi đó là quy định áp dụng tự động cho mọi dịch vụ nội địa.
- [Tổng công ty Bưu điện Việt Nam (Vietnam Post) – thông tin dịch vụ và điều kiện chấp nhận bưu gửi](https://www.vnpost.vn/)
  Tra cứu điều kiện của đúng dịch vụ, yêu cầu khai báo và hướng dẫn hồ sơ do nhà cung cấp công bố trước khi thiết kế cổng nhận; đường dẫn là trang gốc chính thức, cần chọn dịch vụ và phiên bản tài liệu tương ứng khi áp dụng thực tế.
- [GS1 – EPCIS & CBV](https://www.gs1.org/standards/epcis)
  Tra cứu mô hình sự kiện truy xuất để xác định đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ cho quét nhận/bàn giao; tiêu chuẩn sự kiện không thay thế quyền duyệt hồ sơ hay POD của dịch vụ.

Các nguồn trên dùng để đối chiếu cấu trúc hồ sơ và dấu vết nghiệp vụ, không xác nhận điều khoản bảo hiểm, ngưỡng khai giá hoặc chính sách COD của ví dụ. Toàn bộ gói dịch vụ Thủ Công An Tín và các giới hạn trong bài vẫn là giả định học tập chỉ dành cho đồ gốm trang trí trơ, không nguy hại.
