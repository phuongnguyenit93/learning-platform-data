# Đưa kiện vào tủ nhận hàng và xác định ngăn phù hợp

> **Trọng tâm bài học:** Chọn ngăn theo kích thước sử dụng, cửa, tải trọng và điều kiện vận hành thực tế; sau đó nối được từng kiện với phiên nạp, vị trí và bên chịu trách nhiệm. **Nguyên tắc cốt lõi:** Chỉ xác nhận nạp an toàn khi đủ bằng chứng đúng kiện–đúng ngăn–đã khóa; quét mã, gửi thông báo hay thanh toán COD không thay thế bằng chứng nạp hoặc bằng chứng người nhận đã lấy.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và phiên nạp khi mô hình hóa việc đưa hàng vào tủ.
- Tính kích thước có khoảng hở và lập bảng loại/chọn ngăn theo cửa, lòng ngăn, tải trọng, hướng đặt và trạng thái khả dụng.
- Xác định bằng chứng cùng mốc chuyển trách nhiệm để tách đã nạp, sẵn sàng nhận và đã lấy.
- Đối chiếu nhật ký quét và sự kiện cửa để xử lý giữ ngăn trùng, quét lặp, cập nhật sai thứ tự và mất kết nối.
- Lập kết quả từng kiện cùng bảng kê COD khi giao một phần, thanh toán chờ hoặc thiếu tiền.
- Viết tiêu chí nghiệm thu kiểm chứng được cho luồng nạp bình thường, đổi ngăn và khôi phục ngoại lệ.

## Bối cảnh nghiệp vụ

Đưa kiện vào tủ nhận hàng không chỉ là mở một ngăn trống rồi đặt hàng vào. Điểm kiểm soát quan trọng là chứng minh được **đúng kiện đã được đặt vào đúng ngăn, ngăn đã đóng an toàn, người nhận có quyền lấy và trách nhiệm bảo quản đã được chuyển đúng bên**.

Một hệ thống có thể báo “còn ngăn M” nhưng nhân viên vẫn không bỏ được kiện vào vì cửa hẹp hơn lòng ngăn, kiện phải giữ đứng, ngăn đang lỗi khóa hoặc dữ liệu trống đã cũ. Ngược lại, cửa đã đóng không chứng minh kiện đang ở trong. Nếu phân tích thiếu các trường hợp này, dữ liệu có thể báo giao thành công trong khi kiện vẫn nằm trên xe.

Bài học tập trung vào tủ ở điểm nhận cuối chặng: nhân viên giao nhận nạp kiện để người nhận đến lấy. Với tủ dùng cho người gửi gửi hàng đầu chặng, nguyên tắc chọn ngăn vẫn tương tự nhưng mốc bàn giao và trạng thái vận đơn khác nhau; phần cuối bài chỉ rõ ranh giới này.

Các tên, kích thước, thời hạn và số tiền trong ví dụ là dữ liệu giả định để phân tích quy trình, không phải tiêu chuẩn chung của mọi mạng lưới tủ.

## 1. Xác định đúng đối tượng trước khi thiết kế luồng

| Đối tượng | Ý nghĩa trong nghiệp vụ tủ nhận hàng | Không nên đánh đồng với |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc yêu cầu thực hiện dịch vụ; có thể gồm nhiều kiện | Một lần mở ngăn |
| Kiện hàng | Đơn vị vật lý đã đóng gói, có mã nhận diện, kích thước và khối lượng | Một dòng sản phẩm trong đơn |
| Vận đơn | Hồ sơ vận chuyển gắn với hành trình, dịch vụ và trách nhiệm theo dõi; có thể liên kết một hoặc nhiều kiện theo mô hình vận hành | Mã ngăn tủ |
| Lần giao | Một lần thực hiện đưa hàng đến điểm giao hoặc tủ, có kết quả và lý do riêng | Toàn bộ vòng đời vận đơn |
| Tủ nhận hàng | Điểm có địa chỉ, giờ tiếp cận, năng lực phục vụ và tập hợp ngăn | Một ngăn riêng lẻ |
| Ngăn | Vị trí vật lý có cửa, khóa và giới hạn sử dụng riêng | Một bản ghi “còn chỗ” trên màn hình |
| Phiên nạp kiện | Chuỗi thao tác cho một kiện: kiểm tra, giữ ngăn, mở cửa, đặt kiện, đóng cửa, xác nhận | Một sự kiện quét mã đơn lẻ |
| Phiên lấy hàng | Chuỗi xác thực và lấy một hoặc nhiều kiện theo chính sách đã công bố | Bằng chứng nạp kiện |

Trong bài này, giả định **mỗi ngăn chỉ chứa một kiện đang phục vụ**. Một đơn có ba kiện có thể chiếm ba ngăn. Nếu đơn vị muốn nhiều kiện chung ngăn, phải bổ sung quy tắc gom nhóm, danh sách kiện trong ngăn, cách lấy một phần và cách chứng minh ngăn đã rỗng; không thể chỉ bỏ kiểm tra trùng ngăn.

### Mục tiêu cần quan sát được

Sau một phiên nạp thành công, người vận hành phải trả lời được:

- Kiện nào, thuộc vận đơn nào và lần giao nào, đang ở tủ/ngăn nào?
- Vì sao ngăn này phù hợp về kích thước, tải trọng, dịch vụ và khả năng tiếp cận?
- Ai đã nạp, vào lúc nào và bằng chứng nào xác nhận việc nạp?
- Ngăn đã khóa chưa; quyền lấy hàng đã được kích hoạt chưa?
- COD đã đủ điều kiện cho lấy hàng chưa, nếu có?
- Bên nào đang chịu trách nhiệm bảo quản nếu người nhận chưa đến lấy?

## 2. Điều kiện để một kiện được nhận vào tủ

Có ngăn vừa kích thước là điều kiện cần, chưa phải điều kiện đủ.

### 2.1. Điều kiện về kiện và hành trình

Trước khi chọn ngăn, cần kiểm tra ít nhất:

1. Mã kiện tồn tại, đọc được và ánh xạ đúng vận đơn đang thực hiện.
2. Kiện được phép giao qua tủ tại điểm đích này; thay đổi địa điểm đã được phê duyệt theo chính sách.
3. Kiện chưa được xác nhận đã lấy, đã hoàn tất hoàn trả hoặc đang thuộc một phiên nạp còn hiệu lực ở nơi khác.
4. Nhân viên hoặc đối tác đang có quyền thao tác và có căn cứ tiếp nhận kiện từ chặng trước.
5. Kiện không thuộc nhóm bị loại khỏi dịch vụ tủ: ví dụ cần điều kiện bảo quản mà tủ không cung cấp, hàng có yêu cầu xác minh trực tiếp hoặc bao bì đang hỏng. Danh sách loại trừ do đơn vị vận hành quy định.
6. Thông tin liên hệ hoặc phương thức xác thực người nhận đủ để cấp quyền nhận đúng người.
7. Điều kiện thu hộ, thời hạn lưu và phương án xử lý quá hạn đã xác định.

Khi phát hiện kiện rách, ướt hoặc mã dán có dấu hiệu không khớp, nhân viên ghi nhận ngoại lệ trước khi đặt vào tủ. Không dùng ngăn tủ để che giấu một sự cố đã xuất hiện từ lần bàn giao trước.

### 2.2. Điều kiện về tủ và ngăn

Tủ phải đang cho phép nạp, thuộc đúng điểm giao và chưa bị tạm dừng vì sự cố. Một ngăn chỉ là ứng viên nếu đồng thời:

- Được xác nhận trống và hoạt động bình thường.
- Không bị giữ cho phiên khác, không đang mở và không chờ kiểm tra sau sự cố.
- Đáp ứng kích thước sử dụng, tải trọng và hướng đặt của kiện.
- Đáp ứng điều kiện dịch vụ như vùng nhiệt độ hoặc giới hạn hàng hóa, nếu tủ có cung cấp dịch vụ đó.
- Phù hợp với nhu cầu tiếp cận đã được xác nhận, nếu có yêu cầu về vị trí ngăn.
- Có thể hoàn thành thao tác nạp trong điều kiện kết nối và an toàn hiện tại.

Dữ liệu “trống” chưa cập nhật không đủ để cho phép sử dụng. Một ngăn vừa lấy xong nhưng cửa chưa đóng, hoặc cảm biến vẫn báo vật bên trong, phải nằm ở trạng thái chờ xác minh chứ không lập tức trở thành ngăn khả dụng.

## 3. Từ kích thước kiện đến ngăn phù hợp

### 3.1. Dữ liệu đo cần thống nhất

Kích thước dùng để chọn ngăn là kích thước **bao ngoài của kiện đã đóng gói**, không phải kích thước sản phẩm trong danh mục. Cần tính cả phần phồng, quai, đai buộc hoặc phần nhô ra có thể mắc cửa. Khối lượng dùng để kiểm tra tải trọng là khối lượng cả bao bì.

Mỗi giá trị cần có đơn vị thống nhất. Không so sánh trực tiếp số đo centimet của kiện với số đo milimet của ngăn. Nếu kích thước do người gửi khai báo không đáng tin hoặc không đủ, quy trình cần một bước đo tại điểm trước khi giữ ngăn lâu dài.

Không chỉ lưu nhãn S/M/L. Hai tủ cùng gọi “M” có thể có kích thước sử dụng khác nhau. Nên lưu riêng:

- Kích thước lòng ngăn thực sự sử dụng được.
- Kích thước khoảng mở cửa hữu dụng.
- Giới hạn tải trọng.
- Hạn chế hướng đặt, cấu tạo bên trong và vùng không được chiếm chỗ.
- Nguồn, thời điểm cập nhật hoặc phiên bản cấu hình kích thước.

### 3.2. Quy tắc kiểm tra vừa ngăn

Giả sử kiện có ba kích thước bao ngoài `a, b, c`. Với một hướng đặt được phép, cần kiểm tra cả:

1. Kiện với khoảng hở thao tác vừa lòng ngăn.
2. Kiện đi qua cửa theo một thao tác đặt và lấy khả thi.
3. Khối lượng không vượt giới hạn ngăn.
4. Hướng đặt không vi phạm nhãn hoặc điều kiện xử lý của kiện.

Khoảng hở phải được xác định rõ là cộng tổng trên một chiều hay cộng cho mỗi phía. Ví dụ “1 cm mỗi phía” làm một chiều 42 cm trở thành yêu cầu 44 cm, không phải 43 cm.

```text
Với từng ngăn đang khả dụng:
  Với từng hướng đặt được phép của kiện:
    Tính kích thước bao gồm khoảng hở theo chính sách
    Kiểm tra lòng ngăn, cửa, tải trọng và ràng buộc dịch vụ
    Nếu mọi điều kiện đều đạt: đưa ngăn vào tập ứng viên

Nếu có ứng viên:
  Xếp hạng theo quy tắc ưu tiên đã thống nhất
  Giữ một ngăn; chỉ mở cửa sau khi giữ thành công
Nếu không có:
  Ghi rõ lý do và chuyển phương án xử lý
```

Đây là mô tả quyết định nghiệp vụ, không phải mô phỏng hình học đầy đủ. Với ngăn có vật cản hoặc đường đưa kiện phức tạp, một phép so sánh ba chiều không thay thế kiểm tra khả năng đặt và lấy thực tế. Không hướng dẫn nhân viên nghiêng, ép hoặc tháo bao bì để làm kiện vừa bằng mọi giá.

### 3.3. Ví dụ chọn ngăn

Giả định kiện K-410 có kích thước `42 × 31 × 23 cm`, nặng `6 kg`, phải giữ chiều cao 23 cm. Chính sách yêu cầu khoảng hở 1 cm mỗi phía, nên kích thước cần xét là `44 × 33 × 25 cm`. Bảng dưới ghi theo thứ tự rộng × sâu × cao; cửa ghi rộng × cao.

| Loại ngăn | Lòng ngăn | Cửa hữu dụng | Tải trọng | Kết quả với K-410 |
|---|---|---|---|---|
| S | 35 × 25 × 15 cm | 34 × 14 cm | 5 kg | Không đạt kích thước và tải trọng |
| M | 45 × 35 × 27 cm | 44 × 26 cm | 10 kg | Đạt theo hướng đặt cho phép |
| L | 60 × 45 × 40 cm | 59 × 39 cm | 20 kg | Đạt nhưng dùng nhiều sức chứa hơn cần thiết |

Giả định việc đưa thẳng kiện vào ngăn M là khả thi, cửa không có vật cản khác và chính sách chấp nhận kích thước sau khoảng hở bằng giới hạn hữu dụng. Khi đó M là lựa chọn ưu tiên nếu không có điều kiện khác.

Tuy nhiên, nếu M-01 đang lỗi khóa, M-02 đang được giữ cho người khác và chỉ M-03 còn trống, hệ thống chỉ được đề xuất M-03. Nhãn “ba ngăn M” không có nghĩa có ba ngăn M khả dụng.

### 3.4. Xếp hạng sau khi đã lọc điều kiện bắt buộc

Có thể ưu tiên ngăn nhỏ nhất đáp ứng đầy đủ để dành ngăn lớn cho kiện lớn. Khi nhiều ngăn cùng phù hợp, dùng tiêu chí phụ đã công bố như vị trí tiếp cận, thứ tự ngăn hoặc quy tắc cân bằng sử dụng. Kết quả phải ổn định và giải thích được.

Không được dùng điểm ưu tiên để bù cho điều kiện bắt buộc. Ví dụ ngăn thấp phù hợp người nhận cần hỗ trợ nhưng vượt tải trọng vẫn phải bị loại. Khi không có ứng viên đáp ứng tất cả điều kiện, cần một phương án phục vụ khác được chấp thuận, không âm thầm bỏ ràng buộc.

## 4. Luồng nạp kiện và các điểm xác nhận

Sơ đồ thể hiện các quyết định nghiệp vụ. Nhánh thiếu bằng chứng không tự quay lại bước giữ ngăn: phải xác minh kiện và ngăn cũ trước khi quyết định thử lại.

```mermaid
flowchart TD
    A["Quét kiện và liên kết vận đơn, lần giao"] --> B{"Đủ điều kiện nạp tại tủ?"}
    B -->|Không| X["Ghi lý do, giữ rõ người chịu trách nhiệm"]
    B -->|Có| C["Lọc kích thước, cửa, tải trọng và điều kiện dịch vụ"]
    C --> D{"Có ngăn phù hợp, khả dụng?"}
    D -->|Không| X
    D -->|Có| E["Xếp hạng và yêu cầu giữ độc quyền"]
    E --> F{"Giữ thành công?"}
    F -->|Không| C
    F -->|Có| G["Xác nhận đúng cửa mở, đặt đúng kiện"]
    G --> H{"Đủ bằng chứng hiện diện, đóng và khóa?"}
    H -->|Không hoặc chưa rõ| Y["Bảo vệ kiện, chặn cấp ngăn và xác minh"]
    H -->|Có| I["Chốt vị trí và bàn giao bảo quản"]
    I --> J{"Đủ điều kiện COD và quyền nhận?"}
    J -->|Chưa| K["Đã nạp, chờ điều kiện nhận"]
    K -->|Có xác nhận điều kiện còn thiếu| J
    J -->|Đủ| L["Sẵn sàng nhận và gửi thông báo"]
```

### 4.1. Luồng thành công cơ bản

| Bước | Thao tác và kiểm tra | Kết quả nghiệp vụ cần lưu |
|---|---|---|
| 1. Nhận diện | Quét mã kiện, kiểm tra vận đơn, lần giao và tủ đích | Kiện hợp lệ để xử lý tại tủ này |
| 2. Đánh giá | Kiểm tra dữ liệu đo, tình trạng bao bì, loại dịch vụ và COD | Danh sách ngăn phù hợp hoặc lý do từ chối |
| 3. Giữ ngăn | Chọn một ngăn và giữ độc quyền trong thời hạn cho phép | Mã phiên nạp, mã ngăn và thời điểm hết giữ |
| 4. Mở đúng cửa | Gửi yêu cầu mở và xác nhận cửa của ngăn đã giữ thực sự mở | Kết quả mở cửa; không chỉ kết quả gửi lệnh |
| 5. Đặt kiện | Đối chiếu kiện với phiên, đặt vào và ghi bằng chứng theo chính sách | Căn cứ kiện nào được đặt vào ngăn nào |
| 6. Đóng và kiểm tra | Đóng cửa, kiểm tra khóa và hiện diện kiện hoặc bằng chứng thay thế | Đủ hoặc thiếu điều kiện xác nhận nạp |
| 7. Ghi nhận bàn giao | Chốt liên kết kiện–ngăn và trách nhiệm bảo quản | Kiện đã nạp được xác nhận; ngăn đang có hàng |
| 8. Cho phép nhận | Kiểm tra điều kiện COD, quyền nhận và kênh thông báo | Sẵn sàng nhận hoặc đang chờ điều kiện cụ thể |
| 9. Thông báo | Thông báo vị trí, thời hạn và hướng dẫn nhận được phép công bố | Trạng thái gửi thông báo độc lập với trạng thái kiện |

Thứ tự bước 7 và việc cập nhật hệ thống trung tâm có thể phụ thuộc kiến trúc, nhưng ý nghĩa phải nhất quán: **không thông báo “có thể đến lấy” khi chưa có bằng chứng kiện đã được nạp an toàn hoặc còn điều kiện chặn lấy**.

Gửi thông báo thất bại không làm kiện tự biến mất khỏi ngăn. Hệ thống cần giữ trạng thái vật lý đúng, tạo tác vụ xử lý liên hệ và thử lại thông báo theo chính sách; không nạp lại kiện lần hai chỉ vì tin nhắn chưa gửi được.

### 4.2. Giữ ngăn khác với có hàng trong ngăn

Giữ ngăn có thời hạn giúp hai người không chọn cùng một ngăn. Tuy nhiên, hết thời hạn không có nghĩa ngăn đã trống. Cần phân biệt:

- Chưa từng mở cửa, không có dấu hiệu thao tác vật lý: có thể giải phóng giữ theo điều kiện đã định.
- Đã mở cửa nhưng chưa có kết luận: chuyển chờ xác minh, không tự cấp cho người khác.
- Cửa đã đóng và có bằng chứng kiện bên trong nhưng chưa đồng bộ: giữ liên kết của phiên, chờ hoàn tất ghi nhận.
- Khóa hoặc cảm biến có lỗi: khóa sử dụng ngăn cho tới khi kiểm tra.

Thời hạn giữ không được dùng để xóa dấu vết một phiên chưa giải quyết xong.

### 4.3. Đổi ngăn khi đặt thực tế không vừa

Nếu kiện không vừa dù dữ liệu ban đầu cho rằng vừa:

1. Dừng thao tác, không ép kiện và không đóng cửa khi còn vật cản.
2. Xác nhận kiện vẫn do nhân viên giữ; nếu đã đặt một phần phải kiểm tra và lấy ra an toàn.
3. Ghi nhận kích thước thực tế hoặc nguyên nhân không vừa.
4. Đóng, kiểm tra ngăn cũ trống rồi kết thúc giữ hoặc đưa ngăn vào diện cần kiểm tra.
5. Chọn ngăn khác qua một quyết định giữ mới có liên kết với phiên trước.
6. Chỉ cập nhật vị trí cuối khi việc nạp vào ngăn mới được xác nhận.

Không đổi mã ngăn trên hồ sơ để “khớp màn hình” khi kiện vật lý chưa chuyển.

## 5. Trạng thái kiện và trạng thái ngăn phải tách biệt

Một trạng thái chung như “đã giao tủ” không đủ diễn đạt cả vật lý, quyền nhận và kết quả giao hàng.

### 5.1. Trạng thái vận hành của kiện tại tủ

| Trạng thái minh họa | Ý nghĩa | Điều kiện ra khỏi trạng thái |
|---|---|---|
| Chờ nạp | Kiện đang được đưa tới hoặc đang do nhân viên giữ tại tủ | Chọn được ngăn hoặc ghi nhận không thể nạp |
| Đã giữ ngăn | Một ngăn được dành cho phiên nạp này | Mở cửa, hủy hợp lệ hoặc hết giữ có kiểm tra |
| Đang nạp | Đã bắt đầu thao tác vật lý, chưa đủ bằng chứng hoàn tất | Xác nhận nạp hoặc chuyển ngoại lệ |
| Đã nạp, chờ điều kiện nhận | Có căn cứ kiện ở trong ngăn nhưng còn điều kiện như COD hoặc đồng bộ quyền nhận | Đủ điều kiện nhận hoặc xử lý ngoại lệ |
| Sẵn sàng nhận | Đã nạp an toàn và người nhận có thể lấy theo chính sách | Đã lấy, quá hạn hoặc bị khóa xử lý sự cố |
| Đã lấy | Có bằng chứng phiên nhận hoàn tất theo chính sách | Chỉ sửa qua quy trình hiệu chỉnh có kiểm soát |
| Chờ xác minh | Vật lý và hồ sơ chưa thống nhất | Có kết quả kiểm tra và quyết định được phép |

Đây là mô hình minh họa cho phần tủ, không bắt buộc thay thế toàn bộ trạng thái vận đơn của doanh nghiệp.

### 5.2. Trạng thái ngăn

Các trạng thái tối thiểu thường cần phân biệt: `trống khả dụng`, `đang giữ`, `đang mở/nạp`, `có kiện`, `chờ kiểm tra`, `ngừng sử dụng`. Việc chuyển từ `có kiện` sang `trống khả dụng` cần căn cứ hoàn tất lấy hoặc lấy ra vận hành, xác nhận rỗng và cửa đã đóng an toàn.

Các bất biến phải duy trì trong giả định một kiện mỗi ngăn:

- Một ngăn không đồng thời thuộc hai phiên giữ hoặc hai kiện đang hoạt động.
- Một kiện không đồng thời có hai vị trí lưu tủ đang hiệu lực.
- Ngăn có kiện hoặc chờ kiểm tra không được đưa vào danh sách ngăn trống.
- Kiện “sẵn sàng nhận” phải có liên kết ngăn đang hiệu lực và quyền nhận đáp ứng chính sách.
- Mọi lần hủy, đổi ngăn hoặc hiệu chỉnh phải giữ lịch sử vị trí và người chịu trách nhiệm.

### 5.3. Mốc giao thành công phải được chốt rõ

Trong ví dụ của bài này, nạp vào tủ được xem là **bàn giao bảo quản cho điểm tủ**, chưa phải người nhận đã nhận hàng. Trạng thái giao thành công cuối cùng chỉ được xác lập khi có bằng chứng lấy hợp lệ.

Nếu hợp đồng dịch vụ quy định giao vào tủ là mốc hoàn thành giao hàng, cần thể hiện rõ trên quy tắc vận đơn, thông báo và bằng chứng. Dù chọn mốc nào vẫn phải phân biệt:

- Đã nạp vào tủ.
- Đã cấp quyền hoặc thông báo cho người nhận.
- Người nhận đã lấy.
- COD đã thu và đã đối soát.

Không suy diễn rằng một trong bốn việc trên tự chứng minh ba việc còn lại.

## 6. Nhật ký sự kiện và bằng chứng bàn giao

### 6.1. Một dòng quét mã chứng minh điều gì?

Quét kiện cho biết mã nào vừa được đọc trong một ngữ cảnh thao tác. Nó không tự chứng minh kiện đã vào ngăn, cửa đã khóa hoặc người nhận đã lấy.

Bằng chứng nạp nên liên kết được mã kiện, tủ, ngăn, phiên nạp, nhân viên, kết quả mở/đóng cửa và kiểm tra hiện diện theo cấu hình tủ. Nếu tủ không có cảm biến hiện diện, phải quy định loại bằng chứng thay thế và người chịu trách nhiệm, chẳng hạn xác nhận thao tác có kiểm soát kết hợp bằng chứng hình ảnh được phép. Không gán một cảm biến không tồn tại vào tiêu chí nghiệm thu.

Bằng chứng lấy hàng cần liên kết với phiên xác thực người nhận và kết quả lấy theo chính sách. Chỉ “mã nhận đúng” nhưng cửa chưa mở không đủ để kết luận người nhận đã lấy kiện. Cửa mở xong nhưng còn vật trong ngăn cũng phải có đường xử lý riêng.

### 6.2. Dữ liệu cần truy vết

| Nhóm | Trường dữ liệu điển hình | Câu hỏi vận hành được trả lời |
|---|---|---|
| Nhận diện | Mã đơn, mã vận đơn, mã kiện, mã lần giao | Sự kiện thuộc đối tượng nào? |
| Vị trí | Mã tủ, mã ngăn, phiên bản cấu hình | Đã dùng ngăn nào với giới hạn nào? |
| Phiên | Mã phiên nạp, mã yêu cầu, mã sự kiện | Đây là thao tác mới hay bản gửi lại? |
| Thời gian | Thời điểm xảy ra tại thiết bị, thời điểm hệ thống nhận | Sự kiện đến muộn hay xảy ra muộn? |
| Người thao tác | Nhân viên/đối tác và thiết bị được cấp quyền | Ai có trách nhiệm tại bước này? |
| Vật lý | Kết quả mở, đóng, khóa, kiểm tra hiện diện và độ tin cậy | Có đủ căn cứ kiện đã nạp an toàn? |
| Quyết định | Ngăn được đề xuất, lý do loại ngăn, kết quả giữ | Vì sao không dùng ngăn khác? |
| Tài chính | Mã nghĩa vụ COD, số tiền, mã giao dịch, trạng thái xác nhận | Kiện có được mở để nhận không? |
| Ngoại lệ | Mã lý do, bằng chứng liên quan, người xử lý, kết quả | Sai lệch được giải quyết thế nào? |

Không lưu mã mở tủ còn hiệu lực, mã xác thực người nhận hoặc bí mật tương tự vào nhật ký mà mọi nhân viên đều xem được. Ảnh chỉ thu thập theo nhu cầu bằng chứng, quyền truy cập và thời hạn lưu đã quy định; tránh để lộ nhãn chứa thông tin cá nhân không cần thiết cho người xem.

### 6.3. Tách sự kiện gốc và quyết định trạng thái

Nhật ký cần giữ việc đã xảy ra kể cả khi sự kiện không đủ điều kiện làm đổi trạng thái. Ví dụ một sự kiện `door_closed` đến khi chưa tìm thấy phiên mở tương ứng vẫn có giá trị điều tra, nhưng không đủ để đưa kiện sang “sẵn sàng nhận”.

Khi hiệu chỉnh, ghi sự kiện hiệu chỉnh cùng lý do và người duyệt, không sửa mất sự kiện gốc. Nhờ vậy có thể phân biệt lỗi thao tác, lỗi truyền dữ liệu và sai lệch trách nhiệm giữa các bên.

## 7. Ngoại lệ làm thay đổi quyết định nạp

| Tình huống | Quyết định nghiệp vụ | Điều tuyệt đối không suy diễn |
|---|---|---|
| Hết ngăn phù hợp | Ghi nhận chưa nạp được, lý do và phương án được phép: chờ, chuyển điểm hoặc giao theo phương thức khác | Có ngăn lớn trống nghĩa là được bỏ qua ràng buộc khác |
| Quét trùng cùng kiện trong cùng phiên | Trả lại kết quả đã có hoặc tiếp tục phiên hiện tại, không tạo vị trí mới | Mỗi lần quét là một kiện mới |
| Kiện đã ở ngăn khác còn hiệu lực | Chặn nạp mới, hiển thị trạng thái và chuyển xác minh nếu vật lý mâu thuẫn | Được ghi đè vị trí cũ để tiếp tục nhanh |
| Hai nhân viên chọn cùng ngăn | Chỉ một lượt giữ được chấp nhận; lượt còn lại phải chọn lại | Màn hình vừa thấy trống là quyền sử dụng chắc chắn |
| Gửi lệnh mở nhưng không có xác nhận | Kiểm tra trạng thái thực tế; đánh dấu kết quả chưa rõ nếu cần | Gửi lệnh thành công nghĩa là cửa đã mở |
| Cửa không đóng hoặc khóa lỗi | Không cấp quyền nhận; bảo vệ kiện, cô lập ngăn và xử lý sự cố | Nhân viên bấm hoàn tất là đủ |
| Mở cửa nhưng đặt nhầm kiện | Dừng xác nhận, kiểm kê và lập điều chỉnh có kiểm soát | Đổi mã trên hệ thống là đã sửa vật lý |
| Đã nạp nhưng gửi thông báo lỗi | Giữ vị trí thực tế, xử lý liên hệ và gửi lại thông báo | Cần giữ một ngăn mới để thử lại |
| Người nhận không đủ điều kiện COD | Có thể lưu kiện nếu dịch vụ cho phép, nhưng khóa quyền nhận và nêu điều kiện còn thiếu | Nạp xong nghĩa là COD đã thu |
| Quá thời hạn lưu | Tạo tác vụ xử lý theo chính sách; chỉ đổi vị trí khi đã lấy ra có bằng chứng | Hết hạn làm ngăn tự trống |

### 7.1. Mất kết nối giữa phiên nạp

Cần chốt rõ tủ có được nạp khi mất kết nối hay không. Một phương án an toàn cho mô hình không có khả năng giữ ngăn ngoại tuyến đáng tin cậy là dừng phiên mới, giữ dấu vết phiên đang dở và chuyển phương án vận hành được phép.

Nếu hỗ trợ ngoại tuyến, phải xác định:

- Nguồn nào có quyền quyết định độc quyền đối với ngăn khi mất mạng.
- Cách ghi bền vững sự kiện và bằng chứng tại tủ.
- Điều kiện cho mở cửa, cấp quyền nhận và xử lý COD khi chưa liên lạc được trung tâm.
- Cách nhận biết sự kiện đã đồng bộ để không nạp hoặc thu tiền lặp.
- Cách xử lý nếu trạng thái trung tâm khác với thực tế khi kết nối lại.

Không để cả trung tâm và tủ cùng cấp độc lập một ngăn dựa trên bản sao “trống”. Trong lúc chưa chắc kết quả, kiện/ngăn phải được đánh dấu chờ xác minh; nhân viên không được bỏ lại một kiện ở trạng thái chưa khóa an toàn rồi rời đi.

### 7.2. Cập nhật sai thứ tự và quét trùng

Giả định tủ ghi nhận đủ chuỗi nạp nhưng mạng gửi sự kiện đóng cửa về trước sự kiện quét kiện. Hệ thống phải đối chiếu theo phiên và quan hệ nhân quả, chờ bổ sung phần còn thiếu hoặc chuyển xác minh, không chỉ lấy sự kiện đến sau cùng làm chân lý.

Nếu sau đó nhận bản gửi lại cùng mã sự kiện, kết quả nghiệp vụ không được phát sinh lần hai. Với lần quét mới có mã sự kiện khác nhưng vẫn là cùng kiện đang ở cùng phiên, cũng phải có quy tắc ngăn tạo lần nạp mới. Chống trùng mã sự kiện và chống trùng thao tác nghiệp vụ là hai lớp khác nhau.

Một sự kiện nạp đến muộn không được kéo kiện từ “đã lấy” lùi về “sẵn sàng nhận”. Đồng thời không được bỏ qua sự kiện chỉ vì nó đến muộn: vẫn lưu để hoàn thiện bằng chứng. Khi có hai sự kiện mâu thuẫn không thể giải thích bằng chuỗi phiên, cần xác minh, không tự sắp xếp theo đồng hồ rồi ghi đè.

## 8. Giao một phần và COD tại tủ

### 8.1. Không nâng trạng thái cả đơn từ một kiện

Giả định đơn DH-620 có ba kiện K-621, K-622 và K-623. Hai kiện đầu phù hợp ngăn M; K-623 quá kích thước của mọi ngăn tại tủ.

Kết quả đúng có thể là:

- K-621: đã nạp vào ngăn M-11.
- K-622: đã nạp vào ngăn M-12.
- K-623: chưa giao được qua tủ, vẫn do nhân viên giữ; có lý do và phương án tiếp theo.
- Đơn DH-620: mới hoàn thành một phần theo mô hình tổng hợp của đơn vị.

Chưa có kiện nào trong ví dụ được mặc nhiên ghi “người nhận đã lấy”. Hai lần nạp thành công không được làm biến mất trách nhiệm giao K-623. Nếu chính sách yêu cầu đủ bộ mới cho lấy, cả hai kiện đã nạp vẫn chờ điều kiện đủ bộ, thay vì được công bố sẵn sàng nhận.

Thông báo cần chỉ rõ phần nào đã có thể lấy, phần nào còn chờ, hoặc giải thích việc chưa cấp quyền lấy theo chính sách. Không gửi một thông báo gây hiểu lầm rằng toàn bộ đơn đã đến.

### 8.2. Xác định nghĩa vụ thu hộ trước khi thu

Số tiền COD có thể được quản lý theo đơn, vận đơn hoặc phần giao đã được phân bổ. Phải xác định mô hình áp dụng; không tự chia đều số tiền cho số kiện và không gắn toàn bộ COD của đơn lên từng kiện.

Tiếp tục ví dụ DH-620, giả định đơn vị cho phép giao và thu từng phần, đồng thời đã có phân bổ được duyệt:

| Kiện | COD được phân bổ | Kết quả nạp | Nghĩa vụ có thể thu trong đợt này |
|---|---:|---|---:|
| K-621 | 500.000 đồng | Đã nạp | 500.000 đồng |
| K-622 | 400.000 đồng | Đã nạp | 400.000 đồng |
| K-623 | 300.000 đồng | Chưa nạp | Chưa thu qua phiên nhận này |
| Tổng | 1.200.000 đồng | Nạp 2/3 kiện | 900.000 đồng |

Nếu người nhận thanh toán theo từng kiện, K-621 đã có xác nhận 500.000 đồng nhưng K-622 mới có giao dịch 400.000 đồng đang chờ, chỉ K-621 có thể đạt điều kiện tài chính để mở. K-622 vẫn chờ xác nhận. Nếu chính sách yêu cầu một phiên thanh toán chung 900.000 đồng cho cả hai kiện, phải áp dụng đúng điều kiện chung đó, không tự dùng quy tắc mở từng kiện.

Số tiền thực thu được xác nhận là 500.000 đồng, không phải 900.000 đồng. Khi bảng kê dự kiến 900.000 đồng, phần chênh 400.000 đồng phải được giải thích là khoản chờ hoặc sai lệch cần xử lý tùy trạng thái giao dịch; không đánh dấu đã thu đủ chỉ vì khách bấm thanh toán.

### 8.3. Liên kết bảng kê COD với quyền mở ngăn

Quy tắc cần nêu rõ nguồn xác nhận thanh toán đáng tin cậy và cách liên kết một giao dịch với nghĩa vụ cụ thể. Ảnh chụp màn hình do người nhận đưa ra không tự thay thế xác nhận của nguồn được chỉ định trong quy trình.

Nhận lặp thông báo thanh toán không được tăng thực thu lần hai. Giao dịch bị đảo, tiền thừa, tiền thiếu hoặc thanh toán không rõ nghĩa vụ phải vào luồng đối soát có kiểm soát. Nếu quyền mở đã được dùng trước khi phát hiện sai lệch, ghi nhận ngoại lệ tài chính và trách nhiệm xử lý, không sửa lịch sử thành “kiện chưa từng được lấy”.

Bảng kê nên tách ít nhất: tiền dự kiến thu cho phần được nhận, tiền đã được xác nhận, khoản đang chờ, khoản điều chỉnh và chênh lệch chưa giải thích. Trạng thái hàng và trạng thái tiền phải liên kết được nhưng không thay thế nhau.

## 9. Sản phẩm mẫu: ca nạp có sự cố và hồ sơ chốt vị trí

### 9.1. Đầu vào và diễn biến từ nhận diện đến sẵn sàng nhận

Giả định kiện K-410 ở phần kích thước được đưa tới tủ T-07. Ngăn M-03 là ứng viên phù hợp, M-04 cũng phù hợp nhưng chưa cần sử dụng. Bổ sung cho riêng ca này: K-410 thuộc đơn DH-410, vận đơn VD-410, lần giao LG-410; NV-17 đang giữ kiện hợp lệ. Đây là kiện hàng thông thường được phép giao qua tủ, không thu COD; thông tin người nhận đã được kiểm tra, tủ có cảm biến hiện diện và chính sách coi người nhận lấy hợp lệ mới là giao thành công cuối cùng. Mỗi ngăn chứa một kiện, M-03 và M-04 đều đáp ứng nhu cầu tiếp cận đã xác nhận.

P-410 là hồ sơ phiên nạp của kiện; hai lần giữ/thử ngăn được ghi riêng là P-410/A và P-410/B để liên kết việc đổi ngăn, không tạo một kiện hay một vận đơn mới.

| Mốc | Sự kiện quan sát được | Cách diễn giải và hành động |
|---|---|---|
| 1 | Quét K-410; kiểm tra hành trình hợp lệ | Bắt đầu phiên P-410, chưa xác nhận đã nạp |
| 2 | Giữ M-03 thành công | M-03 không còn được cấp cho phiên khác |
| 3 | Có xác nhận cửa M-03 mở | Cho phép đặt đúng K-410 theo phiên |
| 4 | Nhân viên đặt kiện; cửa đóng nhưng không có xác nhận khóa | Chưa đủ căn cứ nạp an toàn; giữ quyền kiểm soát và xử lý tại tủ |
| 5 | Kiểm tra cho thấy khóa M-03 lỗi; nhân viên lấy K-410 ra có ghi nhận | Cô lập M-03, không coi là ngăn trống khả dụng |
| 6 | Giữ M-04, mở cửa, đặt kiện, đóng và có đủ bằng chứng xác nhận | Chốt vị trí K-410 ở M-04; liên kết lịch sử với phiên trước |
| 7 | Hệ thống nhận lại sự kiện đóng cửa cũ của M-03 | Lưu sự kiện cũ, không đổi vị trí K-410 về M-03 |
| 8 | Đủ điều kiện nhận và gửi thông báo thành công | Người nhận được hướng dẫn tới vị trí hợp lệ hiện tại |

Không tính đây là hai kiện đã nạp. Có một kiện, hai lần thử nạp và một vị trí lưu cuối cùng có hiệu lực. Lỗi khóa thuộc ngăn M-03 cần được theo dõi riêng, dù việc nạp K-410 đã tiếp tục thành công.

Bằng chứng sau ca này phải cho thấy kiện đã rời M-03 và được nạp M-04; không chỉ có hai lần đóng cửa. Nếu không chứng minh được kiện đã lấy ra khỏi M-03, cả việc giải phóng ngăn và việc khẳng định vị trí K-410 đều cần xác minh.

### 9.2. Sản phẩm đầu ra: hồ sơ chốt nạp và quy tắc nghiệm thu

Hồ sơ dưới đây là kết quả tại mốc 8, tức hoàn tất quy trình nạp; chưa có phiên người nhận lấy hàng.

| Thành phần hồ sơ | Giá trị hoặc kết luận phải lưu |
|---|---|
| Liên kết đối tượng | DH-410 → VD-410 → K-410; lần giao LG-410; phiên P-410; người nạp NV-17 |
| Căn cứ chọn ngăn | Kiện 42 × 31 × 23 cm, 6 kg; sau khoảng hở là 44 × 33 × 25 cm; M-04 đạt bảng mục 3, trạng thái trống và giữ thành công trước khi mở |
| Lần thử P-410/A | M-03 mở, đặt kiện, thiếu xác nhận khóa; kiểm tra xác định khóa lỗi; có ghi nhận NV-17 lấy đúng K-410 ra; không xác nhận nạp thành công |
| Lần thử P-410/B | M-04 giữ độc quyền; có liên kết quét đúng kiện, cửa mở, xác nhận đặt/hiện diện, cửa đóng và khóa đạt; đủ điều kiện chốt nạp |
| Vị trí có hiệu lực | T-07 / M-04; chỉ một liên kết vị trí hoạt động của K-410 |
| Ngăn và sự cố | M-04 có kiện; M-03 ngừng sử dụng chờ sửa khóa, dù đã xác minh lấy kiện ra |
| Trách nhiệm bảo quản | NV-17 chịu trách nhiệm trong lần thử lỗi và khi chuyển ngăn; đơn vị vận hành tủ tiếp nhận bảo quản tại mốc 6 theo chính sách ca này |
| Trạng thái kiện và lần giao | K-410 sẵn sàng nhận; LG-410 ghi đã nạp/chờ người nhận lấy, chưa phải giao thành công cuối cùng |
| COD và quyền nhận | Không phát sinh nghĩa vụ thu COD; quyền nhận gắn với vị trí M-04 được kích hoạt khi đã đủ điều kiện, không có quyền nhận còn hiệu lực tại M-03 |
| Thông báo và bằng chứng giao hàng | Thông báo gửi thành công ở mốc 8; chưa có bằng chứng người nhận đã lấy, không tạo bằng chứng giao hàng cuối cùng từ sự kiện nạp |
| Sự kiện cũ | Sự kiện đóng M-03 đến lại ở mốc 7 được lưu/đánh dấu liên quan lần thử A; không đổi vị trí, không tăng số lần nạp thành công |

Trong hồ sơ vận hành thật, từng căn cứ trên phải trỏ được tới mã sự kiện, thời điểm xảy ra/thời điểm nhận và người thao tác; bảng mẫu mô tả kết luận nghiệp vụ chứ không thay thế nhật ký gốc.

| Mã | Given – điều kiện | When – hành động/sự kiện | Then – kết quả phải kiểm chứng |
|---|---|---|---|
| AC-410-1 | M-03 thiếu xác nhận khóa ở lần thử A | NV-17 yêu cầu hoàn tất nạp | Không cấp quyền nhận; giữ trách nhiệm với NV-17 và mở ngoại lệ khóa |
| AC-410-2 | Đã có bằng chứng lấy K-410 khỏi M-03, M-03 được cô lập; M-04 được giữ cho lần thử B | Nhận đủ bằng chứng nạp và khóa đạt ở M-04 | Chỉ M-04 là vị trí có hiệu lực; chốt một lần nạp và bàn giao bảo quản; chưa đánh dấu người nhận đã lấy |
| AC-410-3 | K-410 đã chốt ở M-04 | Nhận lại sự kiện đóng cửa của lần thử A | Giữ nguyên vị trí và số lần nạp thành công; vẫn truy được sự kiện cũ để điều tra |
| AC-410-4 | Không tìm được bằng chứng K-410 đã rời M-03 | Có yêu cầu chốt vị trí mới | Không suy diễn việc chuyển kiện từ hai lần đóng cửa; giữ ngoại lệ, xác minh thực tế và chặn cấp quyền nhận chưa được chứng minh |

### 9.3. Vì sao chọn thiết kế này?

1. **Tách hồ sơ phiên khỏi lần thử ngăn:** P-410 có hai lần thử nhưng chỉ một kết quả nạp thành công, giúp đo được sự cố khóa mà không đếm tăng sản lượng hoặc tạo vận đơn giả.
2. **Chốt vị trí bằng chuỗi bằng chứng, không bằng sự kiện cuối nhận được:** Liên kết lấy ra ở M-03 và nạp vào M-04 giải thích được hành trình vật lý; sự kiện cũ không thể kéo vị trí quay lại ngăn hỏng.
3. **Tách bảo quản, quyền nhận và kết quả giao cuối cùng:** Đơn vị tủ có thể đã chịu trách nhiệm bảo quản trong khi chưa có bằng chứng người nhận lấy; trạng thái hàng không bị suy ra từ thông báo hoặc trạng thái tiền.
4. **Cô lập ngăn lỗi độc lập với kết quả giao kiện:** Chuyển K-410 thành công không làm khóa M-03 tự hoạt động lại. Chỉ đưa ngăn này về khả dụng sau sửa chữa và kiểm tra theo quy trình vận hành.

## 10. Quy tắc và tiêu chí nghiệm thu có thể kiểm chứng

### 10.1. Danh sách quyết định cần chốt với vận hành

Trước khi nghiệm thu luồng tủ, cần có câu trả lời cụ thể cho các câu hỏi sau:

- Mốc nào làm phát sinh trách nhiệm bảo quản của đơn vị vận hành tủ?
- Mốc nào được tính hoàn thành lần giao và mốc nào là người nhận đã lấy?
- Một ngăn chứa một hay nhiều kiện? Có cho lấy một phần không?
- Kích thước, khoảng hở, tải trọng và hướng đặt được lấy từ đâu?
- Ai được sửa dữ liệu đo và sửa trong điều kiện nào?
- Hết thời hạn giữ hoặc mất mạng khi cửa đã mở thì ai xử lý?
- Tủ thiếu cảm biến phải có bằng chứng thay thế nào?
- Có được nạp kiện COD trước khi thanh toán không; ai được mở khi còn chờ tiền?
- Khi một đơn chỉ tới một phần, tiền được phân bổ và quyền nhận được cấp ra sao?
- Ai được mở khẩn cấp, kiểm kê và sửa vị trí; cần phê duyệt và bằng chứng gì?
- Khi người nhận không lấy, đơn vị nào có quyền lấy ra và chịu trách nhiệm cho chặng tiếp?

### 10.2. Các tình huống nghiệm thu trọng yếu

**A. Chọn ngăn đúng kích thước và trạng thái**

- Cho trước K-410 và bảng kích thước ở mục 3, M-01 lỗi, M-02 đang giữ, M-03 trống, L-01 trống.
- Khi yêu cầu chọn ngăn, kết quả là M-03 theo quy tắc ưu tiên ngăn nhỏ nhất phù hợp.
- Không đề xuất S, M-01 hoặc M-02; lưu được lý do loại và nguồn kích thước được dùng.

**B. Không đủ dữ liệu để khẳng định vừa**

- Cho trước kiện chưa có chiều cao đáng tin cậy và không có quy tắc thay thế đã được duyệt.
- Khi nhân viên muốn nạp, yêu cầu đo hoặc chuyển phương án xử lý; không tự coi kiện là kích thước S.

**C. Tranh chấp cùng ngăn**

- Cho trước hai phiên cùng thấy M-03 trống.
- Khi cùng yêu cầu giữ, chỉ một phiên được chấp nhận; phiên còn lại không được mở cửa bằng quyền của phiên thắng và phải nhận kết quả chọn lại rõ ràng.

**D. Quét và gửi lại sự kiện trùng**

- Cho trước một phiên đã xác nhận nạp K-410 vào M-04.
- Khi quét lại K-410 hoặc nhận lại sự kiện hoàn tất cũ, không tạo bản lưu mới, không chiếm thêm ngăn và không phát sinh nghĩa vụ COD mới.
- Nhật ký vẫn phân biệt được lần gửi lại và thao tác mới nếu có.

**E. Cửa đóng nhưng thiếu bằng chứng nạp**

- Cho trước sự kiện đóng cửa mà chưa có đủ liên kết kiện–phiên–ngăn hoặc kết quả kiểm tra bắt buộc.
- Khi xử lý sự kiện, không cấp quyền nhận và không đánh dấu giao thành công. Ngăn đi vào trạng thái chờ xác minh theo quy tắc đã chốt.

**F. Sự kiện đến sai thứ tự**

- Cho trước sự kiện nạp đến sau khi hệ thống đã nhận sự kiện lấy của cùng phiên hành trình.
- Khi đối chiếu, không làm trạng thái lùi; chỉ xác nhận kết quả nếu chuỗi bằng chứng phù hợp. Nếu thiếu quan hệ hoặc mâu thuẫn, tạo ngoại lệ thay vì tự ghi đè theo thời điểm nhận.

**G. Mất mạng sau khi cửa mở**

- Cho trước phiên đã giữ và mở ngăn nhưng chưa xác nhận nạp ở trung tâm.
- Khi mất kết nối, không tự giải phóng ngăn cho người khác; kết quả tại chỗ, trách nhiệm bảo vệ kiện và việc đồng bộ lại phải theo phương án ngoại tuyến đã được duyệt.
- Sau khi kết nối lại, cùng một phiên không được ghi nhận nạp hai lần.

**H. Giao một phần**

- Cho trước DH-620 gồm ba kiện như mục 8.
- Khi chỉ hai kiện nạp thành công, kết quả và thông báo phản ánh đúng từng kiện; K-623 vẫn có người giữ và bước tiếp theo.
- Đơn không được tự ghi nhận đã nhận đủ ba kiện.

**I. COD còn chờ và phản hồi thanh toán lặp**

- Cho trước chính sách mở theo từng kiện, K-621 đã xác nhận 500.000 đồng, K-622 còn chờ 400.000 đồng.
- Khi người nhận yêu cầu lấy K-622, chưa cho mở theo quyền nhận thông thường.
- Khi nhận lặp xác nhận 500.000 đồng của K-621, tổng thực thu vẫn là 500.000 đồng, không phải 1.000.000 đồng.

**J. Hết hạn nhưng kiện còn trong ngăn**

- Cho trước một kiện đã quá hạn lưu và chưa có thao tác lấy ra hợp lệ.
- Khi chạy xử lý hết hạn, tạo tác vụ cần xử lý nhưng không giải phóng ngăn, không xóa liên kết vị trí và không ghi nhận đã hoàn hàng.

**K. Sửa vị trí có kiểm soát**

- Cho trước hồ sơ báo K-410 ở M-04 nhưng kiểm kê phát hiện sai lệch.
- Khi hiệu chỉnh, bắt buộc có căn cứ kiểm kê, người có quyền, lý do và lịch sử trước/sau. Không cho nhân viên chỉ sửa một trường vị trí rồi xóa bằng chứng cũ.

## 11. Phân biệt tủ nhận cuối chặng và tủ gửi đầu chặng

Nếu tủ được dùng để người gửi bỏ hàng chờ nhân viên đến lấy, thao tác nạp thành công chỉ chứng minh kiện được đặt vào điểm gửi theo bằng chứng tương ứng. Nó không tự chứng minh đơn vị vận chuyển đã kiểm đếm, chấp nhận mọi nội dung khai báo hoặc hoàn thành giao tới người nhận.

Cần tách các mốc: người gửi nạp vào tủ, tủ ghi nhận an toàn, nhân viên mở để lấy, quét tiếp nhận và bàn giao sang chặng vận chuyển. Quy tắc chọn ngăn, tránh giữ trùng, xử lý cửa lỗi và mất mạng vẫn hữu ích, nhưng trạng thái đích và người chịu trách nhiệm phải được định nghĩa lại theo hợp đồng dịch vụ.

Không dùng chung một sự kiện tên “giao thành công” cho cả người gửi nạp hàng đầu chặng và người nhận lấy hàng cuối chặng. Cùng là cánh cửa mở/đóng nhưng ý nghĩa logistics khác nhau.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chọn ngăn theo nhãn M hoặc chỉ so lòng ngăn | Bỏ qua cửa hữu dụng, khoảng hở, hướng đặt và tải trọng; đến nơi mới phát hiện không đưa kiện vào được | Sai: “Kiện M thì ngăn M nào cũng được”. Đúng: chuẩn hóa đơn vị, xét từng hướng được phép và loại ngăn không đạt bất kỳ điều kiện bắt buộc nào trước khi xếp hạng |
| 2 | Cửa đóng hoặc quét xong là tự báo đã giao cho người nhận | Nhầm bằng chứng thao tác với bằng chứng nạp và bằng chứng lấy; che mất trách nhiệm bảo quản tại tủ | Tạo điều kiện riêng cho nạp an toàn và lấy hợp lệ; thiếu liên kết kiện–phiên–ngăn hoặc xác nhận khóa thì chờ xác minh, chưa cấp quyền nhận |
| 3 | Hết thời hạn giữ là trả ngăn về trống, dù cửa đã mở | Dùng bộ đếm thời gian thay cho xác minh vật lý; có thể cấp ngăn đang chứa kiện cho người khác | Chỉ tự giải phóng khi đủ điều kiện chưa thao tác vật lý; đã mở mà chưa rõ kết quả thì chặn cấp mới và giao người xử lý hiện trường |
| 4 | Sự kiện đến sau ghi đè trạng thái; quét lại tạo phiên nạp mới | Không đối chiếu quan hệ phiên và hai lớp chống trùng; có thể đếm lặp hoặc kéo kiện đã lấy về sẵn sàng nhận | Nhận lại cùng mã sự kiện không áp dụng lần hai; quét mã sự kiện mới vẫn phải kiểm tra phiên/kiện đang hoạt động; lưu sự kiện muộn nhưng chỉ đổi trạng thái khi chuỗi bằng chứng hợp lệ |
| 5 | Nạp được hai trong ba kiện thì đánh dấu cả đơn đã nhận đủ | Tổng hợp từ một thành công thay vì từ tập kiện bắt buộc; kiện còn trên xe mất người chịu trách nhiệm | Lưu kết quả từng kiện, người giữ phần chưa nạp và bước tiếp theo; tổng hợp đơn theo chính sách cho lấy từng phần hay đủ bộ, thông báo đúng phạm vi |
| 6 | Dùng ảnh thanh toán hoặc giao dịch đang chờ để mở; nhận lặp xác nhận thì cộng tiền lần nữa | Không gắn xác nhận đáng tin cậy với nghĩa vụ COD; có thể giao hàng thiếu tiền và làm sai bảng kê | Xác nhận theo nguồn được duyệt, đối chiếu mã nghĩa vụ/giao dịch và số tiền; chống cộng lặp, tách chờ/thiếu/thừa, chỉ mở khi đủ điều kiện tài chính áp dụng |
| 7 | Ghi mã mở tủ còn hiệu lực hoặc ảnh nhãn đầy đủ vào nhật ký mọi người cùng xem | Thu thập vượt nhu cầu và phân quyền quá rộng; lộ quyền lấy hàng hoặc thông tin người nhận | Chỉ lưu kết quả xác thực và tham chiếu bằng chứng cần thiết; giới hạn người xem, che dữ liệu không cần thiết và áp dụng thời hạn lưu đã được duyệt |

## Bài thực hành

Bốn bài dưới đây là bốn ca độc lập; không cộng dồn kiện, tiền hoặc kết quả giữa các bài. Tất cả là hàng thông thường được phép xử lý tại tủ.

### Bài 1. Lọc ngăn trước khi ưu tiên

**Đầu vào:** K-A có kích thước rộng × sâu × cao là 38 × 28 × 18 cm, nặng 4 kg; chỉ được đặt theo hướng đã ghi. Chính sách cộng 1 cm mỗi phía trên cả ba chiều và chấp nhận giá trị sau khoảng hở bằng giới hạn hữu dụng. Cửa ghi rộng × cao. Việc đưa thẳng kiện qua cửa là khả thi nếu đạt kích thước, không có vật cản; mọi điều kiện dịch vụ và tiếp cận đều đạt.

| Ngăn | Lòng ngăn | Cửa hữu dụng | Tải trọng | Trạng thái |
|---|---|---|---|---|
| A | 41 × 31 × 22 cm | 39 × 21 cm | 5 kg | Trống, hoạt động bình thường |
| B | 40 × 30 × 20 cm | 40 × 20 cm | 5 kg | Trống, hoạt động bình thường |
| C | 40 × 30 × 20 cm | 40 × 20 cm | 5 kg | Đang giữ cho phiên khác |
| D | 55 × 40 × 30 cm | 54 × 29 cm | 15 kg | Trống, hoạt động bình thường |

**Yêu cầu đầu ra:** Tính kích thước cần xét; lập bốn dòng đạt/loại và lý do; chọn ngăn ưu tiên theo quy tắc nhỏ nhất đáp ứng đầy đủ. Nêu bước còn thiếu trước khi được mở cửa và vì sao kết quả chọn ngăn chưa chứng minh đã nạp.

### Bài 2. Khôi phục nhật ký sau mất mạng

**Đầu vào:** K-B thuộc VD-B, lần giao LG-B, không COD; đã đủ điều kiện dịch vụ và quyền nhận chỉ chờ xác nhận nạp tại trung tâm. P-B giữ M-B thành công. Tủ có cảm biến hiện diện; chính sách cho hoàn tất phiên đã giữ khi mất mạng bằng nhật ký bền vững, không tạo phiên mới và chỉ cấp quyền nhận sau khi trung tâm đối chiếu đủ bằng chứng. Người nạp phải bảo vệ kiện nếu chưa khóa an toàn.

| Thứ tự xảy ra tại tủ | Mã sự kiện | Nội dung |
|---|---|---|
| 1 | E-B1 | Quét K-B, liên kết đúng P-B / M-B / VD-B / LG-B |
| 2 | E-B2 | Giữ M-B được chấp nhận |
| 3 | E-B3 | Cửa M-B mở; trung tâm đã nhận đến sự kiện này |
| 4 | E-B4 | Sau mất mạng, nhân viên xác nhận đặt đúng K-B, cảm biến hiện diện đạt, cùng phiên P-B |
| 5 | E-B5 | Cửa đóng và khóa đạt, cùng phiên P-B; nhật ký tại tủ ghi bền vững |

Thời hạn giữ hết sau E-B3 nhưng trước E-B4. Khi có mạng lại, trung tâm nhận theo thứ tự E-B5 → E-B4 → bản gửi lại E-B5. Không có dấu hiệu kiện bị lấy ra; các sự kiện đã xác thực, liên kết nhất quán.

**Yêu cầu đầu ra:** Lập bảng quyết định tại bốn mốc: hết giữ, mới nhận E-B5, nhận đủ E-B4 và nhận lại E-B5. Mỗi mốc nêu trạng thái ngăn/kiện, có được cấp ngăn cho phiên khác hoặc cấp quyền nhận không. Viết hai tiêu chí nghiệm thu cho chống áp dụng trùng và điều kiện không giải phóng ngăn theo thời gian.

### Bài 3. Giao một phần và số tiền xác nhận bị thiếu

**Đầu vào:** DH-C gồm K-C1, K-C2 và K-C3, mỗi kiện thuộc một vận đơn tương ứng VD-C1, VD-C2 và VD-C3. Cho phép nhận và thanh toán riêng từng kiện, không đòi đủ bộ. COD được phân bổ hợp lệ lần lượt là 100.000, 200.000 và 300.000 đồng. K-C1 và K-C2 đã nạp, khóa an toàn ở M-C1 và M-C2; mọi điều kiện nhận khác đều đạt. K-C3 quá cỡ mọi ngăn tại điểm, vẫn do NV-C giữ để xử lý tiếp, chưa thu qua tủ.

- Mốc A: nguồn thanh toán được duyệt xác nhận TX-C1 = 100.000 đồng cho nghĩa vụ K-C1; cùng xác nhận được gửi hai lần. TX-C2 = 200.000 đồng cho K-C2 đang chờ, chưa phải tiền đã thu.
- Mốc B: đối soát kết thúc trạng thái chờ của TX-C2 và xác nhận thực nhận chỉ 180.000 đồng cho nghĩa vụ K-C2. Chưa có khoản bổ sung hoặc điều chỉnh nghĩa vụ được duyệt. TX-C1 không thay đổi; chưa ai lấy kiện.

**Yêu cầu đầu ra:** Lập bảng từng kiện về vị trí, quyền nhận và trách nhiệm tại mỗi mốc. Lập bảng kê riêng cho phần đã nạp gồm dự kiến thu, đã xác nhận, đang chờ và phần thiếu chưa xử lý tại A/B; giải thích 300.000 đồng của K-C3 nằm ở đâu. Nêu trạng thái tổng hợp đơn và một tiêu chí nghiệm thu để xác nhận lặp TX-C1 không tăng thực thu.

### Bài 4. Thiết kế quyết định khi tranh chấp và kết quả vật lý chưa rõ

**Đầu vào:** T-D áp dụng một kiện/ngăn. D-01 là ngăn duy nhất đang trống và phù hợp cả K-D1 lẫn K-D2; D-02 đang có kiện khác, D-03 lỗi khóa. NV-D1 và NV-D2 đều có quyền nạp tại tủ, đang giữ hợp lệ K-D1 và K-D2 tương ứng; cả hai kiện không COD. Hai phiên P-D1, P-D2 cùng thấy D-01 trống, nhưng kết quả giữ độc quyền chỉ chấp nhận P-D1. NV-D1 mở D-01 thì mất mạng, chưa có kết luận đặt kiện/đóng/khóa. Tủ không cho tạo phiên ngoại tuyến mới; phiên đang dở phải được kiểm tra tại chỗ bởi người có quyền theo quy trình đã duyệt. Sau đó thời hạn giữ hết và NV-D2 quét lại K-D2 để xin dùng D-01.

**Yêu cầu đầu ra:** Viết bảng ít nhất năm quyết định cho: phiên giữ thất bại, cửa đã mở nhưng chưa rõ kết quả, hết giữ, quét lại K-D2 và kết thúc xác minh. Nêu người chịu trách nhiệm bảo vệ từng kiện khi chưa bàn giao được. Viết bốn tiêu chí Given–When–Then kiểm tra độc quyền ngăn, không mở bằng quyền của phiên khác, không giải phóng ngăn chưa rõ vật lý và điều kiện để ngăn trở lại khả dụng. Nêu dữ liệu kiểm toán cần lưu nhưng không ghi mã mở cửa còn hiệu lực.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Kích thước sau khoảng hở là **40 × 30 × 20 cm**, vì cộng tổng 2 cm trên mỗi chiều. A bị loại do cửa rộng 39 cm nhỏ hơn yêu cầu 40 cm, dù lòng ngăn và tải trọng đạt. B đạt đúng biên kích thước đã cho phép. C đạt vật lý nhưng bị loại do đang giữ cho phiên khác. D đạt nhưng lớn hơn cần thiết, nên ưu tiên B. Cần giữ B độc quyền thành công trước khi mở; sau đó còn đặt đúng kiện, kiểm tra hiện diện, đóng/khóa và ghi nhận bàn giao. Quyết định đề xuất ngăn chưa chứng minh thao tác vật lý nào đã hoàn tất.

**Bài 2.** Trạng thái trong bảng là kết luận được phép tại trung tâm, không phủ nhận nhật ký vật lý đã ghi tại tủ.

| Mốc | Kết luận về kiện và ngăn | Cấp ngăn cho phiên khác / cấp quyền nhận |
|---|---|---|
| Hết giữ sau E-B3 | Phiên đã mở nhưng kết quả chưa rõ; M-B chờ xác minh, K-B đang nạp/chờ xác minh; nhân viên tiếp tục bảo vệ kiện | Không / Không: thời gian hết giữ không chứng minh ngăn rỗng |
| Mới nhận E-B5 | Đã có bằng chứng đóng/khóa nhưng còn thiếu xác nhận đặt/hiện diện bắt buộc; lưu sự kiện, chờ bổ sung E-B4 | Không / Không: không chốt chỉ từ cửa đóng |
| Nhận đủ E-B4 | Đối chiếu được chuỗi E-B1 đến E-B5 đúng P-B; chốt một lần nạp, M-B có kiện, K-B sẵn sàng nhận vì không còn điều kiện chặn | Không / Có, sau khi hoàn tất đối chiếu và ghi nhận quyền nhận |
| Nhận lại E-B5 | Kết quả và vị trí không đổi; ghi nhận bản gửi lại theo mã sự kiện | Không / Giữ quyền đã có, không tạo quyền hoặc lần nạp mới |

Tiêu chí 1: **Given** E-B5 đã áp dụng cho P-B, **When** nhận lại cùng mã E-B5, **Then** số lần nạp thành công vẫn là một và không chiếm ngăn mới. Tiêu chí 2: **Given** đã mở cửa theo E-B3 nhưng chưa rõ kết quả, **When** hết thời hạn giữ, **Then** M-B không trở về trống khả dụng, có người xử lý tại chỗ và không cấp quyền nhận khi thiếu bằng chứng. Cả hai tiêu chí kiểm soát kết quả nghiệp vụ thay vì chỉ đếm số dòng nhật ký.

**Bài 3.** Đơn DH-C có 2/3 kiện đã nạp, 0/3 kiện được người nhận lấy ở cả hai mốc; không ghi giao đủ. Đơn vị tủ bảo quản K-C1/K-C2 theo bàn giao đã xác nhận; NV-C giữ K-C3 và phải có bước xử lý quá cỡ tiếp theo theo chính sách.

| Kiện | Vị trí/người giữ | Quyền nhận tại A | Quyền nhận tại B |
|---|---|---|---|
| K-C1 | M-C1, đơn vị vận hành tủ | Có: đã xác nhận đủ 100.000 đồng | Có, chưa sử dụng; xác nhận lặp không đổi nghĩa vụ |
| K-C2 | M-C2, đơn vị vận hành tủ | Chưa: 200.000 đồng còn chờ | Chưa: mới xác nhận 180.000 đồng, còn thiếu 20.000 đồng |
| K-C3 | NV-C giữ, chưa vào tủ | Không có quyền nhận qua tủ | Không có quyền nhận qua tủ |

| Bảng kê phần đã nạp | Mốc A | Mốc B |
|---|---:|---:|
| Dự kiến thu theo phân bổ | 300.000 đồng | 300.000 đồng |
| Tiền đã xác nhận | 100.000 đồng | 280.000 đồng |
| Khoản đang chờ xác nhận | 200.000 đồng | 0 đồng |
| Phần thiếu chưa xử lý, không nằm trong khoản chờ | 0 đồng | 20.000 đồng |

Tại A, chênh giữa dự kiến và đã xác nhận là 200.000 đồng, đã được giải thích bằng khoản chờ chứ chưa được phép coi là thu đủ. Tại B, không còn khoản chờ; phần thiếu 20.000 đồng phải theo luồng xử lý tài chính, không tự giảm nghĩa vụ. Tổng COD cả đơn vẫn là 600.000 đồng: 300.000 đồng của K-C3 nằm ngoài bảng kê nhận tại tủ đợt này, chưa thu, không bị xóa hoặc chuyển sang K-C1/K-C2. Tiêu chí: **Given** TX-C1 đã ghi nhận 100.000 đồng vào đúng nghĩa vụ, **When** nhận lại cùng xác nhận, **Then** tiền xác nhận của K-C1 vẫn 100.000 đồng, tổng tại A vẫn 100.000 đồng và không sinh nghĩa vụ COD mới. Lý do là một giao dịch được gửi lại không phải một lần khách trả tiền mới.

**Bài 4.** Một bảng quyết định hợp lệ:

| Điểm quyết định | Kết quả cần có |
|---|---|
| P-D2 giữ thất bại | Báo chọn lại/chưa có ngăn; NV-D2 tiếp tục giữ K-D2, không được dùng quyền của P-D1 |
| D-01 đã mở rồi mất mạng | Chặn cấp mới, NV-D1 bảo vệ K-D1 và phối hợp người có quyền kiểm tra tại chỗ; chưa xác nhận bàn giao bảo quản |
| Hết thời hạn giữ | D-01 chờ xác minh, không tự trống; D-02 vẫn có kiện, D-03 vẫn lỗi khóa |
| Quét lại K-D2 | Chưa có ngăn đủ điều kiện nên không mở; giữ liên kết K-D2 với NV-D2 và nêu phương án xử lý được phép, không chiếm D-02/D-03 |
| Kết thúc xác minh | Nếu đã nạp đúng K-D1 và đủ bằng chứng đóng/khóa thì chốt có kiện và bàn giao; nếu xác minh ngăn rỗng, phiên cũ đã kết thúc và khóa/cửa hoạt động an toàn thì mới cho khả dụng; chưa rõ hoặc có lỗi thì tiếp tục cô lập |

Bốn tiêu chí tương ứng:

1. **Given** chỉ D-01 khả dụng, **When** hai phiên cùng yêu cầu giữ, **Then** đúng một phiên được chấp nhận; phiên còn lại không nhận quyền mở.
2. **Given** D-01 thuộc P-D1, **When** P-D2 xin mở, **Then** từ chối và lưu căn cứ từ chối, dù NV-D2 cũng có quyền nạp tại tủ.
3. **Given** D-01 đã mở mà chưa rõ kiện trong ngăn hay do nhân viên giữ, **When** mất mạng hoặc hết giữ, **Then** không cấp ngăn mới và không xác nhận nạp/lấy từ thời gian hết hạn.
4. **Given** có kết quả kiểm tra tại chỗ bởi người có quyền, **When** muốn đưa D-01 về khả dụng, **Then** phải có xác nhận rỗng, cửa đóng/khóa đạt và kết thúc liên kết phiên cũ; nếu còn K-D1 thì ngăn phải là có kiện, không khả dụng.

Lưu mã kiện, vận đơn/lần giao liên quan, tủ/ngăn, phiên, yêu cầu giữ và kết quả, người thao tác, thời điểm xảy ra/nhận, bằng chứng vật lý, người kiểm tra và lý do quyết định. Chỉ lưu tham chiếu/kết quả xác thực với phân quyền bằng chứng; không ghi mã mở cửa còn hiệu lực vào nhật ký dùng chung. Cách này giải thích được trách nhiệm mà không phát tán quyền lấy hàng.

</details>

## Câu hỏi tự kiểm tra

1. Một lần quét mã kiện, một xác nhận nạp an toàn và một bằng chứng người nhận lấy khác nhau về điều chúng chứng minh như thế nào?
2. Vì sao nhãn ngăn S/M/L không thể thay cho dữ liệu cửa hữu dụng và lòng ngăn của từng mẫu tủ?
3. Vì sao bên vận hành tủ đã nhận trách nhiệm bảo quản không nhất thiết có nghĩa lần giao đã thành công cuối cùng?
4. Tủ không có cảm biến hiện diện có được tự đặt kết quả cảm biến là “đạt” không? Cần chốt điều gì với vận hành?
5. Kiện đã nạp an toàn nhưng gửi thông báo thất bại thì có cần nạp lại hoặc giải phóng ngăn không? Vì sao?
6. Nếu giao dịch COD bị đảo sau khi người nhận đã lấy hợp lệ, có nên xóa bằng chứng lấy để trạng thái hàng khớp trạng thái tiền không?
7. Người gửi nạp kiện vào tủ đầu chặng khác người nhận lấy kiện cuối chặng ở mốc bàn giao nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–7</summary>

1. **Quét** chứng minh mã được đọc trong ngữ cảnh phiên; **nạp an toàn** cần đúng kiện–ngăn cùng bằng chứng đặt/hiện diện, đóng và khóa theo cấu hình; **đã lấy** cần bằng chứng phiên người nhận xác thực và lấy hợp lệ. Không suy ra ba kết quả từ một lần quét, vì vật lý và trách nhiệm ở ba mốc khác nhau.
2. S/M/L là cách đặt tên của mạng lưới hoặc mẫu tủ; cửa có thể hẹp hơn lòng ngăn. Phải dùng kích thước hữu dụng, tải trọng, hướng đặt và khoảng hở đúng cấu hình để tránh đề xuất ngăn không đưa kiện qua được.
3. Bảo quản là trách nhiệm trong thời gian kiện ở tủ; hoàn thành giao cuối cùng phụ thuộc mốc dịch vụ đã chốt. Trong mô hình của bài, chỉ khi người nhận lấy hợp lệ mới hoàn thành giao, nên nạp an toàn chưa phải bằng chứng người nhận đã nhận.
4. Không. Phải xác định bằng chứng thay thế thực sự có thể thu được, người chịu trách nhiệm, điều kiện kiểm tra và giới hạn chấp nhận. Gán “đạt” cho cảm biến không tồn tại tạo bằng chứng giả và làm tiêu chí nghiệm thu không kiểm chứng được.
5. Không. Giữ đúng vị trí và trạng thái vật lý, tạo tác vụ liên hệ/gửi lại theo chính sách. Lỗi thông báo không làm kiện rời ngăn, nên nạp lại hoặc giải phóng sẽ tạo sai vị trí hoặc cấp trùng ngăn.
6. Không. Giữ bằng chứng lấy và mở ngoại lệ đối soát/thu hồi khoản thiếu theo quy trình có quyền xử lý; giao dịch đảo không làm hành động nhận hàng trong quá khứ biến mất. Hai trạng thái liên kết nhưng không ghi đè lịch sử của nhau.
7. Ở đầu chặng, nạp tủ chưa tự chứng minh đơn vị vận chuyển đã kiểm đếm và tiếp nhận để vận chuyển; cần mốc nhân viên lấy, quét và bàn giao tương ứng. Ở cuối chặng, người nhận lấy hợp lệ là mốc nhận hàng theo chính sách đang xét. Cùng một cửa mở/đóng nhưng chủ thể và trách nhiệm thay đổi khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Truy được từng phiên nạp tới đúng kiện, vận đơn và lần giao; không dùng mã đơn hay mã ngăn thay mã kiện.
- [ ] Chạy lại phép chọn ngăn bằng số đo bao ngoài, đơn vị, khoảng hở, cửa hữu dụng, tải trọng và hướng đặt đã chốt; có kiểm tra đúng biên bằng giới hạn.
- [ ] Loại ngăn lỗi, có kiện, đang giữ hoặc chờ xác minh trước khi xếp hạng; ưu tiên không bù được điều kiện bắt buộc.
- [ ] Thử hai phiên tranh cùng ngăn: chỉ một phiên giữ được và chỉ phiên đó có quyền mở; quét lại không chiếm thêm ngăn.
- [ ] Xác nhận nạp chỉ khi có đủ liên kết kiện–phiên–ngăn, bằng chứng hiện diện/thay thế và đóng/khóa; người nhận lấy có bằng chứng riêng.
- [ ] Thử đổi ngăn: chứng minh kiện đã rời ngăn cũ, có bằng chứng nạp ngăn mới, chỉ một vị trí có hiệu lực và ngăn lỗi không tự khả dụng.
- [ ] Gửi lại sự kiện và đảo thứ tự nhận: không đếm lặp nạp, không cộng lặp tiền, không kéo trạng thái đã lấy lùi về sẵn sàng nhận.
- [ ] Thử mất mạng khi cửa mở và hết giữ: không tự giải phóng ngăn; có người bảo vệ kiện và kết quả đối chiếu nhật ký sau kết nối lại.
- [ ] Ca nhiều kiện phản ánh đúng từng phần đã nạp/chưa nạp/đã lấy, người giữ phần còn lại và điều kiện cho nhận từng phần hay đủ bộ.
- [ ] Bảng kê COD phân biệt dự kiến, xác nhận, chờ và thiếu/thừa; thử phản hồi lặp, tiền thiếu và giao dịch đảo không làm sai quyền nhận hoặc xóa lịch sử lấy.
- [ ] Thử lỗi gửi thông báo và quá hạn lưu: không đổi sai vị trí, không tự trả ngăn về trống, có tác vụ cùng người chịu trách nhiệm xử lý.
- [ ] Kiểm tra nhật ký/ảnh theo quyền xem và thời hạn lưu; không lộ mã mở tủ còn hiệu lực hoặc dữ liệu người nhận không cần thiết cho việc đối chiếu.

## Kết luận

Một thiết kế nạp kiện vào tủ đáng tin cậy nối được ba lớp: **điều kiện vật lý của ngăn**, **dấu vết bàn giao của từng kiện** và **quyền nhận hàng đi kèm điều kiện tài chính**. Chọn ngăn đúng là lọc đầy đủ điều kiện trước khi xếp hạng; xác nhận nạp đúng là dựa vào bằng chứng chứ không chỉ một lần quét hay đóng cửa.

Khi xảy ra quét trùng, mất kết nối, cập nhật sai thứ tự, giao một phần hoặc lệch COD, hệ thống vẫn phải giữ được câu trả lời: kiện đang ở đâu, ai đang chịu trách nhiệm, điều gì đã được xác nhận và bước nào còn phải giải quyết.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu chuẩn sự kiện và quy định của từng mạng lưới, không biến kích thước hay thời hạn của một nhà vận hành thành chuẩn chung. Với nguồn dẫn tới trang gốc, tìm đúng mục được nêu và đối chiếu thị trường/dịch vụ áp dụng trước khi đưa vào yêu cầu nghiệp vụ.

1. [GS1 – EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)
   Tra mô hình sự kiện truy xuất về đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ để thiết kế nhật ký nạp/lấy; quy tắc khóa ngăn, mốc bàn giao và COD vẫn phải được đơn vị vận hành chốt riêng.
2. [DHL – Packstation, cổng thông tin chính thức](https://www.dhl.de/)
   Tìm mục Packstation để đối chiếu điều kiện kiện được nhận, giới hạn kích thước/khối lượng và hướng dẫn gửi/nhận qua tủ của mạng lưới DHL; dùng để phân biệt quy định dịch vụ với phép chọn ngăn nội bộ.
3. [InPost – Parcel Lockers, cổng thông tin chính thức](https://inpost.pl/)
   Tra các mục về kích thước kiện, điều kiện gửi/nhận tại tủ và quy định dịch vụ để so sánh cách phân loại ngăn; không mặc định nhãn kích thước giữa InPost và mạng tủ khác có cùng giới hạn.
