# Tách kiện, gộp kiện và lịch sử thay đổi cấu trúc hàng

> **Trọng tâm bài học:** Theo dõi một kiện được tách thành nhiều kiện hoặc được mở để đóng chung với hàng từ kiện khác mà lượng hàng và nghĩa vụ thu hộ không tự tăng lên. **Nguyên tắc cốt lõi:** Mỗi thay đổi cấu trúc phải nối được đầu vào, đầu ra, người thực hiện và bằng chứng để truy ngược từ kiện đang giao về phần hàng ban đầu, đồng thời ngăn sử dụng lại nguồn đã hết hiệu lực.

## Mục tiêu học tập

- Phân biệt thay đổi quan hệ chứa, tái đóng gói vật lý và thay đổi nhóm nghiệp vụ qua dữ kiện tại sàn vận hành.
- Lập hồ sơ đầu vào–đầu ra để truy được lượng của từng dòng hàng qua các thao tác tách/gộp nối tiếp.
- Kiểm chứng bảo toàn lượng, hiệu lực mã, chuỗi nhận giữ và nghĩa vụ COD khi nghiệm thu cấu trúc mới.
- Xử lý bản quét trùng, dữ liệu ngoại tuyến đến muộn và xung đột sử dụng cùng nguồn mà không làm sống lại kiện cũ.
- Xây dựng kết quả đối chiếu và tiêu chí nghiệm thu cho giao một phần, hoàn hàng và chênh lệch nộp COD sau đóng lại.

Trong một mạng logistics, hàng được gom, tách và đóng lại nhiều lần. Có lần chỉ tháo ba kiện khỏi một pallet; có lần mở một thùng để chia hàng bên trong sang hai thùng mới; cũng có lần chỉ thay đổi phân công vận đơn mà không động đến bao bì. Nếu gọi tất cả là “tách kiện”, người vận hành sẽ không biết phải in nhãn mới, kiểm đếm hàng bên trong hay chỉ cập nhật quan hệ chứa.

Bài học tập trung vào thay đổi cấu trúc vật lý và cách giữ lịch sử phục vụ nhận giữ, bàn giao, giao nhận và COD. Mã, số lượng, giá trị và chính sách trong ví dụ là dữ liệu giả định của một dịch vụ học tập. Quyền mở, chia hoặc đóng chung hàng phải được xác nhận theo điều kiện dịch vụ và thỏa thuận thực tế; không được suy ra từ khả năng thao tác trên phần mềm.

## 1. Gọi đúng loại thay đổi trước khi thiết kế quy tắc

Có ba lớp dễ bị trộn lẫn:

| Loại thay đổi | Thực tế tại sàn vận hành | Dữ liệu cần phản ánh | Điều không được tự suy ra |
|---|---|---|---|
| Thêm/bớt quan hệ chứa | Đưa kiện nguyên vẹn vào bao, lồng hoặc pallet; lấy kiện ra khỏi đơn vị chứa | Thành phần cha–con có hiệu lực theo thời gian; niêm phong và mức kiểm nhận nếu có | Kiện con đã được mở, đổi nội dung hoặc giao cho khách |
| Tách/đóng lại kiện | Mở bao bì được phép, lấy hàng ra và tạo các kiện đầu ra | Đầu vào–đầu ra, số lượng theo mã hàng/lô/sê ri, bao bì và nhãn, định danh còn hiệu lực | Mã cũ và mã mới đều là lượng hàng độc lập còn khả dụng |
| Thay đổi nhóm nghiệp vụ | Chuyển một kiện sang vận đơn, chuyến hoặc nhiệm vụ khác, không đổi bao bì | Liên kết nghiệp vụ, thời điểm hiệu lực, lý do và phê duyệt | Hàng đã di chuyển, đã được kiểm đếm hoặc đã đổi người giữ |

Ví dụ, lấy `K-11` ra khỏi pallet `P-05` không làm `K-11` trở thành kiện mới. Đóng hàng trong `K-11` thành `K-11A` và `K-11B` là thay đổi khác: cần biết mỗi kiện mới chứa gì, kiện cũ có còn được dùng để giao hay không, và sự kiện cũ gắn `K-11` sẽ được hiển thị ra sao.

**Tách vận đơn** cũng không đồng nghĩa tách kiện. Một vận đơn được thay bằng hai vận đơn có thể vẫn giữ nguyên tập kiện vật lý. Ngược lại, một kiện bị đóng lại thành ba kiện có thể vẫn nằm trong cùng phạm vi dịch vụ vận chuyển. Phải xác định hai thay đổi đó riêng, rồi nối chúng bằng nghiệp vụ đã được duyệt.

Khi khảo sát một yêu cầu “gộp”, hãy hỏi: đang gộp hàng bên trong để tạo một kiện mới, gom nhiều kiện còn nguyên vào một đơn vị chứa, hay chỉ gộp thông tin để điều hành? Câu trả lời quyết định dữ liệu, bằng chứng và giới hạn thao tác.

## 2. Giữ riêng bốn đối tượng và các quan hệ của chúng

Trong bài này:

- **Đơn hàng** chứa yêu cầu thương mại và các dòng hàng cần thực hiện. Số lượng đặt mua không đổi chỉ vì người vận hành đóng thêm thùng.
- **Kiện hàng** là đơn vị vật lý được nhận diện để xử lý và bàn giao. Nội dung của kiện có thể thay đổi trong một nghiệp vụ được cho phép, nhưng mọi phiên bản liên quan phải truy vết được.
- **Vận đơn** biểu diễn phạm vi dịch vụ vận chuyển theo mô hình của doanh nghiệp. Nó tham chiếu các kiện phù hợp tại từng giai đoạn, không thay thế danh sách nội dung từng kiện.
- **Lần giao** là một lượt thực hiện giao với phạm vi cụ thể. Kết quả và POD của lần giao trước không tự chuyển thành kết quả của kiện mới sau đóng lại.

Một kiện mới có thể chứa các phần hàng thuộc nhiều kiện cũ, tạo quan hệ **nhiều đầu vào → nhiều đầu ra**. Nếu hệ thống chỉ có một trường `parentParcelId`, nó có thể diễn đạt một nhánh đơn giản nhưng không đủ cho mọi trường hợp đóng lại. Cần một hồ sơ nghiệp vụ trung gian để mô tả toàn bộ quan hệ và lượng được chuyển.

Không cần biến bài toán này thành bài thiết kế cơ sở dữ liệu tổng quát. Sản phẩm của người phân tích là xác định rõ:

1. Đầu vào nào bị chấm dứt vai trò giao/nhận dưới cấu trúc cũ.
2. Đầu ra nào được phép tiếp tục vận hành.
3. Phần hàng nào của đầu vào đi vào từng đầu ra.
4. Đơn, vận đơn, nhiệm vụ và tiền liên quan thay đổi trong phạm vi nào.
5. Bên nào xác nhận hàng thực tế phù hợp với cấu trúc mới.

Một đơn hàng có thể hoàn tất theo lượng hàng chấp nhận mà không cần quay về cùng số kiện ban đầu. Vì thế, báo cáo “đã giao 3/2 kiện” sau đóng lại là dấu hiệu mẫu số đang trộn hai phiên bản, không phải bằng chứng giao dư hàng.

## 3. Các bất biến cần bảo toàn

### 3.1. Bảo toàn hàng theo đúng chiều đo

Với một nghiệp vụ đóng lại không làm thay đổi sản phẩm và không ghi nhận mất/hỏng, tổng lượng đầu vào phải bằng tổng lượng đầu ra **cho từng mã hàng, lô và đơn vị tính cần quản lý**. Nếu theo dõi từng số sê ri, phải đối chiếu tập số sê ri chứ không chỉ đối chiếu tổng số chiếc.

```text
Theo mỗi mã hàng/lô/đơn vị tính:
Lượng đầu vào = lượng đầu ra được xác nhận

Nếu có ngoại lệ đã ghi nhận:
Lượng đầu vào = lượng đầu ra được xác nhận + lượng sai lệch cần xử lý
```

Phần sai lệch không được hợp thức hóa bằng cách giảm âm thầm lượng đầu vào. Nó phải có đối tượng, lý do đang biết, bằng chứng và người xử lý. Ví dụ nhận vào 10 chiếc nhưng chỉ đóng ra 9 chiếc thì không được chọn “hoàn tất đủ hàng” bằng cách đổi phiếu đầu vào thành 9.

Khối lượng tổng có thể thay đổi do bao bì. Hai thùng mới có thể nặng hơn một thùng cũ dù số sản phẩm không đổi. Cần phân biệt khối lượng hàng, bao bì và khối lượng cả bì; không dùng chênh lệch cả bì như một kết luận tự động về mất hàng. Mọi quy tắc quy đổi đơn vị hoặc sai số cân phải được nghiệp vụ xác nhận trước.

### 3.2. Bảo toàn quyền sử dụng mã

Không để cùng một phần hàng đồng thời khả dụng dưới cả mã đầu vào đã đóng và mã đầu ra. Hệ thống có thể giữ mã cũ để tra cứu, nhưng phải chỉ rõ nó không còn dùng để xuất/giao trong cấu trúc hiện hành.

Chính sách định danh trong ví dụ là: khi mở kiện và đóng thành cấu trúc đầu ra mới, cấp mã kiện đầu ra mới và ngừng dùng các mã đầu vào cho thao tác vận hành mới. Đây là chính sách của tình huống, không phải một tuyên bố rằng mọi doanh nghiệp hoặc mọi chuẩn định danh đều có cùng quy tắc. Nếu áp dụng SSCC hay chuẩn đối tác, cần đối chiếu đúng quy tắc cấp mã của chuẩn đó.

Không dùng lại mã đầu vào cho một kiện không liên quan. Việc một nhãn đã được gỡ khỏi bao bì không làm toàn bộ sự kiện lịch sử của mã đó biến mất.

### 3.3. Bảo toàn tiền trong phạm vi được duyệt

Thay đổi số kiện không tự làm thay đổi tổng nghĩa vụ COD. Phân bổ COD sang kiện mới phải dựa trên phần hàng, chính sách giao một phần và giá trị đã được chủ thể có quyền phê duyệt. Không chia đều theo số thùng nếu giá trị các phần hàng khác nhau.

Cần tách ít nhất ba số: COD kế hoạch còn được phép thu; tiền đã thu có căn cứ; tiền đã nộp/đối soát. Một khoản đã thu ở lần giao cũ không được “chuyển mã” rồi thu lần nữa trên kiện mới. Trường hợp có giao một phần trước khi đóng lại cần xử lý cả lượng còn lại và nghĩa vụ chưa hoàn tất, không lấy tổng đơn ban đầu làm tiền phải thu cho phần còn lại.

### 3.4. Bảo toàn chuỗi nhận giữ

Mở kiện tại một kho không mặc nhiên chuyển trách nhiệm nhận giữ sang khách hàng hoặc nhà thầu khác. Hồ sơ đóng lại phải ghi địa điểm, người/bộ phận thực hiện, tình trạng trước và sau, cùng bên tiếp nhận đầu ra nếu có bàn giao.

Cần xác định ai đang giữ **hàng trong quá trình thao tác**. Nếu đầu vào đã được khóa mà đầu ra chưa được nghiệm thu, không được để hàng mất khỏi danh sách đang xử lý chỉ vì chưa có mã đầu ra hoàn chỉnh.

## 4. Hồ sơ thay đổi cấu trúc phải trả lời được điều gì?

Một hồ sơ dùng được trong vận hành cần những thông tin sau, dưới tên trường phù hợp với hệ thống thực tế:

| Nhóm thông tin | Dữ kiện cần có | Mục đích nghiệp vụ |
|---|---|---|
| Định danh nghiệp vụ | Mã thao tác duy nhất, loại tách/gộp/đóng lại, trạng thái hồ sơ | Phân biệt một nghiệp vụ thực với các lần gửi lại dữ liệu |
| Quyền và lý do | Yêu cầu nguồn, người cho phép, phạm vi cho phép, lý do | Chứng minh người thao tác được mở và thay đổi phần hàng đó |
| Phạm vi đầu vào | Mã kiện, phiên bản cấu trúc, dòng hàng/lô/sê ri, lượng | Ngăn xử lý đồng thời cùng phần hàng từ hai cấu trúc khác nhau |
| Phạm vi đầu ra | Mã kiện mới, nội dung, lượng, bao bì, quan hệ với nguồn | Cho phép kiểm nhận và truy ngược đầy đủ |
| Chứng cứ | Phiếu kiểm đếm, ảnh nếu quy trình yêu cầu, tình trạng niêm phong, xác nhận | Giải thích số lượng và trạng thái được nghiệm thu |
| Hiệu lực | Thời điểm thực hiện, thời điểm dữ liệu được tiếp nhận, thứ tự/phiên bản liên quan | Xử lý thao tác ngoại tuyến và bản tin đến muộn |
| Nhận giữ | Địa điểm, bộ phận đang giữ, xác nhận tiếp nhận đầu ra | Không để cấu trúc mới tạo khoảng trống trách nhiệm |
| Nghĩa vụ tiền | Phân bổ COD được duyệt, khoản đã thu cần tham chiếu, phần còn mở | Tránh mất hoặc nhân đôi khoản phải thu |
| Tích hợp | Mã đối tác, nhãn đã in, xác nhận đồng bộ từ đối tác cần thiết | Tránh nội bộ dùng mã mới nhưng bên nhận vẫn dùng mã cũ |

Lưu cả **thời điểm sự việc** và **thời điểm tiếp nhận dữ liệu** khi chúng khác nhau. Nhân viên làm tại 10:00 và đồng bộ lúc 10:20 không có nghĩa cấu trúc mới chỉ tồn tại vật lý từ 10:20. Tuy nhiên, sự kiện đến muộn cũng không tự được phép sửa mọi giao dịch đã chốt trong khoảng đó; phải kiểm tra quan hệ bằng chứng và phát hiện xung đột.

Quan hệ chứa cần có hiệu lực lịch sử. Câu hỏi “kiện K nằm trong bao nào lúc bàn giao chuyến C?” phải trả lời bằng cấu trúc tại thời điểm đó, không lấy bao đang chứa K hiện nay để sửa nghĩa của chuyến cũ.

## 5. Luồng vận hành từ yêu cầu đến nghiệm thu

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu thay đổi cấu trúc"] --> B["Kiểm quyền, phạm vi hàng và trạng thái đầu vào"]
    B --> C["Khóa phần hàng cho nghiệp vụ đã xác định"]
    C --> D["Kiểm nhận và lập bằng chứng trước thao tác"]
    D --> E["Tách hoặc đóng lại theo phương án được duyệt"]
    E --> F["Đếm đầu ra và đối chiếu hàng cùng COD"]
    F --> G{"Đủ căn cứ nghiệm thu?"}
    G -->|Có| H["Chốt liên kết nguồn và mã đầu ra có hiệu lực"]
    H --> I["Bàn giao đầu ra và cập nhật nhiệm vụ liên quan"]
    G -->|Không| J["Giữ hàng tại khu xử lý, mở ngoại lệ có chủ thể"]
    J --> F
    I --> K["Đối chiếu nhãn, dữ liệu đối tác và lịch sử"]
```

**Trước thao tác:** kiểm tra đầu vào còn ở địa điểm phù hợp, chưa giao hoặc chưa nằm trong một nghiệp vụ thay đổi cấu trúc khác đang có hiệu lực. “Được phép tách” phải áp dụng cho đúng phần hàng; không lấy phê duyệt mở một kiện làm quyền mở toàn bộ vận đơn.

**Trong thao tác:** trạng thái như “đang đóng lại” cần bảo đảm hàng vẫn được kiểm soát. Với một thao tác chưa hoàn tất, đầu ra dự thảo không được xuất chuyến như đầu ra đã xác nhận. Nếu cần xử lý độc lập từng phần, phải định nghĩa ranh giới hoàn tất nhỏ hơn ngay từ phương án, thay vì vừa chốt một nửa vừa để hồ sơ báo toàn bộ xong.

**Khi chốt:** chỉ nghiệm thu khi ánh xạ lượng, nhãn và nghĩa vụ liên quan đã nhất quán. Việc chốt phải tạo một kết quả nghiệp vụ thống nhất: đầu vào không còn khả dụng theo cấu trúc cũ, đầu ra được nhận diện và có người giữ. Đây là yêu cầu vận hành; công nghệ thực hiện phải chứng minh không tạo cửa sổ xuất trùng, không phải chỉ hiển thị một thông báo thành công.

**Sau thao tác:** rà soát nhiệm vụ xuất kho/giao hàng, danh sách bàn giao, bảng kê COD và dữ liệu đối tác còn tham chiếu mã cũ. Không cần sửa nội dung lịch sử của chúng. Cần phân biệt chứng từ cũ chứng minh sự việc đã xảy ra với kế hoạch chưa thực hiện cần thay thế hoặc hủy có dấu vết.

## 6. Ví dụ hoàn chỉnh: tách rồi gộp lại trước khi giao

### 6.1. Dữ kiện và chính sách giả định

Đơn `DH-607` có hai dòng hàng:

| Dòng đơn | Mã hàng | Lượng đặt | Giá trị COD mỗi chiếc | Tổng COD |
|---|---|---:|---:|---:|
| `L-A` | `A` | 12 chiếc | 50.000 đồng | 600.000 đồng |
| `L-B` | `B` | 6 chiếc | 100.000 đồng | 600.000 đồng |
| **Tổng** | Hai mã hàng | **18 chiếc** | Không dùng một đơn giá chung | **1.200.000 đồng** |

Kho `WH-01` đang giữ hai kiện của vận đơn `VD-607`: `K-A` chứa 12 chiếc A, `K-B` chứa 6 chiếc B. Chưa giao, chưa thu COD. Bao bì `K-B` cần thay do hư hỏng bên ngoài; kiểm nhận xác nhận sản phẩm bên trong còn đủ theo phạm vi kiểm tra của ví dụ.

Chủ hàng phê duyệt phương án đóng lại tại `WH-01`. Dịch vụ cho phép mở, chia và đóng chung hai mã hàng cho **cùng người nhận và cùng đơn**; cho giao riêng từng kiện đầu ra, COD theo nội dung được chấp nhận. Không phát sinh phí mới trong tình huống. Mỗi kiện đầu ra có nhãn riêng. Mã đầu vào sau khi chốt không dùng cho lần giao mới; việc dùng lại vỏ thùng không làm mã cũ được tiếp tục hiệu lực.

Đây là các điều kiện đã được chốt cho bài tập, không được áp dụng mặc định vào một kiện chưa được chủ hàng cho mở. Tình huống không trộn hàng của khách hàng khác và không yêu cầu suy ra điều kiện pháp lý về bồi thường.

### 6.2. Hai hồ sơ thao tác nối tiếp

Hồ sơ `OP-10` tách/đóng lại hai kiện đầu vào thành bốn kiện:

| Kiện đầu vào | Kiện đầu ra | Nội dung được chuyển | COD đầu ra |
|---|---|---|---:|
| `K-A` | `K-A1` | 8 chiếc A | 400.000 đồng |
| `K-A` | `K-A2` | 4 chiếc A | 200.000 đồng |
| `K-B` | `K-B1` | 4 chiếc B | 400.000 đồng |
| `K-B` | `K-B2` | 2 chiếc B | 200.000 đồng |

Sau khi nghiệm thu `OP-10`, cấu trúc có hiệu lực là bốn kiện A1, A2, B1, B2. Hai mã K-A và K-B vẫn tra cứu được nhưng không được đưa vào lần giao mới. Tổng hàng A là 8 + 4 = 12, B là 4 + 2 = 6; tổng COD vẫn 1.200.000 đồng.

Hồ sơ `OP-20` tiếp tục mở `K-A2` và `K-B2`, đóng chung thành `K-C` chứa 4 chiếc A và 2 chiếc B. COD của `K-C` bằng 200.000 + 200.000 = **400.000 đồng**. Sau khi nghiệm thu `OP-20`, K-A2 và K-B2 không còn là kiện có thể giao; tập kiện đang vận hành là **K-A1, K-B1, K-C**.

Không được cộng bốn kiện sau OP-10 với ba kiện sau OP-20 để báo còn bảy kiện. Đó là hai ảnh chụp cấu trúc ở hai thời điểm. Trong lịch sử, cả các mã cũ và mới đều tồn tại để tra cứu; trong khả năng xuất/giao, chỉ những đơn vị còn hiệu lực theo cấu trúc được xác nhận mới được tính.

### 6.3. Nhật ký nghiệp vụ và bằng chứng

| Thời điểm sự việc | Bằng chứng/sự kiện | Kết quả được phép ghi |
|---|---|---|
| D1 09:00 | Chủ hàng duyệt phương án `YC-607`, bộ phận kho nhận quyền thực hiện | Được chuẩn bị OP-10 trong phạm vi đã duyệt; chưa thay cấu trúc |
| D1 09:20 | Kiểm đếm `KD-10` xác nhận K-A 12 A, K-B 6 B, ghi nhận tình trạng bao bì | Có căn cứ đầu vào và lý do đóng lại |
| D1 09:40 | `OP-10` hoàn thành, xác nhận nội dung bốn đầu ra và nhãn | Bốn kiện đầu ra có hiệu lực; hai đầu vào ngừng dùng cho thao tác mới |
| D1 09:55 | Hệ thống cấp OP-20, giữ K-A2 và K-B2 cho phương án đã duyệt trước khi thiết bị mất mạng | Chặn sử dụng hai nguồn cho thao tác khác; hàng vẫn do WH-01 kiểm soát |
| D1 10:00 | `OP-20` thực hiện khi thiết bị mất mạng, giữ cùng mã thao tác đã cấp | Hàng vật lý được đóng thành K-C; kho giữ tại khu chờ xác nhận theo quy trình ngoại tuyến |
| D1 10:20 | Dữ liệu OP-20 được tiếp nhận, kiểm tra đúng phiên bản và bằng chứng | Chốt K-C; chấm dứt khả năng giao K-A2/K-B2; mở quyền xuất theo kết quả đã xác nhận |
| D1 10:21 | Thiết bị gửi lại nguyên OP-20 | Xác nhận lại cùng kết quả; không cấp thêm K-C và không cộng thêm 400.000 đồng |
| D1 10:30 | Bảng kê `BG-607` bàn giao K-A1, K-B1, K-C, bên nhận chấp nhận đủ | Chuyển nhận giữ đúng ba mã hiện hành |
| D2 14:00 | Lần giao `LG-01`: nhận K-A1 và K-C, từ chối K-B1; POD ghi rõ phạm vi, thu 800.000 đồng | Hai kiện thành công, K-B1 chờ chỉ dẫn; không báo cả đơn đã giao đủ |
| D2 15:00 | Một bản quét K-A2 tại D1 09:50 mới được đồng bộ | Bổ sung lịch sử trước OP-20 nếu hợp lệ; không tái kích hoạt K-A2 hoặc tạo lần giao mới |
| D2 16:00 | Bảng kê nộp COD xác nhận 790.000 đồng cho khoản thu 800.000 đồng | Mở chênh lệch nộp 10.000 đồng, chưa chốt đối soát |
| D3 09:00 | Chủ hàng duyệt hoàn K-B1, kho nhận hoàn sau đó theo chứng từ `NH-01` | Theo dõi kết quả hoàn; 400.000 đồng của B chưa giao chưa từng được thu |

Ở bước ngoại tuyến, ví dụ **không cho xuất K-C trước khi hồ sơ được chấp nhận trên hệ thống điều hành**. Một doanh nghiệp có cơ chế dự phòng khác phải quy định rõ phạm vi quyền ngoại tuyến và kiểm soát xung đột tương ứng. Không chỉ thêm nút “đồng bộ sau” rồi cho cùng một lượng hàng được xử lý lại trên thiết bị khác.

### 6.4. Sản phẩm đầu ra: trạng thái hàng và tiền sau nhận hoàn

| Kiện hiện hành | Nguồn hàng truy ngược | Kết quả vật lý | COD đã thu |
|---|---|---|---:|
| `K-A1` | OP-10 từ K-A, dòng L-A: 8 A | Đã giao theo LG-01 | 400.000 đồng |
| `K-C` | OP-20 từ K-A2: 4 A và K-B2: 2 B; tiếp tục nối về OP-10 | Đã giao theo LG-01 | 400.000 đồng |
| `K-B1` | OP-10 từ K-B, dòng L-B: 4 B | Đã nhận hoàn theo NH-01 | 0 đồng |

Theo **dòng đơn**, đã giao 12 chiếc A và 2 chiếc B; đã nhận hoàn 4 chiếc B. Tổng COD thực thu là 800.000 đồng. Phần 400.000 đồng gắn bốn chiếc B hoàn lại chưa được thu, nên không được cộng vào “thiếu nộp”. Chênh lệch nộp tiền ở ví dụ chỉ là 800.000 − 790.000 = **10.000 đồng**. Cách hủy nghĩa vụ chưa thu và xử lý thương mại cho phần hoàn phải theo chính sách được duyệt, không tự suy ra đơn đã thanh toán toàn bộ.

Các mã K-A, K-B, K-A2, K-B2 vẫn có trang lịch sử nhưng không phải bốn kiện còn đang thất lạc. Báo cáo cần tách mã đã chấm dứt cấu trúc với kiện đang vận hành có kết quả giao/hoàn.

### 6.5. Vì sao cần thiết kế như vậy?

1. **Hồ sơ trung gian giữ quan hệ nhiều–nhiều:** K-C có hai nguồn trực tiếp. Chỉ giữ một “kiện cha” sẽ làm mất một phần hàng hoặc COD khi truy vết.
2. **Đếm theo phiên bản và hiệu lực:** cấu trúc bốn kiện từng đúng sau OP-10; cấu trúc ba kiện đúng sau OP-20. Lịch sử không bị sửa, nhưng báo cáo hiện tại không cộng cả hai.
3. **Giữ tiền theo nội dung và khoản thực thu:** phân bổ mới phản ánh lượng A/B thực tế, còn khoản 800.000 đồng phải nối với giao nhận cụ thể. Không tạo khoản thu mới mỗi lần đổi nhãn.
4. **Không để bản tin đến muộn lật lại kết quả:** thời điểm tiếp nhận giúp kiểm tra dữ liệu, không thay thế thời điểm và quan hệ nghiệp vụ khi xác định hiệu lực.

Ngoại lệ quan trọng: nếu tại 10:20 hệ thống phát hiện K-A2 đã được một thao tác khác sử dụng, không được tự động chốt OP-20 và ghi đè thao tác kia. Giữ K-C ở trạng thái chờ xử lý, đối chiếu hàng vật lý, chứng cứ và quyền đã dùng, giao người có thẩm quyền quyết định. Nhân viên cần biết hàng ở đâu và hành động nào bị chặn, không chỉ nhận lỗi “dữ liệu không hợp lệ”.

## 7. Các quy tắc và tiêu chí nghiệm thu có thể kiểm thử

| Mã | Điều kiện đầu vào và sự kiện | Kết quả phải quan sát được |
|---|---|---|
| R-01 | Người dùng yêu cầu mở kiện ngoài phạm vi cho phép | Thao tác bị chặn hoặc đưa vào chờ phê duyệt; không tự đổi nội dung kiện |
| R-02 | Một phần hàng đang được giữ cho OP-20, một thiết bị khác yêu cầu gộp cùng phần đó | Không tồn tại hai đầu ra được phép xuất từ cùng lượng hàng; thể hiện chủ thể giải quyết xung đột |
| R-03 | Tổng đầu ra thiếu một chiếc so với đầu vào | Hồ sơ không báo hoàn tất đủ; giữ sai lệch, chứng cứ và vị trí hàng đang xử lý |
| R-04 | Cùng mã thao tác và cùng nội dung được gửi lại | Trả lại kết quả của nghiệp vụ cũ; không tạo thêm kiện, khoản COD hoặc bàn giao |
| R-05 | Cùng mã thao tác nhưng nội dung khác | Không coi là bản gửi lại hợp lệ; chặn hoặc mở xung đột có bằng chứng, không sửa lặng |
| R-06 | Bản quét trước OP-20 đến sau khi K-C đã giao | Lưu lịch sử phù hợp; không kích hoạt lại mã cũ hoặc hạ kết quả có POD hợp lệ |
| R-07 | Quét mã K-A2 để tạo lần giao mới sau OP-20 | Cho biết mã đã đổi cấu trúc và hướng tới lịch sử/kiện hiện hành; không tự chọn một nguồn làm toàn bộ kết quả |
| R-08 | Chỉ một trong ba kiện đầu ra có POD hợp lệ | Chỉ kiện đó và phần hàng tương ứng được tổng hợp là đã giao |
| R-09 | Tổng COD ba kiện mới khác tổng phần hàng đủ điều kiện còn phải thu | Không chốt phân bổ mới; nêu chênh lệch và căn cứ cần sửa |
| R-10 | Nhãn nội bộ đổi xong nhưng đối tác chưa xác nhận ánh xạ theo thỏa thuận | Giữ bước bàn giao bị phụ thuộc ở trạng thái chờ; không giả vờ bên nhận đã hiểu mã mới |

Một thao tác hoàn tất không chỉ có nghĩa file dữ liệu đã lưu. Người nghiệm thu cần nhìn thấy đầu vào đã khóa đúng, đầu ra khả dụng đúng, lịch sử truy ngược đủ và công việc tiếp theo không còn dùng cấu trúc lỗi thời.

## 8. Điều chỉnh sai sót mà không xóa sự việc đã xảy ra

Cần phân biệt **dự thảo chưa áp dụng** với **nghiệp vụ đã thực hiện vật lý và đã phát sinh tác động ở nghiệp vụ tiếp theo**. Dự thảo có thể được hủy theo quyền; lịch sử phê duyệt vẫn nên thể hiện việc hủy nếu đã có tác động điều hành. Với cấu trúc đã bàn giao, sửa trực tiếp danh sách con có thể khiến bên nhận giữ một kiện mà hệ thống nguồn cho rằng chưa từng tồn tại.

Nếu nhập nhầm số lượng nhưng hàng chưa rời khu xử lý, quy trình có thể cho sửa thông qua phiên bản/biên bản điều chỉnh, kèm kiểm đếm lại. Nếu hàng đã đi, phải xác định những chứng từ, lần giao và khoản tiền nào dựa vào dữ liệu cũ trước khi chọn cách điều chỉnh. Không có nút “hoàn tác” chung đảm bảo đảo ngược được thực tế đã xảy ra.

Trong ví dụ, sau khi K-C đã giao, không thể xóa OP-20 để làm K-A2 và K-B2 “sống lại”. Nếu COD của K-C nhập sai, phải xử lý sai sót phân bổ và khoản thu theo quyền, giữ liên kết POD và lịch sử điều chỉnh. Nếu nhầm hàng bên trong, đó còn là ngoại lệ vật lý cần xác minh với người giữ/người nhận, không chỉ là sửa thông tin trên nhãn.

Sự kiện chuẩn hóa chia sẻ dữ liệu có thể hỗ trợ mô tả đóng gói, tháo gói và các quan hệ đối tượng. Tuy nhiên, không nên tự ánh xạ mọi hoạt động “tách/gộp” vào một loại sự kiện kỹ thuật duy nhất. Hãy chốt nghĩa nghiệp vụ trước, sau đó đối chiếu đúng chuẩn và thỏa thuận tích hợp. Không dùng tên một loại sự kiện để thay cho phê duyệt mở hàng, bảo toàn lượng hay quy tắc COD.

## Lỗi thường gặp và cách sửa

| Cách làm chưa đúng | Hệ quả thực tế | Hướng sửa |
|---|---|---|
| Chỉ đổi tổng số kiện trên đầu vận đơn | Không truy được hàng nào nằm trong đầu ra nào | Ghi ánh xạ nội dung và lịch sử của từng thao tác, tổng hợp số kiện theo cấu trúc hiệu lực |
| Dùng một mã cho cả kiện đã đóng lại và kiện cũ | Quét không biết đang chỉ bao bì nào; POD bị gắn sai phạm vi | Áp dụng quy tắc định danh đã chốt, phân biệt mã tra cứu lịch sử với mã còn được thao tác |
| Lấy tổng khối lượng làm bằng chứng bảo toàn sản phẩm | Bao bì hoặc sản phẩm khác có thể che mất lượng sai | Đối chiếu mã hàng/lô/sê ri và đơn vị tính; dùng cân như chứng cứ bổ sung theo quy trình |
| Gộp kiện là cộng các giá trị COD hiện tại mà không kiểm khoản đã thu | Thu lại khoản đã phát sinh ở lần giao trước | Đối chiếu nghĩa vụ còn mở và khoản thu đã xác nhận trước khi duyệt phân bổ |
| Lấy cấu trúc hiện tại hiển thị cho mọi bảng kê cũ | Lịch sử không còn khớp chứng cứ bên nhận đã ký | Hiển thị cấu trúc tại thời điểm chứng từ, nối sang thay đổi về sau thay vì viết lại |
| Cho mã cũ “đi theo” sự kiện mới mà không báo tình trạng hết hiệu lực | Cùng hàng xuất/giao hai lần hoặc gắn một POD cho cả nhiều đầu ra | Chặn thao tác mới không hợp lệ, hướng người dùng tới quan hệ nguồn–đích có phạm vi rõ |
| Chỉ dùng thời điểm tải lên để quyết định phiên bản | Thiết bị ngoại tuyến làm lùi cấu trúc, đè kết quả đã giao | Đối chiếu mã nghiệp vụ, quan hệ trước–sau và bằng chứng; đưa xung đột ra xử lý |

Các lỗi này thường lộ ra khi đi qua nhiều đơn vị vận hành. Tại kho nguồn, người dùng còn nhớ đã đóng gì; đến điểm phát, họ chỉ có nhãn và bảng kê. Mô hình phải truyền được đủ nghĩa để bên sau hành động đúng mà không cần gọi hỏi lại người đã thao tác.

## Bài thực hành

### Bài 1. Phân biệt thay đổi quan hệ chứa với thay đổi kiện

Kho có hai kiện nguyên vẹn K-01 và K-02 đang nằm trên pallet P-01. Nhân viên lấy K-02 ra và đặt lên pallet P-02; không mở kiện, không đổi nhãn, không đổi nội dung. Sau đó, trong một thao tác khác đã được phép, kho mở K-01 chứa 10 chiếc A và đóng thành K-01A chứa 6 chiếc, K-01B chứa 4 chiếc.

Yêu cầu: lập hai dòng hồ sơ loại thay đổi, chỉ rõ mã nào giữ nguyên, mã nào cần thực hiện theo chính sách đầu ra mới của bài; nêu bằng chứng và cách trả lời K-02 từng nằm trên pallet nào ở thời điểm trước/sau chuyển.

### Bài 2. Kiểm đếm và xung đột ngoại tuyến

OP-X được phép chia K-X chứa 15 chiếc cùng mã hàng/lô thành K-X1: 9 chiếc và K-X2: 6 chiếc. Thiết bị làm ngoại tuyến. Khi đồng bộ, dữ liệu thực tế ghi K-X2 chỉ 5 chiếc; đồng thời một yêu cầu OP-Y trên thiết bị khác muốn sử dụng toàn bộ K-X. Chưa có đầu ra nào được bàn giao.

Yêu cầu: nêu ít nhất bốn điều kiện ngăn chốt sai, vị trí/phạm vi hàng phải giữ trong trạng thái chờ và thông tin cần đối chiếu để xử lý một chiếc chênh lệch. Phân biệt việc từ chối OP-Y do xung đột với kết luận một bên đã làm mất hàng.

### Bài 3. Tính lại lượng và COD sau gộp

Đơn có K-M1 chứa 3 A, COD 150.000 đồng; K-M2 chứa 2 B, COD 200.000 đồng; K-M3 chứa 1 C, COD 80.000 đồng. Chưa thu tiền. Dịch vụ cho mở và gộp K-M1 + K-M2 thành K-N, cho giao từng kiện đầu ra. K-N được giao, khách trả đủ theo phân bổ đã duyệt; K-M3 bị từ chối và được nhận hoàn sau đó. Nhân viên nộp 340.000 đồng cho khoản thu của K-N.

Yêu cầu: lập tập kiện còn được thao tác sau gộp; kết quả hàng và COD theo từng phần; khoản chưa thu và chênh lệch nộp tiền; hai tiêu chí nghiệm thu để ngăn quét lại K-M1 làm phát sinh thu mới.

### Bài 4. Thiết kế truy vết qua hai lần thay cấu trúc

Đơn DH-880 gồm 10 chiếc X cùng lô, COD 30.000 đồng/chiếc; vận đơn VD-880 ban đầu có K-U chứa 6 chiếc và K-V chứa 4 chiếc. Chưa giao, chưa thu tiền. Kho WH-88 giữ toàn bộ hàng, có phê duyệt mở và đóng lại cho cùng người nhận; mọi đầu vào bị ngừng dùng cho thao tác mới sau khi hồ sơ hoàn tất. Được giao từng kiện đầu ra; COD theo số chiếc được chấp nhận, không có phí bổ sung.

- D1 09:00: OP-A được nghiệm thu, tách K-U thành K-U1 chứa 2 chiếc và K-U2 chứa 4 chiếc; K-V không đổi.
- D1 10:00: OP-B được nghiệm thu, gộp K-U2 và K-V thành K-W chứa 8 chiếc; kho bàn giao K-U1 và K-W theo bảng kê BG-88 được bên nhận chấp nhận đủ.
- D2 15:00: LG-88 có POD hợp lệ cho K-U1; khách trả đủ 60.000 đồng. K-W chưa giao vì khách hẹn lại, còn do nhân viên giao giữ theo nhiệm vụ.
- D2 16:00: máy chủ mới nhận một bản quét K-U tại D1 08:50 và một bản gửi lại OP-B giữ nguyên mã, nội dung. Quỹ đã xác nhận nhận 60.000 đồng theo bảng kê nộp; chưa có thông tin chuyển tiền cho chủ hàng.

Yêu cầu đầu ra: (a) lập bảng phạm vi kiện có hiệu lực sau OP-A, sau OP-B và tại D2 16:00; (b) lập bảng nguồn của K-W, kết quả hàng, COD thực thu, chưa thu và chênh lệch nộp; (c) viết ba tiêu chí Given–When–Then kiểm soát bản quét muộn, bản gửi lại OP-B và một yêu cầu tạo lần giao mới bằng K-U2. Không biến ba ảnh chụp thời điểm thành ba tập hàng độc lập.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1 — Phân loại hai thay đổi.**

   | Thao tác | Loại hồ sơ và mã | Bằng chứng cần giữ |
   |---|---|---|
   | Chuyển K-02 từ P-01 sang P-02 | Thay quan hệ chứa; giữ nguyên K-02 vì kiện chưa đổi | Xác nhận lấy khỏi P-01, đặt vào P-02, thời điểm hiệu lực và người thực hiện |
   | Mở K-01 và đóng thành K-01A/K-01B | Thay cấu trúc nội dung; đầu ra mang hai mã mới theo chính sách của bài, K-01 hết quyền giao mới sau chốt | Phê duyệt, kiểm đếm đầu vào 10 A, đầu ra 6 A + 4 A, ánh xạ nguồn–đích và xác nhận nghiệm thu |

   Tra lịch sử K-02 trước mốc chuyển phải thấy P-01, sau mốc chuyển phải thấy P-02; không sửa quan hệ trong chứng từ cũ thành P-02. Đối chiếu 10 = 6 + 4 để không nhân hàng khi cấp thêm mã. Đề không có bằng chứng bàn giao sang bên giữ khác hoặc dữ kiện tiền, nên không tự suy chuyển nhận giữ hay COD từ hai thao tác này.

2. **Bài 2 — Chặn chốt sai và khoanh vùng.** Ít nhất bốn điều kiện cần kiểm là: quyền và phạm vi OP-X đã được duyệt; nguồn K-X còn đúng phiên bản và không được dùng đồng thời; đầu ra đủ lượng theo mã hàng/lô/đơn vị; bằng chứng kiểm đếm cùng vị trí, người giữ được xác nhận. Mã thao tác và nội dung gửi lại cũng phải được đối chiếu để tránh lặp đầu ra. Hiện 15 ≠ 9 + 5, chênh một chiếc, nên chưa được nghiệm thu đủ hàng.

   Giữ cả hồ sơ nguồn K-X, hai đầu ra vật lý K-X1/K-X2 và phần sai lệch dưới kiểm soát tại khu thao tác; chỉ rõ bộ phận đang giữ và chặn xuất đầu ra chưa nghiệm thu. Nếu nguồn đã mở thì hồ sơ nguồn vẫn là căn cứ kiểm đếm, không có nghĩa lại tồn tại thêm một kiện nguyên vẹn 15 chiếc. Kiểm lại phiếu trước/sau, vị trí thao tác, bản ghi thiết bị và quyền đã cấp để tìm phần chênh. OP-Y không được sử dụng cùng nguồn đang bị giữ; điều đó ngăn dùng trùng, **không chứng minh** người nào làm mất một chiếc. Không đổi đầu vào còn 14 để làm khớp.

3. **Bài 3 — Đối chiếu hàng và tiền.** Sau gộp, tập mã vận hành là K-N và K-M3; K-M1/K-M2 vẫn tra lịch sử nhưng không được tạo giao mới. K-N chứa 3 A + 2 B, COD 150.000 + 200.000 = **350.000 đồng**; phần này đã giao và đã thu 350.000 đồng. K-M3 chứa 1 C được nhận hoàn, COD thực thu 0; **80.000 đồng chưa từng thu** được theo dõi trong xử lý phần hoàn theo chính sách, không phải thiếu nộp. Chênh lệch của khoản thực thu là 350.000 − 340.000 = **10.000 đồng**.

   Hai tiêu chí nghiệm thu: khi người dùng quét K-M1 để tạo lần giao mới sau gộp đã chốt, hệ thống chặn sử dụng mã cũ và cho truy sang hồ sơ K-N; khi cùng mã sự kiện/thu gửi lại với cùng nội dung, hệ thống xác nhận kết quả cũ mà không thêm lần giao hay tiền. Cả hai cần kiểm tra phạm vi, không chỉ thông báo “mã đã tồn tại”. Chưa thể kết luận chủ hàng đã nhận tiền từ dữ kiện nhân viên nộp.

4. **Bài 4 — Ảnh chụp theo thời điểm và tiêu chí.**

   | Mốc | Phạm vi mã hiện hành và hàng | Ý nghĩa hiệu lực |
   |---|---|---|
   | Sau OP-A | K-U1: 2 X; K-U2: 4 X; K-V: 4 X | K-U chỉ tra lịch sử; tổng vẫn 10 X |
   | Sau OP-B | K-U1: 2 X; K-W: 8 X | K-U2/K-V hết quyền thao tác mới; tổng vẫn 10 X |
   | D2 16:00 | K-U1 đã giao: 2 X; K-W chờ giao lại: 8 X | Vẫn cùng cấu trúc sau OP-B; hàng chờ giao chỉ còn 8 X ở K-W |

   | Phần hàng | Truy nguồn và nhận giữ/kết quả | COD thực thu | Chưa thu |
   |---|---|---:|---:|
   | K-U1: 2 X | Từ K-U qua OP-A; đã giao theo POD của LG-88 | 60.000 đồng | 0 |
   | K-W: 8 X | 4 X từ K-U2 qua OP-A, cộng 4 X từ K-V, rồi qua OP-B; nhân viên giao còn giữ | 0 | 240.000 đồng |

   Tổng kế hoạch 300.000 đồng = 60.000 đã thu + 240.000 chưa thu. Quỹ nhận đủ 60.000 nên **chênh lệch nộp bằng 0**, nhưng không suy ra chủ hàng đã được chuyển tiền. Bảng kê BG-88 vẫn mô tả đúng K-U1/K-W tại lúc bàn giao; không sửa thành bộ mã ban đầu.

   - **GWT-1:** Given OP-B đã chốt và K-U đã hết hiệu lực cho giao mới; When nhận bản quét K-U xảy ra trước OP-A; Then lưu lịch sử đúng thời điểm nếu hợp lệ, không kích hoạt K-U hoặc hạ kết quả K-U1 đã có POD.
   - **GWT-2:** Given OP-B đã được nghiệm thu; When nhận lại cùng mã OP-B và cùng nội dung; Then trả cùng kết quả K-W, không cấp thêm kiện hoặc cộng thêm 240.000 đồng nghĩa vụ COD. Nếu cùng mã nhưng nội dung khác, phải chuyển sang kiểm tra xung đột chứ không áp tiêu chí bản gửi lại này.
   - **GWT-3:** Given K-U2 đã được OP-B sử dụng; When yêu cầu tạo lần giao mới bằng K-U2; Then chặn yêu cầu và hiển thị quan hệ tới K-W để người có quyền xác định đúng phạm vi cần giao, không tự tạo lần giao cho cả mã cũ và mã mới.

   Các kết quả dựa trên lượng và hiệu lực, vì số mã từng xuất hiện trong lịch sử không bằng số kiện còn được phép xuất/giao.

</details>

## 9. Câu hỏi cần chốt với đơn vị vận hành

- Dịch vụ nào cho phép mở, chia hoặc đóng chung, ai chấp thuận và phạm vi nào tuyệt đối không được ghép?
- Khi thay bao bì mà không thay nội dung, quy tắc mã và nhãn khác gì khi thay cấu trúc nội dung?
- Hệ thống nào là nguồn cấu trúc hiệu lực; bên nhận xác nhận mã mới như thế nào trước bàn giao?
- Trong mất kết nối, ai đang giữ hàng, được làm bước nào và bước nào phải chờ xác nhận?
- Phần đã giao/đã thu trước khi tái đóng gói được loại khỏi phạm vi thao tác và phân bổ mới bằng căn cứ gì?
- Khi kiểm đếm lệch hoặc phiên bản xung đột, ai chịu trách nhiệm đưa hàng về một trạng thái đủ căn cứ để tiếp tục?

Câu trả lời phải gắn với dữ liệu và quyết định vận hành quan sát được. Một chính sách “khi có lỗi thì liên hệ quản lý” còn thiếu nếu người dùng không biết giữ kiện nào, chặn thao tác gì và cần cung cấp chứng cứ nào.

## Câu hỏi tự kiểm tra

1. Vì sao chuyển một kiện nguyên vẹn từ bao này sang bao khác không mặc nhiên cần tạo một kiện đầu ra mới?
2. Đối chiếu tổng khối lượng cả bì có thay thế được việc kiểm bảo toàn sản phẩm khi tách kiện không? Vì sao?
3. Một mã cũ vẫn tra cứu được sau gộp thì có nên cho tạo lần giao mới bằng mã đó không?
4. Khi một kiện đầu ra chứa hàng từ hai kiện nguồn, vì sao chỉ lưu một mã “kiện cha” không đủ?
5. Hai bản tin có cùng mã thao tác nhưng nội dung khác có được coi là gửi lại an toàn không?
6. Vì sao phải tách COD chưa thu của phần hoàn với chênh lệch giữa tiền thực thu và tiền đã nộp?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không mặc nhiên.** Kiện còn nguyên nhãn và nội dung; thay đổi trực tiếp là quan hệ chứa và mốc hiệu lực của nó. Phải giữ mã để nối lịch sử vật lý, thay vì dùng việc đổi bao làm căn cứ giả tạo một đơn vị hàng mới.
2. **Không.** Khối lượng bao bì có thể tăng/giảm, còn sản phẩm khác nhau có thể bù khối lượng cho nhau. Kiểm lượng theo mã hàng, lô, đơn vị tính và số sê ri khi quản lý; cân là chứng cứ bổ sung trong quy trình đã duyệt.
3. **Không theo chính sách tình huống.** Quyền tra cứu là để giải thích lịch sử, không phải quyền dùng lại hàng đã chuyển sang đầu ra. Tạo giao bằng cả nguồn lẫn đầu ra có thể xuất trùng một phần hàng hoặc thu COD hai lần.
4. **Vì cần bảo toàn cả hai nhánh nguồn.** Hồ sơ nguồn–đích phải ghi lượng theo từng nguồn và dòng hàng; chỉ giữ một cha sẽ làm đứt truy vết phần còn lại, nhất là khi kiểm POD, COD hoặc lỗi lô hàng sau đó.
5. **Không.** Mã giống nhau chỉ cho biết cần đối chiếu cùng nghiệp vụ; nội dung thay đổi là một xung đột hoặc yêu cầu điều chỉnh cần xác minh. Ghi đè như bản gửi lại sẽ làm biến mất căn cứ của kết quả đã nghiệm thu.
6. **Vì chúng là hai phần việc khác nhau.** Chưa thu không chứng minh nhân viên đang giữ tiền; thiếu nộp chỉ được tính trên khoản đã thu có căn cứ và đến bước đối chiếu tương ứng. Gộp hai số sẽ báo thiếu tiền giả hoặc che mất chênh lệch cần xử lý; nghĩa vụ thương mại cho phần hoàn còn phải xử lý theo chính sách riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu đã được phân loại là đổi quan hệ chứa, đổi cấu trúc vật lý hay đổi nhóm nghiệp vụ; không suy chuyển nhận giữ từ việc đổi nhóm.
- [ ] Quyền mở/tách/gộp và phạm vi hàng được phép có chủ thể phê duyệt cùng căn cứ tra cứu được.
- [ ] Mỗi nguồn được kiểm tra phiên bản và giữ cho đúng thao tác; không có hai đầu ra cùng được xuất từ một lượng nguồn.
- [ ] Tổng lượng đầu vào–đầu ra đã đối chiếu theo từng mã/lô/đơn vị và tập số sê ri nếu có; sai lệch không bị xóa để làm khớp.
- [ ] Từng đầu ra truy được về mọi nguồn liên quan, và từng nguồn truy xuôi được tới đủ đầu ra cùng phần sai lệch.
- [ ] Mã hết hiệu lực vẫn tra lịch sử nhưng bị chặn xuất/giao mới; đối tác cần thiết đã chấp nhận ánh xạ trước bàn giao phụ thuộc.
- [ ] Hàng đang thao tác hoặc chờ nghiệm thu có vị trí, người giữ và giới hạn xuất rõ; mất mạng không tạo khoảng trống nhận giữ.
- [ ] Kiểm thử đã chứng minh bản gửi lại không nhân kiện/tiền và bản tin muộn không khôi phục cấu trúc cũ; nội dung xung đột có người xử lý.
- [ ] POD và kết quả giao/hoàn gắn đúng kiện, lần giao và phần hàng; chỉ tổng hợp lượng đã có bằng chứng, không cộng các phiên bản cấu trúc.
- [ ] COD mới bảo toàn nghĩa vụ còn mở; tiền đã thu, đã nộp và chưa thu có đối chiếu riêng, không sửa chứng từ cũ hoặc mặc định đã chuyển tiền chủ hàng.

## 10. Ghi nhớ

Lịch sử thay đổi cấu trúc là cầu nối giữa những nhãn kiện khác nhau nhưng cùng một phần hàng. Muốn theo dõi đúng, cần phân biệt **quan hệ chứa**, **tái đóng gói vật lý** và **nhóm nghiệp vụ**; bảo toàn lượng theo đúng mã/đơn vị; giữ hiệu lực mã; nối nghĩa vụ COD và chuỗi nhận giữ.

Khi kiểm tra một phương án, hãy thử truy từ một POD của kiện hiện tại về dòng hàng ban đầu, rồi đi xuôi từ một kiện nguồn tới toàn bộ phần đầu ra. Nếu một chiều bị đứt, nếu cùng lượng hàng còn khả dụng hai lần, hoặc nếu bản tin muộn có thể dựng lại mã cũ, mô hình chưa đủ để vận hành an toàn.

## Tài liệu tham khảo

- [GS1: EPCIS and CBV Linked Data Model — AggregationEvent](https://ref.gs1.org/epcis/AggregationEvent): đối chiếu cách mô tả quan hệ gom đối tượng và định danh cha; không thay thế quy tắc mở kiện của doanh nghiệp.
- [GS1: EPCIS and CBV Linked Data Model — TransformationEvent](https://ref.gs1.org/epcis/TransformationEvent): tra cứu biểu diễn đầu vào và đầu ra khi thiết kế trao đổi sự kiện phù hợp; không mặc định mọi lần đóng lại đều phải dùng cùng một loại sự kiện.
- [GS1 Việt Nam: Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc): tham khảo vai trò định danh đơn vị logistics và liên kết thông tin vận chuyển; chính sách mã nội bộ minh họa trong bài phải được đối chiếu riêng khi áp dụng chuẩn.
