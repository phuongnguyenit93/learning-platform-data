# Xử lý kiện thiếu khi chốt bàn giao cho đơn vị vận chuyển

> **Trọng tâm bài học:** Chốt bàn giao theo từng mã kiện và bằng chứng tiếp nhận, đồng thời giữ phần thiếu thành hồ sơ có người xử lý. **Nguyên tắc cốt lõi:** Đóng một phần chỉ kết thúc phần đã đủ căn cứ, không biến kiện chưa rõ vị trí thành đã xuất, không xóa trách nhiệm phần tồn và không tự sinh kết quả giao hàng hay tiền COD.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thiếu kiện vật lý, thiếu bằng chứng bàn giao và sai lệch danh sách dự kiến.
- Thiết lập đối soát theo danh tính kiện, không chỉ theo tổng số lượng.
- Mô tả điều kiện đóng đủ, đóng một phần, chặn chốt và mở hồ sơ ngoại lệ.
- Giữ liên kết giữa đơn hàng, kiện hàng, vận đơn và các lần giao khi chia phần xuất.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện sai thứ tự, thiết bị mất kết nối và thay đổi COD.

## 1. Bài toán: thiếu một kiện không có nghĩa là cả chuyến chưa đi

Một chuyến xuất kho có 12 kiện trong kế hoạch nhưng nhân viên chỉ đối chiếu được 9 kiện với đơn vị vận chuyển. Nhấn “Hoàn tất bàn giao” cho đủ 12 kiện sẽ tạo ra ba kiện đã rời kho trên hệ thống dù chưa có bằng chứng. Giữ cả chuyến ở trạng thái chưa xuất lại che khuất trách nhiệm đối với 9 kiện thực sự đã giao. Cách xử lý đúng phải phản ánh đồng thời **phần đã bàn giao có chứng cứ** và **phần tồn cần xử lý có người chịu trách nhiệm**.

Bài học này tập trung vào phân tích nghiệp vụ ở điểm chốt bàn giao từ kho sang đơn vị vận chuyển. Mục tiêu không phải thiết kế một nút đóng chuyến, mà xác định: kiện nào được chốt, kiện nào phải giữ lại, chứng cứ nào đủ tin cậy, ai quyết định, và làm sao xử lý thông tin đến muộn mà không viết lại lịch sử.

> Các mã, số tiền, ngưỡng thời gian và quyền phê duyệt trong bài là dữ liệu, chính sách giả lập để luyện phân tích. Khi áp dụng, BA phải xác nhận với chủ quy trình và từng đối tác; không mặc định mọi đơn vị vận chuyển đều nhận bàn giao một phần.

## 2. Chốt đúng đối tượng và ranh giới trách nhiệm

### 2.1. Bốn đối tượng dễ bị nhập làm một

| Đối tượng | Câu hỏi nghiệp vụ | Ảnh hưởng khi thiếu một kiện |
|---|---|---|
| Đơn hàng | Khách đã đặt và được cam kết nhận những mặt hàng nào? | Có thể chỉ xuất một phần; chưa đủ căn cứ kết luận toàn đơn đã giao khách |
| Kiện hàng | Đơn vị vật lý có mã nhận diện nào đang được di chuyển? | Là đơn vị chính để kiểm tra hiện diện và đối chiếu bàn giao trong bài này |
| Vận đơn | Hồ sơ vận chuyển nào liên kết kiện, dịch vụ, người nhận và nghĩa vụ thu tiền? | Một hoặc nhiều kiện có thể thuộc cùng vận đơn, tùy mô hình đối tác |
| Lần giao | Một lần thực hiện giao tại địa chỉ người nhận với kết quả riêng | Chưa phát sinh chỉ vì kiện đã được bàn giao ở kho; không dùng số lần quét xuất kho làm số lần giao |

Một đơn hàng có thể tách thành nhiều kiện. Một vận đơn nhiều kiện có thể bị ràng buộc nhận đủ bộ. Ngược lại, một số đối tác cho phép nhận một phần nhưng yêu cầu lập chứng từ riêng. BA phải ghi rõ quan hệ đang được sử dụng thay vì mặc định “mỗi đơn = mỗi kiện = mỗi vận đơn”.

Ngoài bốn đối tượng trên cần nhận diện **đợt bàn giao**: một tập kiện được hai bên đối chiếu trong một phạm vi xác định, gắn kho, cửa xuất, đối tác và chứng từ. Đợt bàn giao không nhất thiết trùng một xe, một chuyến vận chuyển hay một đơn hàng. Nếu đổi xe nhưng trách nhiệm và danh sách không đổi, quy tắc nghiệp vụ phải chỉ ra có cần tạo đợt mới hay chỉ cập nhật phương tiện.

### 2.2. Bốn lớp trạng thái phải tách biệt

1. **Kế hoạch:** kiện được dự kiến xuất trong đợt nào.
2. **Vật lý:** bằng chứng gần nhất cho thấy kiện đang ở đâu, do ai giữ.
3. **Bàn giao:** bên nhận đã xác nhận tiếp nhận kiện hay chưa.
4. **Xử lý sai lệch:** thiếu bằng chứng, đang tìm, đã tìm thấy, đã chuyển sang đợt khác hoặc đã có kết luận mất.

“Đã quét ra cửa xuất” chỉ chứng minh một thao tác tại một điểm kiểm soát nếu thao tác đó hợp lệ. Nó không tự chứng minh đối tác đã nhận. “Đã in vận đơn” cũng không chứng minh kiện đã rời kho. Ngược lại, khi có chứng từ hai bên xác nhận nhận hàng mà dữ liệu máy quét chưa đồng bộ, không được kết luận kiện vẫn ở kho chỉ vì màn hình chưa thấy sự kiện.

**Nguyên tắc trọng tâm:** trạng thái đóng của đợt không được ghi đè trạng thái của từng kiện. Đợt có thể “đã đóng một phần” trong khi một số kiện đã bàn giao, số khác vẫn thuộc trách nhiệm kho.

## 3. Phân loại sai lệch trước khi quyết định

Từ “thiếu” thường gộp nhiều hiện tượng khác nhau. Mỗi loại đòi hỏi một đường xử lý khác.

| Loại sai lệch | Dấu hiệu ban đầu | Cần xác minh | Không được tự động làm |
|---|---|---|---|
| Thiếu vật lý trong tập dự kiến | Có tên trên danh sách nhưng không tìm được tại điểm bàn giao | Lần quét cuối, vị trí, người thao tác, khu đóng gói, khu giữ hàng | Đánh dấu đã bàn giao hoặc kết luận mất ngay |
| Có hàng nhưng chưa đủ chứng cứ | Hai bên khai đã giao/nhận, dữ liệu chưa thể hiện đủ | Bảng kê ký nhận, mã kiện, người ký, sự kiện ngoại tuyến | Gán trách nhiệm theo bên gửi thông tin trước |
| Sai kế hoạch | Kiện chưa hoàn tất đóng gói nhưng vẫn nằm trong đợt | Điều kiện sẵn sàng, phiên bản danh sách, thay đổi cắt đợt | Xóa kiện khỏi kế hoạch cũ mà không lưu dấu |
| Sai nhận diện | Nhãn nhòe, quét nhầm nhãn cũ, mã không khớp | Mã kiện gốc, lịch sử đổi nhãn, đặc điểm kiện theo quy trình | Dùng một mã mới để bù cho kiện thiếu khác |
| Kiện ngoài danh sách | Có mặt ở cửa xuất nhưng không thuộc đợt | Đợt hợp lệ, đối tác, tuyến, quyền bổ sung | Nhận vào đợt chỉ để số lượng khớp |
| Chênh đếm do sự kiện | Số lượt quét nhiều nhưng số mã duy nhất ít | Quét trùng, trạng thái đảo chiều, bản ghi đồng bộ muộn | Cộng mỗi lượt quét thành một kiện |
| Tranh chấp trách nhiệm giữ hàng | Kho nói đã giao, đối tác nói chưa nhận hoặc ngược lại | Bằng chứng hai phía và điểm chuyển trách nhiệm được thỏa thuận | Đóng sạch sai lệch bằng một ghi chú tự do |

Với thông tin chưa đủ, dùng trạng thái trung gian đúng nghĩa như “đang xác minh bàn giao”. Không dùng “thất lạc” chỉ để đưa kiện ra khỏi màn hình xuất kho. Kết luận mất hàng thường thuộc quy trình điều tra và bồi hoàn riêng, sau khi đối chiếu bằng chứng và thẩm quyền.

## 4. Đối soát theo tập mã kiện và phiên bản danh sách

### 4.1. Định nghĩa các tập tại một thời điểm chốt

Trong mô hình giả lập, với một phiên bản danh sách đã được xác nhận:

- `P`: các mã kiện dự kiến bàn giao, không trùng mã.
- `A`: các mã thuộc `P` đã đủ chứng cứ được bên vận chuyển chấp nhận.
- `H`: các mã thuộc `P` đã xác minh chưa bàn giao và đang giữ tại kho, có vị trí rõ.
- `M`: các mã thuộc `P` chưa có chứng cứ bàn giao và chưa xác định được vị trí vật lý.
- `Q`: các mã thuộc `P` còn xung đột hoặc đang chờ xác minh việc tiếp nhận.
- `X`: các mã quan sát được nhưng không thuộc `P`.

Tại cùng một ảnh chụp đối soát, bốn tập `A`, `H`, `M`, `Q` phải không giao nhau và bao phủ toàn bộ `P`:

```text
P = A ∪ H ∪ M ∪ Q
|P| = |A| + |H| + |M| + |Q|
Phần tồn chưa bàn giao R = H ∪ M ∪ Q
X được xử lý riêng, không dùng để bù cho R.
```

Đây là **quy ước phân loại cho bài học**, không phải trạng thái chuẩn áp dụng bắt buộc cho mọi doanh nghiệp. Một sự kiện mới có thể làm kiện chuyển nhóm nhưng không thể khiến kiện đồng thời vừa đã nhận vừa còn ở kho trong cùng một phiên bản đối soát.

Hai bên cùng báo “nhận 9 kiện” chưa đủ. Nếu kho ghi `K01…K09` nhưng đối tác ghi `K01…K08, K13`, tổng lượng giống nhau vẫn có một mã dự kiến thiếu và một mã ngoài danh sách. Bảng kê phải cho phép đối chiếu danh tính, không chỉ một ô nhập số tổng.

### 4.2. Khóa phạm vi, không khóa sự thật

Trước chốt phải biết đang đối soát phiên bản nào. Một ảnh chụp cần gắn:

- Mã đợt, phiên bản, kho, điểm bàn giao và đối tác.
- Danh sách mã kiện dự kiến và các thay đổi được duyệt so với phiên bản trước.
- Thời điểm nghiệp vụ kết thúc tiếp nhận cùng thời điểm hệ thống lập ảnh chụp.
- Tập được nhận, phần tồn, kiện ngoài danh sách và hồ sơ ngoại lệ liên quan.
- Người xác nhận mỗi bên và bằng chứng đi kèm.

Không xóa `M` khỏi `P` rồi tuyên bố “đã giao đủ 100%”. Nếu thay đổi kế hoạch hợp lệ, giữ lịch sử phiên bản trước và lý do loại khỏi đợt; đồng thời duy trì một thước đo theo kế hoạch gốc để không che khuất sai lệch.

“Khóa danh sách” nghĩa là mọi thay đổi tiếp theo phải có kiểm soát. Nó không có nghĩa từ chối bằng chứng hợp lệ đến muộn. Bằng chứng mới được xem xét qua quy trình bổ sung hoặc hiệu chỉnh, không sửa ngầm bảng kê đã ký.

## 5. Quy trình xử lý tại cửa xuất

### 5.1. Phát hiện và khoanh phạm vi

Khi phát hiện thiếu, nhân viên xuất kho tạo sai lệch gắn với đúng mã kiện và đợt. Ghi lại số lượng theo danh sách, số mã đã đối chiếu, vị trí bàn giao, người phát hiện và dữ kiện đầu tiên. Không đóng toàn bộ cửa xuất nếu chỉ một đợt bị ảnh hưởng, trừ khi điều kiện kiểm soát tại kho yêu cầu.

Đồng thời xác định phần có thể tiếp tục: liệu các kiện đã được đối tác xác nhận có thể rời kho độc lập không, có đơn hoặc vận đơn bắt buộc đủ bộ không, và thay đổi đó có ảnh hưởng thu hộ hay cam kết dịch vụ không. Đây là quyết định nghiệp vụ, không chỉ là quyết định của trưởng ca vì xe đang chờ.

### 5.2. Tìm có mục tiêu, không quét lại vô hạn

Truy vết từ sự kiện đáng tin gần nhất của từng kiện thiếu:

1. Kiện đã được đóng gói và xác nhận sẵn sàng xuất chưa?
2. Sau lần đó có chuyển khu, giữ kiểm tra, tháo kiện hay đổi nhãn không?
3. Có quét vào sai lồng, sai cửa xuất hoặc sai đợt không?
4. Có người ghi nhận giao bằng chứng từ dự phòng vì mất kết nối không?
5. Có dấu hiệu hệ thống nhận trễ hoặc nhận bản ghi đảo thứ tự không?

Kết quả tìm phải là một kết luận có căn cứ: tìm thấy tại vị trí cụ thể, bằng chứng tiếp nhận được bổ sung, sai nhãn được xác minh, hoặc chưa tìm thấy sau các bước đã thực hiện. “Đã hỏi mọi người” không đủ để xác nhận vị trí.

Thời lượng tìm ban đầu và cấp báo động là chính sách cấu hình theo vận hành. Không nên đặt một thời gian cứng cho mọi kho, tuyến và cam kết dịch vụ. Hết thời gian tìm không làm phát sinh bằng chứng bàn giao.

### 5.3. Hai bên đối chiếu phần thực nhận

Đơn vị vận chuyển xác nhận danh sách thực nhận theo cơ chế thỏa thuận: bảng kê điện tử có xác nhận, chứng từ ký nhận hoặc phương án dự phòng đã được duyệt. Nếu chỉ một bên sửa số lượng, phần đó vẫn chưa được coi là đồng thuận.

Chứng từ phải tách rõ “danh sách dự kiến”, “danh sách được nhận” và “ngoại lệ”. Chữ ký bên dưới một bảng 12 kiện nhưng ghi tay “thiếu 3” mà không chỉ rõ mã thiếu có thể không đủ khả năng truy trách nhiệm. BA cần yêu cầu đánh dấu từng mã hoặc đính kèm danh sách ngoại lệ có liên kết không mơ hồ.

### 5.4. Quyết định và tạo phần tồn

Nếu được phép đóng một phần, hệ thống chốt chỉ những kiện đủ điều kiện trong `A`. Mỗi mã trong `R` phải có hồ sơ theo dõi và người chịu trách nhiệm tiếp theo, kể cả chưa tìm thấy. Với kiện đang giữ, ghi vị trí và điều kiện để đưa vào đợt sau. Với kiện chưa tìm thấy, giao đầu mối điều tra và thời hạn cập nhật theo chính sách.

Không dùng một người nhận danh nghĩa cho mọi phần tồn để hoàn tất màn hình. Người nhận trách nhiệm cần là vai trò vận hành có quyền và khả năng xử lý, kèm cơ chế nhận việc và leo thang nếu quá hạn.

### 5.5. Đóng đợt không đồng nghĩa đóng hồ sơ thiếu

Sau khi đóng một phần:

- Các kiện được nhận phản ánh đúng mốc bàn giao và bằng chứng của mình.
- Phần tồn không tự chuyển sang “đang vận chuyển”.
- Các đơn liên quan thể hiện xuất một phần khi phù hợp, không thành “đã giao khách”.
- Hồ sơ tìm kiếm và ngoại lệ vẫn mở đến khi có kết quả được phê duyệt.
- Bàn giao phần tồn ở lần sau tạo chứng từ tiếp nối, không cộng lặp vào lần trước.

```mermaid
flowchart TD
    A["Chênh lệch khi đối chiếu"] --> B["Khóa phiên bản và nhận diện từng mã"]
    B --> C["Kiểm tra vị trí và bằng chứng hai phía"]
    C --> D{"Còn tranh chấp việc tiếp nhận?"}
    D -->|Có| E["Chặn chốt theo chính sách; phân công xác minh"]
    E --> C
    D -->|Không| F{"Đã nhận đủ phạm vi?"}
    F -->|Có| G["Chốt đủ với chứng từ hợp lệ"]
    F -->|Không| H{"Được phép nhận một phần?"}
    H -->|Không| I["Giữ hoặc điều chỉnh kế hoạch có phê duyệt"]
    H -->|Có| J["Chốt tập đã nhận và lập phần tồn"]
    J --> K["Theo dõi từng kiện tồn đến kết luận"]
```

Trong sơ đồ, chặn chốt không cho phép xóa thực tế đã giao. Nếu hàng đã rời kho trước khi phát hiện tranh chấp, phải ghi nhận bằng chứng hiện có và mở ngoại lệ bàn giao đang xác minh, thay vì “đưa về kho” trên hệ thống. Quy trình khẩn phải chỉ rõ người được quyết định khi không thể giữ phương tiện để đối chiếu.

## 6. Bảng quyết định và các bất biến nghiệp vụ

### 6.1. Bảng quyết định chốt

| Tình huống sau xác minh | Điều kiện bổ sung | Quyết định trong mô hình giả lập | Theo dõi tiếp |
|---|---|---|---|
| `A = P`, không có xung đột | Chứng từ và xác nhận hợp lệ | Chốt đủ | Lưu chứng từ, kết thúc đối soát đợt |
| `A` nhỏ hơn `P`, `Q` rỗng | Đối tác cho phép nhận một phần; không vi phạm ràng buộc đủ bộ | Chốt một phần với danh sách chính xác | Tạo phần tồn, người xử lý và liên kết đơn/vận đơn |
| `A` nhỏ hơn `P`, `Q` rỗng | Vận đơn nhiều kiện bắt buộc nhận đủ | Không chốt nhận một phần cho vận đơn đó | Thỏa thuận giữ lại hoặc tách hợp lệ trước khi chốt |
| `Q` chưa rỗng | Chưa có cơ chế xác nhận thay thế được chấp thuận | Chưa đủ điều kiện chốt đợt bình thường | Xác minh từng mã; xử lý tình huống hàng đã rời kho riêng |
| Có mã `X` tại cửa xuất | Chưa xác nhận thuộc đợt | Tách riêng mã ngoài danh sách | Xác minh nguồn, đợt đúng; không bù số lượng |
| Không có kiện nào được nhận | Chỉ có kế hoạch hoặc quét chuẩn bị | Không tạo bàn giao thành công | Đóng theo kết quả không thực hiện/hủy kế hoạch nếu được phép |
| Bằng chứng hợp lệ đến sau chốt | Xác định được mã và đợt; có thẩm quyền duyệt | Bổ sung hoặc hiệu chỉnh có phiên bản | Tính lại phần tồn, giữ nguyên lịch sử trước đó |

“Chưa đủ điều kiện” khác “không bao giờ được làm”. Bảng quyết định phải nêu rõ có đường xử lý ngoại lệ nào, ai duyệt và cần bằng chứng gì. Không tạo quyền bỏ qua mọi kiểm soát chỉ bằng nhập lý do.

### 6.2. Các bất biến cần giữ

- Một kiện không được ghi nhận đã bàn giao thành công đồng thời trong hai đợt đang có hiệu lực cho cùng chặng.
- Mỗi lần chốt phải quy về được danh sách mã cụ thể và phiên bản chứng từ.
- Không có kiện biến mất khỏi cả tập đã nhận và phần tồn sau chốt.
- Kiện ngoài danh sách không thay thế kiện dự kiến, dù cùng kích thước hoặc cùng đơn hàng.
- Hủy hoặc hiệu chỉnh một xác nhận không xóa chứng cứ cũ; phải có lý do và người quyết định.
- Một đợt đã đóng một phần không kéo theo việc đóng hồ sơ mất hàng hoặc hoàn thành nghĩa vụ COD.
- Một thay đổi đến muộn không tự làm đảo trạng thái vật lý hiện tại về một mốc quá khứ.

## 7. Bộ dữ liệu tối thiểu để truy vết được

| Nhóm | Dữ liệu cần lưu | Vì sao có ý nghĩa vận hành |
|---|---|---|
| Danh tính | Mã kiện ổn định, nhãn đang hiệu lực, liên kết mã nhãn cũ nếu có | Tránh đổi nhãn làm sinh một kiện “mới” hoặc mất dấu kiện thiếu |
| Liên kết thương mại | Mã đơn, vận đơn, số thứ tự kiện trong bộ, ràng buộc nhận đủ bộ | Xác định tác động của thiếu một kiện lên phần còn lại |
| Phạm vi bàn giao | Mã đợt, phiên bản, đối tác, kho, điểm xuất | Ngăn lấy bằng chứng ở đợt khác để hợp thức hóa chênh lệch |
| Sự kiện | Loại thao tác, thời điểm xảy ra, thời điểm nhận vào hệ thống, người/thiết bị, địa điểm | Phân biệt sự kiện đến muộn với thao tác mới thực hiện |
| Bằng chứng | Danh sách được ký nhận, người xác nhận hai phía, tham chiếu tài liệu | Chứng minh kiện nào được chấp nhận, không chỉ ai nhấn nút |
| Ngoại lệ | Mã lý do, nhóm sai lệch, vị trí đã xác minh hoặc chưa rõ, đầu mối xử lý | Duy trì trách nhiệm cho phần tồn |
| Kiểm soát thay đổi | Giá trị trước/sau, lý do, phê duyệt, liên kết phiên bản thay thế | Giải trình khi bổ sung bằng chứng sau chốt |
| Tiền thu hộ | Nghĩa vụ COD theo chính sách, vận đơn/kiện liên quan, phiên bản chỉ dẫn thu | Ngăn thiếu kiện làm thay đổi số phải thu không được phép |

Mốc bàn giao cho đơn vị vận chuyển không phải bằng chứng giao hàng cho người nhận cuối. Bằng chứng giao hàng, thường được gọi là POD, thuộc mốc giao nhận sau đó. Nếu doanh nghiệp dùng cùng một loại tệp cho nhiều mốc, trường “loại bằng chứng” và “sự kiện được chứng minh” phải tách rõ để không lấy ảnh ký nhận ở cửa kho làm bằng chứng khách đã nhận hàng.

Chỉ thu thập thông tin cần cho đối soát và phân quyền người xem chứng từ. Không phát tán toàn bộ dữ liệu người nhận trong nhóm tìm kiện nếu mã kiện và vị trí đủ để phối hợp. Thời hạn lưu bằng chứng và quyền truy cập cần theo chính sách được doanh nghiệp xác nhận.

## 8. Quét trùng, sai thứ tự và mất kết nối

### 8.1. Quét trùng không làm tăng số kiện

Cần phân biệt hai trường hợp:

- Cùng một sự kiện được thiết bị gửi lại sau lỗi mạng: ghi nhận một lần về tác động nghiệp vụ.
- Hai lần quét thật của cùng mã kiện: có thể giữ cả hai dòng nhật ký để điều tra, nhưng không đếm thành hai kiện được nhận trong cùng đợt.

Vì vậy, “số lượt quét” là chỉ số thao tác, còn “số kiện đã nhận” dựa trên mã duy nhất và điều kiện chứng cứ. Quét lại để kiểm tra không phải thao tác bàn giao lần thứ hai. Nếu cùng mã xuất hiện ở hai vị trí không thể cùng đúng, mở xung đột để kiểm tra nhãn trùng hoặc nhập nhầm, không âm thầm chọn bản ghi sau cùng.

### 8.2. Sự kiện đến sai thứ tự không được kéo lùi hiện trạng

Ví dụ: lúc 15:14 hệ thống đã nhận xác nhận bàn giao hợp lệ của `K06`; đến 15:18 mới nhận bản ghi “đưa ra cửa xuất” xảy ra lúc 15:08. Bản ghi muộn bổ sung đường đi của kiện, không kéo `K06` về trạng thái “chờ bàn giao”.

BA cần chốt:

1. Thời điểm nào dùng để tái dựng diễn biến nghiệp vụ?
2. Thời điểm nào dùng để biết hệ thống đã nhìn thấy thông tin khi người dùng quyết định?
3. Nguồn nào có thẩm quyền xác nhận tiếp nhận, nguồn nào chỉ ghi thao tác nội bộ?
4. Xung đột nào được tự hòa giải, xung đột nào phải có người xác minh?

Không nên coi đồng hồ thiết bị luôn chính xác. Khi mốc giờ mâu thuẫn với trình tự có chứng cứ, lưu cả hai và chuyển xử lý theo quy tắc, không tự sửa giờ để câu chuyện “trông hợp lý”.

### 8.3. Mất kết nối cần quy trình bằng chứng dự phòng

Khi ngoại tuyến, màn hình phải phân biệt “đã ghi nhận cục bộ/chờ đồng bộ” với “đã được hệ thống chấp nhận”. Người giám sát không được kết luận thiếu hàng chỉ từ danh sách trực tuyến nếu còn thiết bị đang có sự kiện chưa gửi.

Phương án dự phòng được duyệt có thể dùng bảng kê hai bên ký với mã kiện rõ ràng. Khi nhập lại, liên kết bản ghi điện tử với chứng từ gốc và người xác minh. Đồng bộ không tự cho phép phát sinh một lần bàn giao mới nếu đợt đó đã được xác nhận qua chứng từ dự phòng.

Nếu chưa đủ bằng chứng để quyết định, cần trạng thái “chờ xác minh” cùng người xử lý, không giả tạo một lần quét thành công. Khi kết nối phục hồi, đối soát lại theo danh tính và phiên bản đợt; thông báo các mã xung đột thay vì chỉ hiện “đồng bộ thành công”.

## 9. Ví dụ hoàn chỉnh: 12 kiện, chốt nhận 9 kiện

### 9.1. Phạm vi và giả định

Kho `WH-A` chuẩn bị đợt `BG-27`, danh sách phiên bản 1 gồm `K01` đến `K12`. Chính sách giả lập cho phép đối tác `VC-A` nhận một phần khi hai bên xác nhận từng mã và mọi phần tồn có đầu mối xử lý. Các vận đơn trong ví dụ đều cho phép xử lý từng kiện theo thỏa thuận này.

Một số liên kết cần theo dõi:

| Đơn | Kiện | Vận đơn | Chỉ dẫn liên quan |
|---|---|---|---|
| `O-A` | `K01`, `K10` | `V-A` | Hai kiện; được phép xuất tách, phải hiển thị đơn xuất một phần |
| `O-B` | `K02`, `K03` | `V-B` | Hai kiện cùng được nhận, không có nghĩa đã giao khách |
| `O-C` | `K11` | `V-C` | COD dự kiến 450.000 đồng, chưa được bàn giao |
| Các đơn khác | `K04…K09`, `K12` | Các vận đơn tương ứng | Không có ràng buộc đủ bộ ảnh hưởng quyết định trong ví dụ |

Đây không phải tổng nghĩa vụ COD của cả đợt. Chỉ số tiền của `O-C` được nêu để phân tích tác động thiếu kiện; không được lấy 450.000 đồng làm tổng tiền phải thu của 12 kiện.

### 9.2. Kết quả kiểm tra lần đầu

| Nhóm | Mã kiện | Số lượng | Bằng chứng tại lúc đối soát |
|---|---|---:|---|
| `A` | `K01…K09` | 9 | Đối tác xác nhận từng mã; `K07` có bảng kê dự phòng đã được hai bên xác minh |
| `H` | `K10` | 1 | Tìm thấy tại khu đóng gói, chưa ra cửa xuất |
| `M` | `K11` | 1 | Lần quét nội bộ cuối ở khu chờ xuất, chưa tìm được vị trí hiện tại |
| `Q` | `K12` | 1 | Kho và đối tác chưa thống nhất kiện đã được nhận hay vẫn đang giữ |
| `X` | `K13` | 1 | Kiện ngoài danh sách xuất hiện tại cửa, chưa đủ điều kiện bổ sung |

Kiểm tra cân bằng: `12 = 9 + 1 + 1 + 1`. `K13` không được tính vào 12 và không bù cho `K11`. Lúc này chưa được chốt theo đường bình thường vì `Q` chưa rỗng.

Nhật ký còn có ba điểm gây nhiễu:

- Thiết bị gửi lại cùng sự kiện quét của `K03` hai lần: số mã nhận vẫn là 9.
- Sự kiện đưa `K06` ra cửa xuất đến hệ thống sau xác nhận tiếp nhận: không kéo lùi trạng thái.
- `K07` chưa có bản ghi trực tuyến vào thời điểm kiểm đếm đầu, nhưng bảng kê dự phòng đã xác minh ghi rõ mã này: không đưa vào nhóm thiếu chỉ vì chưa đồng bộ.

### 9.3. Kết quả xác minh và quyết định

Nhân viên tìm thấy `K12` tại khu giữ kiểm tra của kho, đối chiếu được đúng mã. Đơn vị vận chuyển xác nhận danh sách thực nhận chỉ có `K01…K09`. `K12` chuyển từ `Q` sang `H`, không chuyển sang `A`.

Ảnh chụp cuối trước chốt:

```text
P = 12 kiện
A = 9 kiện: K01…K09
H = 2 kiện: K10, K12
M = 1 kiện: K11
Q = 0 kiện
R = 3 kiện: K10, K11, K12
X = 1 kiện: K13, xử lý ngoài phạm vi đợt BG-27
```

Sau khi xác nhận các ràng buộc và chứng từ, `BG-27` được đóng một phần với 9 kiện thực nhận. Không sửa danh sách gốc xuống còn 9 để đổi nhãn thành “đủ”. Ba kiện còn lại được phân công:

| Kiện | Trạng thái sau chốt | Trách nhiệm tiếp theo | Điều kiện kết thúc theo dõi |
|---|---|---|---|
| `K10` | Chưa bàn giao, giữ tại khu đóng gói | Tổ đóng gói hoàn tất và bàn giao cho đầu mối lập đợt kế tiếp | Có xác nhận sẵn sàng và liên kết sang đợt mới; không tự tạo nhận hàng |
| `K11` | Chưa bàn giao, đang tìm | Đầu mối kiểm soát kho điều tra theo hồ sơ thiếu | Tìm thấy và xử lý được duyệt, hoặc có kết luận theo quy trình tổn thất |
| `K12` | Chưa bàn giao, giữ kiểm tra | Tổ giữ hàng giải quyết lý do giữ | Có quyết định giải phóng hoặc xử lý khác được phê duyệt |

Đơn `O-A` được ghi nhận xuất một phần, liên kết `K01` đã bàn giao và `K10` chưa bàn giao. `O-B` đã xuất đủ số kiện trong ví dụ nhưng vẫn chờ các mốc giao nhận tiếp theo. Vận đơn `V-C` không có xác nhận tiếp nhận; nghĩa vụ thu 450.000 đồng chưa được biến thành tiền đã thu hay tiền đối tác phải đối soát.

### 9.4. Bằng chứng mới xuất hiện sau chốt

Giả sử sau đó có người gửi ảnh bảng kê nói rằng `K11` đã được nhận. Không thêm ngay kiện này vào 9 kiện đã chốt. Trước hết xác minh ảnh thuộc đợt nào, có ghi rõ `K11` không, ai xác nhận, có chứng từ gốc và có mâu thuẫn với kết quả kiểm tra hai phía không.

- Nếu bằng chứng không đủ: bổ sung vào hồ sơ điều tra, giữ trạng thái đang xác minh.
- Nếu được hai bên xác minh và người có thẩm quyền duyệt: tạo phiên bản hiệu chỉnh liên kết bản chốt cũ; chuyển `K11` sang phần đã nhận với mốc nghiệp vụ có căn cứ, đồng thời kết thúc phần tồn tương ứng bằng lý do hiệu chỉnh bằng chứng.
- Nếu thực tế `K11` chỉ được giao ở một đợt sau: ghi nhận đợt sau, không sửa thành đã giao trong `BG-27` để cải thiện tỷ lệ xuất đúng kế hoạch.

Báo cáo cần cho phép xem cả “tại lúc chốt đã biết gì” và “hiện đã xác minh được gì”. Hai góc nhìn trả lời hai câu hỏi khác nhau và không nên ghi đè lẫn nhau.

### 9.5. Sản phẩm đặc tả và lý do thiết kế

Bộ đầu ra của BA cho `BG-27` gồm bảng phân loại đầu/cuối, danh sách nhận 9 mã, hồ sơ tồn 3 mã ở trên và các quy tắc kiểm chứng sau. Các mã `K01…K09` trong phần trình bày là cách viết gọn; chứng từ vận hành phải liệt kê đủ từng mã, không lưu một chuỗi khoảng thay cho danh sách.

| Quy tắc | Given — Dữ kiện | When — Thao tác | Then — Kết quả phải kiểm chứng |
|---|---|---|---|
| BG27-01 | Phiên bản 1 có 12 mã; `K12` còn ở `Q` | Người dùng đề nghị chốt bình thường | Chặn chốt và chỉ rõ tranh chấp `K12`; không coi 9 xác nhận là đủ để bỏ qua mã này |
| BG27-02 | Đã xác minh `K12` ở khu giữ; `Q` rỗng; đủ quyền và thỏa thuận nhận một phần | Giám sát duyệt chốt | Đóng một phần với đúng `K01…K09`; lưu phiên bản danh sách, xác nhận hai bên; tạo hoặc liên kết hồ sơ `K10`, `K11`, `K12` với các đầu mối đã nêu |
| BG27-03 | Bản gửi lại của `K03` hoặc bản đồng bộ của `K07` đến sau chứng từ dự phòng | Hệ thống đối soát bổ sung | Số được nhận vẫn là 9; nối sự kiện với bằng chứng cũ, không tạo thêm lần nhận hay kết quả giao khách |
| BG27-04 | Có ảnh mới liên quan `K11` sau chốt | Đầu mối đề nghị hiệu chỉnh | Giữ bản chốt cũ; chỉ phát hành phiên bản thay thế khi đủ căn cứ và phê duyệt; không sinh COD thực thu 450.000 đồng từ việc sửa bàn giao |

Ba lựa chọn thiết kế cần giải thích được khi trình bày với vận hành:

1. **Đối soát tập mã thay vì số tổng:** `K13` có thể làm con số tại cửa trông đủ hơn nhưng không chứng minh `K11` đã được nhận. Danh tính kiện ngăn chuyển sai trách nhiệm cho đối tác.
2. **Đóng đợt và đóng hồ sơ tồn tách nhau:** xe có thể rời kho với 9 kiện hợp lệ, trong khi tổ đóng gói, kiểm soát kho và tổ giữ hàng vẫn nhận được việc cụ thể cho ba kiện còn lại. Nếu dùng một trạng thái chung, một trong hai sự thật này sẽ bị che khuất.
3. **Hiệu chỉnh có phiên bản, tách mốc nghiệp vụ khỏi mốc nhận tin:** bảng kê đến muộn có thể thay đổi kết luận đã biết nhưng không được xóa căn cứ của người chốt ban đầu. Cách này giữ khả năng giải trình và tránh biến giao ở đợt sau thành giao đúng ở đợt cũ.

## 10. Tác động lên vận đơn nhiều kiện, COD và chăm sóc khách hàng

### 10.1. Không tách vận đơn bằng cách đổi một ô trạng thái

Với vận đơn nhiều kiện, BA cần hỏi đối tác có chấp nhận nhận thiếu bộ không, nhận bộ phận có dùng cùng mã vận đơn không, và cách theo dõi tổng số kiện thế nào. Nếu phải tách vận đơn, cần quy tắc liên kết vận đơn gốc với vận đơn mới, chứng từ liên quan và việc hủy/giữ chỉ dẫn cũ.

Không tự sinh mã mới để làm mất dấu kiện thiếu. Nhãn được thay hợp lệ vẫn phải truy về cùng kiện vật lý hoặc hồ sơ đóng gói lại có quan hệ rõ. Các chứng từ cũ không được tiếp tục có hiệu lực gây thu tiền hoặc vận chuyển trùng.

### 10.2. Thiếu kiện không tự động làm giảm COD theo tỷ lệ

Một đơn hai kiện với COD 1.000.000 đồng không mặc định có COD 500.000 đồng cho mỗi kiện. Số phải thu có thể được tổ chức theo đơn, theo vận đơn, theo kiện được chỉ định hoặc theo thỏa thuận khác. Tách phần xuất cần xác nhận cách thu và điều kiện được giao một phần.

Cần tách ít nhất ba giá trị:

- **Nghĩa vụ phải thu:** chỉ dẫn được phê duyệt cho phần giao hợp lệ.
- **Số tiền thực thu:** có chứng từ phát sinh tại mốc giao/thu tiền.
- **Số tiền đã nộp hoặc đối soát:** được ghi nhận trong bảng kê tiền của đối tác.

Bàn giao cho đơn vị vận chuyển không làm ba giá trị trên trở thành bằng nhau. Với `K11` chưa được tiếp nhận trong tình huống, không ghi nhận 450.000 đồng là khoản tiền đối tác đã thu. Nếu có điều chỉnh chỉ dẫn COD, lưu người duyệt, giá trị cũ/mới, đối tượng áp dụng và xác nhận đối tác đã nhận chỉ dẫn trước mốc cần sử dụng.

Nếu chỉ dẫn ở hai bên chưa thống nhất, chọn đường giữ/chặn phù hợp đã được duyệt, không để nhân viên giao tự suy ra số tiền. Khi đối soát sau này xuất hiện lệch tiền, cần nối từ bảng kê COD về lần giao, bằng chứng giao hàng, vận đơn, các kiện thực sự được giao và lịch sử điều chỉnh; không quy mọi chênh lệch về sự kiện thiếu tại cửa kho.

### 10.3. Phản ánh đúng cho bộ phận theo dõi đơn

Bộ phận chăm sóc khách hàng cần biết phần nào đã xuất và phần nào chưa, lý do có thể chia sẻ, đầu mối cập nhật và mốc dự kiến tiếp theo đã được xác nhận. Không hứa “giao đủ hôm nay” chỉ vì đợt đã đóng. Khi chưa có kế hoạch xử lý phần tồn, hiển thị “đang xác minh kế hoạch tiếp theo”, không tự đặt một thời điểm mới.

Thông tin nội bộ như nghi ngờ cá nhân hoặc kết luận mất chưa được phê duyệt không nên trở thành thông báo cho khách. Bài toán BA là thiết kế nội dung/trạng thái theo từng người xem; việc gửi thông báo thực tế phải đi qua quy trình liên lạc được doanh nghiệp cho phép.

## 11. Quyền quyết định, bàn giao công việc và chỉ số theo dõi

### 11.1. Phân vai theo hành động

| Hành động | Vai trò thực hiện trong mô hình giả lập | Kiểm soát cần có |
|---|---|---|
| Ghi nhận sai lệch ban đầu | Nhân viên xuất kho | Không được tự kết luận đối tác đã nhận khi chưa có chứng cứ |
| Xác minh vị trí trong kho | Tổ giữ hàng/đầu mối khu vực | Có mã vị trí và căn cứ xác minh |
| Xác nhận thực nhận | Đại diện đơn vị vận chuyển theo thỏa thuận | Xác nhận đúng danh sách và phiên bản |
| Duyệt đóng một phần | Giám sát xuất kho trong phạm vi được giao | Đủ điều kiện đối tác, ràng buộc đơn/vận đơn và phân công phần tồn |
| Duyệt thay đổi COD | Vai trò được giao quyền về chỉ dẫn thu | Tách với việc sửa số lượng, có xác nhận chỉ dẫn hiệu lực |
| Duyệt hiệu chỉnh sau chốt | Vai trò có thẩm quyền theo quy trình | Không xóa lịch sử; có bằng chứng và lý do |
| Điều tra kiện chưa tìm thấy | Đầu mối kiểm soát kho | Có hạn cập nhật, cấp leo thang và kết luận được duyệt |

Một người có thể kiêm vai ở kho nhỏ, nhưng quyền và dấu vết quyết định vẫn phải phân biệt. Không cho phép một quyền “sửa đợt” đồng thời âm thầm sửa danh sách nhận, chứng từ và COD đã có hiệu lực.

### 11.2. Chỉ số có mẫu số rõ ràng

Trong ví dụ sau khi chốt:

- Tỷ lệ kiện được nhận theo kế hoạch gốc tại lúc chốt: `9/12 = 75%`.
- Tỷ lệ phần tồn chưa bàn giao tại lúc chốt: `3/12 = 25%`.
- Trong phần tồn, tỷ lệ chưa xác định được vị trí: `1/3`, khoảng `33,3%`.
- Trong toàn kế hoạch, tỷ lệ chưa xác định được vị trí: `1/12`, khoảng `8,3%`.

Hai tỷ lệ cuối khác nhau vì khác mẫu số; tên chỉ số phải thể hiện điều đó. Không đếm `K13` vào số được nhận của đợt. Không dùng số lượt quét làm tử số. Khi dữ liệu được hiệu chỉnh, báo cáo cần nêu đang dùng ảnh chụp lúc chốt hay kết quả xác minh mới nhất.

Theo dõi thêm tuổi hồ sơ thiếu, tỷ lệ tìm thấy trước đợt sau, số lần sửa chứng từ sau chốt, sai lệch do nhãn và tỷ lệ bàn giao một phần theo nguyên nhân. Không tối ưu riêng tỷ lệ đóng đủ bằng cách loại kiện khó khỏi kế hoạch vào cuối ca.

## 12. Tiêu chí nghiệm thu theo tình huống vận hành

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Danh sách 12 mã; 9 mã được hai bên nhận, 3 mã tồn; được phép nhận một phần và không còn tranh chấp | Chốt đúng 9 mã; đợt đóng một phần; 3 mã tồn có hồ sơ và người xử lý; không đổi thành 12 mã đã nhận |
| AC-02 | Kho và đối tác đều nhập tổng 9 nhưng khác một mã | Hiển thị chênh danh tính; không coi hai bên đã khớp chỉ dựa tổng lượng |
| AC-03 | Cùng sự kiện của `K03` được gửi lại | Không tăng số kiện, không tạo thêm bàn giao; truy được bản ghi gửi lại |
| AC-04 | Hai lần quét thật cùng mã trong cùng đợt | Giữ dấu vết thao tác phù hợp, chỉ tính một kiện; phát hiện xung đột nếu vị trí bất hợp lý |
| AC-05 | Bản ghi ra cửa xuất đến sau xác nhận tiếp nhận hợp lệ nhưng xảy ra trước | Bổ sung lịch sử, không kéo kiện về chờ bàn giao |
| AC-06 | Thiết bị ngoại tuyến, có chứng từ dự phòng đã được hai bên xác minh | Nhận diện cơ sở xác nhận dự phòng; khi đồng bộ không tạo một lần nhận mới |
| AC-07 | Thiết bị ngoại tuyến nhưng không có bằng chứng thay thế được chấp thuận | Không tự xác nhận đã nhận; tạo chờ xác minh và đầu mối xử lý theo đường ngoại lệ |
| AC-08 | Còn một mã tranh chấp tiếp nhận | Không chốt theo đường bình thường; nêu rõ mã, lý do, việc cần làm; không xóa thực tế hàng đã rời kho nếu có |
| AC-09 | Có một mã ngoài danh sách và một mã dự kiến thiếu | Hai sai lệch được tách; không lấy kiện ngoài bù số thiếu |
| AC-10 | Vận đơn bắt buộc đủ bộ nhưng chỉ có một phần kiện | Chặn đường nhận thiếu cho vận đơn đó hoặc yêu cầu tách hợp lệ; không tự mở quyền bằng ghi chú |
| AC-11 | Một người yêu cầu xóa ba kiện thiếu khỏi danh sách gốc | Không ghi đè ảnh chụp cũ; nếu sửa kế hoạch được duyệt thì có phiên bản, lý do và truy vết phần bị loại |
| AC-12 | Đơn hai kiện được bàn giao một kiện | Hiển thị xuất một phần và từng kiện; không tự hoàn tất đơn hoặc tạo kết quả giao thành công |
| AC-13 | Tách phần xuất của đơn COD mà chưa có chỉ dẫn thu được duyệt | Không tự chia tiền theo tỷ lệ kiện; cảnh báo/chặn theo chính sách đã xác nhận |
| AC-14 | Bằng chứng `K11` đến sau chốt | Đưa vào xác minh; chỉ hiệu chỉnh có thẩm quyền và phiên bản khi đủ căn cứ; không âm thầm thay bản ký |
| AC-15 | Kiện tồn được đưa sang đợt sau | Giữ liên kết từ hồ sơ cũ, chỉ xác nhận bàn giao ở đợt thực tế; không đếm hai lần |
| AC-16 | Người không đủ quyền sửa kết quả đã chốt | Từ chối thay đổi, hướng đến luồng đề nghị hiệu chỉnh; không cấp quyền qua đổi vai trò giao diện |

Bằng chứng nghiệm thu không chỉ là ảnh màn hình thông báo thành công. Cần đối chiếu danh sách mã trước/sau, trạng thái từng kiện, chứng từ, hồ sơ phần tồn, quyền thực hiện và tác động lên đơn/vận đơn/COD. Dữ liệu thử phải có cả trường hợp đúng và trường hợp tổng số khớp nhưng mã sai.

## Những câu hỏi BA phải chốt với vận hành

Đây là câu hỏi khai thác yêu cầu tại từng doanh nghiệp, không có đáp án chung thay cho thỏa thuận của hai bên. Trước khi coi đặc tả đã đủ dùng, hãy ghi lại câu trả lời và người xác nhận:

1. Điểm nào chuyển trách nhiệm giữ hàng, và bằng chứng nào được hai bên chấp nhận cho điểm đó?
2. Đối tác nào nhận một phần, theo đơn, theo vận đơn hay theo kiện; có điều kiện đủ bộ nào?
3. Ai được giữ xe, cho đi có ngoại lệ, duyệt đóng một phần và nhận trách nhiệm phần tồn?
4. Khi hệ thống hoặc thiết bị mất kết nối, quy trình dự phòng nào có hiệu lực và ai xác minh khi nhập lại?
5. Khi nào bắt buộc chặn chốt, khi nào được đóng một phần, khi nào phải dùng đường khẩn vì hàng đã rời kho?
6. Mã kiện được đổi nhãn/đóng lại thế nào mà không đứt dấu vết?
7. Thông tin đến sau chốt được bổ sung ra sao; bên nào xác nhận và báo cáo nào cần giữ ảnh chụp cũ?
8. Phần COD thuộc đối tượng nào và ai được sửa chỉ dẫn khi tách phần xuất?
9. Hồ sơ thiếu có hạn cập nhật, cấp leo thang và điều kiện kết thúc nào?
10. Báo cáo có phân biệt tỷ lệ thực hiện theo kế hoạch gốc với kết quả mới nhất sau hiệu chỉnh không?

## Lỗi thường gặp và cách sửa

| Biểu hiện làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Hai bên cùng đếm 9 nên coi là khớp | Tổng bằng nhau che giấu mã dự kiến thiếu và mã ngoài danh sách | So sánh tập mã hai phía, liệt kê từng chênh lệch; chỉ chốt sau khi giải quyết mã tranh chấp |
| Xóa ba kiện thiếu khỏi danh sách để chốt đủ 9/9 | Mất kế hoạch gốc, tỷ lệ xuất đúng bị làm đẹp và phần tồn mất đầu mối | Giữ ảnh chụp 12 mã; chốt một phần 9/12; thay đổi kế hoạch phải có phiên bản, lý do và người duyệt |
| Mọi lần quét đều cộng một kiện | Quét lại hoặc gửi lại mạng làm tăng lượng bàn giao, dễ xác nhận cả kiện không có thật | Tính mã duy nhất trong đúng đợt; nhận diện sự kiện gửi lại và giữ nhật ký các lần quét thật để điều tra |
| Scan nội bộ đến muộn làm kiện trở về chờ xuất hoặc tự thành đã nhận | Trộn thứ tự nhận tin với thứ tự nghiệp vụ; nhầm bằng chứng di chuyển với xác nhận tiếp nhận | Lưu hai mốc thời gian và loại chứng cứ; bổ sung diễn biến nhưng không đảo trạng thái đã có căn cứ hoặc nâng quyền chứng minh của scan |
| Đánh dấu mất ngay khi chưa thấy trên màn hình trực tuyến | Thiết bị ngoại tuyến hoặc chứng từ dự phòng chưa nhập có thể tạo thiếu giả | Kiểm tra nguồn chưa đồng bộ và chứng từ hai phía; phân loại chờ xác minh, chỉ kết luận mất qua quy trình có thẩm quyền |
| Chia COD theo tỷ lệ số kiện hoặc coi bàn giao là đã thu tiền | Sai chỉ dẫn thu, phát sinh khoản phải đối soát không có lần thu thực tế | Xác nhận đối tượng mang nghĩa vụ COD, phiên bản chỉ dẫn và người duyệt; tách phải thu, thực thu và đã nộp, nối về POD/bảng kê khi có giao hàng |
| Đợt đã đóng thì đóng luôn hồ sơ ba kiện tồn | Chỉ theo dõi trạng thái đợt khiến kiện thiếu không còn ai xử lý | Mỗi mã tồn có hồ sơ, vai trò nhận việc, hạn cập nhật và điều kiện kết thúc; bàn giao đợt sau phải nối về hồ sơ cũ |

## Bài thực hành

Bốn bài dưới đây độc lập; không cộng dồn dữ liệu giữa các bài. Dùng quy ước tập mã trong bài học và nêu rõ dữ kiện nào còn cần xác minh.

### Bài 1. Tổng số khớp nhưng có thể chốt không?

Đợt dự kiến gồm `A1`, `A2`, `A3`, `A4`, `A5`, `A6`. Kho ghi nhận đối tác nhận `A1`, `A2`, `A3`, `A4`. Đối tác ghi nhận `A1`, `A2`, `A3`, `B9`. `A5` đã tìm thấy trong kho; `A6` chưa rõ vị trí. `B9` không thuộc danh sách. Chưa có kết quả xác minh `A4`.

**Đầu ra:** lập các tập `P`, `A`, `H`, `M`, `Q`, `X`, kiểm tra cân bằng sáu mã, xác định điều kiện đang chặn chốt và nêu bằng chứng cần tìm. Không dùng việc hai bên cùng đếm 4 kiện để bỏ qua chênh mã.

### Bài 2. Một vận đơn hai kiện và chỉ dẫn COD

Đơn `D20` có `C1`, `C2`, cùng vận đơn `VD20`, tổng COD 800.000 đồng. Chỉ `C1` có mặt tại kho, chưa có bằng chứng đối tác nhận kiện nào; vị trí `C2` đang xác minh. Hợp đồng vận hành của tình huống quy định `VD20` chỉ được tiếp nhận đủ hai kiện; chưa có quyền tách vận đơn hay thay đổi COD.

**Đầu ra:** đề xuất quyết định tại cửa xuất, bảng trạng thái cho đơn, từng kiện, vận đơn và lần giao; liệt kê các phê duyệt cần có nếu doanh nghiệp muốn chuyển sang xuất một phần. Không giả định `C1` được thu 400.000 đồng.

### Bài 3. Nhật ký đến muộn sau chốt

Đợt `BG-X` đã đóng một phần, kiện `Z8` nằm trong hồ sơ chưa tìm thấy. Hôm sau thiết bị gửi một bản ghi “đưa ra cửa xuất” có thời điểm xảy ra trước lúc chốt. Người thao tác yêu cầu chuyển `Z8` thành đã bàn giao ngay vì “đã có scan”. Không có xác nhận tiếp nhận mới từ đối tác.

**Đầu ra:** phân biệt điều bản ghi mới chứng minh và điều chưa chứng minh; viết ba tiêu chí Given–When–Then lần lượt bảo vệ lịch sử, duy trì xử lý phần tồn và ngăn phát sinh COD thực thu không có chứng từ.

### Bài 4. Thiết kế chốt một phần và kiểm soát lệch COD về sau

Đợt `BG-Y` có `P = {T1, T2, T3, T4, T5, T6, T7, T8}`. Hai bên ký nhận `T1` đến `T5`; `T6`, `T7` đang giữ tại hai vị trí đã xác minh trong kho; `T8` chưa tìm thấy, không có tranh chấp tiếp nhận. Đối tác cho phép nhận một phần, các vận đơn không bắt buộc đủ bộ và giám sát có quyền chốt. Tại cửa còn `U9` không thuộc kế hoạch. Một sự kiện của `T2` bị gửi lại; scan nội bộ của `T3` đến sau ký nhận nhưng xảy ra trước đó.

Đơn `O77` gồm `T4`, `T6`, được phép giao tách. Chỉ dẫn COD phiên bản 2 đã được duyệt và đối tác xác nhận trước khi xuất: lần giao phần `T4` thu 0 đồng; 600.000 đồng gắn với phần `T6`, phần này chưa bàn giao. Sau đó, `T4` có POD hợp lệ xác nhận giao và không thu tiền, nhưng bảng kê đối tác ghi đã thu 600.000 đồng từ lần giao phần `T4`. Chưa có bằng chứng thu tiền nào khác.

**Đầu ra:** lập bảng đối soát, quyết định chốt và ba hồ sơ tồn với vai trò xử lý; tính tỷ lệ đã nhận/phần tồn theo kế hoạch gốc; viết ba tiêu chí Given–When–Then cho gửi lại, sự kiện đến muộn và lệch bảng kê COD. Nêu trạng thái đơn `O77` tại mốc xuất kho và cách xử lý 600.000 đồng đang lệch, không tự sửa chỉ dẫn để làm khớp tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

`P = {A1, A2, A3, A4, A5, A6}`; theo cách phân loại thận trọng, `A = {A1, A2, A3}`, `H = {A5}`, `M = {A6}`, `Q = {A4}`, `X = {B9}`. Sáu mã dự kiến được bao phủ bởi `3 + 1 + 1 + 1`; `X` không nằm trong tổng này. `A4` còn tranh chấp nên chưa đủ điều kiện chốt bình thường.

Cần đối chiếu bảng kê từng mã và hiện diện vật lý của `A4`, nguồn gốc `B9`, kiểm tra quét nhầm/nhãn trùng. Sau xác minh mới tính lại tập và áp dụng điều kiện nhận một phần. Số tổng 4 ở mỗi bên không thay thế được xác nhận cùng một danh sách.

### Đáp án bài 2

Không chốt nhận một phần cho `VD20` theo quyền hiện có. Giữ dấu vết kế hoạch và xác định vị trí `C2`; xác nhận việc giữ lại `C1` cùng trách nhiệm kho vì chưa bàn giao.

| Đối tượng | Kết quả cần giữ |
|---|---|
| Đơn `D20` | Chưa có căn cứ xuất thành công; không đánh dấu đã giao khách |
| `C1` | Chưa bàn giao, có vị trí ở kho; không tự chuyển sang đang vận chuyển |
| `C2` | Chưa bàn giao, vị trí đang xác minh; có đầu mối tìm và hạn cập nhật |
| Vận đơn `VD20` | Chưa được tiếp nhận; ràng buộc đủ bộ vẫn hiệu lực |
| Lần giao | Không tạo kết quả giao hoặc thu tiền chỉ từ thao tác tại cửa kho |

Muốn tách cần thỏa thuận vận hành với đối tác theo quy trình được duyệt, quyền tách/liên kết vận đơn cũ–mới, chỉ dẫn COD có thẩm quyền và xác nhận đối tác đã nhận chỉ dẫn, cùng thông tin phần giao được phép. Không sửa thành giao đủ hoặc tự phân bổ 800.000 đồng. Nếu thực tế phát hiện đối tác đã lấy hàng, phải ghi nhận và xử lý ngoại lệ thay vì giả vờ hàng vẫn ở kho; dữ kiện hiện tại chưa cho phép kết luận đó.

### Đáp án bài 3

Bản ghi chỉ hỗ trợ rằng có thao tác đưa `Z8` ra cửa xuất tại mốc được ghi; nó chưa chứng minh đối tác chấp nhận. Ba tiêu chí phù hợp:

1. **Given** `BG-X` có bản chốt đã lưu và scan `Z8` xảy ra trước chốt nhưng đến sau; **When** tiếp nhận bản ghi; **Then** giữ bản chốt cũ, lưu cả thời điểm xảy ra/nhận tin và bổ sung lịch sử, không tự đổi `Z8` thành đã bàn giao.
2. **Given** `Z8` còn trong hồ sơ chưa tìm thấy và chưa có xác nhận nhận; **When** xử lý scan muộn; **Then** liên kết chứng cứ vào hồ sơ, giao đầu mối tiếp tục xác minh và giữ hạn cập nhật, không đóng hồ sơ chỉ vì đã có scan.
3. **Given** chưa có chứng từ giao/thu tiền; **When** bản ghi cửa xuất được nhập; **Then** không sinh số COD thực thu hoặc tiền đối tác phải nộp. Scan xuất không chứng minh việc thu từ người nhận.

Nếu sau đó có chứng cứ tiếp nhận hợp lệ, dùng quy trình hiệu chỉnh có phiên bản và thẩm quyền thay vì sửa ngầm.

### Đáp án bài 4

| Tập | Kết quả |
|---|---|
| `A` | `{T1, T2, T3, T4, T5}` — 5 mã |
| `H` | `{T6, T7}` — 2 mã |
| `M` | `{T8}` — 1 mã |
| `Q` | Rỗng |
| `X` | `{U9}` — xử lý riêng, không bù `T8` |

Cân bằng `8 = 5 + 2 + 1 + 0`. Đủ điều kiện chốt một phần đúng 5 mã, lưu chứng từ và phiên bản kế hoạch 8 mã. Tỷ lệ đã nhận là `5/8 = 62,5%`; phần tồn `3/8 = 37,5%`. Không cộng lần gửi lại của `T2` hay `U9` vào tử số.

Ba hồ sơ tồn phải có mã, vị trí hoặc cờ chưa rõ vị trí, vai trò nhận việc và hạn cập nhật theo chính sách: `T6` giao tổ quản lý vị trí giữ thứ nhất chuẩn bị phần xuất kế tiếp, nối chỉ dẫn COD phiên bản 2; `T7` giao tổ quản lý vị trí giữ thứ hai xác nhận điều kiện giải phóng; `T8` giao kiểm soát kho truy vết và leo thang khi quá hạn. Không đóng hồ sơ chỉ bằng thao tác phân công; kết thúc cần bàn giao thực tế sang đợt sau có liên kết hoặc kết luận xử lý được duyệt.

Ba tiêu chí kiểm chứng:

1. **Given** sự kiện `T2` đã xử lý; **When** cùng sự kiện được gửi lại; **Then** tác động nghiệp vụ và số kiện nhận không đổi, vẫn 5, có dấu vết để phân biệt với một lần quét thật mới.
2. **Given** `T3` đã được hai bên ký nhận; **When** scan nội bộ cũ đến muộn; **Then** bổ sung diễn biến với hai mốc thời gian, giữ kết luận tiếp nhận, không kéo lùi hoặc tạo thêm lần bàn giao.
3. **Given** chỉ dẫn phiên bản 2 yêu cầu phần `T4` thu 0 đồng, POD xác nhận không thu nhưng bảng kê ghi 600.000 đồng; **When** đối soát; **Then** mở chênh lệch 600.000 đồng gắn đúng lần giao, giữ bảng kê gốc và chỉ dẫn, yêu cầu đầu mối COD kiểm tra bằng chứng thu/khả năng gán sai dòng, chưa tự xác nhận tiền thực thu hoặc khoản nộp này là hợp lệ.

Tại mốc xuất kho, `O77` chỉ xuất một phần vì `T6` còn ở kho; chưa thể gán toàn đơn đã giao khách. POD sau đó của `T4` chỉ xác nhận phần đó. Khoản phải thu 600.000 đồng vẫn gắn phần `T6` theo chỉ dẫn, không được dùng để hợp thức hóa dòng sai của `T4`. Phải phân biệt dữ liệu đối tác báo đã thu với khoản thực thu đã xác minh; kết luận và hiệu chỉnh tiền cần bằng chứng cùng phê duyệt, không sửa chỉ dẫn hồi tố để khớp bảng kê.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần phân biệt đợt bàn giao với một lần giao cho người nhận cuối?
2. Khi nào một kiện thuộc `M`, khi nào phải đưa vào `Q` thay vì gộp chung là thiếu?
3. Tại sao đợt đã đóng một phần vẫn có thể giữ hồ sơ thiếu đang mở?
4. Chữ ký ghi “nhận 9 kiện” nhưng không chỉ rõ mã còn thiếu điều kiện gì để truy trách nhiệm?
5. Vì sao phải giữ cả ảnh chụp lúc chốt và kết quả mới nhất sau hiệu chỉnh?
6. Khi phần tồn được đưa sang đợt sau, điều gì ngăn cùng một kiện bị tính đã bàn giao hai lần cho cùng chặng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đợt bàn giao là tập kiện kho và đối tác đối chiếu tại điểm chuyển giao; lần giao là một lần thực hiện giao tại người nhận cuối. Nhập hai đối tượng thành một sẽ khiến ký nhận ở kho bị hiểu nhầm là POD và có thể tạo sai kết quả giao hoặc thu tiền.
2. `M` dùng khi chưa có căn cứ tiếp nhận và chưa xác định vị trí, không có xung đột tiếp nhận cần xử lý riêng; `Q` dùng khi việc tiếp nhận còn tranh chấp hoặc đang chờ xác minh. Tách hai nhóm giúp biết cần tìm vị trí hay giải quyết mâu thuẫn bằng chứng; nếu xuất hiện tranh chấp thì ưu tiên phân loại `Q`, không đếm cùng mã vào cả hai.
3. Đợt kết thúc phần đối chiếu đã đủ căn cứ, còn hồ sơ thiếu quản lý trách nhiệm chưa giải quyết. Đóng cả hai cùng lúc làm mất công việc tìm kiếm và che khuất ba kiện chưa bàn giao trong ví dụ.
4. Thiếu danh sách định danh liên kết rõ với phiên bản đợt và ngoại lệ. Hai bên cần xác nhận từng mã hoặc tài liệu đính kèm truy được từng mã; cùng tổng 9 chưa chứng minh cùng chín kiện.
5. Ảnh chụp giải thích quyết định dựa trên thông tin đã có khi chốt; kết quả mới nhất phản ánh điều đã được xác minh thêm. Giữ hai góc nhìn giúp không đánh đồng hiệu chỉnh bằng chứng với việc kiện thực sự được giao ở đợt sau.
6. Cần liên kết hồ sơ tồn với đợt mới, kiểm tra xác nhận có hiệu lực theo từng mã/chặng và giữ lịch sử hiệu chỉnh. Đợt cũ vẫn thể hiện kiện là phần tồn, còn đợt mới ghi nhận sự kiện thực tế; không gán thành công ở cả hai để cải thiện tỷ lệ.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu danh tính từng kiện theo đúng phiên bản kế hoạch; tổng bằng nhau nhưng khác mã vẫn được báo sai lệch.
- [ ] Kiểm tra `A`, `H`, `M`, `Q` không giao nhau và bao phủ `P`; `X` được theo dõi riêng, không bù phần thiếu.
- [ ] Thử đường chốt đủ, chốt một phần, vận đơn bắt buộc đủ bộ và không có kiện được nhận; kết quả khớp bảng quyết định.
- [ ] Xác minh chữ ký hoặc chứng từ dự phòng truy được từng mã, hai bên xác nhận và người có quyền duyệt; scan nội bộ không tự thay thế việc nhận.
- [ ] Chốt một phần chỉ cập nhật các mã đủ căn cứ; mỗi mã tồn có hồ sơ, vị trí hoặc cờ chưa rõ, người nhận việc, hạn cập nhật và cấp leo thang.
- [ ] Gửi lại cùng sự kiện và quét thật lặp cùng mã; số kiện nhận không tăng, nhật ký cần cho điều tra vẫn còn.
- [ ] Nhập sự kiện sai thứ tự và dữ liệu ngoại tuyến; lưu đúng hai mốc thời gian, không kéo lùi hiện trạng hoặc tạo bàn giao thứ hai.
- [ ] Thử hiệu chỉnh sau chốt với người đủ/không đủ quyền; giữ bản cũ, lý do, bằng chứng và liên kết phiên bản thay thế.
- [ ] Kiểm tra đơn xuất một phần không thành đã giao khách; COD không chia theo số kiện, không sinh thực thu từ mốc cửa kho; chênh bảng kê nối được về lần giao và POD.
- [ ] Chuyển kiện tồn sang đợt sau có liên kết; không ghi nhận thành công hai lần cho cùng chặng và báo cáo vẫn dùng được mẫu số kế hoạch gốc.

## Ghi nhớ

Một thiết kế tốt không làm mọi sai lệch biến mất ở cuối ca. Nó cho phép kho kết thúc phần công việc đã có căn cứ, bảo toàn trách nhiệm cho phần chưa giải quyết và giúp người tiếp theo biết chính xác cần làm gì, với kiện nào, dựa trên chứng cứ nào.

## Tài liệu tham khảo

Các nguồn GS1 dưới đây hỗ trợ thiết kế nhận diện, nhật ký và từ vựng sự kiện; không thay thế thỏa thuận nhận một phần, điểm chuyển trách nhiệm hoặc chính sách COD của từng doanh nghiệp.

1. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/) — Tra cứu mô hình sự kiện, phân biệt thời điểm nghiệp vụ với thời điểm lưu nhận và cách khai báo hiệu chỉnh khi bổ sung bằng chứng sau chốt.
2. [GS1 Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/) — Tra cứu ngữ nghĩa bước nghiệp vụ như xuất và nhận hàng, để không đồng nhất thao tác nội bộ với xác nhận tiếp nhận của đối tác.
3. [GS1 Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/) — Tra cứu nhận diện đơn vị logistics bằng SSCC và nhãn, làm cơ sở đối chiếu đúng kiện thay vì chỉ khớp tổng số lượng.
