# Bàn giao hàng hoàn cho người gửi hoặc kho được chỉ định

> **Trọng tâm bài học:** Chốt kết quả bàn giao hàng hoàn theo từng kiện, đúng bên có quyền nhận, đúng phiên bản bảng kê và đúng phạm vi bằng chứng. **Nguyên tắc cốt lõi:** Chỉ ghi đã bàn giao khi có căn cứ chấp nhận hợp lệ; phần chưa nhận phải tiếp tục thể hiện người giữ, vị trí và việc cần xử lý, không bị che bởi trạng thái tổng hợp.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần bàn giao để xác định đúng phạm vi hàng phải hoàn.
- Thiết lập điều kiện kiểm tra người nhận, nơi nhận, bảng kê và bằng chứng trước khi chuyển trách nhiệm giữ kiện.
- Tính kết quả bàn giao đủ hoặc một phần từ các tập kiện không chồng lấn, không đếm thêm vì quét trùng.
- Xử lý ngoại lệ nhận có ghi chú, từ chối, chưa xuất trình, sự kiện đến muộn và bàn giao ngoại tuyến theo thẩm quyền.
- Viết tiêu chí nghiệm thu tách bàn giao vật lý khỏi nhập tồn bán được và đối soát COD.

Một kiện đã về bưu cục hoàn chưa có nghĩa là người gửi đã nhận lại hàng. Giữa hai mốc này còn có việc xác định đúng nơi nhận, kiểm đếm, ghi nhận tình trạng, xử lý chênh lệch và xác nhận ai đang giữ kiện. Nếu hệ thống chỉ có nút “Đã hoàn”, bộ phận chăm sóc khách hàng có thể báo hoàn tất trong khi hàng vẫn nằm trên xe, còn kho nhận có thể bị ghi tăng tồn cho những kiện họ chưa nhận.

Bài học tập trung vào điểm bàn giao cuối của luồng chuyển hoàn: từ đơn vị vận chuyển sang người gửi hoặc kho được người gửi ủy quyền. Hàng hóa trong các ví dụ là hàng thông thường, không nguy hiểm; mọi việc mở kiện, đổi nơi nhận và xử lý tiền đều phải nằm trong thẩm quyền đã được xác nhận. Các mã và số liệu dưới đây là dữ liệu minh họa, không phải quy định chung của mọi doanh nghiệp logistics.

## 1. Xác định đúng đối tượng đang được bàn giao

Không dùng lẫn đơn hàng, kiện hàng, vận đơn và lần giao:

| Đối tượng | Ý nghĩa trong nghiệp vụ chuyển hoàn | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán của người gửi và khách hàng, có thể gồm nhiều dòng hàng | Một kiện hoàn không làm toàn bộ đơn tự động bị hủy |
| Kiện hàng | Đơn vị vật lý được dán mã, quét, kiểm đếm và bàn giao | Nhiều lần quét cùng một mã không tạo thêm kiện |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện theo mô hình của doanh nghiệp | Trạng thái tổng hợp của vận đơn không thay cho kết quả từng kiện |
| Lần giao | Một lần thực hiện giao ở chặng đi, có thời điểm và kết quả riêng | Giao không thành công nhiều lần không tạo nhiều nghĩa vụ hoàn cùng một kiện |
| Lần bàn giao hoàn | Một cuộc giao nhận hàng hoàn với người gửi hoặc kho nhận, có danh sách kiện và bằng chứng riêng | Bàn giao lại kiện từng bị từ chối là lần bàn giao mới, không sửa cuộc bàn giao cũ thành thành công |

Một vận đơn có thể gồm ba kiện: một kiện đã giao khách, hai kiện phải hoàn. Phạm vi bàn giao hoàn chỉ gồm hai kiện được xác định phải hoàn. Chỉ được tạo trạng thái hoàn toàn bộ đơn nếu quy tắc của đơn hàng thực sự yêu cầu và mọi điều kiện liên quan đã thỏa mãn.

Cần liên kết mã kiện hoàn với mã kiện gốc, vận đơn gốc, yêu cầu hoàn và lần giao liên quan. Nếu hệ thống phát hành mã vận chuyển riêng cho chặng hoàn, phải giữ liên kết với mã gốc, không tạo ra một kiện vật lý thứ hai. Khi có chia hoặc đóng lại kiện được phép, quan hệ kiện cha, kiện con phải được ghi nhận trước khi dùng các mã mới để bàn giao.

### Ranh giới của kết quả bài toán

Có ba kết quả thường bị gộp nhầm:

- **Kết thúc vận chuyển hoàn:** bên nhận đã nhận những kiện thuộc phạm vi hoàn và bên giao có bằng chứng hợp lệ.
- **Nhập kho kinh doanh:** kho đã kiểm phẩm, phân loại và cho hàng vào tồn được phép sử dụng hoặc bán lại.
- **Kết thúc tài chính:** COD, phí vận chuyển, phí hoàn, bồi thường và hoàn tiền đã được xử lý theo các nghĩa vụ riêng.

Ba kết quả này có thể xảy ra ở ba thời điểm khác nhau. Kho nhận vào khu chờ kiểm có thể đã tiếp nhận trách nhiệm giữ hàng, nhưng chưa được tăng tồn bán được. Một tranh chấp COD cũng không phủ nhận việc kho đã thực nhận kiện có đầy đủ bằng chứng.

## 2. Ai có quyền nhận và nhận ở đâu?

Bên giao cần biết không chỉ địa chỉ mà còn biết **căn cứ giao hàng đến địa chỉ đó**. Người gửi có thể trực tiếp nhận, hoặc chỉ định một kho khác với kho đã gửi hàng ban đầu.

Thông tin nghiệp vụ cần xác nhận trước chuyến bàn giao gồm:

| Nhóm thông tin | Nội dung cần làm rõ | Rủi ro nếu thiếu |
|---|---|---|
| Chủ thể nhận | Người gửi hay tổ chức được chỉ định; mã chủ hàng nếu kho nhận cho nhiều chủ | Giao đúng kho nhưng sai chủ hàng |
| Phạm vi ủy quyền | Kho nào, nhóm kiện nào, thời hạn áp dụng, đầu mối có thẩm quyền | Dùng một chỉ định cũ cho lô không thuộc phạm vi |
| Điểm nhận | Địa chỉ, cửa nhận hàng hoàn, lịch tiếp nhận, yêu cầu đặt lịch | Xe đến nơi nhưng không được tiếp nhận |
| Người xác nhận | Vai trò hoặc danh sách người được nhận thay; cách kiểm tra thay người | Người có mặt ký nhưng không có quyền nhận |
| Quy tắc nhận | Nhận nguyên niêm phong, kiểm đếm ngoài, hay được đồng kiểm bên trong | Tranh chấp vì mỗi bên hiểu khác về nội dung ký nhận |
| Ngoại lệ | Cách xử lý khi rách bao, thiếu kiện, sai mã hoặc kho từ chối | Tài xế tự quyết điều vượt thẩm quyền |

Việc xác thực chỉ thu thập thông tin đủ phục vụ giao nhận theo quy trình được duyệt, không mặc định phải chụp toàn bộ giấy tờ cá nhân. Kho tiếp nhận thuê ngoài phải được đối chiếu cả mã kho và mã chủ hàng; tên thương mại giống nhau không đủ để xác định đúng bên nhận.

Nếu người nhận đề nghị đổi địa chỉ ngay tại điểm giao, không coi lời đề nghị đó là lệnh điều hướng hợp lệ. Cần ghi nhận yêu cầu, kiểm tra qua kênh có thẩm quyền và cập nhật chỉ định nhận trước khi tiếp tục. Trong thời gian chờ, phải xác định kiện đang ở đâu và ai giữ, thay vì đánh dấu đã hoàn để kết thúc chuyến.

## 3. Chuẩn bị bảng kê và đường cơ sở kiểm đếm

Bảng kê bàn giao hoàn là danh sách dự kiến, không phải bằng chứng rằng tất cả kiện đã được nhận. Mỗi lần bàn giao cần có mã riêng và một phiên bản bảng kê đã chốt để hai bên cùng đối chiếu.

Một dòng bảng kê nên xác định được:

- Mã kiện duy nhất; mã vận đơn gốc; mã yêu cầu hoặc chặng hoàn.
- Chủ hàng và điểm nhận được chỉ định.
- Lý do hoàn và ghi chú xử lý có liên quan trực tiếp đến việc nhận lại.
- Tình trạng bao gói, niêm phong và bất thường đã biết tại lần bàn giao trước.
- Số lượng đơn vị hàng bên trong nếu có căn cứ hợp lệ và thực sự cần đối chiếu.
- Kết quả của lần bàn giao này, lượng thực nhận nếu cho phép nhận một phần, mã ngoại lệ và bằng chứng liên quan.

Không trộn “số kiện” với “số sản phẩm”. Một kiện chứa sáu hộp hàng vẫn là một kiện vận chuyển. Quét đúng mã kiện không chứng minh đã kiểm đủ sáu hộp; chỉ biên bản đồng kiểm trong phạm vi được cho phép mới hỗ trợ kết luận đó.

Trước khi xuất điểm giữ hàng cuối, đối chiếu bảng kê với nhật ký quét tại kho và kết quả chất xe. Những kiện đã thiếu từ trước phải được tách thành ngoại lệ, không đưa vào cột “kho nhận từ chối”. Nếu thay đổi danh sách sau khi chốt, cần lưu phiên bản mới và lý do; chữ ký trên phiên bản cũ không tự động xác nhận thêm các kiện vừa bổ sung.

## 4. Luồng bàn giao tại điểm nhận

Một luồng vận hành phù hợp có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Chốt nơi nhận và phiên bản bảng kê"] --> B["Đối chiếu tại điểm xuất, ghi bất thường"]
    B --> C{"Đúng điểm nhận và đủ quyền nhận?"}
    C -->|Không| X["Chờ xác minh, giữ rõ vị trí và người giữ"]
    C -->|Có| D["Đối chiếu bảng kê, quét kiện thực tế xuất trình"]
    D --> E{"Kết quả đối chiếu từng kiện"}
    E -->|Chấp nhận| F["Nhận hoặc nhận có ghi chú được phép"]
    E -->|Không chấp nhận| G["Từ chối, nêu lý do và nơi giữ"]
    E -->|Chưa đưa ra giao| H["Chưa xuất trình, xác định vị trí"]
    F --> I["Chốt bằng chứng, kết quả và phiên bản"]
    G --> I
    H --> I
    I --> J["Cập nhật người giữ và trạng thái tổng hợp"]
    J --> K["Theo dõi phần chưa nhận, kiểm phẩm và COD riêng"]
```

### Bước 1: Xác thực đúng cuộc bàn giao

Người thao tác chọn đúng lần bàn giao, đúng chủ hàng và đúng nơi nhận. Hệ thống không nên tự chấp nhận kiện chỉ vì mã đó tồn tại ở bất kỳ bảng kê hoàn nào. Kiện không thuộc danh sách phải được phân loại là ngoài bảng kê để kiểm tra nguồn gốc, không tự thêm vào danh sách đã ký.

### Bước 2: Kiểm đếm theo thực tế

Quét kiện khi kiện thực sự được đưa ra giao nhận. Nhật ký quét tại kho xuất, quét lên xe và quét ở cửa kho nhận có ý nghĩa khác nhau. Chỉ một thao tác “đã quét ở điểm nhận” chưa đủ chứng minh người nhận chấp nhận kiện.

Hai bên đối chiếu tình trạng bên ngoài với ghi nhận trước đó. Việc mở kiện chỉ thực hiện khi được quy trình và thẩm quyền cho phép, có nội dung đồng kiểm rõ ràng. Nếu không được mở, biên bản chỉ xác nhận phạm vi kiểm tra bên ngoài, không khẳng định chất lượng hay số lượng hàng bên trong.

### Bước 3: Chốt kết quả từng kiện

Phân biệt ít nhất bốn kết quả:

- **Đã nhận:** bên nhận chấp nhận kiện theo phạm vi kiểm tra đã thống nhất.
- **Đã nhận có ghi chú:** bên nhận vẫn tiếp nhận giữ kiện nhưng ghi rõ bất thường và quyền xử lý tiếp theo. Không mặc định mọi loại bất thường đều được nhận theo cách này.
- **Từ chối nhận:** kiện đã được xuất trình nhưng bên nhận không tiếp nhận; cần lý do và nơi giữ sau khi bị từ chối.
- **Chưa xuất trình:** kiện có trong kế hoạch nhưng chưa được đưa ra cho bên nhận, chẳng hạn còn trên xe hoặc chưa đến nơi. Đây không phải từ chối nhận.

Một kiện chỉ được có một kết quả hiệu lực tại một thời điểm trong một lần bàn giao. Nếu hai bên thay đổi quyết định trước khi chốt, lưu quá trình sửa và người xác nhận, không xóa dấu vết ban đầu.

### Bước 4: Xác nhận và chuyển trách nhiệm

Chữ ký hoặc phương thức xác nhận được duyệt phải gắn với danh sách thực nhận, thời điểm, người nhận và các ngoại lệ. Không để người nhận ký một tổng số rồi hệ thống mặc định chọn toàn bộ kiện, dù có kiện chưa xuất trình.

Thời điểm chuyển trách nhiệm phải được chốt theo thỏa thuận vận hành. Trong mô hình minh họa của bài này, trách nhiệm giữ kiện chuyển khi bên nhận thực nhận và xác nhận đúng kiện; việc máy chủ tiếp nhận dữ liệu chỉ là thời điểm ghi nhận hệ thống. Không áp dụng máy móc mô hình này cho hợp đồng quy định mốc chuyển trách nhiệm khác.

Kết thúc phiên giao nhận phải ghi được cả phần bên nhận giữ và phần bên giao mang về. Không cho đóng chuyến nếu vẫn có kiện không xác định được nơi giữ.

## 5. Mô hình trạng thái không che khuất hàng chưa nhận

Nên tách trạng thái của từng kiện khỏi trạng thái của cả bảng kê, đồng thời tách việc giữ hàng khỏi việc giải quyết tranh chấp.

| Trạng thái kiện trong luồng hoàn | Căn cứ chuyển vào | Trách nhiệm cần thể hiện |
|---|---|---|
| Chờ bàn giao hoàn | Đã đủ điều kiện hoàn và có nơi nhận hợp lệ | Điểm giữ hiện tại quản lý kiện |
| Đang vận chuyển đến nơi nhận | Có bàn giao xuất kho hoặc chất xe hợp lệ | Bên vận chuyển chịu trách nhiệm giữ theo quy trình |
| Đã xuất trình, chờ xác nhận | Kiện đã được đối chiếu tại điểm nhận | Chưa tự suy ra đã chuyển trách nhiệm |
| Đã bàn giao hoàn | Có kết quả chấp nhận và bằng chứng xác nhận hợp lệ | Bên nhận tiếp nhận trách nhiệm theo mốc đã thống nhất |
| Chưa bàn giao, có ngoại lệ | Từ chối, sai điểm nhận, không đủ quyền nhận hoặc thiếu điều kiện khác | Vẫn phải xác định bên đang giữ và hướng xử lý |

“Từ chối nhận” là kết quả của một lần thử bàn giao. Nếu sau đó kiện quay về kho vận chuyển, nơi giữ hiện tại là kho đó, còn lịch sử vẫn lưu cuộc bàn giao bị từ chối. Lần đi tiếp theo cần liên kết ngoại lệ cũ để tránh một kiện bị đưa vào hai chuyến đang mở cùng lúc.

### Trạng thái tổng hợp của bảng kê

Gọi:

- `E`: tập mã kiện thuộc phiên bản bảng kê đã chốt.
- `A`: tập mã kiện đã được nhận hợp lệ, gồm cả nhận có ghi chú nếu quy trình cho phép.
- `R`: tập mã kiện đã xuất trình nhưng bị từ chối.
- `U`: tập mã kiện chưa xuất trình.
- `P`: tập mã kiện đã xuất trình nhưng còn chờ kết luận.

Trong phạm vi một bảng kê không bị điều chỉnh, các tập kết quả phải không chồng lấn và thỏa mãn:

```text
E = A ∪ R ∪ U ∪ P
|E| = |A| + |R| + |U| + |P|

Chưa bàn giao: A rỗng
Bàn giao một phần: 0 < |A| < |E|
Bàn giao đủ: A = E, có đủ bằng chứng theo quy định
```

Kiện ngoài bảng kê không nằm trong phép tính này; phải xử lý riêng. Nếu còn kết quả đang chờ thì không được kết luận đã bàn giao đủ. Trạng thái vận đơn cũng cần tính trên đúng các kiện thuộc phạm vi hoàn của vận đơn đó, không lấy trạng thái của cả xe hoặc cả bảng kê nhiều chủ hàng.

Nếu phạm vi bàn giao thay đổi do quyết định hợp lệ, cần lưu phiên bản, căn cứ và liên kết phần được rút ra với hướng xử lý mới. Không xóa kiện đang thiếu khỏi bảng kê chỉ để tỷ lệ hoàn tất đạt 100%.

### Nhận có ghi chú không đồng nghĩa hết khiếu nại

Kho có thể nhận một kiện móp góc vào khu chờ kiểm và ghi rõ bất thường. Khi đó:

- Kết quả bàn giao vật lý có thể là đã nhận, nếu đúng quy trình và bên nhận đồng ý.
- Tồn bán được chưa tăng nếu chưa qua kiểm phẩm.
- Hồ sơ hư hỏng vẫn mở; việc ký nhận có ghi chú không tự quy trách nhiệm gây hư hỏng cho một bên.

Cần lưu tình trạng tại các mốc trước và sau để bộ phận được phân công xác minh, không chỉ dựa vào ảnh cuối hành trình.

## 6. Bằng chứng bàn giao phải chứng minh điều gì?

Bằng chứng giao hàng hoàn là bằng chứng của chặng hoàn, không dùng lại chữ ký giao hàng cho khách ở chặng đi. Bộ bằng chứng cần giúp người không có mặt tại hiện trường trả lời được:

1. Kiện nào được giao, thuộc bảng kê và phiên bản nào?
2. Ai giao, ai nhận, nhận với vai trò gì và cho chủ hàng nào?
3. Bên nhận chấp nhận những gì, loại trừ những gì?
4. Thời điểm thực tế diễn ra và thời điểm dữ liệu được ghi nhận là khi nào?
5. Sau cuộc bàn giao, mỗi kiện do ai giữ và ở đâu?

| Loại dữ liệu | Chứng minh tốt cho | Không tự chứng minh được |
|---|---|---|
| Nhật ký quét mã | Mã kiện được ghi nhận tại một bước nghiệp vụ, bởi người hoặc thiết bị nào | Người nhận đã chấp nhận kiện |
| Ảnh kiện và nhãn | Nhận dạng kiện, tình trạng nhìn thấy trong phạm vi ảnh | Đủ hàng bên trong hoặc nguyên nhân gây hỏng |
| Biên bản đối chiếu | Số lượng, kết quả từng kiện, bất thường hai bên ghi nhận | Đã giải quyết xong mọi trách nhiệm tài chính |
| Xác nhận của bên nhận | Ý chí nhận đúng phạm vi thể hiện trong xác nhận | Quyền nhận thay nếu chưa xác thực ủy quyền |
| Biên nhận nhập khu chờ kiểm | Kho đã tiếp nhận ở vị trí nghiệp vụ xác định | Hàng đã sẵn sàng bán hoặc đã hoàn tiền cho khách |

Bằng chứng phải gắn với kết quả cụ thể, tránh một ảnh dùng chung cho cả xe mà không biết xác nhận những kiện nào. Nếu biên bản có nhiều trang hoặc nhiều tệp, cần liên kết thành một bộ và giữ quan hệ với phiên bản bảng kê đã ký.

Sau khi chốt, sửa kết quả phải có lý do, người có quyền phê duyệt và lịch sử trước/sau. Không cho thay ảnh, thay người nhận hoặc sửa số kiện âm thầm trên hồ sơ đã xác nhận. Quyền xem và thời gian lưu ảnh, chữ ký, thông tin cá nhân cần tuân theo chính sách được duyệt của doanh nghiệp.

## 7. Quét trùng, cập nhật sai thứ tự và mất kết nối

Các lỗi này không chỉ là vấn đề dữ liệu. Chúng có thể khiến hệ thống ghi sai bên đang giữ hàng, tạo việc thu hồi không cần thiết hoặc làm kho tăng tồn hai lần.

### Quét trùng

Phân biệt hai trường hợp:

- Cùng một sự kiện được gửi lại do thiết bị chưa nhận phản hồi.
- Hai thao tác khác nhau cùng quét một kiện tại một cuộc bàn giao.

Cả hai đều không được làm tăng số kiện duy nhất đã nhận. Lưu nhật ký cần thiết để tra cứu, nhưng mỗi kiện chỉ được ghi nhận một lần vào kết quả hiệu lực của cuộc bàn giao. Quét lần hai có thể nhắc “kiện đã được đối chiếu”, không tự tạo một lượt nhập kho mới.

Nếu quét trùng đi kèm hai kết luận khác nhau, chẳng hạn một người chọn nhận và người khác chọn từ chối, đó là xung đột cần giải quyết theo thẩm quyền, không đơn thuần bỏ bản ghi đến sau. Kết quả đã được hai bên chốt không được bị một thao tác chưa chốt ghi đè.

### Cập nhật sai thứ tự

Giả sử kiện đã được nhận thực tế lúc 10:10 và đồng bộ lúc 10:15. Đến 10:20, máy chủ mới nhận nhật ký “đang đến kho nhận”, phát sinh từ 09:30. Không được dùng bản ghi đến sau để kéo kiện từ “đã bàn giao” về “đang vận chuyển”.

Cần giữ riêng thời điểm phát sinh nghiệp vụ và thời điểm hệ thống tiếp nhận. Việc sắp xếp còn phải dựa vào quan hệ chuyến, lần bàn giao, phiên bản và bằng chứng; đồng hồ thiết bị có thể sai nên không chỉ chọn thời gian lớn nhất. Khi thiếu một mốc trung gian, lưu ngoại lệ để xác minh, không tự sinh ra lần quét chưa từng có.

Nếu có yêu cầu sửa vì thực tế chưa hề giao nhưng bị xác nhận nhầm, phải đi qua luồng điều chỉnh được phân quyền. Đây là một nghiệp vụ sửa sai có bằng chứng, không phải tự động lùi trạng thái từ sự kiện cũ.

### Mất kết nối tại kho nhận

Quy trình cần chốt trước có cho phép xác nhận ngoại tuyến hay không và phạm vi nào được phép. Nếu cho phép, có thể chuẩn bị danh sách kiện, thông tin chỉ định còn hiệu lực và phiên bản bảng kê trước khi đến nơi. Tại điểm nhận, lưu được kết quả, người xác nhận, bằng chứng và thời điểm thực tế.

Giao diện phải phân biệt rõ:

- Đã ghi nhận trên thiết bị, chưa đồng bộ.
- Đã đồng bộ và kiểm tra hợp lệ.
- Có xung đột, chờ xử lý.

Không hiển thị “đã hoàn tất trên hệ thống” khi dữ liệu vẫn chỉ nằm ở thiết bị. Tuy nhiên, cũng không mặc định hàng chưa được nhận về mặt vật lý: phải giữ thông tin người đang giữ hàng và bằng chứng tại hiện trường theo quy trình đã thống nhất.

Khi kết nối lại, hệ thống đối chiếu bản ghi gửi lại, phiên bản bảng kê và những thay đổi thẩm quyền đã phát sinh. Nếu phát hiện chỉ định kho nhận đã thay đổi, không tự chuyển toàn bộ kết quả thành hợp lệ hoặc xóa bằng chứng đã thu. Cần xử lý ngoại lệ dựa trên mốc hiệu lực và thực tế bàn giao.

Nếu doanh nghiệp không cho phép bàn giao ngoại tuyến, nhân viên phải theo kênh dự phòng được duyệt hoặc hoãn xác nhận. Không dùng tài khoản người khác, tạo chữ ký thay hoặc xác nhận khống để vượt việc mất mạng.

## 8. Giao một phần và các ngoại lệ tại điểm nhận

### Một phần số kiện khác với một phần hàng trong kiện

Nhận hai trong bốn kiện là bàn giao một phần ở cấp kiện. Nếu nhận ba trong năm sản phẩm bên trong một kiện, cần quy trình khác: quyền mở kiện, đồng kiểm số lượng, định danh phần đã nhận, bao gói lại phần còn lại và xác định bên giữ từng phần.

Không thể biểu diễn trường hợp thứ hai chỉ bằng trạng thái “kiện đã nhận”. Nếu quy trình không hỗ trợ chia nhận bên trong, đưa kiện vào ngoại lệ để xử lý, không tự tách mã hoặc tự ghi đủ hàng. Khi được phép chia nhận, tổng số lượng theo dòng hàng phải được bảo toàn giữa phần nhận, phần còn lại và phần chênh lệch đã lập hồ sơ; số lượng không được tự biến mất sau khi đổi bao bì.

| Tình huống | Ghi nhận cần có | Trạng thái và việc tiếp theo |
|---|---|---|
| Thiếu kiện so với bảng kê | Mã kiện chưa xuất trình, mốc quét cuối, người giữ được biết gần nhất | Không xác nhận nhận; mở truy tìm hoặc kiểm tra theo quy trình |
| Dư một kiện ngoài bảng kê | Mã thực tế, tình trạng, điểm phát hiện | Không nhập vào chủ hàng đang nhận khi chưa xác định nguồn gốc |
| Mã trên nhãn không đọc được | Dấu nhận dạng và căn cứ đối chiếu được duyệt | Chờ xác minh hoặc gắn nhãn lại có liên kết; không đoán mã |
| Đúng mã nhưng rách, ướt hoặc móp | Tình trạng, ảnh, kết quả đồng kiểm nếu được phép | Nhận có ghi chú hoặc từ chối theo quyền và quy tắc đã chốt |
| Kho không nhận do hết giờ | Thời điểm đến, lịch đã hẹn, ý kiến đầu mối | Ghi lần bàn giao chưa thành công, xác định nơi giữ qua đêm và lịch tiếp |
| Người nhận không đủ thẩm quyền | Nội dung kiểm tra và đầu mối cần xác minh | Chưa chuyển trách nhiệm; không lấy chữ ký cho có |
| Hai điểm cùng xác nhận một kiện | Mã lần bàn giao, người xác nhận, mốc và bằng chứng hai phía | Khóa kết luận xung đột để kiểm tra, không tạo hai tồn kho |

Tài xế, nhân viên bàn giao, kho vận chuyển và kho nhận cần có đầu mối xử lý ngoại lệ rõ ràng. Quy tắc phải nói ai được đổi nơi nhận, ai duyệt nhận có ghi chú, ai điều chỉnh hồ sơ đã ký và thời hạn xử lý nội bộ. Các thời hạn cụ thể phải lấy từ thỏa thuận vận hành, không tự áp một con số chung cho mọi kho.

## 9. COD và phí hoàn không được nhập nhằng với hàng thực nhận

Bàn giao lại hàng là chuyển giao vật lý; đối soát COD là xác định tiền đã hoặc phải thu ở chặng giao khách. Không mặc định người gửi phải trả lại đúng số COD của vận đơn chỉ vì họ đang nhận hàng hoàn.

Đối với đơn giao một phần, cần dựa vào kết quả từng phần giao, bằng chứng giao hàng và quy tắc phân bổ tiền đã được thống nhất để xác định COD phải thu. Không phân bổ theo số kiện bằng nhau nếu giá trị hàng trong các kiện khác nhau. Cũng không xóa khoản thiếu COD chỉ vì phần hàng còn lại đã về người gửi.

### Ví dụ tiền độc lập với lô bàn giao ở mục tiếp theo

Một đơn có tổng COD 900.000 đồng. Hai bên đã cho phép giao một phần và xác định rõ phần khách giữ có COD 500.000 đồng; phần hàng không được khách nhận có giá trị COD phân bổ 400.000 đồng và được hoàn về người gửi. Bằng chứng giao hàng hợp lệ xác nhận khách đã nhận phần thứ nhất.

Bảng kê thu hộ ghi nhân viên đã thu 480.000 đồng cho phần khách nhận. Khi đó:

```text
COD phải thu cho phần giao thành công:       500.000 đồng
COD ghi nhận đã thu trên bảng kê thu hộ:     480.000 đồng
Chênh lệch cần xác minh:                      20.000 đồng thiếu
Giá trị COD phân bổ cho hàng không giao:     400.000 đồng
```

Khoản 400.000 đồng không phải khoản tiền đã thu để tự động hoàn trả. Chênh lệch 20.000 đồng cần đối chiếu với chứng từ thanh toán, bằng chứng giao hàng và các điều chỉnh được duyệt. Bảng kê “đã thu” cũng chưa chứng minh nhân viên đã nộp tiền hoặc doanh nghiệp đã chuyển tiền cho người gửi; các mốc đó phải có chứng từ riêng.

Nếu hàng hoàn được nhận đủ và hợp lệ, có thể ghi nhận hoàn tất bàn giao vật lý trong khi hồ sơ COD vẫn đang chờ đối soát. Nếu doanh nghiệp có điều kiện giữ hàng chờ thanh toán phí hợp lệ, điều kiện đó phải được công bố và phân quyền rõ ràng; nhân viên không tự đặt khoản thu tại cửa kho.

Phí hoàn, phí lưu kho hoặc phí kiểm đếm là các nghĩa vụ khác, chỉ phát sinh theo thỏa thuận. Nếu được thu tại điểm bàn giao, cần có loại khoản thu, người trả, căn cứ tính và chứng từ riêng, không gộp vào COD chặng giao khách để cân bằng số tiền.

## 10. Sản phẩm mẫu: bàn giao bốn kiện, chỉ hai kiện được nhận

Người gửi S01 đã chỉ định kho W01 nhận hàng hoàn, có hiệu lực cho lô BH-07. Bảng kê phiên bản 1 có bốn kiện, mỗi kiện là một đơn vị vận chuyển nguyên vẹn. Tất cả đã được xác định phải hoàn; không có chia nhận bên trong kiện. Hai kiện thuộc vận đơn VD-A, hai kiện thuộc VD-B. Kho W01 có quyền nhận kiện có ghi chú bao gói theo quy trình đã thống nhất.

| Kiện | Vận đơn | Dữ kiện tại điểm nhận | Kết quả hai bên xác nhận |
|---|---|---|---|
| K01 | VD-A | Đúng mã, bao gói bình thường | Nhận |
| K02 | VD-A | Đúng mã, móp góc bao ngoài; không mở kiện | Nhận có ghi chú móp góc, đưa khu chờ kiểm |
| K03 | VD-B | Đúng mã nhưng niêm phong bất thường; kho không nhận theo quyền hiện có | Từ chối; bên vận chuyển sẽ đưa về H01 theo điều phối |
| K04 | VD-B | Có trên bảng kê nhưng chưa được đưa ra khỏi xe, chưa qua đối chiếu | Chưa xuất trình; vẫn do bên vận chuyển giữ |

K01 được quét hai lần do người thao tác bấm lại. Sau khi hai bên xác nhận, số kiện nhận duy nhất vẫn là hai: K01 và K02. Không tính thành ba và không tăng tồn K01 lần thứ hai.

Kết quả đúng của BH-07:

- Dự kiến: 4 kiện; đã nhận: 2; từ chối: 1; chưa xuất trình: 1; chờ kết luận: 0.
- Tổng đối chiếu: `4 = 2 + 1 + 1 + 0`; mức hoàn thành theo số kiện của bảng kê là `2/4 = 50%`.
- BH-07 ở trạng thái bàn giao một phần. VD-A có thể kết thúc chặng hoàn của hai kiện thuộc phạm vi này khi bằng chứng đầy đủ; VD-B chưa kết thúc.
- Kho W01 giữ K01 và K02. Bên vận chuyển tiếp tục chịu trách nhiệm giữ K03, K04 theo mốc chuyển trách nhiệm đã thống nhất.
- K02 được nhận có ghi chú, không kết luận nội dung bên trong đủ hoặc đạt chất lượng. Việc nhập tồn bán được chờ kết quả kiểm phẩm.
- K03 phải có xác nhận trở về H01; K04 cần đối chiếu tại xe rồi lập hướng bàn giao tiếp. Không ghi cả hai thành “kho W01 từ chối”.

Biên bản phải liệt kê bốn mã cùng kết quả tương ứng và phạm vi chữ ký nhận chỉ bao gồm K01, K02. Không để dòng tiêu đề “nhận đủ bốn kiện” rồi ghi chú nhỏ bên dưới rằng còn thiếu hai kiện.

Khi giao lại K03 hoặc K04, tạo lần bàn giao tiếp theo có liên kết BH-07. Lịch sử BH-07 vẫn là bàn giao một phần. Báo cáo tiến độ cuối cùng của lô có thể tổng hợp thêm kết quả mới, nhưng không sửa lịch sử để thể hiện rằng cả bốn đã được nhận trong lần đầu.

### Đầu ra hoàn chỉnh: biên bản chốt và công việc tiếp nối

Để hoàn thiện hồ sơ minh họa, giả định chỉ định nhận mang mã UQ-S01-07 còn hiệu lực tại lúc bàn giao; nhân viên BG-C07 đại diện bên vận chuyển và NV-W01-07 là người nhận có quyền của W01. Đây là mã vai trò minh họa, không phải thông tin cá nhân thật. Mốc chốt dưới đây là ngay sau giao nhận tại W01, trước khi xe về H01.

| Trường của biên bản | Giá trị đã chốt |
|---|---|
| Cuộc bàn giao và đường cơ sở | BH-07, phiên bản bảng kê 1, chủ hàng S01, phạm vi K01–K04 |
| Chỉ định và người tham gia | UQ-S01-07 chỉ định W01; đã đối chiếu quyền của NV-W01-07; bên giao BG-C07 |
| Mốc nghiệp vụ và ghi nhận | Bàn giao thực tế 10:10; máy chủ tiếp nhận 10:15 cùng ngày minh họa; hai mốc lưu riêng |
| Phạm vi kiểm tra | Kiểm mã, số kiện và tình trạng bao ngoài; không mở kiện, không xác nhận số lượng hoặc chất lượng bên trong |
| Tổng đối chiếu | E = {K01, K02, K03, K04}; A = {K01, K02}; R = {K03}; U = {K04}; P rỗng |
| Kết quả phiên | Bàn giao một phần, 2/4 kiện = 50%; VD-A hoàn tất chặng hoàn nếu đủ bằng chứng; VD-B còn mở |
| Phạm vi xác nhận hai bên | Cùng xác nhận kết quả cả bốn dòng; bên nhận chỉ tiếp nhận giữ K01, K02; không ký nhận đủ bốn kiện |
| Bộ bằng chứng | BB-BH07-v1 lưu bốn dòng và xác nhận của hai bên; ANH-K02 ghi móp góc; ANH-K03 ghi niêm phong bất thường; nhật ký quét liên kết từng mã |
| Kho và tiền | K02 vào khu chờ kiểm, chưa tăng tồn bán được; không dùng biên bản này làm chứng từ thu COD, phí hoặc hoàn tiền |

| Kiện | Kết quả hiệu lực | Người giữ và vị trí tại mốc chốt | Việc tiếp theo và người phụ trách |
|---|---|---|---|
| K01 | Nhận, quét lặp không làm tăng số lượng | W01, khu tiếp nhận hàng hoàn | Kho chuyển kiểm phẩm theo quy trình; một lần tiếp nhận duy nhất |
| K02 | Nhận có ghi chú móp góc, không mở kiện | W01, khu chờ kiểm | Kho lập yêu cầu kiểm phẩm có liên kết ANH-K02, không kết luận bên gây hỏng |
| K03 | Từ chối do niêm phong bất thường | Bên vận chuyển, xe C07 | Điều phối đưa về H01; chỉ đổi vị trí thành H01 sau xác nhận nhập thực tế; xác minh hướng bàn giao lại |
| K04 | Chưa xuất trình | Bên vận chuyển, xe C07 | Đối chiếu tại xe, xác định kế hoạch bàn giao tiếp có liên kết BH-07 |

Hồ sơ khép kín cuộc giao nhận tại W01 nhưng không đóng phần công việc chưa xong của K03, K04. Người phụ trách điều phối tiếp tục theo dõi hai kiện này đến khi có mốc giữ hàng mới và hướng xử lý hợp lệ. Bằng chứng nhắc trong mẫu là mã tham chiếu nội bộ minh họa; khi vận hành phải thay bằng hồ sơ thực sự tồn tại và truy xuất được.

### Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Chốt theo mã kiện và phiên bản, không theo số lần quét.** Nhờ vậy lần quét lại K01 chỉ bổ sung nhật ký, không làm mẫu số hoặc số thực nhận thay đổi. Việc bổ sung kiện sau khi ký đòi hỏi phiên bản và xác nhận mới.
2. **Lưu kết quả riêng với nơi giữ.** K03 và K04 đều chưa được W01 nhận nhưng khác nguyên nhân; ghi riêng giúp điều phối không gửi yêu cầu xử lý từ chối cho một kiện chưa được xuất trình.
3. **Giới hạn phạm vi chữ ký và ảnh.** Chữ ký nhận hai kiện cùng ảnh bao ngoài bảo vệ tính chính xác của hồ sơ, không bị diễn giải thành đã nhận đủ bốn kiện hoặc kiểm đủ hàng bên trong.
4. **Tách các vòng hoàn tất.** VD-A có thể kết thúc vận chuyển hoàn, nhưng kiểm phẩm K02 và đối soát tiền vẫn theo hồ sơ riêng. Không dùng một trạng thái đóng để kéo theo tồn bán được hoặc xóa chênh lệch COD.

**Nhánh ngoại lệ:** Nếu tại cửa kho xuất hiện người thay NV-W01-07 nhưng chưa xác thực được quyền nhận, dừng bước chấp nhận mới, ghi nơi giữ thực tế và liên hệ đầu mối được duyệt để xác minh. Không mượn chữ ký hoặc coi tên W01 trên bảng kê là đủ quyền. Nếu được xác minh hợp lệ, tiếp tục chốt theo phiên bản còn hiệu lực; nếu không, ghi lần bàn giao chưa thành công và kế hoạch giữ hàng, không tái sử dụng biên bản mẫu đã ký như thể việc nhận đã diễn ra.

## 11. Chuyển quy tắc vận hành thành tiêu chí nghiệm thu

Tiêu chí cần kiểm tra cả số lượng, trách nhiệm giữ hàng và bằng chứng, không chỉ kiểm tra màu trạng thái trên màn hình.

| Ca nghiệm thu | Dữ kiện và hành động | Kết quả mong đợi |
|---|---|---|
| Nhận đủ | Mọi kiện trong phiên bản bảng kê được đúng người có quyền nhận; bằng chứng đầy đủ | Từng kiện được nhận một lần; bảng kê bàn giao đủ; nơi giữ cập nhật đúng |
| Nhận một phần | Dùng đúng bốn kiện BH-07 và kết quả ở mục 10 | Hai kiện nhận, một từ chối, một chưa xuất trình; bảng kê 50%, không kết thúc VD-B |
| Quét trùng cùng sự kiện | Thiết bị gửi lại xác nhận K01 đã được xử lý | Có thể tra cứu lần gửi lại; không tăng số nhận, không tạo nhập kho hoặc chuyển trách nhiệm lần hai |
| Hai kết luận xung đột | Một người chọn nhận K03, người khác chọn từ chối trước khi chốt | Báo xung đột, yêu cầu chốt theo quyền; không cùng lúc tồn tại hai kết quả hiệu lực |
| Sự kiện đến muộn | Bản ghi đang vận chuyển đến sau bằng chứng bàn giao đã hợp lệ | Lưu nhật ký; không kéo lùi trạng thái, không trả trách nhiệm về tài xế một cách tự động |
| Mất mạng được phép | Ghi nhận K01 ngoại tuyến rồi đồng bộ hai lần | Hiển thị chờ đồng bộ trước khi gửi; khi hợp lệ chỉ ghi nhận một kết quả; giữ cả thời điểm thực tế và tiếp nhận |
| Sai quyền hoặc điểm nhận | Người ký không thuộc phạm vi cho phép, hoặc kho không đúng chỉ định | Không hoàn tất bàn giao; ghi rõ ai đang giữ hàng và bước xác minh tiếp theo |
| Kiện ngoài bảng kê | Quét một mã không thuộc BH-07 | Không tự thêm vào phạm vi đã chốt hoặc nhập vào tồn S01; ghi ngoại lệ để đối chiếu |
| Thiếu bằng chứng | Chọn nhận đủ nhưng thiếu xác nhận bắt buộc theo quy trình | Chưa công bố bàn giao hoàn tất; giữ trạng thái chờ và chỉ rõ dữ liệu cần bổ sung |
| Lệch COD | Dùng ví dụ độc lập: phải thu 500.000, bảng kê ghi thu 480.000 | Tạo chênh lệch thiếu 20.000; không đổi thành COD 900.000 và không tự xóa chênh lệch khi hoàn hàng |
| Sửa hồ sơ đã chốt | Người có quyền xác minh một kiện bị xác nhận nhầm | Có nghiệp vụ điều chỉnh, lý do và bằng chứng; lưu kết quả cũ, cập nhật tác động liên quan có kiểm soát |

Một số bất biến cần được kiểm tra xuyên suốt:

1. Một kiện không đồng thời được ghi nhận do hai bên khác nhau giữ trong cùng một thời đoạn hiệu lực, trừ khi có mô hình trách nhiệm đã được mô tả rõ cho trường hợp đặc biệt.
2. Mỗi mã kiện chỉ được tính một lần trong tập thực nhận của một cuộc bàn giao.
3. Mỗi kiện chưa được nhận phải có nơi giữ hoặc ngoại lệ truy tìm có người phụ trách, không biến mất khỏi báo cáo vì bảng kê đã đóng.
4. Không có bằng chứng hoặc căn cứ nghiệp vụ thì không tạo thêm sự kiện giao nhận để làm đẹp chuỗi trạng thái.
5. Kết thúc bàn giao không tự kích hoạt hủy toàn bộ đơn, hoàn tiền, xóa nợ COD hoặc nhập hàng vào tồn bán được.

## 12. Theo dõi hiệu quả bàn giao

Báo cáo vận hành nên cho thấy số kiện đã thực nhận, số kiện chưa bàn giao theo lý do, thời gian chờ tại từng bên và số hồ sơ thiếu bằng chứng. Khi tính thời gian, cần tách thời điểm thực tế khỏi độ trễ đồng bộ; nếu không, một cuộc bàn giao ngoại tuyến dễ bị đánh giá thành giao trễ.

Tỷ lệ bàn giao đủ ngay lần đầu cần có mẫu số rõ ràng: theo cuộc bàn giao hay theo kiện, trong kỳ nào, có tính cuộc bị hủy trước xuất phát không. Số lần quét không phải sản lượng kiện hoàn. Tiền COD chênh lệch nên được theo dõi riêng với hàng chờ nhận để bộ phận chịu trách nhiệm có thể xử lý đúng việc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Gắn “đã hoàn” ngay khi xe về bưu cục hoàn | Nhầm điểm giữ trung gian với bên có quyền nhận cuối; chăm sóc khách hàng báo sai tiến độ | Sai: quét về bưu cục → hoàn tất. Đúng: chờ bàn giao; chỉ chuyển đã bàn giao sau chấp nhận và bằng chứng đúng phạm vi |
| Cho mọi người tại đúng địa chỉ ký nhận | Chỉ kiểm tra địa chỉ, bỏ phạm vi ủy quyền; có thể giao sai chủ hàng tại kho dùng chung | Đối chiếu mã chủ hàng, mã kho, hiệu lực chỉ định và vai trò người nhận; thiếu căn cứ thì chờ xác minh, ghi bên đang giữ |
| Lấy ba lần quét làm ba kiện đã nhận | Đếm bản ghi thay cho mã kiện duy nhất; tăng ảo số nhận và có thể nhập kho hai lần | Nhóm theo cuộc bàn giao và mã kiện; cùng sự kiện gửi lại không phát sinh kết quả mới; kết luận mâu thuẫn chuyển xử lý xung đột |
| Ghi mọi kiện chưa nhận là “kho từ chối” | Không phân biệt xuất trình với chưa xuất trình; đẩy sai trách nhiệm truy tìm sang kho nhận | Yêu cầu ghi có xuất trình hay chưa; K03 từ chối, K04 chưa xuất trình, kèm vị trí và đầu mối theo dõi riêng |
| Sự kiện đến sau ghi đè trạng thái hiện tại | Dùng giờ tiếp nhận máy chủ làm thứ tự nghiệp vụ duy nhất; làm lùi trạng thái sau khi đã chuyển giữ hàng | Đối chiếu lần bàn giao, phiên bản, giờ nghiệp vụ và bằng chứng; sự kiện cũ chỉ bổ sung lịch sử, sửa sai đi qua luồng được phân quyền |
| Ngoại tuyến nhưng thông báo hệ thống đã hoàn tất | Nhầm lưu cục bộ với đã kiểm tra trên máy chủ; điều phối không biết còn chờ đồng bộ hoặc xung đột | Hiển thị “đã ghi nhận trên thiết bị, chờ đồng bộ”, lưu bằng chứng thực nhận; khi kết nối lại kiểm tra quyền và phiên bản trước công bố hợp lệ |
| Nhận có ghi chú rồi tự tăng tồn bán được hoặc xóa lệch COD | Gộp giao nhận vật lý, kiểm phẩm và đối soát tiền; bán hàng chưa đạt hoặc làm mất nghĩa vụ tiền | Tách kết quả vận chuyển, khu chờ kiểm và hồ sơ tiền; chỉ tăng tồn theo kết quả kiểm phẩm, chỉ điều chỉnh COD theo chứng từ được duyệt |

## Bài thực hành

Các bài dưới đây là các ca **độc lập**, không cộng số kiện hoặc tiền giữa các bài. Áp dụng mô hình nhận nguyên kiện, hàng thông thường, không tự mở kiện hay đổi điểm nhận ngoài thẩm quyền.

1. **Phân loại và tính kết quả.** Bảng kê TH-01 phiên bản 1 có E = {A1, A2, A3, A4, A5}. Người nhận đúng quyền chấp nhận A1 bình thường, A2 có ghi chú bao ngoài được phép; A3 đã xuất trình nhưng bị từ chối; A4 chưa ra khỏi xe; A5 đã xuất trình nhưng còn chờ kết luận. A1 bị quét hai lần. Hãy liệt kê A, R, U, P; tính tỷ lệ nhận theo kiện duy nhất; xác định trạng thái bảng kê và bên tiếp tục giữ từng phần, giả định chưa có chuyển giữ nào khác.
2. **Thẩm quyền và yêu cầu đổi kho.** Bảng kê TH-02 gồm B1, B2, chỉ định kho W02 còn hiệu lực, doanh nghiệp không cho bàn giao ngoại tuyến. Khi mất mạng, một người tự xưng nhận thay đề nghị đưa sang W03 qua tin nhắn cá nhân; không có căn cứ quyền nhận được duyệt và cũng chưa xác minh việc đổi kho. Hàng còn trên xe do bên vận chuyển giữ. Hãy lập quyết định cho chuyến hiện tại, tối thiểu bốn dữ liệu cần ghi và điều kiện để tiếp tục, không tự tạo xác nhận nhận hàng.
3. **Sự kiện trễ, gửi lại và xung đột.** TH-03 cho phép ghi nhận ngoại tuyến với bảng kê phiên bản 2 đã tải trước, quyền nhận còn hiệu lực. C1 được người có quyền nhận lúc 10:10; thiết bị lưu đủ xác nhận và ảnh. Máy chủ nhận bản này lúc 10:15 và bản gửi lại cùng sự kiện lúc 10:16; lúc 10:20 mới nhận quét “đang vận chuyển” phát sinh 09:30. Lúc 10:21 xuất hiện kết luận “từ chối C1” của nhân viên khác, chưa chốt. Hãy viết kết quả hiệu lực, cách xử lý từng bản đến sau và nội dung cần xác minh trước khi giải quyết xung đột.
4. **Thiết kế nghiệm thu tích hợp.** Lô TH-04 có D1 thuộc VD-D được W04 nhận đúng quyền, đủ bằng chứng; D2 cùng vận đơn chưa xuất trình và vẫn trên xe. W04 chỉ kiểm bao ngoài, chưa kiểm phẩm. Độc lập với giá trị hai kiện, hồ sơ thu hộ chặng đi đã có căn cứ COD phải thu 620.000 đồng, bảng kê ghi đã thu 600.000 đồng; chưa có chứng từ nộp hoặc chuyển tiền. Hãy tính kết quả bàn giao và lệch COD, rồi viết ít nhất bốn tiêu chí Given–When–Then phủ bàn giao một phần, nơi giữ, tồn bán được và tài chính.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **TH-01:** A = {A1, A2}; R = {A3}; U = {A4}; P = {A5}. Kiểm tra `5 = 2 + 1 + 1 + 1`; tỷ lệ `2/5 = 40%`, trạng thái bàn giao một phần. Kho nhận giữ A1, A2; bên vận chuyển vẫn giữ A3, A4, A5 do chưa có chấp nhận chuyển giữ hợp lệ. Quét lại A1 không tăng số kiện. A2 vẫn chờ kiểm phẩm nếu mới kiểm bao ngoài; A5 cần đầu mối chốt kết quả, không được tự đổi thành nhận.
2. **TH-02:** Chưa bàn giao B1, B2, không tự đổi W02 sang W03 và không chốt ngoại tuyến. Ghi mã kiện và phiên bản, nơi xe đang giữ hàng, người/nguồn yêu cầu đổi kho, thời điểm mất mạng và yêu cầu, tình trạng bao gói, đầu mối xác minh và hướng giữ hàng. Dùng kênh dự phòng được doanh nghiệp cho phép hoặc hoãn. Chỉ tiếp tục sau khi có chỉ định điểm nhận hợp lệ còn hiệu lực, xác minh người nhận đúng quyền và khôi phục được cách xác nhận theo quy trình; lời nhắn chưa kiểm chứng không thay thế ba điều kiện đó.
3. **TH-03:** Khi bản 10:15 được kiểm tra đúng quyền, phiên bản và bằng chứng, C1 có kết quả nhận hợp lệ; lưu 10:10 là giờ nghiệp vụ và 10:15 là giờ tiếp nhận. Bản 10:16 không sinh thêm lần nhận hoặc nhập kho. Bản 10:20 bổ sung lịch sử di chuyển 09:30, không kéo lùi kết quả. Kết luận 10:21 được đánh dấu xung đột, không ghi đè xác nhận đã chốt và không tự công nhận từ chối. Người có quyền kiểm tra cùng mã kiện, cuộc bàn giao, phiên bản, vai trò hai người, bằng chứng hiện trường và nơi giữ thực tế; nếu phát hiện xác nhận sai, mở điều chỉnh có lý do và dấu vết thay vì xóa hồ sơ.
4. **TH-04:** Nhận 1/2 kiện = 50%; VD-D chưa hoàn tất chặng hoàn; W04 giữ D1, bên vận chuyển giữ D2. Thiếu COD `620.000 − 600.000 = 20.000 đồng`; chưa biết tiền đã nộp hoặc chuyển vì thiếu chứng từ. Bộ tiêu chí tối thiểu:
   - **Given** bảng kê hai kiện, **When** chỉ D1 được nhận hợp lệ, **Then** bảng kê bàn giao một phần, không đóng VD-D, không tính D2 vào chữ ký nhận.
   - **Given** D2 chưa xuất trình, **When** chốt phiên tại W04, **Then** lưu D2 do bên vận chuyển giữ trên xe và giao điều phối theo dõi, không gán lý do kho từ chối.
   - **Given** D1 mới được kiểm bao ngoài, **When** W04 tiếp nhận, **Then** ghi vào khu chờ kiểm và không tăng tồn bán được chỉ nhờ ký nhận; kiểm phẩm là bước riêng.
   - **Given** COD phải thu 620.000 và bảng kê đã thu 600.000, **When** đối soát, **Then** mở lệch thiếu 20.000, yêu cầu xác minh chứng từ, không coi ký nhận hàng là đã nộp/chuyển tiền hoặc là căn cứ xóa lệch.

</details>

## Câu hỏi tự kiểm tra

1. K02 được kho nhận nguyên kiện có ghi chú móp góc. Có đủ căn cứ kết luận mọi sản phẩm bên trong đạt chất lượng không?
2. Nếu lần hai của BH-07 chỉ nhận thêm K04, số kiện còn chưa bàn giao trong phạm vi lô là bao nhiêu? Có sửa BH-07 thành nhận ba kiện ở lần đầu không?
3. Vì sao không được dùng nhật ký quét lên xe làm bằng chứng người gửi đã nhận lại hàng?
4. Một bảng kê có hai kiện đã nhận hợp lệ nhưng vẫn còn chênh lệch COD. Những trạng thái nào được kết thúc, những việc nào phải tiếp tục theo dõi?
5. Khi thiết bị ngoại tuyến gửi xác nhận nhận hàng đến sau một yêu cầu đổi kho, cần đối chiếu những dữ liệu gì trước khi chốt?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–5</summary>

1. Không. Phạm vi xác nhận mới là nguyên kiện và tình trạng bao ngoài; chất lượng bên trong cần kiểm phẩm theo quy trình.
2. Còn một kiện là K03. Lần đầu vẫn ghi nhận hai kiện; lần tiếp theo ghi K04, và báo cáo lũy kế có ba kiện đã nhận duy nhất.
3. Quét lên xe chứng minh một bước xuất hoặc chất hàng, chưa có ý chí chấp nhận và bằng chứng thực nhận của người gửi hay kho được chỉ định.
4. Có thể kết thúc bàn giao vật lý đối với đúng phần đã nhận khi đủ điều kiện; bảng kê tổng thể chỉ kết thúc nếu toàn bộ phạm vi được xử lý hợp lệ. Hồ sơ COD vẫn phải đối soát, không bị xóa bởi trạng thái hàng.
5. Đối chiếu thời điểm hiệu lực của chỉ định, thời điểm thực tế bàn giao, phạm vi ủy quyền, phiên bản bảng kê, người xác nhận và bằng chứng. Không lấy riêng thứ tự đến máy chủ để quyết định ai đã nhận kiện.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã kiện liên kết được vận đơn gốc và phạm vi hoàn, không coi các lần quét là kiện mới.
- [ ] Chủ hàng, điểm nhận, người nhận và hiệu lực ủy quyền được kiểm tra trước khi cho phép chấp nhận.
- [ ] Bằng chứng xác nhận gắn đúng phiên bản bảng kê; thêm hoặc rút kiện có căn cứ và dấu vết phiên bản.
- [ ] Mọi kiện thuộc bảng kê nằm trong đúng một tập A, R, U hoặc P; tổng các tập khớp tập E.
- [ ] Từ chối và chưa xuất trình có mã kết quả riêng, không dùng thay thế nhau.
- [ ] Phạm vi chữ ký chỉ rõ các kiện thực nhận và giới hạn kiểm tra bên ngoài hoặc đồng kiểm được phép.
- [ ] Mỗi kiện chưa nhận có người giữ, vị trí biết gần nhất và người phụ trách xử lý; vị trí chưa xác minh có ngoại lệ truy tìm.
- [ ] Quét trùng hoặc gửi lại không tăng số kiện nhận, không nhập kho và không chuyển trách nhiệm lần hai.
- [ ] Sự kiện trễ không tự kéo lùi kết quả đã chốt; kết luận xung đột phải qua đối chiếu và phân quyền.
- [ ] Ngoại tuyến chỉ được dùng khi quy trình cho phép, phân biệt lưu trên thiết bị, đồng bộ hợp lệ và chờ xử lý xung đột.
- [ ] Nhận có ghi chú không tự tăng tồn bán được; COD, phí và bồi thường có hồ sơ đối soát riêng.
- [ ] Điều chỉnh hồ sơ đã ký và bàn giao lại lưu lịch sử, căn cứ, người duyệt; không sửa phiên đầu thành đã nhận đủ.

## Ghi nhớ

Điểm cốt lõi là chốt được **đúng kiện, đúng bên nhận, đúng phạm vi xác nhận và đúng nơi giữ hàng sau mỗi lần bàn giao**. Khi bốn yếu tố này rõ ràng, trạng thái hoàn và số liệu kho mới phản ánh vận hành; các việc kiểm phẩm, tranh chấp và tài chính có thể tiếp tục mà không làm mất dấu hàng hóa.

## Tài liệu tham khảo

1. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/sscc). Tra cứu định danh duy nhất cho đơn vị logistics và cách liên kết mã với hồ sơ theo dõi; định danh không thay thế xác nhận nhận hàng.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cứu mô hình sự kiện truy xuất để phân biệt đối tượng, thời điểm, địa điểm và bước nghiệp vụ trong chuỗi giao nhận; dùng để rà nội dung nhật ký chứ không bắt buộc triển khai một công nghệ cụ thể.
3. [UNECE — Transport, Công ước CMR và Nghị định thư bổ sung e-CMR](https://unece.org/transport). Tra cứu văn bản chính thức về chứng từ và trở ngại giao nhận trong vận tải đường bộ quốc tế. Chỉ đối chiếu khi loại hình vận chuyển và hợp đồng thuộc phạm vi áp dụng; không dùng làm quy định mặc định cho mọi lô chuyển hoàn nội địa.
