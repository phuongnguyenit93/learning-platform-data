# Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao

> **Trọng tâm bài học:** Phân biệt yêu cầu thương mại, đơn vị vật lý, phạm vi dịch vụ vận chuyển và lượt thực hiện giao để biết một kết quả đang xác nhận phần hàng nào. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái và ghi nhận tiền cho đúng đối tượng, phạm vi và bằng chứng; một mã quét, một POD hoặc một bản tin gửi lại không được tự đại diện cho toàn bộ đơn.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao bằng đối tượng được quản lý và bằng chứng tương ứng.
- Mô tả quan hệ từ dòng hàng đến kiện, vận đơn và kết quả từng lần giao mà không áp đặt quan hệ một-một.
- Kiểm chứng phạm vi của một POD hoặc một xác nhận nhận giữ trước khi tổng hợp kết quả giao một phần.
- Xử lý quét trùng, bản tin gửi lại và sự kiện đến muộn mà không tạo thêm kiện, lần giao hoặc khoản thu.
- Tính riêng COD kế hoạch, tiền đã thu và chênh lệch nộp từ nhật ký giao nhận cùng bảng kê có căn cứ.

## Bối cảnh và phạm vi bài học

Một khách mua năm sản phẩm có thể nhận ba kiện trong hai lần giao. Đơn vị vận chuyển có thể quản lý ba kiện đó bằng một vận đơn, trong khi người bán theo dõi một đơn hàng duy nhất. Nếu hệ thống dùng một mã và một trạng thái cho cả bốn đối tượng, chỉ một lần quét hoặc một chữ ký cũng có thể làm đóng nhầm phần hàng chưa giao, tạo thu hộ trùng hoặc làm mất lịch sử giao lại.

Bài học làm rõ ranh giới giữa **cam kết hàng hóa**, **đơn vị vật lý**, **hồ sơ dịch vụ vận chuyển** và **một lần thực hiện giao**. Mục đích là đọc đúng diễn biến kho và giao nhận, xác định phạm vi của bằng chứng, rồi tổng hợp kết quả mà không đánh đồng hàng đã giao với tiền đã đối soát.

## 1. Quy ước phạm vi: cùng một tên gọi có thể che giấu các mô hình khác nhau

Trong bài này:

- **Đơn hàng** là yêu cầu thương mại có các dòng hàng và số lượng cần thực hiện. Nếu hệ thống có cả đơn bán hàng, yêu cầu xuất kho và lệnh vận chuyển, phải gọi rõ từng loại thay vì dùng chung chữ “đơn”.
- **Kiện hàng** là đơn vị đóng gói vật lý được nhận diện riêng để lưu giữ, bàn giao và theo dõi. Kiện có thể chứa nhiều sản phẩm; số kiện không bằng số sản phẩm.
- **Vận đơn** được dùng theo nghĩa hồ sơ nghiệp vụ vận chuyển của dịch vụ đang xét: liên kết bên gửi, bên nhận, phạm vi kiện, điều kiện dịch vụ và mã theo dõi liên quan. Không suy từ quy ước này sang chức năng pháp lý của mọi chứng từ vận tải biển, hàng không hay đa phương thức.
- **Lần giao** là một lượt thực hiện giao có phạm vi, người thực hiện, thời điểm và kết quả riêng theo chính sách dịch vụ. Một lần giao có thể bao gồm nhiều kiện; một kiện có thể trải qua nhiều lần giao.

Trong bài, COD là khoản tiền hàng được dịch vụ thu hộ từ người nhận theo số tiền và phạm vi đã được phê duyệt.

Các mã và quy tắc trong ví dụ là dữ liệu học tập của một mạng giao nhận nội địa giả định. Không mặc định mọi hãng cho phép giao tách, mọi vận đơn chỉ có một kiện hoặc mọi cuộc gọi cho người nhận đều được tính là một lần giao.

Điều đầu tiên cần chốt với đơn vị vận hành là: **đối tượng nào được cấp mã, cấp ở thời điểm nào, và một kết quả đang áp dụng cho phạm vi nào?**

## 2. Bảng đối chiếu bốn đối tượng

| Đối tượng | Trả lời câu hỏi gì? | Thông tin cốt lõi | Bằng chứng thường liên quan | Không được suy ra chỉ từ đối tượng này |
|---|---|---|---|---|
| Đơn hàng | Khách yêu cầu mua hoặc nhận những dòng hàng nào, số lượng bao nhiêu? | Bên đặt, dòng hàng, số lượng, địa chỉ yêu cầu, điều kiện thực hiện | Xác nhận đơn, thay đổi đơn, phân bổ thực hiện | Đã có hàng vật lý được hãng vận chuyển nhận |
| Kiện hàng | Đơn vị vật lý nào đang ở đâu, ai đang giữ, chứa phần hàng nào? | Mã kiện, nội dung liên kết, đặc tính đóng gói, tình trạng, bên giữ | Kiểm đếm, quét mã, xác nhận tiếp nhận, biên bản sai lệch | Đã giao đủ toàn bộ đơn hàng hoặc vận đơn |
| Vận đơn | Phần vận chuyển nào đang được tổ chức theo điều kiện dịch vụ nào? | Mã hồ sơ, bên gửi/nhận, tập kiện, điểm đầu/cuối, COD theo thỏa thuận | Chấp nhận dịch vụ, bảng kê bàn giao, hành trình, kết quả giao | Nhãn đã in nghĩa là đã lấy hàng; một kiện giao nghĩa là cả vận đơn giao xong |
| Lần giao | Trong lượt thực hiện này đã thử giao kiện nào, cho ai, kết quả ra sao? | Mã lần giao, người thực hiện, phạm vi kiện, mốc thực hiện, kết quả từng kiện | Nhật ký thực hiện, lý do thất bại, bằng chứng giao hàng, khoản thu thực tế | Mọi lần quét đều là một lần giao mới; kết thúc lượt giao nghĩa là mọi kiện thành công |

Một màn hình có thể hiển thị cả bốn mã trên cùng một dòng. Điều đó giúp người dùng tra cứu, không làm bốn đối tượng trở thành một thực thể.

**Ví dụ đọc một thông báo:** “VD-2406 đã giao” chưa đủ để nghiệm thu. Cần biết vận đơn gồm kiện nào, kiện nào có bằng chứng, thông báo là kết quả của một kiện hay kết quả tổng hợp, và còn phần hàng hoặc nghĩa vụ tiền nào đang mở.

## 3. Đơn hàng: phạm vi cam kết nằm ở dòng hàng và số lượng

Đơn hàng được hình thành trước khi toàn bộ kiện hàng được đóng gói. Một dòng đặt ba sản phẩm có thể được đóng vào hai kiện, xuất từ hai kho hoặc thực hiện vào các ngày khác nhau. Bản thân mã đơn không chỉ ra vị trí vật lý của từng phần hàng.

Ví dụ đơn `DH-2406` gồm:

| Dòng hàng | Số lượng đặt | Đơn vị tính | Giá trị dùng trong ví dụ |
|---|---:|---|---:|
| `L-01`, sản phẩm A | 3 | chiếc | 200.000 đồng/chiếc |
| `L-02`, sản phẩm B | 2 | chiếc | 150.000 đồng/chiếc |
| **Tổng** | **5** | **chiếc** | **900.000 đồng** |

Năm chiếc có thể được đóng thành ba kiện. Nếu chỉ lưu `order_id` trên một bản quét, người xử lý không biết bản quét đó xác nhận nhận hai chiếc A hay cả năm chiếc.

Cần giữ mối liên hệ ở mức đủ chi tiết:

- Mỗi phần thực hiện chỉ rõ dòng hàng, số lượng, kho xuất và kiện chứa khi đã xác định.
- Số lượng đã giao phải được tính từ phần hàng có kết quả chấp nhận phù hợp, không lấy số bản ghi quét làm số lượng giao.
- Hủy phần chưa xuất không tự hủy được kiện đã rời kho. Phần hàng đang vận chuyển cần luồng ngăn giao, đổi chỉ dẫn hoặc hoàn phù hợp.
- Hàng hoàn phải liên kết về phần đã xuất. Quyết định hoàn tiền hay điều chỉnh thương mại không được tự suy ra chỉ vì kho đã nhận kiện hoàn.

Trong vận hành, nên phân biệt **chưa phân bổ**, **đã chuẩn bị**, **đã bàn giao vận chuyển**, **đã giao một phần**, **có phần hoàn**. Tên trạng thái tổng cụ thể do doanh nghiệp chốt; các lượng thành phần và căn cứ không được mất đi chỉ vì màn hình cần một nhãn ngắn.

## 4. Kiện hàng: đối tượng vật lý cần theo dõi qua bàn giao

Kiện là thứ nhân viên kho kiểm đếm và bên nhận tiếp nhận. Mã kiện trả lời “đang nói đến đơn vị vật lý nào”, không chỉ “đang phục vụ đơn nào”. Cần xác định miền duy nhất của mã: toàn mạng, theo hãng, theo chủ hàng hay theo một thời hạn nghiệp vụ.

### Mã kiện không đồng nghĩa mọi loại mã in trên nhãn

Một nhãn có thể mang mã vận đơn, mã kiện và mã tuyến cùng lúc. Khi người vận hành quét một mã, hệ thống phải biết mã đó đại diện cho đối tượng nào. Không được lấy chuỗi in lớn nhất làm định danh kiện nếu chuỗi ấy được dùng chung cho nhiều kiện trong cùng vận đơn.

GS1 phân biệt định danh đơn vị logistics với các nhóm phục vụ vận chuyển. [Khái niệm đơn vị logistics của GS1](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-) là nguồn đối chiếu hữu ích cho ranh giới vật lý này. Các mã `K-A`, `K-B` trong bài là mã nội bộ giả định, không phải ví dụ mã SSCC hợp lệ.

### Nội dung kiện và lịch sử thay đổi cần truy được

| Tình huống | Cách xử lý ranh giới đối tượng |
|---|---|
| In lại nhãn bị mờ, vật lý kiện và định danh không đổi | Ghi nhận in lại; không đếm thêm một kiện chỉ vì có thêm nhãn |
| Quét cùng kiện hai lần ở cửa nhận | Kiểm tra lần đọc và phạm vi bàn giao; không tăng số kiện thực nhận lên hai |
| Chia một kiện thành hai đơn vị đóng gói mới được theo dõi độc lập | Áp dụng quy tắc cấp mã mới và liên kết kiện nguồn với các kiện kết quả; giữ lịch sử trước chia |
| Đặt nhiều kiện vào túi hoặc pallet để trung chuyển | Lưu quan hệ chứa và hiệu lực của quan hệ; mã túi/pallet không tự thay thế mã kiện con |
| Đóng thêm băng keo hoặc sửa nhãn nhưng chưa thay đổi đơn vị theo dõi | Làm theo quy tắc nhận diện đã thống nhất; không mặc định mọi thao tác đóng gói đều tạo kiện mới |

Khi nhận một túi niêm phong, bằng chứng có thể chỉ xác nhận nhận túi theo điều kiện niêm phong, chưa phải kiểm đếm độc lập từng kiện con. Yêu cầu phải ghi rõ **mức xác nhận** và cách mở sai lệch nếu danh sách kiện bên trong không khớp.

## 5. Vận đơn: hồ sơ tổ chức vận chuyển, không phải chính kiện hàng

Vận đơn gắn phạm vi hàng được nhận vận chuyển với dịch vụ cụ thể. Việc tạo hồ sơ, chấp nhận yêu cầu, in nhãn, lấy hàng thực tế và xác nhận giao là các mốc khác nhau.

Ví dụ, `VD-2406` được tạo lúc 08:00 nhưng kho chỉ bàn giao ba kiện lúc 10:00. Trong hai giờ đó, có hồ sơ và có kế hoạch, chưa có căn cứ nói ba kiện đang thuộc bên vận chuyển giữ. Nếu yêu cầu bị hủy lúc 09:00, cần biết đã hủy hồ sơ trước lấy; nếu lúc 11:00 mới yêu cầu hủy, phải xử lý hàng đã ở trên mạng.

Các quan hệ không nên khóa cứng theo cách bố trí màn hình hiện tại:

- **Một đơn có thể có nhiều vận đơn:** chia kho xuất, chia đợt sẵn hàng hoặc chia phương án vận chuyển.
- **Một vận đơn có thể gồm nhiều kiện:** mỗi kiện cần được nhận diện nếu phải theo dõi riêng.
- **Một hồ sơ vận chuyển có thể gom phần hàng của nhiều đơn khi dịch vụ cho phép:** phải giữ liên kết về từng đơn/dòng, không chỉ một ô `order_id`. Không bật khả năng này nếu dịch vụ thực tế cấm gom.
- **Chặng hoặc đối tác khác có thể dùng mã vận chuyển khác:** lưu ánh xạ mã theo hệ thống và phạm vi, không ghi đè mã cũ rồi làm đứt lịch sử.

GS1 dùng các khái niệm riêng cho nhóm logistics theo mục đích thương mại và vận chuyển. [GS1 Glossary](https://ref.gs1.org/glossary/) giúp đối chiếu thuật ngữ shipment, consignment và logistic unit. Không ánh xạ máy móc “đơn hàng = shipment”, “vận đơn = GINC” nếu chưa xác minh cách doanh nghiệp và đối tác sử dụng chúng.

Một trạng thái “đã giao” ở cấp vận đơn nên được tạo theo một quy tắc tổng hợp có phiên bản hoặc căn cứ rõ ràng. Với dịch vụ yêu cầu giao đủ ba kiện, hai kiện đã giao và một kiện chờ không đạt điều kiện giao đủ. Với dịch vụ cho phép kết quả hỗn hợp, hệ thống có thể đóng quá trình vận chuyển sau khi phần còn lại đã hoàn, nhưng vẫn phải thể hiện **hai kiện giao, một kiện hoàn**, không đổi thành “giao đủ”.

## 6. Lần giao: một lượt thực hiện có kết quả theo từng kiện

Lần giao giúp giữ lịch sử nhân viên đã thực hiện điều gì. Cần phân biệt các mốc:

1. Lập kế hoạch hoặc phân công giao.
2. Xác nhận nhận kiện để đi giao.
3. Thực hiện thao tác tiếp cận và giao theo dịch vụ.
4. Ghi kết quả cùng bằng chứng, lý do và khoản thu nếu có.
5. Kết thúc lượt thực hiện hoặc xử lý hủy lượt chưa thực hiện.

Doanh nghiệp cần quyết định rõ thời điểm cấp mã và tiêu chí **tính là một lần giao đã thực hiện**. Có nơi cấp mã ngay khi lập kế hoạch; khi đó chỉ đếm các bản ghi đủ điều kiện thực hiện, không đếm mọi bản ghi đã cấp mã. Một cuộc gọi hẹn trước, một lần mất sóng hoặc một lần tải lại ảnh không tự trở thành lượt giao mới.

### Một lần giao có thể có kết quả hỗn hợp

Giả sử `LG-01` bao gồm ba kiện của cùng người nhận. Kết quả có thể là:

| Kiện trong lần giao | Kết quả của riêng kiện | Bằng chứng hoặc lý do | Hành động tiếp theo |
|---|---|---|---|
| `K-A` | Người nhận chấp nhận | POD chỉ rõ `K-A` và số tiền thực thu | Giữ kết quả giao; theo dõi nộp COD |
| `K-B` | Từ chối vì vỏ hộp móp | Lý do, ảnh tình trạng, bên tiếp tục giữ | Chờ quyết định xử lý hoặc hoàn |
| `K-C` | Người nhận hẹn nhận vào hôm sau | Ghi nhận hẹn lại theo chính sách | Đưa vào phạm vi lượt giao tiếp theo |

`LG-01` đã kết thúc lượt thực hiện, nhưng không phải cả ba kiện đều giao thành công. `LG-02` chỉ cần mang `K-C`; không đưa `K-A` vào như chưa giao và không buộc tạo lần giao mới cho `K-B` nếu kiện này đi hoàn theo chỉ dẫn được chấp nhận.

**Bằng chứng giao hàng (POD)** phải chỉ rõ phạm vi: ai xác nhận, kiện nào, kết quả gì, lúc nào và gắn với lần giao nào. Một POD có thể chứa nhiều kiện nếu dịch vụ và chứng từ hỗ trợ, nhưng không được dùng một chữ ký không rõ phạm vi để tự đánh dấu mọi kiện của đơn đã nhận.

## 7. Nối bốn đối tượng bằng quan hệ, không bằng việc dùng chung một mã

Sơ đồ dưới đây biểu diễn phạm vi của ví dụ một đơn, một vận đơn, ba kiện. Nó không khẳng định quan hệ một-một cho mọi mạng vận hành.

```mermaid
flowchart TD
    DH["Đơn DH-2406: năm chiếc"] --> L1["Dòng L-01: ba chiếc A"]
    DH --> L2["Dòng L-02: hai chiếc B"]
    L1 --> KA["Kiện K-A: hai chiếc A"]
    L1 --> KB["Kiện K-B: một chiếc A"]
    L2 --> KC["Kiện K-C: hai chiếc B"]
    VD["Vận đơn VD-2406: ba kiện"] --> KA
    VD --> KB
    VD --> KC
    LG1["Lần LG-01: phạm vi A, B, C"] --> KA
    LG1 --> KB
    LG1 --> KC
    LG2["Lần LG-02: chỉ phạm vi C"] --> KC
    LG1 --> POD1["POD-01: chấp nhận K-A"]
    LG2 --> POD2["POD-02: chấp nhận K-C"]
```

Một mô hình dữ liệu nghiệp vụ tối thiểu cần diễn đạt được các liên kết sau, dù tên bảng hoặc cấu trúc lưu trữ khác nhau:

| Liên kết | Nội dung bắt buộc thể hiện | Câu hỏi kiểm chứng |
|---|---|---|
| Đơn → dòng hàng | Sản phẩm, số lượng và đơn vị tính | Ba chiếc A khác ba kiện A như thế nào? |
| Dòng hàng → phần hàng trong kiện | Kiện, dòng nguồn và số lượng được đóng | Đã giao `K-A` thì hoàn thành bao nhiêu của `L-01`? |
| Vận đơn → phạm vi kiện | Tập kiện có hiệu lực, quan hệ thay đổi nếu có | Vận đơn đang bao gồm đúng những kiện nào ở mốc xét? |
| Lần giao → kết quả từng kiện | Kiện dự kiến, kiện thực mang, kết quả, lý do, POD | Một lượt giao hỗn hợp có bị ép thành một giá trị thành công/thất bại không? |
| Khoản thu → căn cứ thu | Mã giao dịch, kiện/lần giao hoặc phân bổ tương ứng, bên thu, số tiền | Khoản 400.000 đồng thuộc phần đã được nhận nào? |
| Bàn giao → bên giữ tiếp theo | Kiện/phạm vi, bên giao, bên nhận, điều kiện chấp nhận | Có bằng chứng nào chuyển trách nhiệm giữ `K-B` không? |

Không cần đưa mọi thao tác vào một bảng trạng thái duy nhất. Điều quan trọng là truy được từ dòng hàng đến kiện, từ kiện đến hành trình và lần giao, từ kết quả giao đến bằng chứng và khoản thu tương ứng.

## 8. Nhật ký quét: phân biệt sự kiện với đối tượng và kết quả nghiệp vụ

Một bản quét là một quan sát hoặc thao tác được ghi nhận. Nó có thể đọc mã kiện, mã vận đơn hoặc mã túi. Trước khi cho phép chuyển trạng thái, phải giải được **loại đối tượng + định danh trong miền tương ứng + mục đích thao tác**.

Một nhật ký cần đủ dữ liệu để kiểm tra:

| Nhóm dữ liệu | Ví dụ | Tác dụng nghiệp vụ |
|---|---|---|
| Định danh sự kiện và nguồn | `EV-103`, thiết bị `TB-07`, đơn vị nguồn | Nhận biết bản gửi lại cùng sự kiện và truy nguồn |
| Đối tượng | Loại `PARCEL`, mã `K-A` | Không lấy mã vận đơn làm mã kiện |
| Ngữ cảnh | Nhận vào kho, xuất chuyến, xác nhận giao; mã bàn giao/lần giao khi liên quan | Một lần đọc mã không được áp dụng như mọi loại nghiệp vụ |
| Thời điểm | Thời điểm phát sinh, thời điểm máy chủ tiếp nhận, độ tin cậy khi cần | Dữ liệu đến sau không mặc định là diễn biến mới hơn |
| Chủ thể và địa điểm | Bên thực hiện, điểm đọc, bên nhận giữ nếu có | Kiểm tra người thực hiện có đúng vai trò/phạm vi |
| Căn cứ | POD, kết quả kiểm đếm, bảng kê hoặc lý do | Xác minh điều kiện thay đổi kết quả đã đủ chưa |

GS1 mô tả dữ liệu sự kiện và trạng thái trong [GS1 System Architecture](https://ref.gs1.org/architecture/system-architecture/). Bài học dùng các trường minh họa để đặt yêu cầu vận hành, không khẳng định đó là một gói tin EPCIS hoàn chỉnh hoặc schema bắt buộc.

### Ba trường hợp phải xử lý khác nhau

- **Gửi lại cùng một sự kiện:** thiết bị mất mạng rồi gửi lại `EV-103` đã được nhận. Cùng mã nguồn/sự kiện và cùng nội dung hợp lệ phải có một hiệu lực nghiệp vụ, không phát sinh thêm kiện, lần giao hay khoản thu.
- **Hai lần đọc vật lý khác nhau:** `EV-103` và `EV-104` cùng đọc `K-A`. Có thể là quét lại thực sự, không phải bản tin trùng. Giữ dấu vết phù hợp, nhưng vẫn chỉ có một kiện `K-A`; kết quả nhận đủ phải theo tập kiện và quy tắc bàn giao.
- **Sự kiện đến sai thứ tự:** kết quả giao `K-A` đã có bằng chứng hợp lệ, sau đó bản ghi “xuất giao” cũ mới đồng bộ. Bổ sung lịch sử hoặc mở xác minh theo quy tắc; không ghi lùi `K-A` thành chưa giao chỉ vì máy chủ vừa nhận bản cũ.

Nếu cùng mã sự kiện nhưng nội dung khác nhau, không chọn đại bản cuối. Cần giữ dấu vết, phát hiện xung đột và đưa vào xử lý có chủ thể. Thời điểm trên thiết bị cũng không phải chứng cứ tuyệt đối nếu đồng hồ sai hoặc thiếu quan hệ nghiệp vụ hỗ trợ.

## 9. Ví dụ hoàn chỉnh: ba kiện, hai lần giao và một phần hoàn

### 9.1. Dữ kiện và chính sách được chốt

Dùng đơn `DH-2406` của mục 3. Kho đóng gói như sau:

| Kiện | Nội dung | Vận đơn | COD phân bổ đã được phê duyệt |
|---|---|---|---:|
| `K-A` | Hai chiếc A của `L-01` | `VD-2406` | 400.000 đồng |
| `K-B` | Một chiếc A của `L-01` | `VD-2406` | 200.000 đồng |
| `K-C` | Hai chiếc B của `L-02` | `VD-2406` | 300.000 đồng |
| **Tổng** | **Năm chiếc, ba kiện** | **Một vận đơn** | **900.000 đồng** |

Dịch vụ giả định cho phép nhận từng kiện nguyên vẹn, không mở kiện để chọn sản phẩm, và chỉ thu COD của kiện được nhận. Phí vận chuyển do chủ hàng trả riêng; không trừ phí vào các khoản tiền trong ví dụ. Bên giữ hàng thay đổi khi có xác nhận tiếp nhận theo quy tắc bàn giao. Hoàn hàng phải được chủ hàng chấp thuận và có xác nhận nhận hoàn; chỉ tạo yêu cầu hoàn chưa kết thúc hành trình kiện.

### 9.2. Diễn biến và bằng chứng

| Mốc | Sự việc | Kết quả được ghi | Điều chưa được kết luận |
|---|---|---|---|
| Ngày 1, trước lấy | Tạo `VD-2406`, in ba nhãn kiện | Hồ sơ dịch vụ và bộ định danh đã sẵn sàng | Hãng đã nhận ba kiện |
| Ngày 1, lấy tại kho | Kho và bên lấy xác nhận đủ `K-A`, `K-B`, `K-C` theo `BG-01` | Ba kiện đã được bên lấy tiếp nhận | Người nhận cuối đã nhận hàng |
| Ngày 1, qua mạng | Các điểm trung chuyển xác nhận phạm vi thực nhận và bàn giao tiếp | Theo dõi bên đang giữ từng kiện | Quét một vận đơn là đã nhận đủ ba kiện nếu chưa có căn cứ phạm vi |
| Ngày 2, `LG-01` | Nhân viên mang cả ba kiện; người nhận nhận `K-A`, từ chối `K-B` do vỏ hộp móp, hẹn nhận `K-C` vào hôm sau | `K-A` giao thành công theo `POD-01`; `K-B`, `K-C` chưa giao; thực thu `THU-01` là 400.000 đồng | Cả vận đơn đã giao; đã thu 900.000 đồng |
| Ngày 2, đồng bộ | Thiết bị mất mạng rồi gửi `EV-GIAO-A` hai lần, nội dung giống nhau | Một kết quả giao `K-A`, một khoản `THU-01` | Hai lần giao hoặc hai khoản 400.000 đồng |
| Ngày 2, nhận muộn | Sự kiện xuất giao xảy ra trước `LG-01` tới sau POD | Bổ sung lịch sử có quan hệ thời gian và bằng chứng | Hạ `K-A` về đang giao |
| Ngày 2, sau tuyến | Bưu cục xác nhận nhận lại `K-B`, `K-C`; chủ hàng chấp thuận hoàn `K-B` | Hai kiện có bên giữ; `K-B` chuyển luồng hoàn; `K-C` chờ giao lại | `K-B` đã về tay chủ hàng |
| Ngày 3, `LG-02` | Chỉ `K-C` được mang giao và chấp nhận theo `POD-02` | `K-C` thành công; `THU-02` là 300.000 đồng | Phát sinh lại kết quả hoặc khoản thu cho `K-A` |
| Ngày 4, hoàn | Chủ hàng xác nhận nhận `K-B` theo `BG-HOAN-01` | `K-B` đã nhận hoàn; không có COD thực thu từ kiện này | Tự động đã hoàn tiền hoặc đã xử lý mọi nghĩa vụ thương mại |
| Kỳ nộp COD | Hai khoản đã thu cộng 700.000 đồng; quỹ xác nhận thực nhận 690.000 đồng | Mở chênh lệch nộp 10.000 đồng, gắn bên cần xử lý | Chênh lệch là 210.000 đồng; hoặc mặc định khoản thiếu là phí |

### 9.3. Bảng kết quả đúng phạm vi

| Phạm vi | Kết quả giao nhận | Thông tin cần giữ |
|---|---|---|
| `LG-01` | Đã kết thúc lượt thực hiện, kết quả hỗn hợp | Một kiện chấp nhận, một từ chối, một hẹn lại |
| `LG-02` | `K-C` chấp nhận | Chỉ một kiện trong phạm vi lượt này |
| `K-A` | Đã giao | Hai chiếc A, `POD-01`, COD thực thu 400.000 đồng |
| `K-B` | Đã nhận hoàn | Một chiếc A, lý do từ chối và bằng chứng nhận hoàn; COD thực thu 0 |
| `K-C` | Đã giao | Hai chiếc B, `POD-02`, COD thực thu 300.000 đồng |
| `VD-2406` | Hai kiện giao, một kiện hoàn | Hành trình hàng có thể kết thúc theo chính sách; không gọi “giao đủ” |
| `DH-2406` | Đã giao hai chiếc A và hai chiếc B; một chiếc A đã hoàn | Kết quả theo dòng hàng, xử lý thương mại phần hoàn còn theo quy trình riêng |
| Nộp tiền thu hộ | Đã thu 700.000 đồng, quỹ nhận 690.000 đồng | Chênh lệch 10.000 đồng còn mở; chưa suy ra tiền đã chuyển cho chủ hàng |

Ở đây có **một đơn hàng, một vận đơn, ba kiện và hai lần giao đã thực hiện**. Việc gửi lại sự kiện không làm tăng bất kỳ số lượng đối tượng nào. Giao `K-A` ở lần đầu và `K-C` ở lần sau là hai kết quả giao thành công ở cấp kiện, không phải hai đơn hàng mới.

Phần COD kế hoạch 200.000 đồng của `K-B` chưa được thu vì kiện không được nhận. Đây là phần kế hoạch không phát sinh thực thu trong kịch bản, không phải tiền nhân viên đã giữ rồi nộp thiếu. Chênh lệch cần đối chiếu tại kỳ nộp là **700.000 − 690.000 = 10.000 đồng**. Khoản thương mại của hàng hoàn được giải quyết bằng quy trình tương ứng, không được lặng lẽ đổi giá trị đơn để làm báo cáo tiền cân.

### 9.4. Vì sao cần thiết kế tách bốn đối tượng?

1. **Theo dõi vật lý ở cấp kiện:** biết chính xác `K-B` còn trên mạng hay đã về chủ hàng, thay vì dùng trạng thái chung của đơn.
2. **Giữ kết quả riêng của từng lần giao:** việc `K-C` thành công ở `LG-02` không xóa lịch sử hẹn lại của `LG-01`, đồng thời không tạo lại nghĩa vụ thu của `K-A`.
3. **Nối về số lượng dòng hàng:** người bán biết còn một chiếc A cần xử lý thương mại, không coi một kiện hoàn là toàn bộ đơn đã hoàn.
4. **Tách giao hàng và dòng tiền:** bằng chứng khách nhận kiện xác nhận kết quả hàng; bảng kê và chứng từ nhận tiền xác nhận mốc tiền khác. Hai loại bằng chứng hỗ trợ đối chiếu, không thay thế nhau.

## 10. Quy tắc chuyển trạng thái và tiêu chí nghiệm thu

Các quy tắc sau áp dụng cho chính dịch vụ giả định đã nêu. Khi triển khai phải chốt quyền, phạm vi và chứng từ với bên vận hành.

| Quy tắc | Điều kiện đầu vào | Hiệu lực được phép | Hiệu lực phải chặn |
|---|---|---|---|
| Nhận kiện | Bên nhận xác nhận đúng mã kiện, đúng phạm vi bàn giao | Đổi bên giữ đối với kiện đã được chấp nhận | Nhận đủ mọi kiện chỉ vì danh sách kế hoạch có đủ |
| Giao thành công | Kết quả hợp lệ gắn đúng kiện, lần giao, người nhận và POD theo dịch vụ | Cập nhật phần hàng tương ứng; ghi khoản thu theo bằng chứng nếu phát sinh | Đánh dấu mọi kiện cùng đơn thành công |
| Giao lại | Kiện chưa giao, có chỉ dẫn hợp lệ, lượt cũ đã được xử lý phù hợp | Mở lượt thực hiện mới có phạm vi cụ thể | Tăng số lần giao khi thiết bị chỉ gửi lại bản tin |
| Giao một phần | Dịch vụ cho phép, xác định phần được nhận và COD được duyệt | Ghi kết quả từng kiện và tổng hợp hỗn hợp | Tự chia đều tiền theo số kiện khi giá trị phân bổ khác nhau |
| Hoàn hàng | Có điều kiện/chỉ dẫn hợp lệ; bên nhận hoàn xác nhận thực nhận | Chốt mốc nhận hoàn cho đúng kiện | Coi yêu cầu hoàn là bằng chứng hàng đã về |
| Gửi lại sự kiện | Cùng định danh sự kiện trong miền nguồn, nội dung nhất quán | Một hiệu lực nghiệp vụ, có dấu vết đồng bộ theo thiết kế | Tạo thêm lần giao, khoản thu hoặc tăng số lượng kiện |
| Sự kiện cũ tới sau | Có căn cứ xác định thứ tự và quan hệ nghiệp vụ | Bổ sung lịch sử hoặc mở xác minh, giữ kết quả hợp lệ đã có | Áp dụng “bản nhận sau cùng luôn thắng” |
| Nộp COD lệch | Có khoản thực thu và chứng từ quỹ thực nhận cùng phạm vi | Ghi chênh lệch, người xử lý và tài liệu cần bổ sung | Sửa POD, giảm tiền khách đã trả hoặc gán thiếu thành phí không căn cứ |

Một số tiêu chí nghiệm thu có thể diễn đạt bằng dữ kiện cụ thể:

- **Cho trước** `VD-2406` gồm ba kiện và chỉ `K-A` có POD hợp lệ, **khi** nhận kết quả `LG-01`, **thì** `K-A` được ghi đã giao, hai kiện còn lại giữ kết quả riêng, vận đơn không được ghi giao đủ.
- **Cho trước** `EV-GIAO-A` đã có một hiệu lực và một `THU-01`, **khi** nhận lại đúng sự kiện đó, **thì** tổng thực thu vẫn 400.000 đồng và số lần giao đã thực hiện vẫn là một.
- **Cho trước** `K-A` đã giao có bằng chứng, **khi** sự kiện xuất giao cũ đến muộn, **thì** lịch sử được xử lý theo thứ tự nghiệp vụ mà không tự hạ kết quả giao hợp lệ.
- **Cho trước** quỹ nhận 690.000 đồng cho hai khoản thu cộng 700.000 đồng, **khi** đối chiếu kỳ nộp, **thì** mở 10.000 đồng chênh lệch, không gộp 200.000 đồng COD chưa thu của kiện hoàn vào thiếu nộp.

## Lỗi thường gặp và cách sửa

| Cách hiểu sai | Hệ quả | Cách sửa |
|---|---|---|
| Một đơn, một vận đơn, một kiện và một lần giao luôn là một | Không biểu diễn được chia kho, nhiều kiện hoặc giao lại | Đặc tả từng đối tượng và quan hệ theo dịch vụ, cho phép lưu phạm vi cụ thể |
| Quét mã vận đơn là nhận một kiện độc lập | Cùng mã chung bị đếm nhiều lần hoặc nhận thiếu nhưng vẫn đủ | Nhận biết loại mã, giải ra tập kiện theo quy tắc đã chốt, kiểm tra mức xác nhận |
| Đã in nhãn là bên vận chuyển đang giữ hàng | Trách nhiệm bị gán trước khi bàn giao thực tế | Tách hồ sơ tạo nhãn khỏi sự kiện chấp nhận nhận giữ |
| Một POD là đủ để đóng cả đơn | Kiện còn lại biến mất khỏi danh sách xử lý | Ràng buộc POD với phạm vi và tổng hợp từ kết quả thành phần |
| Cứ có bản ghi tải lên là thêm một lần giao | Tỷ lệ giao lại bị phóng đại, có thể thu trùng | Tách mã sự kiện, mã lần giao và điều kiện tính lượt đã thực hiện |
| Đã giao thì COD đã đối soát | Tiền còn do người thu giữ không còn đầu mối xử lý | Giữ riêng thực thu, nộp quỹ và chuyển trả, nối qua giao dịch/bảng kê |
| Một kiện hoàn nghĩa là toàn đơn hoàn | Báo sai số lượng đã giao, hoàn tiền hoặc xuất lại sai phạm vi | Truy về dòng hàng và số lượng trong đúng kiện |

Ngay cả một chỉ số tưởng đơn giản như “tỷ lệ giao thành công lần đầu” cũng phải chốt mẫu số: theo đơn, vận đơn, kiện hay lượt thực hiện; tính vào ngày phát sinh hay ngày đồng bộ; xử lý giao tách thế nào. Không so sánh hai báo cáo khi một nơi đếm vận đơn còn nơi kia đếm kiện.

## Bài thực hành

### Bài 1. Nhận diện đối tượng và số lượng

Đơn `DH-901` có bốn sản phẩm được đóng thành `K-91` và `K-92`, cùng vận đơn `VD-901`. `LG-91` thử giao cả hai kiện nhưng chỉ `K-91` được chấp nhận; `LG-92` giao thành công `K-92`. Thiết bị gửi lại sự kiện thành công của `K-91` ba lần cùng mã sự kiện.

Hãy xác định số đơn, vận đơn, kiện và lần giao đã thực hiện. Chỉ ra phạm vi mà POD của `K-91` được phép xác nhận và kết quả vận đơn ngay sau `LG-91`.

### Bài 2. Phân biệt tiền chưa thu với thiếu nộp

Một vận đơn có `K-X` được nhận và thu 450.000 đồng, `K-Y` có COD kế hoạch 250.000 đồng nhưng bị từ chối và đã nhận hoàn. Không có phí bị khấu trừ, quỹ xác nhận nhận từ nhân viên 440.000 đồng. Dịch vụ cho phép giao tách với số tiền được phê duyệt như trên.

Hãy lập bốn giá trị: COD kế hoạch, COD thực thu, tiền quỹ thực nhận và chênh lệch nộp. Giải thích vì sao phần của `K-Y` không tự trở thành tiền nhân viên nộp thiếu.

### Bài 3. Đọc sự kiện sai thứ tự

Tại 15:00, nhân viên giao `K-Z` và tạo POD hợp lệ trong `LG-Z1` khi mất mạng. Máy chủ nhận sự kiện giao này lúc 17:00. Lúc 17:10, máy chủ mới nhận sự kiện xuất giao đã xảy ra lúc 14:00; lúc 17:15 nhận lại bản gửi cùng sự kiện giao lúc 15:00, cùng nội dung và định danh.

Hãy mô tả trạng thái được phép giữ, số lần giao, số kết quả giao có hiệu lực và các liên kết cần dùng để kiểm tra. Nêu thêm cách xử lý nếu bản gửi cùng định danh lại chứa số tiền khác.

### Bài 4. Thiết kế bảng kết quả và tiêu chí nghiệm thu

Đơn `DH-902` có dòng `L-A` gồm hai chiếc A, mỗi chiếc 100.000 đồng, và dòng `L-B` gồm một chiếc B giá 300.000 đồng. `K-93` chứa toàn bộ `L-A`; `K-94` chứa toàn bộ `L-B`. Cả hai thuộc `VD-902`. Dịch vụ cho nhận từng kiện nguyên vẹn, chỉ thu COD tương ứng phần được nhận, không khấu trừ phí. Kho và hãng đã xác nhận bàn giao đủ hai kiện.

Nhật ký đã được xác minh có các diễn biến sau:

| Mốc | Phạm vi và bằng chứng |
|---|---|
| Ngày 1, `LG-93` | Thực hiện giao cả hai kiện; khách nhận `K-93`, POD `P-93`, khoản thu `T-93` là 200.000 đồng; `K-94` chưa giao, hẹn lại |
| Sau mất mạng | Cùng nguồn gửi lại sự kiện xác nhận `K-93` hai lần, cùng định danh và nội dung; bản ghi xuất giao xảy ra trước `LG-93` tới máy chủ sau POD |
| Ngày 2, `LG-94` | Thực hiện giao riêng `K-94`; khách nhận, POD `P-94`, khoản thu `T-94` là 300.000 đồng |
| Kỳ nộp | Quỹ xác nhận thực nhận 490.000 đồng cho đúng hai khoản thu trên; chưa có chứng từ giải thích chênh lệch hoặc chuyển tiền cho chủ hàng |

Hãy lập bảng kết quả **ngay sau `LG-93`** và **sau kỳ nộp**, chỉ rõ kết quả hai kiện, hai dòng hàng, vận đơn và số lượt thực hiện. Lập ba liên kết bằng chứng tối thiểu để truy từ phần hàng đã giao tới tiền đã thu. Viết ba tiêu chí nghiệm thu cho gửi lại sự kiện, sự kiện cũ đến muộn và chênh lệch nộp; mỗi tiêu chí phải nêu dữ kiện ban đầu, thao tác và kết quả được phép.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. Có một đơn, một vận đơn, hai kiện và hai lần giao đã thực hiện. Ba bản gửi lại không thêm lượt. POD của `K-91` không xác nhận `K-92`; sau `LG-91`, vận đơn có kết quả giao một phần, chưa giao đủ.
2. COD kế hoạch 700.000 đồng, thực thu 450.000 đồng, quỹ thực nhận 440.000 đồng, chênh lệch nộp 10.000 đồng. 250.000 đồng của `K-Y` không được thu trong kịch bản; xử lý hàng hoàn và điều chỉnh thương mại là phạm vi khác, không phải khoản tiền đã do nhân viên giữ.
3. Giữ kết quả `K-Z` đã giao khi bằng chứng và quyền thực hiện hợp lệ; lưu lịch sử xuất giao mà không hạ kết quả. Có một lần giao đã thực hiện, một kết quả giao có hiệu lực. Đối chiếu mã kiện, lần giao, nguồn/sự kiện, thời điểm và POD; bản gửi cùng định danh khác tiền phải được coi là xung đột để xác minh, không tự ghi đè hoặc thu thêm.
4. Bảng kết quả cần giữ hai mốc, không thay toàn bộ lịch sử bằng kết quả cuối:

   | Phạm vi | Ngay sau `LG-93` | Sau kỳ nộp |
   |---|---|---|
   | `K-93`, dòng `L-A` | Kiện đã giao; hai chiếc A đã được nhận theo `P-93` | Không thay đổi kết quả hàng |
   | `K-94`, dòng `L-B` | Kiện chưa giao; một chiếc B hẹn lại, vẫn cần bên giữ và kế hoạch tiếp | Đã giao một chiếc B theo `P-94` trong `LG-94` |
   | `VD-902`, `DH-902` | Giao một phần: một kiện, hai chiếc A đã nhận; một kiện, một chiếc B còn mở | Giao đủ hai kiện và đủ số lượng hai dòng; tiền chưa đối soát xong |
   | Lượt thực hiện | Một lượt `LG-93` có kết quả hỗn hợp | Hai lượt `LG-93`, `LG-94`; không cộng bản gửi lại |
   | COD | Kế hoạch 500.000 đồng; thực thu 200.000 đồng; 300.000 đồng chưa thu | Thực thu 500.000 đồng, nộp 490.000 đồng, chênh lệch 10.000 đồng còn mở |

   Ba liên kết tối thiểu là **dòng hàng–kiện và số lượng**, **kiện–kết quả của lần giao–POD**, **khoản thu–phạm vi kiện/lần giao–bảng kê nộp và xác nhận quỹ**. Chúng cho phép kiểm chứng tiền thuộc phần hàng nào thay vì suy từ tổng giá trị đơn.

   - Cho trước sự kiện giao `K-93` đã có hiệu lực và `T-93` là 200.000 đồng, khi nhận lại đúng nguồn/định danh/nội dung, thì vẫn một kết quả giao, một `T-93` và một lượt thực hiện tại mốc ngày 1. Bản gửi lại không phải hoạt động giao mới.
   - Cho trước POD hợp lệ của `K-93`, khi sự kiện xuất giao cũ đến sau và quan hệ nghiệp vụ đã xác minh, thì bổ sung lịch sử, không hạ kiện về đang giao. Thứ tự nhận tin không thay thế thứ tự sự việc.
   - Cho trước hai khoản thực thu cộng 500.000 đồng và quỹ xác nhận 490.000 đồng cùng kỳ, khi đối chiếu, thì mở 10.000 đồng chênh lệch có bên cần xử lý; không giảm `T-93`/`T-94`, không suy đã chuyển đủ cho chủ hàng. Chưa có căn cứ gọi phần thiếu là phí hoặc kết luận gian lận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số sản phẩm của một đơn hàng không thể dùng thay số kiện thực nhận tại cửa kho?
2. Một mã vận đơn có thể xuất hiện trên nhiều kiện. Cần xác định điều gì trước khi dùng một lần quét mã đó để xác nhận nhận hàng?
3. Điều gì xảy ra nếu dùng “lần giao đã kết thúc” làm điều kiện duy nhất để đánh dấu vận đơn giao đủ?
4. In lại nhãn của kiện đang giữ nguyên vật lý và định danh có làm tăng số kiện không? Trường hợp nào cần xét quan hệ kiện nguồn–kiện mới?
5. Vì sao mã lần giao và mã sự kiện cần được quản lý riêng khi thiết bị mất kết nối?
6. Kiện hoàn có COD kế hoạch chưa từng thu khác khoản tiền đã thu nhưng chưa nộp ở điểm nào khi đối chiếu?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Đơn đếm lượng theo dòng hàng và đơn vị tính; kiện đếm đơn vị đóng gói được nhận diện. Một kiện có thể chứa nhiều chiếc hoặc nhiều dòng. Phải kiểm tra tập mã kiện, phạm vi bàn giao và mức xác nhận, rồi truy về số lượng bên trong nếu cần.
2. Cần giải loại mã, miền định danh, tập kiện có hiệu lực và quy tắc xác nhận của thao tác. Nếu bản quét chỉ nhận diện hồ sơ vận chuyển, nó không tự chứng minh mọi kiện trong hồ sơ đã có mặt hoặc được chấp nhận; phải có bằng chứng cho đúng phạm vi.
3. Một lượt có thể kết thúc với một kiện nhận, một kiện từ chối và một kiện hẹn lại. Đóng vận đơn từ riêng mốc kết thúc lượt sẽ che mất phần chưa giao. Kết quả vận đơn phải tổng hợp từ các kiện theo chính sách đã chốt và giữ rõ kết quả hỗn hợp.
4. Không, vì thêm bản nhãn không thêm đơn vị vật lý. Khi chia kiện thành các đơn vị mới cần theo dõi độc lập, phải áp dụng quy tắc cấp mã và liên kết nguồn–kết quả để không đếm đồng thời kiện nguồn cùng các kiện mới như hàng độc lập.
5. Mã lần giao nhận diện lượt thực hiện, còn mã sự kiện nhận diện bản ghi hành động trong miền nguồn. Một lượt có thể sinh nhiều sự kiện; cùng sự kiện có thể được truyền nhiều lần. Giữ hai lớp định danh giúp gửi lại không tạo lượt giao hoặc khoản thu mới và vẫn phát hiện xung đột nội dung.
6. COD chưa thu của kiện hoàn chưa trở thành tiền bên thu đang giữ trong tình huống. Khoản đã thu nhưng chưa nộp thuộc chuỗi trách nhiệm tiền và cần đối chiếu với chứng từ thực nhận. Gộp cả hai thành thiếu nộp sẽ quy sai phạm vi, số tiền và bên phải xử lý.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã trong luồng được xác định rõ là đơn, kiện, vận đơn, lần giao hay sự kiện và thuộc miền định danh nào.
- [ ] Có liên kết từ từng dòng hàng, số lượng, đơn vị tính đến phần hàng trong kiện để tổng hợp đúng lượng đã giao.
- [ ] Quan hệ vận đơn–kiện và phạm vi từng lần giao phù hợp dịch vụ; không ngầm khóa một đơn bằng một kiện bằng một lượt.
- [ ] Tạo hồ sơ/in nhãn được tách khỏi chấp nhận nhận giữ; kết quả bàn giao có đúng phạm vi và bên xác nhận.
- [ ] POD chỉ xác nhận các kiện và kết quả nằm trong phạm vi; giao một phần không làm đóng sớm phần còn lại.
- [ ] Lượt giao hỗn hợp, giao lại và phần hoàn giữ được lịch sử, bên đang giữ và căn cứ quyết định tiếp theo.
- [ ] Gửi lại cùng sự kiện không tăng số kiện, lượt thực hiện hoặc khoản thu; xung đột cùng định danh được đưa ra xác minh.
- [ ] Sự kiện đến muộn được kiểm tra theo thời điểm và quan hệ nghiệp vụ, không áp dụng quy tắc bản nhận cuối luôn thắng.
- [ ] COD kế hoạch, thực thu, nộp quỹ và chuyển trả được tách; chênh lệch dùng đúng phạm vi chứng từ, không gộp tiền chưa thu của kiện hoàn.
- [ ] Mỗi quy tắc tổng hợp và chỉ số báo cáo nêu rõ đơn vị đếm, điều kiện đạt, xử lý ngoại lệ và bằng chứng để kiểm thử.

## Ghi nhớ

Đơn hàng tổ chức phần hàng cần thực hiện; kiện hàng tổ chức vật lý cần theo dõi; vận đơn tổ chức phạm vi dịch vụ vận chuyển; lần giao tổ chức một lượt thực hiện và kết quả của lượt đó. Quan hệ giữa chúng phải được chỉ rõ theo mô hình dịch vụ, không dựa vào giả định rằng một mã đại diện cho mọi việc.

Khi đọc một nhật ký hoặc đề xuất một trạng thái, hãy hỏi: **đối tượng nào, phạm vi nào, bằng chứng nào và nghĩa vụ nào còn mở?** Cách đọc đó giữ được phần giao một phần, hàng hoàn, lịch sử giao lại và tiền thu hộ khi dữ liệu bị quét lặp, đến muộn hoặc đồng bộ sau mất kết nối.

## Tài liệu tham khảo

- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): đối chiếu đơn vị logistics vật lý và nhu cầu định danh để theo dõi, bàn giao.
- [GS1 Glossary](https://ref.gs1.org/glossary/): tra cứu logistic unit, shipment, consignment và các định danh liên quan trước khi ánh xạ sang thuật ngữ nội bộ.
- [GS1 System Architecture](https://ref.gs1.org/architecture/system-architecture/): tham khảo quan hệ giữa định danh, dữ liệu giao dịch, sự kiện và trạng thái; không coi cấu trúc minh họa của bài là bản triển khai một tiêu chuẩn cụ thể.
