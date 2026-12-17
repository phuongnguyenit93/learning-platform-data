# Thực hành xử lý đơn ba kiện có một kiện giao thành công và một kiện bị từ chối

> **Trọng tâm bài học:** Tái dựng độc lập kết quả giao, trách nhiệm giữ hàng và COD của từng kiện trong đơn ba kiện, dựa trên lần giao và chứng từ tương ứng. **Nguyên tắc cốt lõi:** Chỉ tổng hợp lên đơn sau khi xác thực từng kiện; bản tin gửi lại, sự kiện đến muộn hoặc thiếu tiền nộp kho không được tự làm đổi kết quả giao đã có bằng chứng hợp lệ.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, kiện hàng và lần giao qua các mã DH-310, VD-310, K-01 đến K-03 và LG-01/LG-02.
- Tái dựng kết quả giao và bên giữ từng kiện tại 17:30, chỉ rõ chứng từ chuyển trách nhiệm và việc còn mở.
- Quyết định tác động của bản tin mới, bản gửi lại nguyên vẹn, bản trùng mã khác nội dung và sự kiện lịch sử đến muộn.
- Tính đúng COD phải thu, đã thu, phải nộp, thực nộp và chênh lệch mà không lẫn với COD của hàng chưa giao.
- Viết tiêu chí nghiệm thu và bản bàn giao cuối ca bao phủ mất mạng, từ chối nhận, nhận lại tại kho và đối soát tiền chưa khớp.

Một đơn ba kiện không có một kết quả giao duy nhất tại mọi thời điểm. Có thể khách đã nhận một kiện, từ chối một kiện khác, còn kiện cuối vẫn nằm tại kho và chưa được đưa đi giao. Nếu hệ thống chỉ có nút “Giao thành công” hoặc “Giao thất bại” cho cả đơn, nhân viên sẽ phải chọn một kết quả sai, kéo theo sai tồn kho, sai yêu cầu hoàn và sai tiền thu hộ.

Bài thực hành này yêu cầu phân tích kết quả đến từng kiện, nối được kết quả đó với lần giao và bằng chứng, sau đó mới tổng hợp lên đơn. Mục tiêu không phải thiết kế một quy trình phân tích nghiệp vụ chung, mà là chốt các quy tắc có thể dùng khi xây dựng hoặc nghiệm thu chức năng giao một phần trong vận hành logistics.

Các mã, số tiền, thời điểm và chính sách bên dưới là **dữ liệu giả lập riêng của bài**, không phải quy định áp dụng chung cho mọi đơn vị vận chuyển. Mốc chốt để làm bài là **17:30 ngày N**, toàn bộ thời gian cùng múi giờ UTC+7.

## Hồ sơ đơn và chính sách được phép áp dụng

### Phân biệt đối tượng trước khi đọc nhật ký

| Đối tượng | Mã trong tình huống | Ý nghĩa cần giữ đúng |
|---|---|---|
| Đơn hàng | DH-310 | Yêu cầu thương mại gồm ba kiện; dùng để tổng hợp tiến độ thực hiện |
| Kiện hàng | K-01, K-02, K-03 | Ba đơn vị đóng gói có mã riêng, được bàn giao và ghi nhận kết quả riêng |
| Vận đơn | VD-310 | Hồ sơ vận chuyển liên kết ba kiện trong tình huống này; không phải một kiện thứ tư |
| Lần giao | LG-01, LG-02 | Hai lần tiếp cận khách tương ứng với K-01 và K-02; chưa có lần giao cho K-03 |
| Lượt bàn giao hàng | BG-01, BG-02 | Chuyển trách nhiệm giữ hàng giữa kho và người giao, có danh sách kiện và xác nhận nhận |
| Giao dịch COD | TH-01 | Khoản tiền khách đã trả cho kiện giao thành công; tách khỏi trạng thái hàng |
| Lượt nộp tiền | NT-01 | Tiền được kiểm đếm khi người giao nộp cho nhân viên thu ngân tại kho |

Quan hệ một vận đơn chứa nhiều kiện chỉ là mô hình đã chọn cho bài. Nếu doanh nghiệp dùng một vận đơn cho mỗi kiện, cần giữ nguyên nguyên tắc liên kết định danh, không suy từ số vận đơn ra số lần giao. Một kiện cũng có thể có nhiều lần giao qua nhiều ngày, nhưng không được ghi nhận nhiều lần hoàn tất giao cho cùng một nghĩa vụ giao hàng.

### Chính sách nghiệp vụ của DH-310

Người gửi đã cho phép giao từng kiện độc lập trước khi xuất tuyến. Việc cho phép được lưu cùng phiên bản phân bổ COD của đơn, không phải lời nhắn miệng của người giao.

- Mỗi kiện là một đơn vị nhận trọn vẹn. Không mở kiện và không cho khách chọn lấy một phần hàng bên trong.
- COD được phân bổ cố định theo kiện như bảng bên dưới. Không lấy tổng COD của đơn để thu khi chỉ giao một kiện.
- Phí vận chuyển khách phải trả trong bài bằng 0 đồng. Không có chiết khấu, khoản ứng trước hay khoản bù trừ khác.
- Chỉ hỗ trợ thu tiền mặt trong tình huống này. Hoàn tất giao một kiện phải có bằng chứng giao hàng hợp lệ và ghi nhận thu đúng COD của kiện đó.
- Khách từ chối một kiện thì không thu COD của kiện đó. Không chuyển phần COD bị từ chối sang kiện khách đồng ý nhận.
- Hàng bị từ chối phải được mang về kho và bàn giao. Ghi nhận từ chối không tự động có nghĩa là đã hoàn về người gửi.
- Chưa có chỉ dẫn hoàn hoặc giao lại K-02 được người gửi phê duyệt tại mốc chốt. Kho giữ kiện và đưa vào hàng chờ quyết định, không tự xuất hoàn.
- Một lần đồng bộ lại cùng một sự kiện không được sinh thêm kết quả giao, giao dịch COD hoặc thông báo nghiệp vụ mới.

### Phân bổ hàng và COD

Đơn gồm ba kiện niêm phong, mỗi kiện có danh mục hàng riêng. Bài không yêu cầu phân tích tồn từng sản phẩm bên trong.

| Kiện | Nội dung đã đóng | COD phải thu nếu giao thành công | Tình trạng lúc 07:30 ngày N |
|---|---|---:|---|
| K-01 | Một bộ đồ gia dụng | 420.000 đồng | Tại kho KH-A, đủ điều kiện xuất tuyến |
| K-02 | Một bộ đồ dùng nhà bếp | 280.000 đồng | Tại kho KH-A, đủ điều kiện xuất tuyến |
| K-03 | Một bộ đồ dùng sinh hoạt | 300.000 đồng | Tại kho KH-A, chờ bố trí tuyến tiếp theo |
| **Tổng** | **3 kiện** | **1.000.000 đồng** | Không có kiện nào đã giao |

Các con số trên là số tiền cần thu của từng kiện, không dùng để suy ra giá vốn hay giá trị bồi thường. Phiên bản phân bổ đang có hiệu lực là PB-01, được khóa trước khi xuất tuyến. Mọi thay đổi sau đó cần một quyết định điều chỉnh có dấu vết, không sửa âm thầm để khớp một số tiền thực nộp.

## Bộ chứng từ và nhật ký đầu vào

### Sự kiện hàng hóa và kết quả giao

Người giao NV-G có thiết bị DV-07. Thiết bị mất kết nối sau khi nhận hàng đầu tuyến; dữ liệu thu tại hiện trường được lưu cục bộ rồi gửi lại khi có mạng. Tài khoản người giao, thiết bị và mã kiện đều hợp lệ. Thời điểm phát sinh đã được xác thực trong phạm vi bài, không có tranh chấp về đồng hồ thiết bị.

| Mã sự kiện/chứng từ | Phát sinh | Máy chủ nhận | Nội dung và bằng chứng |
|---|---|---|---|
| BG-01 | 07:50 | 07:50 | Kho KH-A bàn giao **K-01 và K-02** cho NV-G; cả hai bên xác nhận đủ hai kiện, niêm phong nguyên vẹn |
| E-XT-01 | 08:05 | 11:13 | Quét K-01 bắt đầu đi giao, tham chiếu BG-01; gửi muộn do mất kết nối |
| E-GT-01 | 09:10 | 11:10 | Kết quả LG-01 của K-01: khách nhận kiện, xác nhận nhận hàng hợp lệ, biên nhận tiền 420.000 đồng; mã bằng chứng POD-01 |
| E-GT-01, lần gửi lại | 09:10 | 11:11 | Gửi lại **cùng mã sự kiện, cùng nội dung và cùng POD-01** vì thiết bị chưa nhận được phản hồi xác nhận |
| E-TC-02 | 09:25 | 11:12 | Kết quả LG-02 của K-02: khách từ chối toàn bộ kiện vì không còn nhu cầu; ghi nhận lý do và xác nhận từ chối theo mẫu của bài; tiền thu 0 đồng; kiện vẫn niêm phong và do NV-G giữ |
| BG-02 | 17:00 | 17:00 | NV-G bàn giao lại K-02 cho kho KH-A; thủ kho quét nhận đúng kiện, xác nhận niêm phong nguyên vẹn và ký bảng kê |
| KT-03 | 17:10 | 17:10 | Kiểm tra vị trí kho: K-03 vẫn ở ô chờ tuyến của KH-A, chưa được bàn giao ra ngoài |

Có một lượt nhận hàng tại cùng địa chỉ nhưng hai kết quả theo kiện. Hệ thống phải lưu được hai lần giao theo mô hình của bài mà không tạo một lần giao giả cho K-03. Nếu doanh nghiệp chọn một “lượt ghé địa chỉ” bao gồm nhiều kết quả kiện, lượt ghé là đối tượng nhóm bổ sung, không thay thế kết quả từng kiện.

**Đọc POD-01 theo đúng phạm vi:** bằng chứng xác nhận khách nhận K-01 và trả 420.000 đồng cho K-01. Không có nội dung xác nhận khách đã nhận cả ba kiện. Bằng chứng từ chối K-02 cũng không đại diện cho K-03.

### Bảng kê COD và tiền kiểm đếm

Bảng kê tuyến được lập từ kết quả giao hợp lệ, không cộng thẳng số lượng bản tin thiết bị gửi lên.

| Chứng từ | Nội dung |
|---|---|
| TH-01 | Thu 420.000 đồng của K-01, gắn LG-01, E-GT-01, POD-01 và PB-01 |
| BK-COD-01 | Tổng phải nộp theo các khoản thu hợp lệ trong tuyến: 420.000 đồng; không có khoản thu nào khác |
| NT-01 lúc 17:15 | Thu ngân kiểm đếm và nhận thực tế 400.000 đồng từ NV-G; hai bên xác nhận số thực nhận |
| CL-01 | Biên bản chênh lệch được mở vì số thực nhận không bằng bảng kê; nguyên nhân chưa xác minh tại 17:30 |

Trong dữ kiện của bài, biên nhận của khách và POD-01 xác nhận đã trả đủ 420.000 đồng. Chưa có bằng chứng cho phép kết luận khách thiếu tiền. Khoản chênh lệch khi nộp tiền là vấn đề ở bước quản lý, bàn giao tiền cần điều tra, không phải căn cứ tự động hủy kết quả giao hàng.

### Những điều chưa xảy ra

Đây cũng là dữ liệu cần giữ nguyên khi lập kết quả:

- Không có lần giao cho K-03; khách chưa được đề nghị nhận hoặc từ chối kiện này.
- Không có bàn giao K-02 về người gửi.
- Không có phê duyệt giao lại hoặc hoàn K-02.
- Không có chứng từ thu thêm 20.000 đồng, nộp bù 20.000 đồng hoặc điều chỉnh biên nhận của khách.
- Không có xác nhận đã chuyển tiền COD cho người gửi.

Không được điền các sự kiện còn thiếu chỉ để làm cho đơn có một trạng thái cuối cùng.

## Sơ đồ trực quan: đường hàng và đường tiền

Sơ đồ thể hiện các quan hệ đã được chứng từ xác nhận, không phải thứ tự máy chủ nhận bản tin. Nhánh K-03 không đi qua một lần giao giả; nhánh thiếu tiền đi vào hồ sơ đối soát, không quay ngược kết quả giao K-01.

```mermaid
flowchart TD
    A["DH-310 / VD-310: ba kiện"] --> B["BG-01: K-01 và K-02 do NV-G nhận"]
    A --> C["K-03: tại KH-A, chưa có lần giao"]
    B --> D["LG-01: K-01 giao thành công theo POD-01"]
    B --> E["LG-02: K-02 bị từ chối, NV-G còn giữ"]
    E --> F["BG-02: KH-A nhận lại K-02"]
    F --> G["K-02: chờ quyết định giao lại hoặc hoàn"]
    D --> H["TH-01: khách trả 420.000 đồng"]
    H --> I["BK-COD-01: phải nộp 420.000 đồng"]
    I --> J["NT-01: kho thực nhận 400.000 đồng"]
    J --> K["CL-01: thiếu 20.000 đồng, chưa đóng"]
```

K-02 vẫn có kết quả lần giao là từ chối sau khi kho nhận lại; chỉ bên giữ hàng thay đổi theo BG-02. Trong nhánh tiền, 400.000 đồng là số kiểm đếm thực nhận, không phải số được phép ghi đè lên biên nhận 420.000 đồng của khách.

## Bài thực hành

Hãy làm phần này trước khi xem phần tự đối chiếu. Có thể lập bảng hoặc viết các quy tắc ngắn, nhưng mọi kết luận phải chỉ ra được kiện nào, lần giao nào và chứng từ nào làm căn cứ.

Bốn bài dưới đây độc lập: mỗi bài dùng trực tiếp hồ sơ và nhật ký đầu vào của DH-310 ở trên, không cần dùng kết quả đã giải ở bài khác. Tất cả cùng chốt tại 17:30 ngày N; không giả định thêm giao lại, hoàn hàng hay nộp bù sau mốc này.

### Bài 1. Tái dựng hàng hóa tại 17:30

Lập một dòng cho mỗi kiện, tối thiểu gồm:

1. Kết quả giao gần nhất và lần giao tương ứng, nếu có.
2. Bên đang giữ hàng hoặc đã nhận hàng.
3. Bằng chứng chuyển trách nhiệm gần nhất.
4. Công việc tiếp theo còn mở.

Sau đó tổng hợp cho DH-310 và VD-310: số kiện giao thành công, số kiện bị từ chối, số kiện chưa có lần giao, số kiện đã hoàn về người gửi. Giải thích vì sao chưa thể đóng toàn bộ hồ sơ vận chuyển.

### Bài 2. Đối chiếu tiền, không suy tiền từ trạng thái tổng

Tính riêng:

- COD của ba kiện theo phân bổ ban đầu.
- COD thực tế phải thu ở khách theo các lần giao đã thành công.
- COD đã có biên nhận thu ở khách.
- Số người giao phải nộp theo bảng kê.
- Số kho thực nhận và chênh lệch.

Cho biết có được yêu cầu khách trả thêm 20.000 đồng, đổi TH-01 thành 400.000 đồng hoặc đánh dấu “Đã thanh toán COD đầy đủ” hay không. Không tự giả định một hợp đồng quyết toán với người gửi mà đề chưa cung cấp.

### Bài 3. Quyết định xử lý từng sự kiện đồng bộ

Với mỗi bản tin máy chủ nhận trong khoảng 11:10 đến 11:13, quyết định:

- Đây là sự kiện mới, bản gửi lại hay dữ liệu lịch sử đến muộn?
- Có thay đổi trạng thái hiện tại không?
- Có tạo giao dịch COD không?
- Có cần lưu để truy vết không?

Nêu cách xử lý nếu một bản gửi lại vẫn dùng mã E-GT-01 nhưng số tiền đổi thành 400.000 đồng. Không được coi trường hợp này giống bản gửi lại nguyên vẹn trong đề.

### Bài 4. Viết quy tắc nghiệm thu vận hành

Viết tiêu chí kiểm tra cho ít nhất các tình huống sau: giao một kiện được phép; từ chối một kiện; kiện chưa có lần giao; gửi lại trùng; sự kiện cũ đến muộn; mất mạng; nhận lại hàng tại kho; chênh lệch nộp COD. Nêu cả điều hệ thống phải làm và điều không được làm.

Kết thúc bằng bản bàn giao ngắn cho điều phối kho và đối soát tiền. Một nhân viên ca sau phải đọc được việc đang chờ mà không cần tự dựng lại toàn bộ nhật ký.

## Sản phẩm mẫu: lời giải hoàn chỉnh và bàn giao cuối ca

Sản phẩm mẫu dùng nguyên bộ đầu vào DH-310, PB-01, nhật ký giao và BK-COD-01 nêu trên. Đầu ra gồm bảng trạng thái từng kiện, bảng đối chiếu COD, bảng quyết định xử lý đồng bộ, bộ tiêu chí nghiệm thu và bản bàn giao cho ca sau. Hãy hoàn thành từng bài trước khi mở lời giải tương ứng trong khối dưới đây.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4: bộ kết quả hoàn chỉnh DH-310</summary>

### Đáp án bài 1. Tái dựng hàng hóa tại 17:30

#### Kết quả tại mốc chốt

| Kiện | Kết quả giao | Trách nhiệm giữ hàng tại 17:30 | Bằng chứng chính | Việc còn mở |
|---|---|---|---|---|
| K-01 | Giao thành công trong LG-01 | Đã chuyển cho người nhận | POD-01, E-GT-01 | Không mở lại giao hàng; theo dõi chênh lệch tiền của tuyến bằng hồ sơ riêng |
| K-02 | Bị từ chối trong LG-02 | Kho KH-A đã nhận lại từ NV-G | E-TC-02, BG-02 | Chờ người gửi quyết định giao lại hoặc hoàn; không tự coi là đã hoàn |
| K-03 | Chưa có lần giao | Vẫn thuộc kho KH-A | Không nằm trong BG-01; KT-03 xác nhận vị trí | Điều phối lên tuyến tiếp theo theo quy trình hiện hành |

K-02 đi qua hai thay đổi khác nhau: khách từ chối lúc 09:25, sau đó kho nhận lại lúc 17:00. Nếu chỉ lưu “Từ chối” thì không biết hàng còn ở người giao hay đã về kho. Nếu chỉ ghi đè thành “Tại kho” thì mất kết quả lần giao và lý do không giao được. Cần giữ cả kết quả lần giao lẫn vị trí/trách nhiệm hiện tại.

Chuỗi trách nhiệm tối thiểu:

```text
K-01: KH-A --BG-01--> NV-G --POD-01--> Người nhận
K-02: KH-A --BG-01--> NV-G --BG-02--> KH-A, chờ quyết định xử lý
K-03: KH-A --------------------------------> KH-A, chưa xuất tuyến
```

Tổng hợp cho đơn và vận đơn:

```text
Tổng kiện:                    3
Đã giao thành công:            1
Bị từ chối ở lần giao gần nhất: 1
Chưa có lần giao:              1
Đã hoàn về người gửi:          0
Tiến độ tổng hợp:              Giao một phần, còn công việc đang mở
Đối soát tiền tuyến:           Chênh lệch thiếu 20.000 đồng, chưa đóng
```

Ba nhóm kết quả giao trong ví dụ cộng thành 3 vì chúng loại trừ nhau ở mốc chốt. “Tại kho” không phải nhóm kết quả giao thứ tư để cộng thêm: K-02 và K-03 đều có thể tại kho nhưng có lịch sử và việc tiếp theo khác nhau.

Không đổi toàn đơn thành “Giao thất bại” vì K-02 bị từ chối. Cũng không đổi toàn đơn thành “Giao thành công” vì đã có POD-01. Nhãn tổng hợp chỉ hữu ích khi người vận hành có thể xem chi tiết từng kiện và phần việc còn lại.

#### Bốn chiều thông tin không nên trộn vào một trạng thái

| Chiều thông tin | Câu hỏi nó trả lời | Ví dụ của K-02 |
|---|---|---|
| Kết quả lần giao | Lần tiếp cận khách vừa rồi kết thúc thế nào? | Từ chối, lý do không còn nhu cầu |
| Vị trí và bên giữ hàng | Ai đang chịu trách nhiệm giữ kiện? | Kho KH-A sau BG-02 |
| Xử lý tiếp theo | Có được giao lại hay xuất hoàn chưa? | Chờ quyết định của người gửi |
| Tiền thu hộ | Đã phát sinh thu tiền nào cho kiện chưa? | Chưa, số thu 0 đồng |

Đây là các khái niệm nghiệp vụ, không bắt buộc phải là bốn cột vật lý trong một cơ sở dữ liệu. Yêu cầu cần bảo vệ là mỗi câu hỏi đều có câu trả lời độc lập, có thời điểm hiệu lực và chứng từ tham chiếu.

“Hoàn tất lần giao” cũng khác “hoàn tất đơn”. LG-02 có thể đã kết thúc bằng kết quả từ chối, trong khi công việc xử lý K-02 vẫn chưa xong. Tương tự, hàng đã giao không đồng nghĩa tiền đã được nộp đủ hoặc đã quyết toán cho người gửi.

### Đáp án bài 2. Đối chiếu tiền, không suy tiền từ trạng thái tổng

#### Tiền phải thu, tiền đã thu và tiền đã nộp

| Chỉ tiêu tại 17:30 | Cách xác định | Kết quả |
|---|---|---:|
| Tổng COD theo phân bổ ban đầu | 420.000 + 280.000 + 300.000 | 1.000.000 đồng |
| COD phải thu theo kết quả giao thành công | Chỉ K-01 đã giao | 420.000 đồng |
| COD có chứng từ đã thu ở khách | TH-01/POD-01, tính một lần | 420.000 đồng |
| COD gắn K-02 bị từ chối | Không giao, không thu | 0 đồng đã thu |
| COD gắn K-03 chưa giao | Chưa phát sinh kết quả giao để thu | 0 đồng đã thu |
| NV-G phải nộp trong BK-COD-01 | Tổng các khoản thu hợp lệ của tuyến | 420.000 đồng |
| Kho thực nhận | NT-01 | 400.000 đồng |
| Chênh lệch thực nhận trừ phải nộp | 400.000 − 420.000 | **−20.000 đồng** |

Đối chiếu theo kiện còn cho thấy 580.000 đồng COD phân bổ chưa được thu, gồm 280.000 đồng của kiện bị từ chối và 300.000 đồng của kiện chưa giao. Đây **không phải** khoản thiếu nộp của NV-G. Nghĩa vụ thu 580.000 đồng còn phụ thuộc việc các kiện đó có được giao thành công về sau hay không.

Ba con số không được lẫn:

```text
580.000 đồng: phân bổ cho các kiện chưa giao thành công, chưa thu ở khách.
 20.000 đồng: chênh lệch thiếu tại lượt nộp tiền của tuyến đã phát sinh thu.
400.000 đồng: tiền kho thực nhận, chưa chứng minh đã chuyển cho người gửi.
```

Nếu cộng lại tổng COD của đơn sau mỗi bản tin, bản E-GT-01 gửi lại có thể làm tăng sai doanh thu hộ. Nếu lấy 1.000.000 trừ 400.000 rồi kết luận người giao thiếu 600.000 đồng, hệ thống đã gộp tiền chưa có nghĩa vụ thu với tiền đã thu phải nộp. Cả hai cách đều sai đối tượng đối soát.

#### Cách giữ hồ sơ khi thiếu 20.000 đồng

Giữ nguyên giao thành công của K-01 và TH-01 là 420.000 đồng theo dữ kiện đã xác thực. Ghi NT-01 đúng số thực nhận 400.000 đồng, không sửa thành 420.000 đồng để đóng bảng kê. Mở CL-01 liên kết BK-COD-01, NT-01, TH-01 và người phụ trách kiểm tra.

Chênh lệch được theo dõi ở bước bàn giao tiền. Chưa đủ căn cứ để quy kết cá nhân làm thất thoát, tự khấu trừ lương hoặc đòi khách trả thêm. Nhân viên cần kiểm tra lại tiền đếm, các chứng từ nộp, khoản tiền có đang ghép nhầm tuyến và lời xác nhận của hai bên bàn giao.

Nếu sau đó có nộp bù 20.000 đồng, tạo chứng từ nộp bổ sung tham chiếu CL-01, không tạo thu COD mới ở khách và không sửa NT-01 mất dấu số đã nhận ban đầu. Nếu xác minh cho thấy một chứng từ gốc sai, thực hiện điều chỉnh được phê duyệt và giữ được lịch sử trước/sau. Không có bước nào trong hai nhánh đó được giả định là đã xảy ra ở 17:30.

Không đánh dấu đối soát “Đủ tiền” khi CL-01 còn mở. Cũng không kết luận người gửi đã được trả 420.000 đồng hoặc chỉ được trả 400.000 đồng: bài chưa cung cấp kỳ thanh toán, điều kiện quyết toán và chứng từ chuyển tiền. Báo cáo đúng là khoản thu ở khách đã ghi nhận 420.000 đồng, kho thực nhận 400.000 đồng, chênh lệch 20.000 đồng đang xử lý, chưa có xác nhận chuyển người gửi.

### Đáp án bài 3. Quyết định xử lý từng sự kiện đồng bộ

#### Xử lý lần lượt theo lúc máy chủ nhận

| Máy chủ nhận | Phân loại | Tác động trạng thái và COD | Dấu vết phải lưu |
|---|---|---|---|
| 11:10, E-GT-01 | Kết quả giao mới | Xác thực quan hệ K-01, LG-01, NV-G, BG-01 và POD-01; ghi nhận giao thành công K-01 và duy nhất TH-01 trị giá 420.000 đồng | Bản gốc, hai mốc thời gian, POD-01 và liên kết TH-01/PB-01 |
| 11:11, E-GT-01 gửi lại | Bản trùng cùng định danh và nội dung | Trả lại kết quả đã xử lý; không đổi trạng thái, không tăng số kiện, không thêm khoản thu, không phát lại thông báo giao thành công cho khách | Lượt nhận lại và tham chiếu bản đã xử lý; không tạo kết quả giao thứ hai |
| 11:12, E-TC-02 | Kết quả từ chối mới | Kết thúc LG-02 bằng từ chối; giữ trách nhiệm hàng ở NV-G cho đến khi có BG-02; không tạo khoản thu COD | Sự kiện, lý do và bằng chứng từ chối gắn K-02/LG-02 |
| 11:13, E-XT-01 | Sự kiện lịch sử hợp lệ đến muộn | Bổ sung mốc bắt đầu đi giao lúc 08:05 vào lịch sử K-01; không kéo trạng thái hiện tại từ giao thành công về đang giao, không tạo COD | Bản sự kiện, giờ phát sinh 08:05 và giờ nhận 11:13 để truy vết độ trễ |

Sự kiện xuất tuyến đến sau không được xóa một kết quả giao xảy ra sau nó ngoài thực tế. Tuy nhiên không nên “bỏ qua mọi sự kiện cũ”: E-XT-01 vẫn có giá trị giải thích đường đi và thời gian xử lý. Cần phân biệt **lưu lịch sử** với **thay đổi trạng thái hiện tại**.

Trong mô hình của bài, BG-01 đã xác nhận NV-G nhận K-01. Vì vậy, khi E-GT-01 đến lúc 11:10, hệ thống có đủ căn cứ về quyền giữ/giao kiện dù bản quét bắt đầu đi giao chưa đồng bộ. Không cần bắt nhân viên tạo một sự kiện xuất tuyến giả ở 11:09 để hợp thức hóa trình tự tiếp nhận.

Nếu một hệ thống bắt buộc có sự kiện tiền đề chưa nhận được, kết quả phải ở trạng thái chờ xác minh/hoàn thiện chuỗi, có việc theo dõi cụ thể. Không được lặng lẽ bỏ POD, tự suy tiền đã thu hoặc báo giao thành công khi điều kiện nghiệm thu chưa đủ. Cách xử lý phụ thuộc quy tắc đã chốt trước, không tùy ý từng ca.

#### Các thông tin tối thiểu để vận hành không bị lặp

Một bản ghi sự kiện cần xác định được mã sự kiện, loại sự kiện, mã kiện, mã lần giao nếu có, thời điểm phát sinh, thời điểm tiếp nhận, người/thiết bị ghi nhận, tham chiếu bàn giao và bằng chứng liên quan. Với kết quả giao có thu tiền, cần thêm phiên bản phân bổ, số tiền và phương thức thu.

Mã sự kiện phải giữ nguyên khi thiết bị gửi lại. Việc chống trùng cần dựa trên định danh ổn định, không dựa đơn thuần vào “cùng kiện trong cùng phút”. Hai lần quét cùng kiện có thể là hai thao tác khác nhau, còn một bản gửi lại có thể đến sau nhiều giờ.

Ngoài trùng mã sự kiện, cũng cần phát hiện trường hợp hai mã sự kiện khác nhau cùng tuyên bố hoàn tất một LG-01. Nếu chỉ kiểm tra mã bản tin, một thao tác bấm lại có thể sinh hai khoản COD. Kết quả thứ hai phải được đối chiếu với nghĩa vụ giao đã hoàn tất, không tự coi là một lần thu mới.

**Trường hợp xung đột:** E-GT-01 đã được tiếp nhận với 420.000 đồng nhưng bản dùng cùng mã đến sau lại ghi 400.000 đồng. Đây không phải trùng an toàn. Cần:

- Giữ nguyên bản đã tiếp nhận và dấu vết cả hai lần gửi.
- Gắn cờ xung đột, không sửa TH-01 hoặc số tiền trên POD-01 bằng quy tắc “bản đến sau thắng”.
- Chuyển kiểm tra có người chịu trách nhiệm, đối chiếu chứng từ thu ở khách và nhật ký thiết bị.
- Nếu thực sự cần sửa, dùng nghiệp vụ điều chỉnh có lý do, người phê duyệt, liên kết bản gốc và ảnh hưởng đối soát; không biến sửa dữ liệu thành một lần giao mới.

#### Khi thiết bị mất mạng

Ở 09:10, thiết bị có thể hiển thị “Đã ghi nhận tại thiết bị, chờ đồng bộ”. Trung tâm chưa thể khẳng định đã nhận kết quả chỉ vì người giao nhìn thấy thao tác thành công cục bộ. Sau 11:10, kết quả máy chủ và xác nhận đồng bộ phải giúp người giao biết không cần ghi thêm một lần giao nữa.

Cần bảo toàn sự kiện, mã định danh và bằng chứng khi gửi lại; thông tin nào chưa tải lên đủ phải hiện rõ. Không cho người giao đổi số tiền rồi gửi lại như thể đó vẫn là cùng một kết quả nguyên vẹn. Nếu máy chủ chưa xác thực được bằng chứng, không được thông báo chắc chắn cho các bộ phận sau rằng hồ sơ đã đủ điều kiện chốt.

Độ trễ dữ liệu làm chậm khả năng nhìn thấy của điều phối, không tự thay đổi thời điểm khách thực nhận hàng. Ngược lại, không tin mù quáng mọi giờ do thiết bị gửi: ngoài giả định đồng hồ hợp lệ của bài, dữ liệu thời gian bất thường cần được đưa vào kiểm tra, nhất là khi ảnh hưởng trách nhiệm giữ hàng và đối soát tiền.

### Đáp án bài 4. Quy tắc nghiệm thu và bàn giao cuối ca

#### Các ca nghiệm thu quan trọng

| Tình huống kiểm tra | Kết quả phải quan sát được | Không được xảy ra |
|---|---|---|
| Giao K-01 khi PB-01 cho phép giao từng kiện, đủ POD và thu 420.000 đồng | LG-01 kết thúc thành công; K-01 được tính một kiện đã giao; đơn hiển thị giao một phần; TH-01 liên kết đúng kiện | Đánh dấu K-02/K-03 đã giao; thu 1.000.000 đồng cho K-01 |
| Ghi từ chối K-02, không thu tiền | LG-02 có lý do từ chối, K-02 còn do NV-G giữ cho đến BG-02 | Hủy kết quả K-01; tạo khoản thu 280.000 đồng; tự nhận đã hoàn về người gửi |
| Tổng hợp khi K-03 không có lần giao | Hiển thị chưa giao/chờ tuyến và vị trí kho đúng | Tự sinh một lần giao thất bại hoặc lý do khách từ chối cho K-03 |
| Nhận lại cùng E-GT-01 và nội dung y hệt | Giữ một kết quả và một TH-01; có dấu vết tiếp nhận lại | Nhân đôi số tiền, số kiện hoặc thông báo giao thành công |
| Nhận E-XT-01 lúc 11:13 với giờ phát sinh 08:05 | Bổ sung lịch sử đúng thời điểm; K-01 vẫn giao thành công | Dùng giờ nhận bản tin để kéo K-01 về đang giao |
| Đồng bộ sau mất mạng | Chỉ rõ dữ liệu chờ đồng bộ và đã được máy chủ xác nhận; giữ mã và bằng chứng | Báo đã đồng bộ dù thiếu POD; bắt tạo kết quả giao giả để gửi lại |
| BG-02 chỉ chứa K-02 | Chuyển trách nhiệm giữ riêng K-02 về KH-A, giữ lý do từ chối và hàng chờ chỉ dẫn | Nhận lại K-01 đã ở khách; đưa cả đơn vào kho hoặc tự xuất hoàn |
| NT-01 thực nhận 400.000 đồng so với bảng kê 420.000 đồng | Lưu thực nhận 400.000 đồng, mở thiếu 20.000 đồng, đối soát chưa đóng | Đổi số thu ở khách, đổi kết quả giao hoặc chốt đủ tiền |
| E-GT-01 được gửi lại với số tiền khác | Gắn xung đột, giữ dữ liệu gốc và chuyển kiểm tra | Tự ghi đè 420.000 bằng 400.000 đồng |

Ví dụ một tiêu chí viết chi tiết để kiểm tra xuyên suốt:

```text
Cho trước:
- DH-310 có ba kiện, phân bổ PB-01 cho phép giao độc lập.
- BG-01 đã bàn giao K-01 và K-02 cho NV-G.
- E-GT-01/POD-01 xác nhận giao K-01, thu 420.000 đồng.

Khi:
- Máy chủ tiếp nhận E-GT-01, nhận lại cùng sự kiện một lần,
  rồi tiếp nhận E-TC-02 và sự kiện xuất tuyến E-XT-01 đến muộn.

Thì:
- K-01 vẫn giao thành công và có đúng một khoản TH-01 là 420.000 đồng.
- K-02 bị từ chối, chưa được coi là đã hoàn.
- K-03 vẫn chưa có lần giao.
- Tổng hợp vẫn là 1 kiện thành công, 1 kiện từ chối, 1 kiện chưa giao.
- Lịch sử giữ cả thời điểm phát sinh và tiếp nhận, truy được sự kiện gửi lại.
```

Các ca này phải quan sát được đồng thời ở màn hình điều phối, lịch sử kiện, bảng kê và hồ sơ đối soát. Một nhãn hiển thị đúng nhưng sổ COD phát sinh trùng vẫn là chưa đạt.

#### Bản bàn giao mẫu tại 17:30

> DH-310/VD-310 đang giao một phần: K-01 đã giao trong LG-01, POD-01 hợp lệ; K-02 bị từ chối trong LG-02 và đã nhận lại kho KH-A theo BG-02, chờ người gửi quyết định giao lại hoặc hoàn; K-03 vẫn tại ô chờ tuyến KH-A, chưa có lần giao. Chưa có kiện nào hoàn về người gửi. Điều phối tiếp tục bố trí K-03 và theo dõi chỉ dẫn cho K-02, không giao lại hoặc xuất hoàn khi chưa đủ căn cứ.
>
> BK-COD-01 phải nộp 420.000 đồng từ duy nhất TH-01 của K-01. Kho nhận thực tế 400.000 đồng theo NT-01; CL-01 đang mở thiếu 20.000 đồng, chuyển phụ trách đối soát kiểm tra chứng từ và kiểm đếm. Không thu thêm từ khách, không sửa TH-01 hoặc hủy giao K-01 để khớp tiền. Chưa có xác nhận chuyển COD cho người gửi.

Bản bàn giao đạt yêu cầu khi ca sau biết **hàng ở đâu, ai chịu trách nhiệm, kết quả nào đã xác thực và việc gì chưa được phép coi là xong**. Với giao một phần, đó là cơ sở để không bỏ quên kiện còn lại, không hoàn nhầm kiện và không đòi sai tiền.

#### Ba lựa chọn thiết kế và lý do

1. **Tách kết quả giao khỏi bên giữ hàng và chỉ dẫn tiếp theo.** BG-02 chuyển trách nhiệm K-02 về kho nhưng không xóa lịch sử từ chối LG-02. Nhờ đó điều phối không xuất hoàn khi chưa được phê duyệt và không tạo giao thất bại cho K-03 còn tại kho.
2. **Giữ định danh sự kiện và kiểm tra cả nghĩa vụ giao.** E-GT-01 gửi lại nguyên vẹn chỉ nhận lại xác nhận xử lý cũ; hai mã khác nhau cùng tuyên bố hoàn tất LG-01 cũng phải được đối chiếu. Cách này bảo vệ cả số kiện thành công, khoản COD và thông báo khỏi bị nhân đôi.
3. **Đối soát tiền theo từng bước có chứng từ.** TH-01 ghi số khách trả, NT-01 ghi số kho thực nhận, CL-01 giữ phần thiếu. Vì thiếu 20.000 đồng chưa được giải quyết, hồ sơ tiền còn mở dù K-01 vẫn giao thành công; không dùng điều chỉnh ngầm để làm cho hàng và tiền cùng hiện “xong”.

**Nhánh ngoại lệ đã được xử lý trong mẫu:** bản E-GT-01 khác số tiền bị giữ để xác minh thay vì ghi đè; E-XT-01 đến muộn bổ sung lịch sử thay vì kéo lùi trạng thái; thiếu 20.000 đồng mở CL-01 thay vì thu lại từ khách. Chỉ khi có chứng từ điều chỉnh hoặc nộp bổ sung được phê duyệt mới cập nhật tiếp, và các bước tương lai đó không nằm trong kết quả 17:30.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng POD-01 để đánh dấu cả đơn ba kiện giao thành công | Gắn bằng chứng ở cấp đơn thay vì đúng phạm vi kiện; K-02 và K-03 biến mất khỏi việc đang chờ | Chỉ xác nhận K-01/LG-01 theo POD-01; tổng hợp đơn là một thành công, một từ chối, một chưa giao |
| Ghi K-02 “đã hoàn người gửi” ngay khi khách từ chối | Nhầm kết quả lần giao với chuyển trách nhiệm; có thể đóng hồ sơ trong khi hàng còn ở NV-G | Giữ từ chối LG-02; cập nhật bên giữ sang KH-A bằng BG-02; chờ chỉ dẫn và chứng từ hoàn riêng |
| Tự tạo lần giao thất bại cho K-03 để đủ ba dòng kết quả | Ép mọi kiện phải có lần giao; làm sai tỷ lệ giao thất bại và lý do khách từ chối | Ghi “chưa có lần giao”, giữ tại KH-A theo KT-03; chỉ tạo lần giao khi có sự kiện thực tế |
| Cộng thêm 420.000 đồng khi E-GT-01 gửi lại hoặc dùng mã khác cho cùng LG-01 | Chỉ đếm bản tin, không đối chiếu sự kiện và nghĩa vụ giao; nhân đôi COD hoặc thông báo | Với bản gửi lại nguyên vẹn, trả kết quả xử lý cũ; với mã khác cùng LG-01, kiểm tra trùng nghiệp vụ trước khi tạo khoản thu |
| Đưa K-01 về “đang giao” khi nhận E-XT-01 sau POD | Dùng thời điểm tiếp nhận làm thứ tự thực tế; điều phối có thể giao lại kiện đã ở khách | Lưu cả giờ phát sinh và nhận; E-XT-01 chỉ bổ sung lịch sử 08:05, giữ kết quả giao 09:10 đã xác thực |
| Sửa TH-01 từ 420.000 thành 400.000 đồng hoặc chấp nhận bản trùng mã đổi tiền | Cho bản đến sau hoặc số nộp kho thắng chứng từ khách; mất dấu vết thu và che chênh lệch | Giữ TH-01 và POD-01 gốc, NT-01 là 400.000 đồng; mở CL-01 thiếu 20.000 đồng, chuyển xung đột sang xác minh |
| Tính NV-G thiếu 600.000 đồng bằng 1.000.000 trừ 400.000 | Trộn COD chưa thu của K-02/K-03 với nghĩa vụ nộp tiền đã thu; đòi sai khách hoặc quy trách nhiệm sai | Đối chiếu BK-COD-01 420.000 đồng với NT-01 400.000 đồng: thiếu 20.000 đồng; theo dõi riêng 580.000 đồng phân bổ chưa phát sinh thu |

## Câu hỏi tự kiểm tra

1. Vì sao vận đơn VD-310 không thể thay thế mã kiện trong bằng chứng giao một phần?
2. Một lần giao đã kết thúc bằng từ chối có làm cho hồ sơ xử lý kiện cũng kết thúc không? Vì sao?
3. “Đã ghi nhận tại thiết bị” và “máy chủ đã xác nhận” khác nhau thế nào khi người giao mất mạng?
4. Vì sao chỉ dùng mã sự kiện để chống trùng vẫn có thể tạo hai khoản thu cho một lần giao?
5. Khi nào được dùng một sự kiện đến muộn để thay đổi trạng thái hiện tại thay vì chỉ bổ sung lịch sử?
6. Vì sao kho đã nhận đủ tiền theo bảng kê cũng chưa đủ để kết luận người gửi đã nhận COD?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **VD-310 nhóm ba kiện, còn bằng chứng có phạm vi từng kiện.** POD-01 chỉ chứng minh K-01 trong LG-01; dùng vận đơn làm bằng chứng cho tất cả sẽ làm sai kết quả của K-02/K-03. Mã vận đơn cần liên kết với mã kiện và lần giao, không thay thế chúng.
2. **Không.** Lần giao có thể đã kết thúc, nhưng hàng vẫn cần quản lý bên giữ và quyết định tiếp theo. K-02 còn phải chờ chỉ dẫn sau khi nhận lại kho; chưa có bằng chứng hoàn về người gửi.
3. **Trạng thái cục bộ chỉ xác nhận thiết bị đã lưu thao tác.** Máy chủ có thể chưa nhận hoặc chưa xác thực đủ POD. Cần hiển thị rõ phần chờ đồng bộ và xác nhận sau xử lý để người giao không bấm tạo một kết quả giao mới.
4. **Hai mã khác nhau có thể cùng chỉ một nghĩa vụ giao đã hoàn tất.** Vì vậy cần kiểm tra cả kiện, lần giao và kết quả đã chấp nhận trước khi ghi khoản thu, thay vì coi mỗi mã mới là một lần giao/thu mới.
5. **Chỉ khi sự kiện hợp lệ theo quy tắc nghiệp vụ và chuỗi bằng chứng thực sự cho phép cập nhật.** Không quyết định bằng giờ nhận đơn thuần. E-XT-01 phát sinh trước kết quả giao chỉ bổ sung lịch sử; một điều chỉnh kết quả phải theo quy trình được phê duyệt và giữ dấu vết, không dựa vào việc nó đến sau.
6. **Nộp tiền tại kho và chuyển tiền cho người gửi là hai bước có chứng từ khác nhau.** Phải có điều kiện quyết toán và xác nhận chuyển tiền tương ứng mới kết luận đã trả người gửi. Riêng đề này còn thiếu 20.000 đồng ở lượt nộp và không có chứng từ chuyển người gửi.

</details>

## Checklist nghiệm thu

- [ ] Liên kết DH-310, VD-310, ba mã kiện và hai lần giao đúng; K-03 không có lần giao được tạo thêm.
- [ ] Giao độc lập được kiểm tra theo PB-01 đã khóa trước xuất tuyến; không thu tổng COD của đơn cho K-01.
- [ ] K-01 có POD-01, LG-01 và duy nhất một TH-01 trị giá 420.000 đồng; không dùng POD này cho kiện khác.
- [ ] K-02 giữ kết quả từ chối LG-02, chuyển bên giữ từ NV-G sang KH-A đúng BG-02 và còn chờ chỉ dẫn.
- [ ] K-03 vẫn tại KH-A theo KT-03; tổng hợp đúng một thành công, một từ chối, một chưa giao, không kiện nào đã hoàn người gửi.
- [ ] Gửi lại cùng E-GT-01 nguyên vẹn không tăng số kiện, COD hoặc thông báo; hai mã khác nhau cùng hoàn tất LG-01 cũng được kiểm tra trùng nghiệp vụ.
- [ ] Bản trùng mã khác nội dung được giữ để xác minh, không tự ghi đè số tiền hoặc bằng chứng gốc.
- [ ] E-XT-01 đến muộn được xếp vào lịch sử theo giờ phát sinh; K-01 không quay lại trạng thái đang giao.
- [ ] Thiết bị phân biệt chờ đồng bộ và đã được máy chủ xác nhận; bằng chứng chưa đủ không được báo hồ sơ đã đủ để chốt.
- [ ] BK-COD-01 phải nộp 420.000 đồng, NT-01 thực nhận 400.000 đồng, CL-01 thiếu 20.000 đồng còn mở; 580.000 đồng chưa thu được theo dõi riêng.
- [ ] Không sửa số thu ở khách, thu thêm khách, tự quy kết thiếu tiền hoặc kết luận đã trả người gửi khi chưa có chứng từ tương ứng.
- [ ] Bản bàn giao nêu rõ vị trí, bên giữ, chứng từ và việc đang chờ; các ca nghiệm thu được đối chiếu đồng thời ở điều phối, lịch sử kiện và sổ COD.

## Tài liệu tham khảo

Các nguồn dưới đây là khung tra cứu định danh và sự kiện logistics, không phải căn cứ suy ra chính sách giao từng kiện hoặc COD của DH-310. Các điều kiện PB-01, số tiền và trình tự xử lý trong bài là chính sách giả lập đã nêu; khi triển khai phải được doanh nghiệp xác nhận riêng. Với nguồn dẫn về cổng chính thức, tra theo đúng tên tài liệu được ghi.

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): tra cấu trúc ghi nhận và trao đổi sự kiện chuỗi cung ứng, liên kết đối tượng với thời điểm và bối cảnh nghiệp vụ; hữu ích khi rà nhật ký phát sinh so với lúc tiếp nhận.
2. [GS1 — Core Business Vocabulary (CBV), tại cổng Standards](https://www.gs1.org/standards): tra từ vựng chuẩn về bước nghiệp vụ và tình trạng đối tượng khi thiết kế cách diễn giải sự kiện bàn giao, giao nhận và trả hàng; không xem từ vựng chuẩn là chính sách tự động đóng đơn.
3. [GS1 — General Specifications, tại cổng GS1](https://www.gs1.org/): tra định danh đơn vị logistics bằng SSCC để đối chiếu nguyên tắc nhận diện riêng từng kiện/đơn vị được quét và bàn giao; các mã K-01 đến K-03 trong bài chỉ là mã giả lập, không tuyên bố là SSCC hợp chuẩn.

