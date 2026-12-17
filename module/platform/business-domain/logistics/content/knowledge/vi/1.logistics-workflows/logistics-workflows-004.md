# Dòng hàng, dòng thông tin, dòng chứng từ và dòng tiền thu hộ

> Trọng tâm bài học là đối chiếu bốn dòng hàng, thông tin, chứng từ và tiền thu hộ theo cùng kiện, lần giao và khoản thu. Nguyên tắc cốt lõi là chỉ xác nhận từng mốc hoàn tất bằng bằng chứng đúng phạm vi: hàng đã giao không tự chứng minh tiền đã nộp, còn bản tin đồng bộ lại không tạo thêm giao dịch thực tế.

## Mục tiêu học tập

- Phân biệt kết quả giao kiện, kết quả lần giao, nghĩa vụ thu và kết quả đối soát tiền.
- Thiết kế liên kết giữa đơn hàng, kiện hàng, vận đơn, lần giao, bằng chứng và khoản thu để truy vết bốn dòng.
- Kiểm chứng hiệu lực của bản tin trùng, bản tin sai thứ tự và dữ liệu phát sinh khi mất kết nối.
- Tính riêng COD đã thu, tiền quỹ đã xác nhận và chênh lệch chưa giải thích từ bảng kê có phạm vi rõ ràng.
- Viết quy tắc cùng tiêu chí nghiệm thu cho giao một phần, thiếu bằng chứng và nộp tiền không đủ.

Một kiện hàng có thể đã giao đến người nhận trong khi hệ thống vẫn hiện “đang giao”; cũng có thể hệ thống đã hiện “giao thành công” nhưng nhân viên chưa nộp tiền thu hộ. Hai tình huống này khác nhau và không thể giải quyết bằng cách sửa chung một trường trạng thái.

Trong phân tích nghiệp vụ logistics, cần theo dõi bốn dòng liên quan nhưng không đồng nhất: **hàng thực tế đang ở đâu, thông tin nào đã được ghi nhận, chứng từ nào chứng minh sự kiện, và tiền thu hộ đang do ai quản lý**. Bài học dùng một mạng giao nhận nội địa giả định để xây dựng các quy tắc đối chiếu, không coi cấu hình minh họa là quy định chung của mọi hãng vận chuyển.

## 1. Bốn dòng cùng đi qua một chuỗi vận hành

| Dòng | Đối tượng cần theo dõi | Câu hỏi nghiệp vụ | Ví dụ dữ liệu hoặc bằng chứng |
|---|---|---|---|
| Hàng | Kiện, túi chứa, pallet hoặc đơn vị hàng được bàn giao | Đang ở đâu? Ai đang giữ? Đã giao bao nhiêu? | Kiểm đếm, xác nhận nhận kiện, trạng thái niêm phong, vị trí lưu giữ |
| Thông tin | Yêu cầu dịch vụ, lệnh điều phối, sự kiện vận hành | Bên nào biết điều gì, vào lúc nào? | Đơn được tiếp nhận, nhật ký quét mã, thông báo giao thất bại |
| Chứng từ | Bản kê, biên bản, bằng chứng giao nhận và hồ sơ sai lệch | Điều gì chứng minh việc giao, nhận hoặc chênh lệch? | Bảng kê bàn giao, bằng chứng giao hàng, phiếu xác nhận tiền |
| Tiền thu hộ | Nghĩa vụ thu và từng khoản thu, nộp, chuyển, đối soát | Phải thu bao nhiêu? Đã thu, đã nộp và đã đối soát bao nhiêu? | Biên nhận thu, bảng kê thu hộ, xác nhận nộp quỹ, giao dịch ngân hàng |

“Dòng chứng từ” không chỉ là giấy di chuyển cùng hàng. Một bằng chứng giao hàng có thể được tạo trên thiết bị cầm tay và lưu ở hệ thống riêng; một bảng kê có thể mô tả cả chuyến xe. Điểm quan trọng là liên kết được tài liệu với đúng đối tượng và đúng sự kiện mà nó chứng minh.

“Dòng thông tin” cũng không chỉ là màn hình theo dõi cho khách hàng. Nó gồm lệnh phân tuyến trước khi hàng đến, dữ liệu nhận hàng, sự kiện giao nhận và các yêu cầu điều chỉnh. Thông tin có thể đến trước, cùng lúc hoặc sau dòng hàng.

### 1.1. Không đánh đồng các mốc kết thúc

Sơ đồ sau tách các mốc hàng, dữ liệu và tiền nhưng nối chúng bằng cùng định danh. Các nhánh xử lý sai lệch không được bỏ qua chỉ để đóng vận đơn.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và phạm vi COD"] --> B["Nhận kiện và xác nhận bàn giao"]
    B --> C["Thực hiện một lần giao cụ thể"]
    C --> D["Nhật ký quét và bằng chứng giao"]
    D --> E{"Đúng kiện, đúng lần và đủ bằng chứng?"}
    E -->|Không| F["Giữ mốc chờ xác minh và giao người xử lý"]
    E -->|Có| G["Xác nhận kết quả giao cho từng kiện"]
    C --> H["Ghi nhận khoản thu theo phương án đã duyệt"]
    H --> I["Bảng kê nộp và xác nhận quỹ thực nhận"]
    I --> J{"Khớp các khoản thuộc cùng đợt?"}
    J -->|Không| K["Mở sai lệch tiền và giữ lịch sử bổ sung"]
    J -->|Có| L["Chốt mốc nộp tiền, theo dõi chuyển trả riêng"]
    D -.-> M["Đồng bộ trùng hoặc đến muộn: kiểm tra trước khi áp hiệu lực"]
    M -.-> E
```

Nhánh ghi nhận khoản thu chỉ có hiệu lực khi điều kiện giao và thu đã được thỏa mãn theo chính sách; mũi tên không cho phép thu trái quyền hạn. Mốc `L` không phải bằng chứng chủ hàng đã nhận tiền.

- **Kết thúc giao kiện:** người nhận đã nhận đúng kiện theo điều kiện dịch vụ và có bằng chứng được chấp nhận.
- **Kết thúc lần giao:** một lần đi giao đã có kết quả, kể cả kết quả không giao được.
- **Kết thúc vận đơn:** các kiện thuộc phạm vi vận đơn đã có kết quả cuối phù hợp chính sách; một hãng có thể có cách gom hoặc tách vận đơn khác hãng khác.
- **Kết thúc thu hộ:** nghĩa vụ tiền tương ứng đã được xử lý đến mốc đối soát quy định; không tự suy ra từ việc giao kiện.

Một lần giao thất bại có thể kết thúc trong ngày, nhưng kiện vẫn nằm trong quy trình giao lại. Một kiện giao thành công cũng có thể còn tiền nhân viên đang giữ. Đóng tất cả các dòng cùng lúc làm mất dấu trách nhiệm còn tồn tại.

## 2. Định danh trước khi nối các dòng

Bốn dòng chỉ đối chiếu được nếu nói về cùng đối tượng. Không dùng một mã đơn hàng thay cho mọi mã trong chuỗi.

| Đối tượng | Ý nghĩa trong mô hình bài học | Ví dụ | Quan hệ cần lưu |
|---|---|---|---|
| Đơn hàng | Yêu cầu mua bán của chủ hàng | `ORD-417` | Các dòng hàng và giá trị cần thực hiện |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn nhãn và theo dõi | `PK-A`, `PK-B` | Thuộc đơn nào, chứa mặt hàng hoặc số lượng nào |
| Vận đơn | Hồ sơ tổ chức dịch vụ vận chuyển | `WB-417` | Bao gồm những kiện nào trong phạm vi nhận vận chuyển |
| Lần giao | Một lần tổ chức giao cho người nhận | `ATT-01`, `ATT-02` | Giao kiện nào, kết quả ra sao, người thực hiện là ai |
| Bằng chứng giao hàng | Hồ sơ xác nhận kết quả giao | `POD-01` | Gắn với lần giao, kiện, người nhận và thời điểm |
| Khoản thu hộ | Một khoản thu phát sinh thực tế | `COL-01` | Nghĩa vụ thu, lần giao và bằng chứng thu liên quan |
| Đợt nộp tiền | Nhóm tiền nhân viên bàn giao | `DEP-01` | Các khoản thu được bao gồm và số tiền được xác nhận |

Trong ví dụ này, một đơn có hai kiện và một vận đơn bao phủ cả hai. Đây là **giả định thiết kế**, không phải khẳng định một đơn luôn có một vận đơn. Khi dùng mạng nhiều hãng, cần có bảng ánh xạ mã nội bộ với mã đối tác và phạm vi của từng mã.

Không dùng chung một mã lần giao cho hai lần xử lý `PK-B`. Nếu lần đầu không gặp người nhận và lần sau giao thành công, hai lần phải tồn tại trong lịch sử. Tương tự, hai bản tin gửi lại cùng một khoản thu không phải hai khoản tiền khác nhau.

GS1 sử dụng SSCC để nhận diện đơn vị logistics và liên kết đơn vị vật lý với thông tin giao dịch. Đó là một tham chiếu hữu ích cho bài toán định danh; các mã `PK-A`, `WB-417` trong bài chỉ là mã nội bộ minh họa, không phải mã GS1 hợp lệ. [GS1: Logistics unit and its identification](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-).

## 3. Dòng hàng: vị trí, số lượng và trách nhiệm giữ hàng

Dòng hàng mô tả sự dịch chuyển thực tế. Một cấu trúc phân tích tối thiểu cho mỗi chặng bàn giao cần trả lời:

1. Đơn vị vật lý nào được chuyển, với số lượng nào?
2. Bên giao và bên nhận là ai, ở địa điểm nào?
3. Thời điểm giao nhận thực tế là lúc nào?
4. Tình trạng kiện, niêm phong hoặc hàng bên trong được xác nhận đến mức nào?
5. Có thiếu, thừa, hỏng hoặc từ chối nhận không?
6. Bằng chứng nào cho phép xác định trách nhiệm đang thuộc bên nào?

Chỉ có bản ghi “đã quét xuất kho” chưa đủ chứng minh bên vận chuyển tiếp theo đã nhận đủ hàng. Nếu kho quét xuất 20 kiện nhưng lái xe chỉ xác nhận 19, luồng hàng có một ngoại lệ đang mở. Quy tắc chuyển trách nhiệm phải dựa trên điều kiện bàn giao đã thống nhất, không dựa riêng vào việc máy quét phát tiếng báo.

### 3.1. Ghi nhận theo đúng mức hạt

Giả sử `WB-417` gồm `PK-A` và `PK-B`:

- `PK-A` giao thành công không làm `PK-B` giao thành công.
- Nếu cho phép giao từng kiện, vận đơn có thể ở trạng thái tổng hợp “đã giao một phần”.
- Nếu không cho phép giao từng phần, nhân viên không được tự tách giao; cần xử lý theo ngoại lệ và điều kiện dịch vụ.
- Nếu người nhận chỉ nhận một phần hàng bên trong kiện, phải có mô hình theo dòng hàng hoặc số lượng. Không thể chỉ ghi “đã giao kiện” rồi suy ra đã giao đủ toàn bộ nội dung.

Bài học giả định chỉ giao nguyên từng kiện và cho phép hoàn thành đơn qua nhiều lần giao. Vì vậy, “giao một phần” trong tình huống mẫu là **giao một trong hai kiện**, không phải mở kiện và giao thiếu một số sản phẩm.

## 4. Dòng thông tin: sự kiện không đồng nghĩa với trạng thái hiện tại

Sự kiện là một điều đã được ghi nhận: đã nhận kiện, đã quét vào điểm trung chuyển, đã giao thất bại. Trạng thái hiện tại là kết quả diễn giải tập hợp sự kiện theo quy tắc nghiệp vụ.

Không dùng nguyên tắc “bản tin nào đến sau thì ghi đè” cho mọi trường hợp. Thiết bị mất kết nối có thể gửi bản tin cũ sau khi sự kiện mới đã được ghi nhận.

### 4.1. Thông tin tối thiểu của một sự kiện

| Trường minh họa | Dùng để làm gì? | Rủi ro nếu thiếu |
|---|---|---|
| `event_id` | Nhận diện bản tin nghiệp vụ để chống xử lý lặp | Gửi lại có thể cộng tiền hoặc tăng số lần giao lần nữa |
| `event_type` | Phân biệt nhận kiện, giao, thu tiền, nộp tiền | Suy sai ý nghĩa từ một nhãn trạng thái chung |
| `parcel_id` | Chỉ rõ kiện liên quan | Cập nhật cả vận đơn thay cho một kiện |
| `attempt_id` | Chỉ rõ lần giao khi sự kiện thuộc giao cuối | Không phân biệt giao thất bại và giao lại |
| `occurred_at` | Thời điểm sự việc thực tế xảy ra | Sai trình tự nghiệp vụ |
| `recorded_at` | Thời điểm hệ thống trung tâm ghi nhận | Không phát hiện độ trễ hoặc dữ liệu đến muộn |
| `actor_id`, `location_id` | Xác định người và điểm thực hiện | Không truy được trách nhiệm |
| `evidence_id` | Liên kết chứng cứ tương ứng | Có kết luận nhưng không kiểm chứng được |
| `source_id` | Nhận diện hệ thống hoặc đối tác phát sinh | Không xác định được nguồn khi mã trùng |

Các tên trường là mô hình minh họa, không phải schema bắt buộc của một chuẩn. EPCIS của GS1 cung cấp cách tiếp cận sự kiện theo các câu hỏi đối tượng gì, xảy ra lúc nào, ở đâu và trong bối cảnh nghiệp vụ nào; có thể dùng làm tài liệu tham chiếu khi phân tích chia sẻ sự kiện giữa các bên. [GS1: EPCIS](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-).

### 4.2. Ví dụ bản tin giao hàng

```json
{
  "event_id": "EV-DEL-001",
  "event_type": "PARCEL_DELIVERED",
  "order_id": "ORD-417",
  "waybill_id": "WB-417",
  "parcel_id": "PK-A",
  "attempt_id": "ATT-01",
  "occurred_at": "2026-12-01T10:00:00+07:00",
  "recorded_at": "2026-12-01T10:20:00+07:00",
  "actor_id": "COURIER-08",
  "location_id": "DELIVERY-POINT-417",
  "evidence_id": "POD-01",
  "source_id": "COURIER-APP"
}
```

Độ trễ 20 phút không tự làm sự kiện không hợp lệ, cũng không tự chứng minh sự kiện đáng tin. Hệ thống phải kiểm tra định danh, quyền thực hiện, bằng chứng và sự tương thích với lịch sử. Nếu thiết bị báo giao thành công trước khi kiện được bàn giao cho nhân viên, không nên chỉ sắp xếp thời gian rồi bỏ qua mâu thuẫn; cần đưa vào hàng đợi kiểm tra.

### 4.3. Ba nhóm xử lý cần tách

- **Trùng truyền tải:** cùng `event_id` được gửi lại. Ghi nhận đã nhận bản tin nhưng không phát sinh hiệu lực nghiệp vụ lần hai.
- **Có khả năng trùng nghiệp vụ:** hai `event_id` khác nhau nhưng cùng mô tả một khoản thu hoặc cùng bằng chứng giao. Phải kiểm tra khóa nghiệp vụ và bằng chứng, không chỉ dựa vào `event_id`.
- **Sự kiện khác hợp lệ:** lần giao mới có mã khác, thời điểm khác và kết quả khác. Không loại bỏ chỉ vì cùng kiện hàng.

## 5. Dòng chứng từ: chứng minh điều gì, cho phạm vi nào?

Chứng từ và bằng chứng được phân tích theo **mệnh đề cần chứng minh**, không theo tên file.

| Bằng chứng | Điều có thể xác nhận trong mô hình | Điều không tự xác nhận |
|---|---|---|
| Bảng kê giao kho → lái xe được hai bên xác nhận | Những kiện đã được chấp nhận tại chặng bàn giao | Hàng đã đến người nhận cuối |
| Bằng chứng giao hàng hợp lệ | Kiện và số lượng đã được người nhận xác nhận theo điều kiện dịch vụ | Nhân viên đã nộp tiền cho công ty |
| Biên nhận thu hộ | Khoản tiền người nhận đã trả, theo phương thức và phạm vi ghi nhận | Chủ hàng đã nhận được tiền chuyển trả |
| Phiếu nhận tiền tại quỹ | Quỹ đã nhận số tiền được xác nhận từ nhân viên | Mọi khoản thu trong bảng kê đều đã được giải thích đầy đủ |
| Xác nhận giao dịch ngân hàng | Giao dịch đã được ghi nhận ở mốc xác thực tương ứng | Khoản chuyển đã được phân bổ đúng cho tất cả vận đơn |

Bằng chứng giao hàng, thường gọi là POD (*proof of delivery*), cần gắn với đúng kiện và lần giao. Nếu một hình ảnh hoặc chữ ký dùng cho nhiều kiện, hồ sơ phải chỉ rõ phạm vi các kiện và số lượng mà người nhận xác nhận. Không tự nhân bản một POD của `PK-A` để kết luận `PK-B` đã giao.

### 5.1. Tình huống bằng chứng đến chậm

Nhân viên giao lúc 10:00 nhưng ảnh chứng minh chỉ tải lên lúc 10:20. Có thể thiết kế một mốc “đã khai báo giao, chờ bằng chứng” trước khi hoàn tất xác nhận giao. Lựa chọn có dùng mốc này hay không tùy rủi ro và quy trình đã thống nhất; điều bắt buộc là không che mất việc bằng chứng còn thiếu.

Nếu bằng chứng bị từ chối do gắn sai kiện, giữ dấu vết bản cũ và quyết định từ chối, sau đó liên kết bản bổ sung. Không âm thầm thay ảnh và để lịch sử trông như chưa từng có lỗi.

### 5.2. Thu thập vừa đủ và kiểm soát truy cập

Trong hồ sơ POD, chỉ thu thông tin người nhận và bằng chứng cần cho mục đích giao nhận đã xác định. Không mặc định yêu cầu ảnh giấy tờ cá nhân cho mọi đơn. Người xem hành trình kiện không nhất thiết được xem toàn bộ hình ảnh, chữ ký hoặc thông tin thanh toán. Quy tắc lưu giữ và truy cập phải được xác định riêng theo nghĩa vụ áp dụng và thỏa thuận, không suy từ ví dụ học tập này.

## 6. Dòng tiền thu hộ: tách nghĩa vụ khỏi tiền thực nhận

Thu hộ COD (*cash on delivery*) trong bài là dịch vụ thu một số tiền được chủ hàng phê duyệt khi giao. Khoản tiền cụ thể có thể được thanh toán bằng phương thức mà dịch vụ chấp nhận; không suy rằng mọi COD chỉ nhận tiền mặt.

Cần phân biệt ít nhất năm đại lượng:

1. **COD được phê duyệt:** số tiền phải thu cho phạm vi hàng được phép giao.
2. **COD đã thu xác thực:** số tiền thực nhận từ người nhận và được ghi nhận hợp lệ.
3. **COD nhân viên còn phải nộp:** phần tiền đã thu chưa được nơi nhận tiền xác nhận nhận đủ, sau các điều chỉnh được phê duyệt.
4. **COD đã chuyển trả chủ hàng:** số tiền được chuyển theo quy tắc thanh toán của hợp đồng.
5. **COD đã đối soát:** khoản tiền và nghĩa vụ đã được ghép, giải thích và chấp nhận kết quả đối chiếu.

“Đã thu”, “đã nộp”, “đã chuyển trả” và “đã đối soát” không phải bốn tên gọi của một trạng thái. Một vận đơn có thể chứa các khoản đang ở nhiều mốc khác nhau.

### 6.1. Không tự chia COD theo số kiện

Giả sử đơn trị giá 1.200.000 đồng gồm hai kiện. Không được mặc định mỗi kiện thu 600.000 đồng. Giá trị hàng, chiết khấu, phí phải thu hoặc điều kiện giao có thể khác nhau.

Bài học sử dụng phương án đã được chủ hàng phê duyệt:

| Kiện | COD phải thu khi giao nguyên kiện | Được giao riêng? |
|---|---:|---|
| `PK-A` | 700.000 đồng | Có |
| `PK-B` | 500.000 đồng | Có |
| Tổng | 1.200.000 đồng | Theo đúng phương án đã phê duyệt |

Nếu không có phương án thu cho giao từng phần, người giao không được tự tính một tỷ lệ rồi thu. Cần tạm dừng thao tác không được phép hoặc xin điều chỉnh được xác nhận trước khi giao.

### 6.2. Đối chiếu tại mốc nộp tiền

Với một đợt nộp tiền không có số dư đầu, hoàn trả hay điều chỉnh:

```text
Chênh lệch chưa giải thích
= Tổng khoản thu hợp lệ thuộc đợt
- Số tiền bên nhận đã xác nhận nhận cho đợt đó
```

Không dùng số tiền “nhân viên khai đã nộp” thay cho số bên nhận đã xác nhận. Nếu có điều chỉnh, phải ghi riêng mã điều chỉnh, lý do, người phê duyệt và liên kết khoản bị ảnh hưởng.

Trong bài này, phí dịch vụ được xử lý riêng; không cho nhân viên tự trừ phí vào tiền phải nộp. Với doanh nghiệp cho phép thanh toán bù trừ, phải biểu diễn từng thành phần gốc, phí hoặc điều chỉnh theo thỏa thuận, không chỉ ghi số tiền ròng làm mất dấu.

## 7. Sản phẩm mẫu: hai kiện, ba lần giao và một khoản thiếu nộp

### 7.1. Dữ kiện và chính sách giả định

Chủ hàng gửi `ORD-417`, gồm `PK-A` và `PK-B`, trên `WB-417`. COD lần lượt là 700.000 và 500.000 đồng như bảng trên. Người nhận được nhận riêng từng kiện; không cho mở kiện nhận một phần sản phẩm. Nhân viên `COURIER-08` phụ trách giao và thu hộ. Chỉ xác nhận “đã nộp đủ” khi bên nhận tiền xác nhận đủ khoản phải nộp.

### 7.2. Nhật ký bốn dòng

| Mốc | Dòng hàng | Dòng thông tin | Dòng chứng từ | Dòng tiền |
|---|---|---|---|---|
| Nhận tại kho | Kho nhận đủ hai kiện | Ghi nhận hai mã kiện và mã vận đơn | Bản kê `HAN-01` xác nhận hai kiện | Có nghĩa vụ thu dự kiến 1.200.000 đồng; chưa có tiền thu |
| Bàn giao đi phát | Nhân viên nhận `PK-A`, `PK-B` | Ghi nhận bàn giao và tuyến giao | Bản kê `HAN-02` chỉ rõ bên nhận và hai mã kiện | Chưa phát sinh khoản thu |
| Ngày 1, `ATT-01` | Người nhận nhận `PK-A`; `PK-B` chưa được giao | Sự kiện giao `PK-A` phát sinh khi thiết bị ngoại tuyến | `POD-01` cho `PK-A`, biên nhận `REC-01` | `COL-01` thu 700.000 đồng cho `PK-A` |
| Đồng bộ lại | Không có dịch chuyển hàng mới | Bản tin giao và thu được gửi hai lần | Cùng `POD-01`, `REC-01` được tham chiếu lại | Vẫn chỉ có 700.000 đồng đã thu, không phải 1.400.000 |
| Nộp cuối ngày 1 | `PK-B` vẫn thuộc phạm vi giữ hàng chưa hoàn tất | Lập đợt `DEP-01`, gồm `COL-01` | Quỹ xác nhận nhận 680.000 đồng | Còn 20.000 đồng chưa giải thích; chưa đóng trách nhiệm nộp |
| Ngày 2, `ATT-02` | Không giao được `PK-B`; kiện được trả về điểm giữ hàng | Ghi “không gặp người nhận”, không chuyển thành đã hoàn hàng cho chủ | Hồ sơ lần giao thất bại và nhận lại kiện tại điểm giữ | Không có khoản thu mới; 500.000 đồng chưa thu không phải thiếu quỹ |
| Ngày 3, `ATT-03` | Người nhận nhận nguyên `PK-B` | Ghi nhận giao `PK-B` thành công | `POD-03`, `REC-03` gắn `ATT-03` | `COL-03` thu 500.000 đồng |
| Nộp cuối ngày 3 | Cả hai kiện đã giao | Đợt `DEP-03` gồm `COL-03` | Quỹ xác nhận đủ 500.000 đồng | Tổng đã thu 1.200.000, tổng đã nộp 1.180.000, còn 20.000 chưa giải thích |

Nếu nhân viên sau đó nộp bổ sung 20.000 đồng và quỹ xác nhận đúng khoản bổ sung cho `DEP-01`, phần chênh lệch mới được giải quyết. Không sửa phiếu 680.000 thành 700.000 để làm đẹp số tổng. Việc chuyển trả chủ hàng vẫn là mốc khác, phải có lịch thanh toán và bằng chứng riêng.

### 7.3. Kết quả tổng hợp đúng

Sau ngày 1:

- Hàng: giao 1/2 kiện; vận đơn chưa giao đủ.
- Thông tin: có thể đã cập nhật trễ, nhưng chỉ ghi nhận một hiệu lực cho mỗi sự kiện hợp lệ.
- Chứng từ: `PK-A` có bằng chứng giao và thu; không dùng bằng chứng đó cho `PK-B`.
- Tiền: thu 700.000 đồng; quỹ nhận 680.000 đồng; chênh lệch 20.000 đồng cần xử lý. Nghĩa vụ 500.000 đồng cho `PK-B` chưa đến mốc thu vì chưa giao.

Sau ngày 3, trước khoản nộp bổ sung:

- Hàng: giao đủ 2/2 kiện theo chính sách giả định.
- Tiền: đã thu đủ 1.200.000 đồng nhưng chưa nộp đủ; không hiển thị “đã đối soát COD hoàn tất”.
- Trách nhiệm: không còn giữ hai kiện để giao, nhưng trách nhiệm giải trình phần tiền chênh lệch vẫn còn.

### 7.4. Vì sao cần thiết kế như vậy?

Sản phẩm đầu ra là hồ sơ đối chiếu dưới đây, được lập sau ngày 3 và trước khoản nộp bổ sung. Bộ phận giao nhận xử lý kết quả kiện; bộ phận thu quỹ và đối soát tiền xử lý chênh lệch. Chưa đủ dữ kiện để kết luận vi phạm hay mức bồi thường.

| Phạm vi | Kết quả xác thực | Hồ sơ liên kết | Việc còn mở |
|---|---|---|---|
| `PK-A` trên `WB-417` | Đã giao tại `ATT-01`, thu 700.000 đồng | `POD-01`, `REC-01`, `COL-01`, `DEP-01` | Quỹ mới nhận 680.000 đồng; theo dõi 20.000 đồng chưa giải thích |
| `PK-B` trên `WB-417` | `ATT-02` thất bại, `ATT-03` giao thành công, thu 500.000 đồng | Hồ sơ `ATT-02`, `POD-03`, `REC-03`, `COL-03`, `DEP-03` | Không còn chênh lệch nộp của khoản này |
| Hai kiện thuộc `ORD-417` | Giao đủ 2/2, thu đủ 1.200.000 đồng | Liên kết hai dòng kiện và hai khoản thu hợp lệ | Không coi hai bản tin `COL-01` là hai khoản tiền |
| Tiền của chủ hàng | Quỹ đã nhận tổng 1.180.000 đồng | Xác nhận quỹ của hai đợt | 20.000 đồng chưa giải thích; chuyển trả chủ hàng chưa được chứng minh |

Điều kiện nghiệm thu hồ sơ: tổng theo khoản thu duy nhất phải khớp bảng kê; mỗi POD chỉ xác nhận phạm vi thực sự được nhận; trạng thái giao đủ và trạng thái COD chưa hoàn tất cùng tồn tại được. Khi quỹ xác nhận khoản bổ sung 20.000 đồng gắn đúng `DEP-01`, hồ sơ tăng tổng thực nhận lên 1.200.000 đồng bằng giao dịch bổ sung, không viết lại lịch sử ngày 1.

**Tách hai loại thiếu:** 500.000 đồng chưa thu từ một kiện chưa giao khác bản chất với 20.000 đồng đã thu nhưng chưa nộp đủ. Gộp thành “thiếu 520.000” sẽ làm sai trách nhiệm và quy trình xử lý.

**Tách kết quả giao và tiền:** giao đủ không có nghĩa là đã đóng quỹ. Ngược lại, một khoản tiền chuyển nhầm cũng không chứng minh hàng đã giao.

**Tách việc đến muộn khỏi việc phát sinh mới:** đồng bộ bản tin cũ chỉ cập nhật thông tin về sự kiện đã xảy ra, không tạo lần giao hoặc khoản thu mới.

**Giữ lịch sử điều chỉnh:** nộp bổ sung, sửa gắn nhầm chứng từ hoặc điều chỉnh nghĩa vụ thu phải có dấu vết riêng. Nếu thay số trực tiếp, người đối soát không biết khoản chênh lệch từng tồn tại hoặc ai xử lý nó.

## 8. Quy tắc xử lý ngoại lệ và tiêu chí nghiệm thu

| Tình huống | Quy tắc cần nêu rõ | Kết quả nghiệm thu mong đợi |
|---|---|---|
| Giao một trong hai kiện | Chỉ kiện đủ điều kiện và bằng chứng mới chuyển đã giao; COD dùng phân bổ đã duyệt | Kiện còn lại không tự giao thành công; tổng tiền không tự chia đều |
| Quét trùng | Một lần quét gửi lại không làm tăng số lượng hoặc tiền; quét ở công đoạn khác phải phân biệt | Gửi lại cùng sự kiện không thay đổi tổng đã thu hoặc số kiện đã giao |
| Bản tin về kho đến sau bản tin giao thành công | Đánh giá thời điểm, mối quan hệ nghiệp vụ và bằng chứng; không dùng thứ tự nhận đơn thuần | Lịch sử được bổ sung nhưng không tự lùi trạng thái đã xác thực |
| Thiết bị mất kết nối | Lưu thời điểm phát sinh và thời điểm ghi nhận; đánh dấu dữ liệu chưa đồng bộ | Không bịa thời điểm giao theo lúc máy chủ nhận tin; hiện rõ khoảng chưa xác minh |
| Bằng chứng giao gắn sai kiện | Không kết luận giao xong cho kiện chưa có bằng chứng phù hợp; xử lý bổ sung có dấu vết | Có hồ sơ lỗi, người xử lý và bằng chứng đúng, không âm thầm xóa bản cũ |
| Quỹ nhận ít hơn bảng kê | Mở sai lệch theo đợt và người có trách nhiệm; không đánh dấu nộp đủ | Số phải nộp, đã nhận, chênh lệch và tình trạng xử lý cùng truy được |
| Khách trả ít hơn COD được phê duyệt | Không tự đổi COD để khớp tiền; cần quyết định chấp nhận hoặc từ chối theo quyền hạn | Giao và thu chỉ hoàn tất khi đúng chính sách hoặc có điều chỉnh được phê duyệt |

Một tiêu chí nghiệm thu phải mô tả được dữ kiện đầu vào và hiệu lực không được lặp. Ví dụ cho đồng bộ trùng:

```text
Cho trước COL-01 đã được chấp nhận, số tiền 700.000 đồng,
liên kết PK-A, ATT-01 và REC-01;
Khi cùng bản tin COL-01 được thiết bị gửi lại sau khi khôi phục kết nối;
Thì hệ thống xác nhận đã nhận bản tin,
không tạo khoản thu mới và tổng COD đã thu vẫn là 700.000 đồng.
```

Ví dụ cho nhận bản tin sai thứ tự:

```text
Cho trước PK-A đã giao thành công theo POD-01 được chấp nhận;
Khi một bản tin nhận tại điểm giữ hàng phát sinh trước lần giao
nhưng được truyền lên muộn hơn;
Thì bản tin được lưu trong lịch sử theo đúng ngữ cảnh,
không tự đổi PK-A về đang ở điểm giữ hàng.
Nếu nội dung mâu thuẫn với chuỗi bàn giao đã xác thực,
thì tạo ngoại lệ kiểm tra thay vì âm thầm chọn một trong hai bản tin.
```

## 9. Bảng điều hành phải chỉ ra dòng nào đang lệch

Một bảng tổng hợp chỉ có cột “trạng thái vận đơn” không đủ cho điều hành. Với `WB-417`, nên xem được:

- Tổng kiện, số kiện đã nhận vận chuyển, đang giữ, đã giao và có ngoại lệ.
- Mốc thông tin cuối đã xác thực, sự kiện đến muộn và số bản tin chưa xử lý.
- Bằng chứng giao còn thiếu, bị từ chối hoặc chưa liên kết đúng phạm vi.
- COD được phê duyệt cho hàng đã giao, COD đã thu, tiền đã nhận tại quỹ và chênh lệch.
- Tiền đã chuyển trả chủ hàng và kết quả ghép với bảng kê, nếu đã đến mốc thanh toán.
- Người hoặc bộ phận đang xử lý từng ngoại lệ, cùng thời điểm cần phản hồi.

Không gộp “hàng giao đúng nhưng tiền thiếu” với “không biết kiện đang ở đâu”. Cả hai đều cần xử lý, nhưng người xử lý, bằng chứng và hành động tiếp theo khác nhau. Công nghệ có ích khi giảm thời gian phát hiện và truy trách nhiệm, không phải chỉ khi màn hình có thêm nhiều trạng thái.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Một kiện có POD là chuyển cả vận đơn nhiều kiện sang giao đủ | Tổng hợp ở sai mức hạt khiến kiện chưa giao biến mất khỏi danh sách xử lý | Xác nhận từng kiện, rồi tổng hợp theo phạm vi đã duyệt; một trong hai kiện chỉ là giao một phần |
| Gửi lại bản tin thu thì cộng tiền thêm lần nữa | Nhầm truyền tải với một khoản thu thực tế; bảng kê có tiền ảo | Giữ định danh nguồn, khoản thu và bằng chứng; bản tin phát lại chỉ được ACK, không tăng tổng tiền |
| Bản tin đến cuối cùng luôn thắng | Thiết bị ngoại tuyến gửi lịch sử cũ làm lùi trạng thái giao đã xác thực | So sánh thời điểm phát sinh, chuỗi bàn giao và bằng chứng; lưu dữ liệu đến muộn, đưa mâu thuẫn ra kiểm tra |
| Có POD là đánh dấu nhân viên đã nộp đủ COD | Chứng từ chứng minh giao hàng bị dùng sai mục đích; không phát hiện thiếu quỹ | Kiểm tra biên nhận thu và xác nhận thực nhận ở quỹ như các mốc riêng; POD không thay phiếu nhận tiền |
| Chia đều COD cho các kiện để cho giao một phần | Giá trị từng kiện có thể không bằng nhau; nhân viên thu sai hoặc giao trái chính sách | Lưu phân bổ được chủ hàng phê duyệt; khi thiếu phương án hợp lệ, xin quyết định trước khi giao riêng |
| Gộp tiền chưa thu của kiện chưa giao với tiền đã thu nhưng thiếu nộp | Hai loại nghĩa vụ có người xử lý và bằng chứng khác nhau bị trộn lẫn | Báo cáo riêng nghĩa vụ chưa đến mốc thu và chênh lệch tại đợt nộp; chỉ cộng trong chỉ tiêu có tên, phạm vi rõ ràng |
| Sửa số tiền quỹ đã nhận để khớp bảng kê | Mất lịch sử sai lệch và dấu vết người giải quyết | Giữ phiếu gốc, ghi giao dịch bổ sung hoặc điều chỉnh được phê duyệt, liên kết với đợt bị lệch |

## Bài thực hành

### Bài 1: Phân loại thông tin cuối ngày

Một vận đơn có ba kiện. Kho đã xác nhận bàn giao đủ cho nhân viên. Hai kiện được người nhận nhận và có POD hợp lệ; kiện còn lại chưa giao. COD được duyệt theo kiện lần lượt là 300.000, 450.000 và 250.000 đồng. Hai kiện đầu đã thu đủ; quỹ xác nhận nhận 700.000 đồng.

Hãy lập bảng bốn dòng, tính số tiền đã thu, chênh lệch tại quỹ và phần COD chưa thu. Nêu vì sao ba con số này không được gộp thành một khoản thiếu.

### Bài 2: Trùng sự kiện hay lần giao mới?

Thiết bị gửi hai lần bản tin `EV-21` mô tả lần giao `ATT-21` không gặp người nhận. Ngày hôm sau, `EV-22` ghi nhận lần giao `ATT-22` thành công cùng kiện. Sau đó, một bản tin khác có `event_id=EV-23` lại tham chiếu đúng bằng chứng thu đã được dùng trong `COL-22`.

Xác định hiệu lực nghiệp vụ của từng bản tin và trường hợp nào cần kiểm tra trùng nghiệp vụ thay vì chỉ kiểm tra mã sự kiện.

### Bài 3: Chứng từ đủ đến đâu?

Chủ hàng hỏi vì sao đã có ảnh người nhận cầm hàng nhưng chưa nhận được tiền COD. Hồ sơ hiện có POD hợp lệ, khoản thu 900.000 đồng và xác nhận quỹ nhận đủ 900.000 đồng; chưa có bằng chứng chuyển trả chủ hàng.

Hãy nêu từng mệnh đề đã chứng minh được, mệnh đề còn thiếu và hồ sơ cần kiểm tra tiếp. Không giả định ảnh giao hàng chứng minh được mọi mốc tiền.

### Bài 4: Thiết kế trạng thái khi ba dòng đã về, một dòng còn lệch

`WB-808` gồm `PK-X` và `PK-Y`, được phép giao riêng; COD đã duyệt tương ứng là 200.000 và 400.000 đồng, chỉ giao nguyên kiện. Nhân viên nhận đủ hai kiện theo bảng kê. `PK-X` có POD hợp lệ và khoản thu `COL-X` 200.000 đồng tại `ATT-X1`; bản tin này được truyền hai lần nhưng cùng mã. `PK-Y` thất bại tại `ATT-Y1`, chưa thu tiền, đang giữ tại bưu cục. Quỹ xác nhận nhận 190.000 đồng cho đợt chỉ gồm `COL-X`. Sau đó, bản tin quét vào kho của `PK-X` phát sinh trước `ATT-X1` mới được đồng bộ lên; chưa có giao dịch chuyển trả chủ hàng hay điều chỉnh nào.

Hãy lập một bản ghi tổng hợp vận đơn tách bốn dòng và liệt kê việc còn mở. Viết hai tiêu chí Cho trước–Khi–Thì: một cho bản tin thu gửi lại và một cho sự kiện vào kho đến muộn. Nêu rõ giá trị tiền, số kiện được phép hiển thị và điều gì chưa được kết luận.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** Hàng đã giao 2/3 kiện, kiện thứ ba chưa giao. COD đã thu là 300.000 + 450.000 = 750.000 đồng. Quỹ nhận 700.000 nên có 50.000 đồng đã thu nhưng chưa được xác nhận nộp đủ. COD 250.000 đồng của kiện thứ ba chưa thu vì chưa giao. Phần 50.000 cần kiểm tra trách nhiệm nộp tiền; phần 250.000 cần tiếp tục xử lý giao hoặc kết quả cuối theo chính sách. Bằng chứng phải liên kết với hai kiện đã giao và từng khoản thu. Bảng bốn dòng tối thiểu: **hàng** = hai kiện đã giao, một kiện còn xử lý; **thông tin** = ba mã kiện liên kết vận đơn và các sự kiện giao; **chứng từ** = bảng kê bàn giao, hai POD, biên nhận thu và xác nhận quỹ 700.000; **tiền** = đã thu 750.000, quỹ nhận 700.000, lệch 50.000, chưa thu của kiện còn lại 250.000. Không cộng các loại này thành một khoản thiếu vì khác mốc và trách nhiệm.

2. **Bài 2:** Hai bản tin `EV-21` chỉ có một hiệu lực giao thất bại. `EV-22` là lần giao mới, được giữ riêng dù cùng kiện. `EV-23` có mã sự kiện mới nhưng tham chiếu cùng bằng chứng thu nên cần kiểm tra khả năng ghi trùng một khoản thu; không tự cộng tiền trước khi xác định đây là khoản thu độc lập hợp lệ. Phải phân biệt chống trùng bản tin với chống trùng giao dịch nghiệp vụ vì đổi `event_id` không tự chứng minh có khoản thu mới.

3. **Bài 3:** POD chứng minh kết quả giao trong phạm vi được xác nhận. Khoản thu và xác nhận quỹ chứng minh đã thu 900.000 đồng, quỹ nhận đủ 900.000 đồng, không có chênh lệch tại mốc này. Chưa có bằng chứng chủ hàng đã được chuyển trả. Cần kiểm tra lịch thanh toán, đợt chuyển, số tiền được duyệt, giao dịch thực tế và liên kết khoản chuyển với khoản thu; không kết luận quá hạn nếu chưa biết mốc cam kết. Các chứng từ xác nhận các sự việc khác nhau nên không thể dùng ảnh giao hàng thay giao dịch chuyển trả.

4. **Bài 4:** Bản ghi đúng là **hàng** = giao 1/2 kiện, `PK-Y` ở bưu cục và còn xử lý; **thông tin** = một hiệu lực cho `COL-X`, một lần giao thất bại riêng của `PK-Y`, một sự kiện vào kho đến muộn của `PK-X`; **chứng từ** = POD cho `PK-X`, hồ sơ lần giao thất bại và giữ `PK-Y`, bảng kê bàn giao và xác nhận quỹ; **tiền** = đã thu 200.000, quỹ nhận 190.000, chênh lệch 10.000, COD 400.000 của `PK-Y` chưa thu, chuyển trả chủ hàng chưa được chứng minh. Việc mở gồm tiếp tục xử lý `PK-Y`, giải trình/nộp bù 10.000 và theo dõi chuyển trả theo lịch; không gọi 410.000 là thiếu quỹ. **Tiêu chí 1:** Cho trước `COL-X` đã được chấp nhận 200.000 đồng; Khi cùng bản tin được gửi lại; Thì xác nhận đã nhận, không tạo khoản thu mới, tổng đã thu vẫn 200.000. **Tiêu chí 2:** Cho trước `PK-X` đã được xác nhận giao bởi POD hợp lệ; Khi bản tin vào kho xảy ra trước lần giao tới muộn; Thì bổ sung lịch sử, không lùi kết quả giao; nếu bằng chứng mâu thuẫn thì mở kiểm tra. Vì không có chuyển động hàng hay khoản thu mới, đồng bộ lại không làm vận đơn giao đủ hoặc tăng COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kết thúc một lần giao thất bại không có nghĩa là kết thúc quy trình xử lý kiện?
2. Đơn hàng, kiện hàng, vận đơn và lần giao trả lời bốn câu hỏi khác nhau nào trong hồ sơ đối chiếu?
3. Một ảnh POD của một kiện có thể chứng minh cả vận đơn đã giao và tiền đã nộp đủ không? Điều kiện phạm vi cần kiểm tra là gì?
4. Vì sao cần lưu cả thời điểm phát sinh lẫn thời điểm hệ thống trung tâm ghi nhận sự kiện?
5. Khi quỹ nhận đủ số tiền đã thu, có thể tự kết luận chủ hàng đã nhận COD không? Còn thiếu mốc và hồ sơ nào?
6. Nếu hai mã sự kiện khác nhau cùng chỉ đến một biên nhận thu, vì sao không được coi ngay đó là hai khoản thu độc lập?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Lần giao chỉ là một lần tổ chức giao có kết quả; kiện có thể còn chờ giao lại, đổi phương án hoặc hoàn theo chỉ dẫn. Vì vậy phải giữ kết quả lần giao và trạng thái xử lý kiện ở hai mức khác nhau.
2. Đơn hàng nói về yêu cầu mua bán; kiện nói về đơn vị vật lý đang theo dõi; vận đơn nói về phạm vi dịch vụ vận chuyển; lần giao nói về một lần thực hiện giao cụ thể. Liên kết chúng giúp quy đúng bằng chứng và tiền cho phần hàng đã xử lý, thay vì dùng một mã thay cho mọi thực thể.
3. Không. Phải xác định POD xác nhận đúng những kiện, số lượng và lần giao nào; POD một kiện không tự bao trùm kiện khác. Tiền nộp đủ cần xác nhận thực nhận của nơi nhận tiền, vì POD không chứng minh việc bàn giao quỹ.
4. Hai thời điểm cho thấy thứ tự nghiệp vụ và độ trễ truyền tin, nhất là khi thiết bị ngoại tuyến. Tuy nhiên, thời gian không thay bằng chứng: khi dữ liệu mâu thuẫn, cần kiểm tra thay vì chỉ sắp xếp lại rồi tin bản ghi.
5. Không. Đây mới là mốc tiền đã tới quỹ; còn phải kiểm tra đợt chuyển trả, giao dịch xác thực, phạm vi phân bổ và điều kiện đối soát với chủ hàng. Không suy ra vi phạm thời hạn nếu chưa biết lịch cam kết.
6. Định danh bản tin khác nhau chỉ chứng minh có hai bản ghi nhận, không chứng minh có hai sự việc thu tiền. Cần đối chiếu khoản thu, nguồn và bằng chứng để loại trùng nghiệp vụ, nếu không tổng thu sẽ bị tăng sai.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết luận giao hoặc thu liên kết đúng kiện, vận đơn và lần giao cụ thể.
- [ ] Trạng thái giao một phần không làm biến mất kiện hoặc số lượng còn mở.
- [ ] POD chỉ xác nhận phạm vi hàng và lần giao thực sự có bằng chứng hợp lệ.
- [ ] Bảng kê phân biệt COD được duyệt, đã thu, quỹ đã nhận và đã chuyển trả.
- [ ] Số tiền phải thu khi giao riêng từng kiện có phương án được chủ hàng phê duyệt.
- [ ] Bản tin gửi lại cùng sự kiện không tăng số lần giao, số kiện hoặc tổng tiền.
- [ ] Mã sự kiện mới dùng lại bằng chứng thu được đưa ra kiểm tra trùng nghiệp vụ.
- [ ] Dữ liệu đến muộn giữ cả hai thời điểm, không tự lùi trạng thái đã xác thực.
- [ ] Chênh lệch tiền có phạm vi đợt, người xử lý và hồ sơ bổ sung/điều chỉnh có dấu vết.
- [ ] Tiêu chí nghiệm thu tách giao hàng, nộp quỹ và chuyển trả chủ hàng; chỉ kết luận mốc có chứng cứ.

## Ghi nhớ khi phân tích yêu cầu

Bắt đầu từ kiện, lần giao và khoản thu cụ thể; sau đó mới tổng hợp lên vận đơn hoặc đơn hàng. Với mỗi kết luận “đã xong”, hỏi rõ xong dòng nào, xong cho phạm vi nào, do ai xác nhận và còn trách nhiệm nào chưa kết thúc.

Bốn dòng không cần luôn đồng thời, nhưng phải **liên kết được, đối chiếu được và giải thích được khi lệch nhau**. Khi đã phân biệt đúng hàng chưa giao, thông tin chưa đồng bộ, chứng từ chưa hợp lệ và tiền chưa nộp đủ, quy tắc chuyển trạng thái cùng tiêu chí nghiệm thu mới phản ánh được vận hành thực tế.

## Tài liệu tham khảo

- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): tra cứu khái niệm đơn vị logistics và vai trò của định danh khi nối đơn vị vật lý với dữ liệu giao dịch.
- [GS1: What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-): tham khảo cách diễn đạt thông tin sự kiện theo đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ; không phải schema mẫu của bài.
- [UNECE/UN-CEFACT: White Paper on Integrated Track and Trace for Multimodal Transportation (ECE/TRADE/466)](https://unece.org/info/Trade/CEFACT/pub/364129): tra cứu cách nối định danh và thông tin theo dõi xuyên các bên trong chuỗi vận tải; không dùng tài liệu này để suy ra quy tắc COD hoặc nghĩa vụ hợp đồng của ví dụ.
