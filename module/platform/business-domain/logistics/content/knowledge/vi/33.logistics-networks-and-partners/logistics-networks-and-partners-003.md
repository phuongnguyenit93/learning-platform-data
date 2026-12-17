# Chuyển hàng giữa đường bộ, đường hàng không, đường biển và đường sắt

> **Trọng tâm bài học:** Mô hình hóa các điểm đổi phương thức theo từng kiện, chặng và phạm vi bàn giao, không chỉ theo vị trí của phương tiện. **Nguyên tắc cốt lõi:** Chỉ đổi trạng thái và bên giữ hàng khi có bằng chứng đúng cấp; kết thúc chặng không thay thế bằng chứng giao cuối hoặc đối soát tiền thu hộ.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, đơn vị chứa, chặng và lần giao khi hàng đi qua nhiều đối tác.
- Thiết kế luồng chuyển tiếp giữa đường bộ, hàng không, đường biển và đường sắt, bao gồm chặng nối và điều kiện tiếp nhận.
- Lập quy tắc chuyển trạng thái từ bảng kê bàn giao, danh sách thực xếp và nhật ký sự kiện theo đúng phạm vi bằng chứng.
- Kiểm chứng kết quả nhận một phần, quét trùng, đồng bộ ngoại tuyến và cập nhật sai thứ tự mà không làm mất lịch sử.
- Tính riêng nghĩa vụ thu tại khách và chênh lệch nộp COD khi chỉ một phần kiện được giao.
- Xây dựng tiêu chí nghiệm thu cho thay chuyến, nhận theo đơn vị chứa và bảo vệ dữ liệu giữa các đối tác.

## 1. Bài toán nghiệp vụ nằm ở điểm đổi phương thức

Một kiện hàng có thể rời kho bằng xe tải, đi chặng chính bằng máy bay, tàu biển hoặc tàu hỏa, rồi trở lại mạng lưới đường bộ để giao tận nơi. Với người gửi, đây có thể vẫn là một yêu cầu giao hàng. Với mạng lưới vận hành, đó là nhiều chặng, nhiều lần nhận trách nhiệm và nhiều bộ bằng chứng khác nhau.

Điểm khó không chỉ là chọn phương tiện. Hệ thống phải trả lời được:

- Kiện nào thực sự được bên nhận chấp nhận, kiện nào mới nằm trong kế hoạch?
- Hàng đã vào sân ga, cảng hoặc nhà ga hàng hóa hay đã thực sự lên chuyến?
- Khi một phần hàng đi trước, phần còn lại đang ở đâu và ai giữ?
- Một cập nhật từ đối tác có đủ căn cứ để đổi trạng thái hay chỉ là thông tin dự kiến?
- Khi kiện tới người nhận cuối, khoản thu hộ nào đến hạn và khoản nào chưa phát sinh?

Bài này tập trung vào phân tích luồng vận hành, dữ liệu, bàn giao và ngoại lệ của hàng thương mại thông thường, không nguy hiểm. Các mốc, thời hạn và chứng từ minh họa là quy ước của tình huống học tập, không phải yêu cầu pháp lý hay quy trình áp dụng chung cho mọi tuyến. Việc theo dõi chỉ dùng dữ liệu phục vụ vận chuyển đã được cho phép, minh bạch với các bên có liên quan.

Kết quả cần có khi phân tích một tuyến chuyển phương thức là mô hình đủ để kho, đơn vị chặng chính, trung chuyển, giao nhận và đối soát cùng hiểu: **đơn vị hàng nào, qua chặng nào, chuyển trách nhiệm cho ai, bằng chứng gì và khi nào được đổi trạng thái**.

## 2. Giữ nguyên danh tính hàng khi thay phương tiện

### 2.1. Không dùng một mã để đại diện mọi thứ

| Đối tượng | Ý nghĩa trong luồng chuyển phương thức | Điều không được suy ra |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người mua hoặc chủ hàng; chứa các dòng hàng và cam kết đã thống nhất | Một đơn không nhất thiết là một kiện, một vận đơn hoặc một chuyến |
| Kiện hàng | Đơn vị hàng vật lý được đóng gói, nhận dạng và theo dõi | Quét một kiện không chứng minh các kiện cùng đơn đã có mặt |
| Vận đơn giao nhận | Đối tượng quản lý một yêu cầu vận chuyển theo mô hình doanh nghiệp; liên kết những kiện thuộc phạm vi của nó | Có mã vận đơn không có nghĩa hàng đã được nhận hoặc giao thành công |
| Lô/chuyến gửi với đối tác | Nhóm hàng được đặt chỗ hoặc giao cho một đối tác ở một chặng | Đặt chỗ thành công không chứng minh đã bàn giao đủ hàng |
| Chặng vận chuyển | Một đoạn hành trình có điểm đi, điểm đến, phương thức và bên thực hiện | Hoàn thành một chặng chưa phải hoàn thành giao tận nơi |
| Đơn vị chứa hàng | Pallet, lồng, túi gom hoặc container chứa các kiện trong một khoảng thời gian | Số lượng đơn vị chứa không phải số lượng kiện bên trong |
| Lần bàn giao | Ghi nhận bên giao, bên nhận, phạm vi hàng và kết quả xác nhận | Bên giao bấm hoàn tất không tự động tạo xác nhận của bên nhận |
| Lần giao | Một lần thực hiện giao cho người nhận cuối, có kết quả và bằng chứng riêng | Dỡ hàng ở cảng, sân ga hoặc sân bay không phải một lần giao cho khách |

Trong tài liệu tích hợp, cần ghi rõ ý nghĩa từng mã theo hệ thống của từng đối tác. Mã vận đơn nội bộ, mã lô hàng của hãng vận tải và mã đặt chỗ không mặc nhiên có quan hệ một-một. Không đánh đồng tên gọi của chứng từ các phương thức chỉ vì chúng đều có trường “tracking number”.

### 2.2. Quan hệ cần giữ được lịch sử

Ví dụ vận đơn `W-01` có hai kiện `K-01`, `K-02`. Chặng đường bộ đưa cả hai đến nhà ga hàng hóa, nhưng chỉ `K-01` kịp chuyến đường hàng không đầu tiên. Hệ thống cần giữ:

- `W-01` vẫn liên kết hai kiện, không đổi thành một vận đơn “đã đi hết”.
- Chặng dự kiến và chặng thực tế của từng kiện có thể khác nhau.
- `K-01` thuộc lô thực xuất của chuyến đầu; `K-02` thuộc danh sách tồn và phương án vận chuyển lại.
- Mã đặt chỗ mới cho `K-02` không tạo một đơn hàng mới và không xóa lịch sử kế hoạch cũ.

Tương tự, khi mở pallet hoặc rút hàng khỏi container, cần kết thúc quan hệ chứa cũ và ghi quan hệ mới theo thời gian. Không sửa đè danh sách chứa khiến người tra cứu tưởng rằng một kiện chưa từng nằm trong đơn vị chứa trước đó.

## 3. Bốn phương thức tạo ra các điểm kiểm soát khác nhau

| Phương thức | Điểm vận hành cần mô hình hóa | Bằng chứng thường dùng trong quy trình đã thỏa thuận | Rủi ro suy diễn trạng thái |
|---|---|---|---|
| Đường bộ | Nhận hàng tại kho, xếp xe, rời điểm, đến cổng, vào bến, dỡ và kiểm nhận | Nhật ký quét kiện, bảng kê xếp/dỡ, xác nhận nhận hàng, dữ liệu xe nếu được phép | Xe đến tọa độ kho chưa có nghĩa kho đã nhận đủ kiện |
| Đường hàng không | Đặt chỗ, hạn tiếp nhận hàng, tiếp nhận thực tế, xác nhận xếp chuyến, khởi hành, nhận tại đầu đến | Xác nhận tiếp nhận, danh sách hàng thực xếp, cập nhật chuyến và biên bản bàn giao | Chuyến bay khởi hành không chứng minh mọi kiện trong đặt chỗ đều đã đi |
| Đường biển | Tập kết tại điểm gom hoặc cảng, tiếp nhận đơn vị chứa, xếp tàu, hành trình, dỡ, nhận để đi tiếp | Phiếu giao nhận đơn vị chứa, số niêm phong nếu có, danh sách thực xếp/dỡ, xác nhận bên nhận | Tàu cập cảng không đồng nghĩa hàng đã được dỡ hoặc sẵn sàng giao cho chặng sau |
| Đường sắt | Đưa hàng đến ga/bãi, kiểm nhận, gán hàng vào đơn vị vận chuyển, xác nhận xếp và khởi hành, dỡ tại ga đến | Bảng kê tiếp nhận/xếp dỡ, mã toa hoặc đơn vị chứa, xác nhận đoàn/chuyến tương ứng | Đoàn tàu đã chạy không đủ để kết luận một kiện đã lên đúng chuyến |

Tên sự kiện thực tế tùy đối tác. BA cần lấy một ca vận hành cụ thể và hỏi “ai ghi, ghi lúc nào, ghi cho đơn vị nào, dựa vào bằng chứng nào”, thay vì chỉ lấy danh mục trạng thái của hãng rồi đổi sang tên nội bộ.

Không nên đưa mọi phương thức vào cùng một chuỗi cứng như `PICKED_UP → IN_TRANSIT → DELIVERED`. Có thể giữ các nhãn tổng hợp để phục vụ khách hàng, nhưng bên dưới phải còn mốc chặng, nơi lưu hàng và trách nhiệm bàn giao để xử lý ngoại lệ.

## 4. Một luồng chuyển phương thức có thể kiểm soát được

Sơ đồ dưới đây áp dụng tại một điểm đổi phương thức; nhánh hàng chờ được xử lý theo kiện, không chặn hoặc nhận thay cho phần hàng đã đủ điều kiện.

```mermaid
flowchart TD
    A["Lập tuyến và bảng kê dự kiến theo kiện"] --> B["Đường bộ đưa hàng tới điểm chuyển"]
    B --> C["Đối chiếu mã, điều kiện nhận và phạm vi bằng chứng"]
    C --> D{"Bên nhận chấp nhận kiện?"}
    D -->|Không| E["Giữ tại điểm chờ, ghi bên giữ và ngoại lệ"]
    E --> F["Khắc phục hoặc duyệt phương án chặng mới"]
    F --> C
    D -->|Có| G["Chốt bàn giao theo tập kiện được nhận"]
    G --> H["Xác nhận thực xếp lên chuyến chặng chính"]
    H --> I["Ghi khởi hành cho đúng tập thực xếp"]
    I --> J["Dỡ và xác nhận nhận tại đầu đến"]
    J --> K["Bàn giao đường bộ chặng cuối"]
    K --> L["Ghi lần giao, POD và tiền thực thu"]
    L --> M["Đối chiếu bảng kê COD với tiền thực nộp"]
```

Nếu kiện đã được nhận nhưng chưa được xếp, nó dừng ở bước chờ thực xếp, không được kéo theo sự kiện khởi hành cấp chuyến. Đường biển hoặc đường sắt có thể thêm điểm gom/rút đơn vị chứa và chặng đường bộ nối giữa hai đầu mối; mỗi lần nhận thực tế vẫn phải giữ phạm vi chứng nhận.

### Bước 1: Lập tuyến và điều kiện chuyển tiếp

Tuyến dự kiến phải chỉ rõ các chặng, điểm chuyển, đối tác, đơn vị hàng, giờ tiếp nhận cuối và thời gian đệm. Thời gian đệm bao gồm hoạt động thực tế như chờ vào bãi, dỡ hàng, kiểm đếm, xử lý sai nhãn và bàn giao cho đơn vị chặng chính, không chỉ thời gian xe chạy.

Cần tách ít nhất ba mốc: giờ chặng trước dự kiến đến, hạn chặng sau tiếp nhận và giờ chặng sau dự kiến khởi hành. Đến trước giờ khởi hành nhưng sau hạn tiếp nhận vẫn có thể lỡ chuyến.

### Bước 2: Chuẩn bị phạm vi bàn giao

Bên giao lập danh sách dự kiến theo mã kiện và đơn vị chứa, kèm phiên bản danh sách. Các thông tin cần thiết gồm điểm đến kế tiếp, nhãn, số lượng, khối lượng theo nguồn đo đã thống nhất, tình trạng bên ngoài và tham chiếu đặt chỗ. Chỉ chia sẻ dữ liệu người gửi/người nhận trong phạm vi bên nhận thực sự cần cho chặng của họ.

### Bước 3: Kiểm tra điều kiện tại điểm nhận

Điểm nhận xác định hàng có đúng tuyến, đúng đặt chỗ, đúng nhãn và đáp ứng điều kiện vận hành đã thỏa thuận hay không. Hàng chưa đủ điều kiện phải có khu vực giữ và người phụ trách, không bị biến mất khỏi danh sách vì “chưa nhận lên hệ thống”.

Ví dụ sai nhãn có thể khiến một kiện bị giữ lại trong khi ba kiện khác được nhận. Việc sửa nhãn phải giữ được mã kiện gốc và dấu vết thay nhãn, tránh sinh một kiện mới rồi mất liên kết với kiện cũ.

### Bước 4: Đối chiếu thực tế và xác nhận trách nhiệm

Đối chiếu danh sách dự kiến với hàng thực kiểm theo từng kiện hoặc theo đơn vị chứa đã được hai bên chấp thuận. Ghi rõ:

- Hàng được chấp nhận.
- Hàng bị từ chối và lý do.
- Hàng dự kiến nhưng chưa có mặt.
- Hàng có mặt nhưng không thuộc danh sách.
- Hàng đang chờ hai bên làm rõ, chưa chốt trách nhiệm mới.

Một lần bàn giao có thể có kết quả một phần. Chỉ những đơn vị được bên nhận chấp nhận mới được chuyển bên giữ theo quy tắc đã thống nhất. Phạm vi chứng nhận phải rõ: nhận một container nguyên niêm phong không có cùng ý nghĩa với kiểm đếm từng kiện bên trong.

### Bước 5: Ghi nhận thực xếp và thực khởi hành

Danh sách thực xếp phải phản ánh hàng thực sự lên chuyến, không sao chép nguyên danh sách đặt chỗ. Hàng được nhận tại ga/cảng nhưng chưa được xếp vẫn đang ở điểm trung chuyển. Khi phát sinh sự kiện khởi hành của phương tiện, chỉ cập nhật những kiện có quan hệ thực xếp hợp lệ với chuyến đó.

### Bước 6: Nhận tại đầu đến và bàn giao chặng sau

Các mốc phương tiện đến, hàng được dỡ, hàng được đối tác đầu đến tiếp nhận và hàng sẵn sàng cho chặng sau cần phân biệt. Nếu tuyến có xe trung chuyển giữa hai nhà ga hoặc hai bãi, đoạn xe đó là một chặng thực, có bên giữ hàng và bàn giao riêng; không coi là một “khoảng trống hệ thống”.

### Bước 7: Giao cuối và kết thúc nghĩa vụ liên quan

Chỉ luồng giao cuối mới tạo kết quả lần giao cho người nhận: giao đủ, giao một phần theo thỏa thuận, không giao được hoặc kết quả khác đã định nghĩa. Bằng chứng giao hàng phải chỉ ra kiện nào, người nhận được phép nào, thời điểm nào và số tiền thu thực tế nếu có thu hộ.

Hoàn thành giao hàng và hoàn thành đối soát tiền là hai kết quả riêng. Cảng hoặc hãng vận tải chặng chính xác nhận giao cho đối tác nội địa không phải bằng chứng người mua đã nhận hàng, cũng không phải bằng chứng COD đã thu đủ.

## 5. Mô hình tuyến, chặng và bàn giao

### 5.1. Tách kế hoạch khỏi thực hiện

Một chặng nên lưu được:

- Mã chặng, thứ tự trong tuyến, phương thức, điểm đi và điểm đến.
- Đối tác dự kiến và bên thực hiện thực tế nếu có thay đổi được phép.
- Chuyến/đặt chỗ liên quan và phiên bản kế hoạch.
- Các mốc thời gian dự kiến, cam kết và thực tế, với múi giờ rõ ràng.
- Tập kiện dự kiến, tập kiện được nhận, tập kiện thực xếp, tập kiện được nhận tại đầu đến.
- Bàn giao đầu đi và bàn giao đầu đến.
- Ngoại lệ mở, phạm vi ảnh hưởng và người có trách nhiệm xử lý.

Không đóng chặng chỉ vì phương tiện đã đến nếu phạm vi hàng cần xác nhận còn thiếu. Nếu nghiệp vụ cho phép đóng chặng vận tải trước khi hoàn tất xử lý chênh lệch, phải giữ một hồ sơ ngoại lệ còn mở và không xóa phần hàng chưa đối chiếu.

### 5.2. Bốn trục trạng thái nên xem độc lập

| Trục | Ví dụ trạng thái hoặc giá trị | Câu hỏi trả lời |
|---|---|---|
| Thực hiện vận chuyển | Chờ nhận, đã nhận tại điểm chuyển, đã xếp, đang đi chặng, đã nhận đầu đến | Hàng đã đi đến bước vật lý nào? |
| Bên giữ hàng và xác nhận bàn giao | Bên A giữ; A đề nghị giao B; B chấp nhận một phần; đang tranh lệch | Ai đang giữ và ai đã xác nhận phạm vi nào? |
| Ngoại lệ/chất lượng dữ liệu | Sai nhãn, chưa đủ điều kiện nhận, sai tuyến, thiếu bằng chứng, sự kiện đến muộn | Điều gì cản trở xử lý hoặc làm giảm độ tin cậy? |
| Giao cuối và tiền thu hộ | Chưa giao; giao một phần; đã giao; đã thu; chờ nộp; lệch đối soát | Nghĩa vụ với người nhận và tiền đã đến đâu? |

Ví dụ một kiện có thể “đã nhận tại điểm trung chuyển”, do đối tác B giữ, có ngoại lệ lỡ chuyến và chưa phát sinh lần giao cuối. Gộp thành một trạng thái “thất bại” sẽ che mất nơi giữ hàng và việc cần làm tiếp.

Bên giữ vật lý, bên tổ chức vận chuyển và đầu mối xử lý ngoại lệ có thể khác nhau. Nếu dùng một trường “đối tác chịu trách nhiệm”, phải giải thích đó là trách nhiệm nào. Các trường này phục vụ vận hành theo thỏa thuận, không tự kết luận trách nhiệm pháp lý hay bồi thường.

## 6. Dữ liệu và bằng chứng qua ranh giới đối tác

### 6.1. Bản ghi sự kiện tối thiểu

Ví dụ một sự kiện quét xác minh kiện tại điểm chuyển:

```json
{
  "event_id": "EV-K02-0902",
  "source_partner": "AIR-HANDLER-C",
  "event_type": "PARCEL_SCANNED_AT_HANDOVER",
  "parcel_id": "K-02",
  "internal_waybill_id": "W-01",
  "leg_id": "L-AIR-01",
  "handover_id": "H-02",
  "location_id": "AIR-HUB-ORIGIN",
  "occurred_at": "D 09:02 +07:00",
  "received_at": "D 11:10 +07:00",
  "manifest_version": 2,
  "evidence_ref": "EVIDENCE-H02-K02",
  "capture_mode": "OFFLINE_THEN_SYNC"
}
```

`D` là ngày giả định của tình huống, không phải định dạng ngày dùng cho hệ thống thật. Hệ thống triển khai phải dùng thời gian máy có ngày và múi giờ đầy đủ. Bản ghi minh họa cũng không có nghĩa rằng cứ quét là chuyển trách nhiệm; phải kiểm tra loại sự kiện, phạm vi xác nhận và bằng chứng bàn giao.

Cần phân biệt:

- **Thời điểm xảy ra:** lúc thao tác hoặc sự kiện thực tế xảy ra theo nguồn cung cấp.
- **Thời điểm hệ thống nhận:** lúc nền tảng tiếp nhận bản ghi.
- **Thời điểm xác minh/hiệu chỉnh:** lúc người có quyền xác nhận một dữ liệu bị nghi ngờ.

Không thay thời điểm xảy ra bằng giờ đồng bộ để tạo một hành trình có vẻ trơn tru. Nếu đồng hồ thiết bị lệch hoặc không xác minh được thứ tự, đánh dấu chất lượng thời gian và đưa vào xử lý, không tự sắp xếp chỉ theo giờ thiết bị.

### 6.2. Mỗi bằng chứng có phạm vi riêng

| Bằng chứng | Có thể hỗ trợ xác nhận | Không tự chứng minh |
|---|---|---|
| Nhật ký quét kiện tại điểm nhận | Kiện được ghi nhận ở địa điểm/thao tác xác định, nếu mã và nguồn hợp lệ | Bên nhận đã chấp nhận trách nhiệm nếu quy trình còn bước xác nhận |
| Biên bản/bảng kê bàn giao đã xác nhận | Bên nhận chấp nhận phạm vi ghi trên biên bản | Các kiện ngoài phạm vi hoặc số lượng chi tiết chưa được kiểm |
| Danh sách thực xếp | Kiện hoặc đơn vị chứa được gán thực tế vào chuyến | Chuyến đã khởi hành hoặc người nhận cuối đã nhận |
| Cập nhật phương tiện khởi hành | Chuyến đã rời điểm theo nguồn được chấp nhận | Những kiện chỉ đặt chỗ nhưng chưa thực xếp đã đi cùng |
| Bằng chứng giao hàng | Kết quả một lần giao cuối theo kiện và người nhận | Tiền đã được nộp về đơn vị đối soát |
| Bảng kê COD và giao dịch nộp tiền | Nghĩa vụ thu, số đã thu, số đã nộp và chênh lệch theo phạm vi | Vị trí vật lý hiện tại của mọi kiện trong vận đơn |

Nền tảng cần tham chiếu bằng chứng gốc đủ để kiểm tra lại, hạn chế sao chép ảnh, chữ ký hoặc thông tin cá nhân sang những đối tác không cần dùng. Nhật ký sửa dữ liệu phải giữ nguồn, người sửa, thời điểm, lý do và bản ghi bị thay thế.

## 7. Quy tắc nghiệp vụ cho chuyển phương thức

### R01. Không chuyển “dự kiến” thành “thực tế”

Tạo đặt chỗ, phát hành mã vận đơn hoặc khai báo bảng kê chỉ tạo quan hệ kế hoạch. Chuyển trạng thái thực nhận/thực xếp phải có sự kiện và bằng chứng phù hợp với cấp đơn vị hàng.

### R02. Mỗi bàn giao phải có tập dự kiến và kết quả đối chiếu

Với một tập dự kiến cố định, tại thời điểm chốt đối chiếu, các kiện phải được phân loại rõ: được nhận, bị từ chối, chưa xuất trình hoặc đang chờ xác minh. Các tập này không trùng nhau. Hàng ngoài danh sách được theo dõi riêng, không cộng vào “đã nhận đủ” để bù cho một kiện khác bị thiếu.

Số kiện nhận đủ không bù được sai danh tính. Giao nhầm một kiện và thiếu một kiện vẫn là hai vấn đề, dù tổng số không đổi.

### R03. Phải rõ quy tắc nhận theo đơn vị chứa

Nếu hai bên nhận theo container nguyên niêm phong, hệ thống có thể ghi nhận đơn vị chứa đã nhận, số niêm phong và tình trạng quan sát được. Danh sách kiện bên trong vẫn mang nguồn “theo khai báo/bảng kê” cho tới khi có kiểm đếm ở cấp kiện hoặc bằng chứng được quy trình chấp nhận. Không hiển thị “đã quét đủ 100 kiện” chỉ vì quét mã một container có bảng kê 100 kiện.

### R04. Cho phép chia chặng theo kiện, không làm mất phần còn lại

Một vận đơn có thể có nhiều nhóm kiện đi các chuyến khác nhau. Sau chia chuyến, mọi kiện vẫn phải thuộc một phương án đang hoạt động hoặc một ngoại lệ có chủ xử lý. Không tạo đồng thời hai chỉ dẫn vận chuyển còn hiệu lực cho cùng kiện tại cùng thời điểm nếu chúng có thể khiến hai bên cùng tổ chức lấy hàng.

### R05. Chuyển trách nhiệm theo phạm vi được xác nhận

Với bàn giao nhận ba trên bốn kiện, chỉ chuyển bên giữ đối với ba kiện được chấp nhận. Kiện còn lại phải giữ bên giữ trước đó hoặc trạng thái tranh lệch có căn cứ; không dùng trạng thái toàn lô để chuyển cả bốn.

### R06. Sự kiện lặp không được tạo thêm hàng hay tiền

Cùng `source_partner + event_id` nhận nhiều lần chỉ có một hiệu lực nghiệp vụ. Hai mã sự kiện khác nhau nhưng cùng ghi nhận một lần quét có thể là trùng thao tác, cần quy tắc nhận diện phù hợp. Không được coi hai lần quét gần nhau là hai kiện; cũng không được xóa một lần bàn giao thực mới chỉ vì nó có cùng mã kiện với lần trước.

### R07. Đến muộn không đồng nghĩa xảy ra sau

Một sự kiện đồng bộ muộn có thể bổ sung lịch sử chặng trước mà không kéo lùi trạng thái hiện tại. Hệ thống kiểm tra chuỗi chặng, nguồn và quan hệ nhân quả; trường hợp mâu thuẫn phải mở ngoại lệ, không chỉ lấy bản ghi nhận cuối cùng làm sự thật.

### R08. Thay chuyến phải giữ lịch sử và phạm vi được duyệt

Khi lỡ chuyến, ghi lý do, kiện ảnh hưởng, phương án mới, dự báo giao mới và việc thay đổi cam kết. Thay đường biển bằng đường hàng không có thể đổi chi phí, năng lực và cách gom hàng; không tự động coi đó là một thay đổi không cần thẩm quyền. Quy tắc phê duyệt cần quy định ai được đổi trong giới hạn nào và việc xác nhận với khách do ai thực hiện.

### R09. Chặng kết thúc không đóng giao cuối

Hoàn tất đường sắt tại ga đến chỉ làm hàng sẵn sàng bước tiếp theo khi điều kiện đầu đến đã đủ. Chỉ đóng giao cuối sau bằng chứng giao theo yêu cầu vận đơn. Việc không kịp nối chuyến không tự tạo kết quả “giao không thành công” nếu chưa có một lần giao cuối.

### R10. COD gắn với kết quả giao và thỏa thuận thu

Giao một phần chỉ được thu theo quy tắc đã thỏa thuận, chẳng hạn khoản phân bổ sẵn cho các kiện được giao. Không tự chia đều tiền thu hộ theo số kiện, theo khối lượng hoặc theo số chặng. Nếu không có quy tắc giao/thu một phần rõ ràng, cần chặn xác nhận giao một phần và chuyển đầu mối xử lý thay vì tự tính tiền.

Tiền thu hộ không bị nhân lên khi cùng vận đơn đi qua nhiều đối tác. Cần phân biệt khoản khách phải trả khi giao, khoản đã thu, khoản phải nộp, khoản thực nộp và phí được phép khấu trừ. Chỉ khấu trừ phí nếu có quy tắc rõ, không lấy một khoản phí chưa xác nhận để làm biến mất chênh lệch.

### R11. Hiệu chỉnh không xóa dấu vết

Sai mã chuyến, sai nhãn hoặc quét sai kiện phải được đánh dấu và hiệu chỉnh có liên kết đến bản gốc. Không xóa bản ghi gốc rồi chèn một hành trình hoàn hảo. Người dùng phải phân biệt trạng thái vận hành đã xác minh với cập nhật đang tranh lệch.

## 8. Áp dụng theo từng điểm đổi phương thức

### 8.1. Đường bộ → đường hàng không → đường bộ

Tại đầu đi, BA cần làm rõ hạn tiếp nhận thực tế của đối tác hàng không, thời gian kiểm nhận và quy tắc xử lý hàng chưa đạt điều kiện. Một xe tới đúng giờ nhưng có một kiện sai nhãn không làm mọi kiện cùng xe phải có cùng kết quả.

Các quan hệ quan trọng là kiện ↔ bảng kê nhận ↔ lô thực xếp ↔ chuyến bay. Nếu chuyến bay thay đổi nhưng mã đặt chỗ giữ nguyên, hệ thống vẫn cần lưu được chuyến thực tế theo từng kiện. Ở đầu đến, việc chuyển cho xe giao cuối cần thêm bằng chứng nhận của bên đường bộ, không chỉ cập nhật “máy bay đã hạ cánh”.

### 8.2. Đường bộ ↔ đường biển

Cần xác định nơi thay đổi cấp theo dõi: gom kiện thành pallet/container, giao đơn vị chứa cho bên tiếp theo, hoặc mở đơn vị chứa để phân lại hàng. Mã container, số niêm phong và danh sách chứa phải có thời điểm hiệu lực.

Nếu hàng đi chung một đơn vị chứa rồi được tách tại đầu đến, trạng thái cấp container chỉ cung cấp thông tin trong phạm vi container. Sau khi mở và chia hàng, mỗi kiện có thể theo tuyến khác. Thông tin “container được dỡ” không đủ để tự xác nhận từng kiện đã giao cho đơn vị giao cuối.

Nếu điểm nhận chưa cho phép đưa hàng sang chặng sau theo điều kiện vận hành đã thống nhất, hệ thống cần giữ trạng thái chờ xử lý cụ thể. Không biến việc phương tiện đến cảng thành điều kiện duy nhất để lên lịch xe đến lấy hàng chắc chắn.

### 8.3. Đường bộ ↔ đường sắt

Cần quản lý điểm xe giao/nhận với ga hoặc bãi, quan hệ hàng với toa hoặc đơn vị chứa và danh sách thực xếp theo chuyến. Thay toa hoặc điều chuyển đơn vị chứa phải cập nhật quan hệ theo thời gian, tránh để một mã toa cũ tiếp tục kéo theo trạng thái của kiện đã chuyển đi.

Ở đầu đến, tách mốc đoàn tàu đến khỏi mốc hàng đã dỡ và sẵn sàng cho xe nhận. Nếu xe tới sớm, cần biết xe đang chờ hàng hay hàng đang chờ xe để phân tích nguyên nhân chậm nối chặng.

### 8.4. Đường biển ↔ đường sắt hoặc đường hàng không ↔ đường sắt

Không giả định hai phương thức nối trực tiếp chỉ vì bản đồ có cảng, sân bay và ga gần nhau. Nếu có di chuyển qua bãi trung gian, xe đưa đón hoặc điểm gom, mô hình phải thể hiện chặng nối đó và các lần bàn giao thật.

Một đơn vị chứa có thể được chuyển nguyên trạng hoặc phải rút hàng, phân loại, đóng lại. Hai phương án này có số điểm kiểm đếm, cơ hội phát sinh chênh lệch và thời gian chờ khác nhau. BA phải xác định phương án vận hành trước khi chốt luồng trạng thái và tiêu chí “đã chuyển tiếp”.

## 9. Ngoại lệ cần thiết kế ngay từ đầu

| Tình huống | Cách thể hiện đúng | Hành động vận hành và bằng chứng cần có |
|---|---|---|
| Bên nhận chỉ nhận một phần | Tập kiện được nhận và tập chưa nhận tách biệt | Chốt danh sách hai bên; giữ vị trí, bên giữ và phương án cho phần còn lại |
| Quét lặp tại cùng điểm | Lưu dấu vết tiếp nhận nhưng không tăng số kiện nhận | Kiểm tra định danh sự kiện và lần thao tác; không nhân đôi bàn giao hoặc COD |
| Sự kiện đến sai thứ tự | Lưu lịch sử theo thời điểm và ngữ cảnh, không kéo lùi tự động | Kiểm tra bằng chứng gốc, đồng hồ và chuỗi chặng; mở ngoại lệ nếu mâu thuẫn |
| Mất kết nối tại bãi | Ghi thời điểm thao tác, thiết bị, người thao tác và lần đồng bộ | Có phương án xác nhận nhận hàng khi ngoại tuyến; khi đồng bộ không tạo lần bàn giao thứ hai |
| Hàng đã nhận nhưng không lên chuyến | Đang ở điểm chuyển, chưa khởi hành trên chặng đó | Danh sách tồn, bên giữ, lý do rớt chuyến và phương án tiếp theo |
| Có hàng ngoài bảng kê | Ngoại lệ hàng thừa/sai phạm vi, chưa tự gán vào đơn thiếu | Giữ ở khu vực kiểm soát; xác minh mã, nhãn và nguồn giao |
| Đổi chuyến hoặc đổi phương thức | Kế hoạch mới có phiên bản, hàng ảnh hưởng và quyết định | Ghi phê duyệt cần thiết, dự kiến giao mới và bàn giao mới phát sinh |
| Niêm phong khác ghi nhận trước | Ngoại lệ cần xác minh, không tự kết luận mất hàng | Đối chiếu lần thay hợp lệ, bằng chứng ảnh/biên bản và người xác nhận |
| Giao một phần, thu thiếu so với toàn đơn | Chưa chắc là lệch nếu mới phát sinh nghĩa vụ thu một phần | Đối chiếu phân bổ tiền, kiện đã giao, POD và khoản thực thu |
| Đã thu đủ nhưng nộp thiếu | Ngoại lệ đối soát tiền, tách khỏi trạng thái kiện | Đối chiếu bảng kê thu, giao dịch nộp, khấu trừ được phép và người phụ trách |

Mỗi ngoại lệ cần có đầu mối, thời điểm phát sinh, hạn xử lý theo thỏa thuận, cách nâng mức và điều kiện đóng. Không đặt thời hạn mặc định giống nhau cho mọi phương thức nếu lịch chuyến và giờ hoạt động khác nhau. Chỉ định người theo dõi chưa đủ; phải rõ ai có quyền xác nhận dữ kiện và ai có quyền duyệt phương án mới.

## 10. Ví dụ hoàn chỉnh — Tình huống A: bốn kiện, một kiện lỡ chặng hàng không

### 10.1. Dữ kiện

Đây là tình huống độc lập, mọi thời điểm cùng ngày `D`, múi giờ `+07:00`. Hàng là sản phẩm thương mại thông thường. Tuyến dự kiến gồm `L-ROAD-01 → L-AIR-01 → L-ROAD-02`.

| Đơn hàng | Vận đơn | Kiện | Khối lượng | COD được phân bổ theo thỏa thuận |
|---|---|---|---:|---:|
| O-01 | W-01 | K-01 | 6 kg | 350.000 đồng |
| O-01 | W-01 | K-02 | 4 kg | 250.000 đồng |
| O-02 | W-02 | K-03 | 5 kg | 150.000 đồng |
| O-02 | W-02 | K-04 | 5 kg | 250.000 đồng |

Khách đã đồng ý giao một phần theo kiện và thu đúng khoản phân bổ trên. Không có phí khấu trừ trong bảng kê COD của tình huống. Kho A giao cho đối tác đường bộ B; bên tiếp nhận hàng không là C; đối tác giao cuối là E. Các xác nhận nhận đầu đến và bàn giao cho E của ba kiện đi chuyến đầu đều hợp lệ.

Diễn biến:

1. **07:10:** A và B xác nhận `H-01`: B nhận đủ bốn kiện, tổng 20 kg theo bảng kê đã đối chiếu.
2. **09:00:** Tại `H-02`, B xuất trình bốn kiện. C chấp nhận `K-01`, `K-02`, `K-03`; từ chối `K-04` vì nhãn không khớp bảng kê. Biên bản nêu rõ `K-04` vẫn do B giữ tại khu vực chờ xử lý. Phạm vi C nhận là ba kiện, 15 kg.
3. **09:02:** C quét bổ sung `K-02` khi thiết bị ngoại tuyến; bản ghi chỉ đồng bộ về lúc **11:10**. Biên bản `H-02` đã có xác nhận hợp lệ, nên lần quét này không phải một lần chuyển trách nhiệm mới.
4. **09:05:** Nguồn gửi lại cùng sự kiện quét `K-01` hai lần với cùng mã sự kiện.
5. Hạn tiếp nhận là **09:15**. `K-04` chưa khắc phục nhãn kịp nên không đi chuyến đầu.
6. **10:00:** Danh sách thực xếp của `L-AIR-01` có đúng ba kiện `K-01`, `K-02`, `K-03`. **10:20:** chuyến khởi hành. Một cập nhật khác gán nhầm `K-04` vào trạng thái đã đi chuyến này, nhưng không có xác nhận thực xếp cho kiện đó và mâu thuẫn với biên bản giữ hàng của B.
7. **11:05:** Đầu đến xác nhận nhận đủ ba kiện đi chuyến đầu. Sau đó ba kiện được bàn giao hợp lệ cho E để thực hiện `L-ROAD-02`.
8. **14:00:** Lần giao `A-01` của `W-01` giao cả `K-01`, `K-02`, thu 600.000 đồng. Lần giao `A-02` của `W-02` giao `K-03`, thu 150.000 đồng; kết quả là giao một phần. Hai lần giao có POD chỉ rõ kiện đã giao và tiền đã thu. `K-04` chưa có lần giao cuối.
9. **19:00:** Bảng kê ghi E đã thu 750.000 đồng; giao dịch nộp thực tế được đối chiếu là 740.000 đồng.

### 10.2. Cách đọc đúng kết quả

- Chặng hàng không đầu tiên vận chuyển ba kiện, không phải bốn. Tỷ lệ kiện thực đi trên số kiện dự kiến của riêng chuyến này là `3/4 = 75%`; khối lượng thực đi là 15 kg trên 20 kg dự kiến. Hai chỉ số tình cờ cùng bằng 75% trong bộ số liệu này, không có nghĩa tỷ lệ kiện luôn bằng tỷ lệ khối lượng.
- `W-01` giao đủ hai trên hai kiện. `W-02` mới giao một trên hai kiện. Không dùng tỷ lệ 75% toàn nhóm để mô tả từng vận đơn.
- `K-04` chưa đi chặng hàng không đầu, vẫn thuộc phạm vi B giữ theo bằng chứng đã nêu. Cần xử lý nhãn và lập phương án chặng tiếp, không đánh dấu đã mất hoặc đã giao thất bại cho khách.
- Bản đồng bộ `K-02` lúc 11:10 bổ sung lịch sử 09:02. Nó không đưa kiện từ “đã nhận đầu đến” quay về “đang nhận tại đầu đi”.
- Hai bản sao sự kiện `K-01` không làm số kiện C nhận thành bốn hay số kiện vận chuyển thành năm.
- Cập nhật `K-04` “đã khởi hành” cần bị giữ khỏi luồng đổi trạng thái được tin cậy và mở xử lý mâu thuẫn. Không vì đó là bản ghi mới hơn mà chuyển bên giữ từ B sang C.

### 10.3. Tách hai bài toán COD

Nghĩa vụ thu phát sinh từ các kiện đã giao theo thỏa thuận:

`350.000 + 250.000 + 150.000 = 750.000 đồng`.

Số đã thu theo bằng chứng là 750.000 đồng, vì vậy ở cấp thu tại khách chưa có chênh lệch trong dữ kiện này. Khoản 250.000 đồng gắn với `K-04` là nghĩa vụ chưa phát sinh do kiện chưa giao, không phải khoản E đã thu thiếu.

Ở cấp nộp tiền, chênh lệch là:

`750.000 phải nộp − 740.000 thực nộp = 10.000 đồng chưa đối soát đủ`.

Không đóng hồ sơ COD của phần đã thu chỉ vì các kiện đã có POD. Đồng thời, không kéo trạng thái vận chuyển của ba kiện đã giao quay lại “chưa giao” vì thiếu 10.000 đồng nộp tiền.

### 10.4. Phương án cho kiện còn lại

Phương án tiếp theo cho `K-04` cần tham chiếu kiện và vận đơn cũ, ghi bước khắc phục nhãn, xác nhận đủ điều kiện nhận và chặng/chuyến mới. Nếu đổi sang đường bộ thay vì chờ chuyến bay sau, phải áp dụng quyền duyệt thay đổi và cam kết liên quan. Không tự đánh dấu `H-02` nhận đủ bốn kiện sau khi `K-04` được nhận ở một lần bàn giao khác.

### 10.5. Sản phẩm đầu ra: bảng quyết định và kết quả cuối ngày

Bảng dưới là đầu ra nghiệp vụ đã chốt từ dữ kiện đến 19:00; trạng thái hiện tại không thay cho lịch sử chặng đã hoàn thành. Các mã bằng chứng là tham chiếu đã nêu trong tình huống, không phải tệp đính kèm mới.

| Kiện / vận đơn | Chặng hàng không đầu | Kết quả cuối ngày và bên giữ | Bằng chứng quyết định | Nghĩa vụ thu và kết quả |
|---|---|---|---|---|
| K-01 / W-01 | Thực đi | Đã giao người nhận cuối | H-02 nhận, danh sách thực xếp, nhận đầu đến, POD A-01 | Phải thu 350.000 đồng; đã thu 350.000 đồng |
| K-02 / W-01 | Thực đi | Đã giao người nhận cuối | Như K-01; quét 09:02 nhận lúc 11:10 chỉ bổ sung lịch sử | Phải thu 250.000 đồng; đã thu 250.000 đồng |
| K-03 / W-02 | Thực đi | Đã giao người nhận cuối; W-02 còn giao một phần | H-02 nhận, danh sách thực xếp, nhận đầu đến, POD A-02 | Phải thu 150.000 đồng; đã thu 150.000 đồng |
| K-04 / W-02 | Không thực đi | B giữ tại khu chờ; ngoại lệ nhãn và cập nhật sai đang cần xử lý | H-02 từ chối và không có xác nhận thực xếp | 250.000 đồng chưa phát sinh nghĩa vụ thu; chưa có lần giao cuối |

Quyết định vận hành hoàn chỉnh gồm:

- Chấp nhận các kết quả giao A-01 và A-02, tổng thực thu 750.000 đồng; giữ W-02 ở kết quả giao một phần.
- Giữ nguyên H-02 nhận ba kiện. B xử lý nhãn K-04 và đề xuất chặng mới theo thẩm quyền; chỉ chuyển bên giữ khi có bàn giao mới hợp lệ.
- Cô lập cập nhật sai “K-04 đã khởi hành” khỏi trạng thái tin cậy, lưu nguồn và lý do mâu thuẫn. Phát lại các sự kiện trùng không tạo hiệu lực mới.
- Mở chênh lệch nộp tiền của E là 10.000 đồng, với bảng kê 750.000 đồng và giao dịch nộp 740.000 đồng làm căn cứ; chưa đóng đối soát cho phần đã thu.

### 10.6. Vì sao chọn thiết kế này?

1. **Tập kiện là đơn vị quyết định:** bàn giao, thực xếp và POD đều liên kết cùng mã kiện nên chia chuyến không làm thất lạc phần còn lại của vận đơn. Nếu chỉ lưu trạng thái W-02, hệ thống không thể phân biệt K-03 đã giao với K-04 đang chờ.
2. **Bằng chứng và thời gian có ngữ cảnh:** sự kiện đến muộn được ghi vào lịch sử đúng chặng; bản sai không ghi đè xác nhận có căn cứ. Nhờ vậy mất kết nối và gửi lại không làm tăng số hàng nhận hoặc kéo lùi kiện đã tới đầu đến.
3. **Giao hàng tách khỏi luồng tiền:** phân bổ COD đã được thỏa thuận quyết định số phải thu cho phần đã giao; bảng kê và giao dịch nộp xác định chênh lệch sau thu. Không chia đều COD hay dùng việc nộp thiếu để hủy POD hợp lệ.
4. **Ngoại lệ có đầu ra tiếp tục được:** K-04 vẫn có nơi giữ, người xử lý và liên kết với kế hoạch cũ. Nếu được duyệt đổi sang đường bộ, phương án mới thay chỉ dẫn còn hiệu lực chứ không sửa H-02 thành nhận đủ hoặc tạo vận đơn giả.

## 11. Tình huống B: nhận container không đồng nghĩa kiểm đủ kiện

Tình huống này độc lập với tình huống A, không cộng gộp số kiện hoặc tiền.

Một lô hàng đường biển có container `U-SEA-01`, danh sách khai báo 12 kiện. Theo quy trình đã thỏa thuận, tại cảng đầu đến, đối tác đường bộ nhận nguyên container, kiểm mã đơn vị chứa, tình trạng bên ngoài và niêm phong khớp hồ sơ; chưa mở container để kiểm đếm từng kiện. Xe đưa container tới bãi đường sắt rồi giao nguyên trạng cho bên tiếp nhận tại bãi. Sau chặng đường sắt, tại điểm được phép mở và kiểm đếm, kho cuối ghi nhận 11 kiện khớp mã và thiếu một kiện so với bảng kê 12 kiện.

Phân tích đúng cần thể hiện:

1. Có hai chặng nối thực tế: đường bộ từ cảng tới bãi và đường sắt từ bãi tới điểm đến; không ghi thẳng từ tàu biển sang tàu hỏa rồi bỏ qua xe nối.
2. Các bàn giao container có thể hợp lệ ở cấp đơn vị chứa. Số 12 vẫn là số theo danh sách khai báo tại những điểm chưa kiểm cấp kiện.
3. Khi điểm mở kiểm nhận 11 kiện, tạo kết quả thực kiểm 11, thiếu một theo danh sách, và ngoại lệ chênh lệch có tham chiếu mọi bàn giao trước đó.
4. Chưa đủ dữ kiện để khẳng định kiện bị thiếu tại cảng, trên xe hay ở bãi đường sắt. Niêm phong khớp là một bằng chứng trong phạm vi của nó, không tự xác định thời điểm và người gây chênh lệch.
5. Không sửa danh sách khai báo từ 12 xuống 11 để làm hồ sơ “khớp”. Phải lưu cả số khai báo, số đã kiểm và kết quả xử lý sau xác minh.

Nếu khách hàng xem hành trình từng kiện, giao diện phải thể hiện mức độ bằng chứng, chẳng hạn “đơn vị chứa đã được nhận; số kiện theo bảng kê”. Không trình bày thành “12 kiện đã được quét nhận trực tiếp”.

## 12. Tiêu chí nghiệm thu gắn với bằng chứng

Các tiêu chí sau cần được cụ thể hóa theo quy trình và tên trường thật của doanh nghiệp; không chỉ kiểm tra rằng màn hình đổi màu trạng thái.

| Mã | Khi có dữ kiện | Khi thực hiện | Kết quả chấp nhận |
|---|---|---|---|
| AC-01 | Bảng kê dự kiến bốn kiện, bên nhận xác nhận ba | Chốt bàn giao một phần | Ba kiện có bên giữ mới; một kiện còn bên giữ cũ hoặc trạng thái tranh lệch có căn cứ; tra được danh sách và lý do |
| AC-02 | Cùng nguồn và mã sự kiện gửi ba lần | Hệ thống xử lý lại | Một hiệu lực nhận hàng; không tăng số kiện, số bàn giao hoặc tiền; vẫn tra được việc nhận lặp |
| AC-03 | Kiện đã nhận ở đầu đến; sự kiện hợp lệ đầu đi được đồng bộ muộn | Nhận sự kiện cũ | Lịch sử được bổ sung đúng thời điểm, trạng thái hiện tại không bị kéo lùi; tham chiếu bằng chứng giữ nguyên |
| AC-04 | Thiết bị nhận hàng ngoại tuyến theo quy trình cho phép | Đồng bộ lại sau khi đã có xác nhận bàn giao | Không tạo bàn giao thứ hai; giữ thời điểm thao tác và giờ nhận; bản ghi xung đột được tách xử lý |
| AC-05 | Chuyến đã khởi hành, một kiện không có trong thực xếp | Đối tác gửi trạng thái khởi hành toàn đặt chỗ | Kiện ngoài thực xếp không tự chuyển sang đang đi; sinh ngoại lệ cần làm rõ |
| AC-06 | Container nhận nguyên niêm phong có danh sách 12 kiện | Quét nhận container | Xác nhận một đơn vị chứa; số 12 mang nguồn khai báo, không sinh 12 lần quét kiện giả |
| AC-07 | Đối tác giao một trong hai kiện của vận đơn, có quy tắc phân bổ COD | Xác nhận POD và thu tiền | Vận đơn giao một phần; chỉ kiện có bằng chứng được giao; số phải thu lấy theo phân bổ, không theo toàn vận đơn |
| AC-08 | Đã thu 750.000 đồng, nộp 740.000 đồng, không có khấu trừ | Đối soát | Ngoại lệ thiếu nộp 10.000 đồng; không coi 250.000 đồng của kiện chưa giao là tiền thiếu; không xóa kết quả giao hợp lệ |
| AC-09 | Một kiện được chuyển sang chuyến khác sau khi lỡ chuyến | Duyệt và kích hoạt phương án mới | Giữ liên kết đơn/kiện/vận đơn; lưu phiên bản cũ; chỉ dẫn cũ không còn gây điều phối trùng; có phương án đang hiệu lực |
| AC-10 | Một cập nhật sai bị hiệu chỉnh | Người có quyền xác nhận sửa | Bản gốc và lý do sửa còn truy xuất; trạng thái tin cậy dựa trên dữ kiện được xác minh, không mất lịch sử |

Với các thao tác tài chính và bàn giao, cần thử cả tình huống người dùng bấm gửi lại sau mất kết nối. Kết quả đúng không chỉ là thông báo thành công mà còn là không tăng nghĩa vụ, không tạo thêm một lần thu hoặc chuyển bên giữ hai lần.

## 13. Chỉ số để đánh giá mạng lưới chuyển tiếp

Một chỉ số chỉ hữu ích khi chốt rõ đơn vị đo, phạm vi và nguồn thời gian.

- **Tỷ lệ nối chặng thành công:** số kiện thực đi đúng chặng/chuyến đã cam kết chia số kiện thuộc phạm vi cam kết đó. Cần nêu cách xử lý kiện đã hủy hoặc đổi kế hoạch được chấp nhận; không tự bỏ kiện lỡ chuyến khỏi mẫu số.
- **Thời gian lưu tại điểm chuyển:** đo giữa hai mốc được định nghĩa, ví dụ bên nhận xác nhận tiếp nhận đến thực xếp khởi hành. Nếu muốn tách thời gian chờ kiểm nhận khỏi thời gian chờ chuyến, phải có các mốc riêng.
- **Tỷ lệ chênh lệch bàn giao:** có thể tính theo lần bàn giao hoặc theo kiện, nhưng phải đặt tên khác nhau. Một bàn giao thiếu ba kiện không được báo như ba bàn giao lỗi.
- **Độ trễ cập nhật:** chênh giữa giờ nhận sự kiện và giờ xảy ra, chỉ tính khi thời gian nguồn đủ tin cậy. Độ trễ dữ liệu không phải thời gian hàng bị chậm thực tế.
- **Tỷ lệ bằng chứng đủ cấp:** số kết quả có bằng chứng đáp ứng quy tắc trên số kết quả cần bằng chứng đó; phân biệt cấp kiện và cấp đơn vị chứa.
- **Chênh lệch COD còn mở:** theo khoản đã đến hạn thu/nộp trong kỳ, người giữ tiền và vận đơn liên quan. Không dùng tổng giá trị đơn chưa giao làm tiền thu thiếu.

Khi so sánh đối tác, phân nhóm theo tuyến, điểm chuyển, phương thức, lịch hoạt động và loại phạm vi nhận. Một bên nhận nguyên container và một bên kiểm từng kiện không nên bị so trực tiếp bằng số lần quét. Chỉ số phải giúp tìm nút thắt như xe đến trễ, chờ kiểm nhận, chờ chuyến hay chậm cập nhật, không tạo động cơ quét cho đủ số.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Sao chép bốn kiện đặt chỗ thành bốn kiện đã khởi hành | Dùng kế hoạch thay thực xếp; kiện còn tại bãi bị mất khỏi danh sách chờ | Sai: cập nhật toàn đặt chỗ. Đúng: chỉ cập nhật các kiện trong tập thực xếp hợp lệ của chuyến đã khởi hành; mở ngoại lệ cho phần còn lại |
| Đánh dấu mọi kiện đã kiểm sau một lần nhận container | Nhầm cấp đơn vị chứa và cấp kiện; làm sai bằng chứng khi thiếu hàng ở đầu đến | Lưu cấp chứng nhận là container, số kiện theo khai báo; chỉ tạo kết quả kiểm kiện khi thực sự kiểm hoặc có bằng chứng được quy trình chấp nhận |
| Chuyển bên giữ của cả vận đơn khi đối tác chỉ nhận một phần | Chỉ lưu tổng số hoặc trạng thái toàn lô; không biết ai đang giữ kiện bị từ chối | Chốt tập mã nhận/từ chối/chờ xác minh và lý do; chỉ chuyển bên giữ cho tập được chấp nhận |
| Lấy bản ghi nhận cuối cùng làm trạng thái đúng nhất | Bỏ qua thời điểm xảy ra, chuỗi chặng và chất lượng nguồn; quét đầu đi đồng bộ muộn kéo lùi hàng đã tới nơi | Giữ cả giờ xảy ra và giờ nhận; kiểm quan hệ nhân quả, bổ sung lịch sử, tách xung đột để xác minh |
| Đếm mỗi lần gửi lại là một lần nhận hoặc thu mới | Thiếu quy tắc một hiệu lực cho cùng sự kiện/nghĩa vụ; số lượng và COD bị nhân đôi | Dùng nguồn cộng mã sự kiện và định danh nghiệp vụ để chống lặp; thử gửi lại sau mất kết nối và đối chiếu tổng trước/sau |
| Thu toàn COD khi mới giao một kiện | Không có phân bổ được thỏa thuận; thu sai với khách hoặc báo nhầm phần chưa giao là tiền thiếu | Kiểm điều kiện giao một phần; dùng khoản phân bổ theo kiện đã giao, tách chưa đến hạn, đã thu và thực nộp |
| Đổi phương thức bằng cách ghi đè chặng cũ | Bỏ lịch sử và không hết hiệu lực chỉ dẫn trước; có thể hai bên cùng tới lấy kiện | Lưu phiên bản, phạm vi kiện, quyết định duyệt, dự kiến giao mới; hết hiệu lực chỉ dẫn cũ và giữ truy vết |

## Bài thực hành

Bốn bài sau độc lập với nhau và với tình huống A/B. Chỉ dùng hàng thương mại thông thường, dữ liệu theo dõi được phép; thời điểm giả định cùng ngày của từng bài, múi giờ +07:00. Mọi điều kiện nêu dưới đây là thỏa thuận học tập, không phải quy định chung.

### Bài 1 — Đối chiếu bàn giao đường bộ sang đường sắt

**Đầu vào:** Vận đơn W-R có ba kiện R1, R2, R3 do đơn vị đường bộ T giữ. Bảng kê H-R phiên bản 1 dự kiến giao cả ba cho ga G, đầu mối nhận của đơn vị thực hiện chặng đường sắt. G kiểm và chấp nhận R1, R2; từ chối R3 vì sai nhãn, hai bên xác nhận R3 còn do T giữ. Nhật ký chứa cùng sự kiện quét R2 với mã E-R2 do G gửi ba lần. Danh sách thực xếp chuyến tàu TR-1 chỉ có R1, R2; chuyến đã khởi hành.

**Đầu ra yêu cầu:** Lập bảng ba kiện gồm bên giữ, được nhận/thực đi hay chưa và bằng chứng. Tính số kiện G thực nhận và số kiện thực đi; viết một tiêu chí Given–When–Then kiểm việc gửi lặp.

### Bài 2 — Nhận nguyên đơn vị chứa từ đường biển

**Đầu vào:** Container U-B có bảng kê năm kiện B1–B5. Tại cảng, đối tác X nhận nguyên container với niêm phong khớp, không mở kiểm kiện; sau đó bàn giao nguyên trạng cho bãi Y theo cùng phạm vi. Tại kho Z, lần mở kiểm được phép xác nhận B1–B4 có mặt và B5 chưa tìm thấy. Không có bằng chứng khác xác định vị trí mất hoặc sai khai báo ban đầu.

**Đầu ra yêu cầu:** Viết ba dòng kết quả nhận của X, Y, Z, nêu cấp bằng chứng và nguồn số lượng. Đề xuất nội dung ngoại lệ cùng điều kiện đóng; viết một câu hiển thị cho khách tại thời điểm Y nhận để không khẳng định đã quét năm kiện.

### Bài 3 — Sự kiện hàng không đến muộn và COD một phần

**Đầu vào:** W-C có C1 phân bổ COD 180.000 đồng và C2 phân bổ 120.000 đồng; khách đã chấp thuận giao/thu theo kiện. Cả hai đã qua chặng hàng không với bằng chứng hợp lệ. Quét C1 ở đầu đi xảy ra 08:00 nhưng đồng bộ 13:00; đầu đến đã nhận C1 lúc 10:00. Lần giao cuối A-C lúc 14:00 chỉ giao C1, có POD và thực thu 180.000 đồng. C2 ở kho giao cuối, chưa có lần giao. Đối tác phải nộp toàn bộ tiền đã thu, không có khấu trừ; giao dịch thực nộp là 175.000 đồng. POD A-C được gửi lại hai lần cùng mã nghiệp vụ.

**Đầu ra yêu cầu:** Xác định trạng thái tin cậy của C1 khi nhận quét muộn lúc 13:00 và kết quả của W-C cuối ngày. Tính nghĩa vụ thu đã phát sinh, khoản chưa phát sinh, chênh lệch thu và chênh lệch nộp; nêu cách xử lý POD lặp mà không tạo thêm tiền hoặc lần giao.

### Bài 4 — Thiết kế đổi tuyến đường biển, đường bộ, đường sắt

**Đầu vào:** W-D gồm D1 và D2, không COD. Sau khi container đến cảng, kho được phép rút và kiểm đủ hai kiện. Đường bộ M nhận cả hai theo H-D để đưa tới bãi đường sắt. D1 được bãi N chấp nhận và thực xếp lên tàu; D2 bị từ chối do nhãn sai và vẫn do M giữ tại khu chờ. Hạn tiếp nhận tàu đã qua. Người điều phối được duyệt chuyển D2 sang xe đường bộ mới do P thực hiện, không thay đổi điểm giao cuối; P chưa nhận kiện. Dự kiến giao mới phải được cập nhật trước khi kích hoạt chỉ dẫn mới.

**Đầu ra yêu cầu:** Lập phương án còn hiệu lực cho mỗi kiện và xác định bên giữ D2 trước/sau bàn giao mới. Nêu tối thiểu sáu trường dữ liệu của bản đổi tuyến. Viết ba tiêu chí Given–When–Then cho nhánh đổi tuyến hợp lệ, thiếu xác nhận nhận và phát lại chỉ dẫn cũ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1**

| Kiện | Bên giữ theo xác nhận | Kết quả | Bằng chứng |
|---|---|---|---|
| R1 | G trong phạm vi chặng đường sắt | Đã nhận và thực đi TR-1 | H-R chấp nhận, thực xếp và khởi hành TR-1 |
| R2 | G trong phạm vi chặng đường sắt | Đã nhận và thực đi TR-1 | Như R1; ba bản E-R2 chỉ một hiệu lực |
| R3 | T tại điểm chờ | Bị từ chối; chưa đi TR-1 | H-R từ chối và xác nhận T giữ |

G thực nhận hai kiện và TR-1 thực đi hai kiện, không phải bốn vì số bản tin không phải số kiện. Given E-R2 đã được xử lý từ G, When G gửi lại cùng mã sự kiện, Then số kiện nhận vẫn là hai, không thêm bàn giao và có dấu vết tiếp nhận lặp. Tiêu chí này kiểm hiệu lực nghiệp vụ chứ không chỉ thông báo màn hình.

**Bài 2**

- X: nhận một container U-B nguyên niêm phong; năm kiện là số khai báo, chưa kiểm trực tiếp.
- Y: nhận một container theo phạm vi tương tự; không tạo năm sự kiện quét kiện giả.
- Z: kiểm thực tế bốn kiện B1–B4; B5 thiếu so với bảng kê năm kiện, chưa đủ căn cứ xác định ai gây thiếu.

Ngoại lệ cần U-B, phiên bản bảng kê gốc, B5, kết quả kiểm, tình trạng/niêm phong và các bàn giao, đầu mối xác minh. Chỉ đóng khi có kết luận được người có quyền xác nhận, cách xử lý B5 và dữ liệu liên quan được cập nhật có truy vết; không sửa số khai báo thành bốn để đóng. Có thể hiển thị “Y đã nhận container U-B; số lượng 5 kiện theo bảng kê, chưa kiểm từng kiện”, vì bằng chứng chỉ ở cấp đơn vị chứa.

**Bài 3**

Lúc 13:00 C1 vẫn là đã nhận đầu đến theo bằng chứng 10:00; quét 08:00 được bổ sung vào lịch sử chặng đầu, không kéo lùi trạng thái. Cuối ngày W-C giao một phần: C1 đã giao ở A-C, C2 còn kho và chưa có lần giao. Phải thu đã phát sinh 180.000 đồng; 120.000 đồng chưa phát sinh. Chênh lệch thu là 180.000 − 180.000 = 0 đồng; chênh lệch nộp là 180.000 − 175.000 = 5.000 đồng. POD gửi lại vẫn chỉ một kết quả A-C và một khoản thu 180.000 đồng; giữ liên kết nghiệp vụ và nhật ký xử lý lặp. Hai chiều thời gian và hai loại chênh lệch giải quyết hai vấn đề khác nhau.

**Bài 4**

D1 giữ phương án đường sắt đang thực hiện; không bị đổi chỉ vì cùng W-D với D2. D2 có quyết định đổi sang đường bộ P, nhưng trước bàn giao mới M vẫn giữ; chỉ chuyển sang P khi P xác nhận đúng D2 tại bàn giao mới. Phương án D2 phải giữ liên kết với tuyến cũ nhưng chỉ có một chỉ dẫn điều phối đang hiệu lực.

Bản đổi tuyến tối thiểu gồm mã kiện/vận đơn, chặng/phiên bản cũ, lý do cùng bằng chứng từ chối, chặng/đối tác mới, điểm nhận/giao, người duyệt và thời điểm, dự kiến giao mới, thời điểm hết hiệu lực chỉ dẫn cũ, tham chiếu bàn giao mới. Các trường này giữ được cả quyết định lẫn nơi giữ thực tế.

1. Given đổi tuyến D2 đã được duyệt và dự kiến giao mới được cập nhật, When kích hoạt kế hoạch đường bộ, Then chỉ dẫn đường sắt của riêng D2 hết hiệu lực, D1 không đổi, lịch sử vẫn tra được.
2. Given P chưa xác nhận nhận D2, When tạo đặt chỗ/chỉ dẫn cho P, Then bên giữ D2 vẫn là M; kế hoạch không được thay thế xác nhận vật lý.
3. Given chỉ dẫn đường sắt cũ của D2 đã hết hiệu lực, When đối tác gửi lại chỉ dẫn đó, Then không điều phối lấy D2 lần nữa; ghi nhận bản đến muộn và xử lý nếu có xung đột thực tế.

</details>

## Câu hỏi tự kiểm tra

### Câu hỏi

Dựa riêng vào tình huống A:

1. Tại 11:10 trong tình huống A, bằng chứng nào phân biệt ba kiện thực đi với K-04 chưa đi?
2. Vì sao không được cập nhật cả bốn kiện sang “đã khởi hành” khi nhận sự kiện chuyến bay rời điểm?
3. Cho biết kết quả giao của hai vận đơn, số lần giao cuối được ghi nhận và khoản COD chưa phát sinh nghĩa vụ thu.
4. Phân biệt chênh lệch thu tại khách với chênh lệch nộp tiền, dùng đúng số liệu của tình huống.
5. Nêu ba thông tin phải giữ khi chuyển `K-04` sang một chuyến mới.

Dựa riêng vào tình huống B:

6. Tại sao việc nhận container ở bãi đường sắt không tạo bằng chứng đã kiểm đủ 12 kiện?
7. Khi kho cuối kiểm thấy 11 kiện, có được xác định ngay đối tác nào làm mất một kiện không? Cần giữ những dữ liệu nào để tiếp tục xác minh?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>


1. `K-01`, `K-02`, `K-03` có trong danh sách thực xếp, có sự kiện chuyến khởi hành và xác nhận nhận đầu đến hợp lệ. `K-04` không có thực xếp, có biên bản B giữ lại. Bản quét đồng bộ muộn của `K-02` không phủ định bằng chứng nhận đầu đến.
2. Phạm vi đặt chỗ là bốn nhưng phạm vi thực xếp chỉ ba. Sự kiện cấp chuyến chỉ có thể lan xuống tập hàng có liên kết thực tế hợp lệ, không lan theo toàn bộ danh sách dự kiến.
3. `W-01` giao đủ; `W-02` giao một phần. Có hai lần giao cuối `A-01`, `A-02`; không tạo lần giao thất bại cho `K-04`. Khoản 250.000 đồng của `K-04` chưa đến nghĩa vụ thu trong dữ kiện này, vì chưa có giao cuối và POD cho kiện đó.
4. Thu tại khách: phải thu cho phần đã giao là 750.000 đồng và đã thu 750.000 đồng, chênh lệch bằng không. Nộp tiền: phải nộp 750.000 đồng, thực nộp 740.000 đồng, còn chênh 10.000 đồng.
5. Tối thiểu giữ mã kiện/vận đơn gốc; lý do và bằng chứng lỡ chuyến; phiên bản tuyến hoặc chặng mới cùng quyết định có thẩm quyền. Đồng thời bảo đảm nơi giữ hàng và chỉ dẫn đang hiệu lực được xác định, nhờ đó đổi chuyến không tạo kiện mới hoặc hai lệnh lấy hàng song song.
6. Điểm bàn giao chỉ nhận cấp đơn vị chứa theo quy trình; số 12 lấy từ bảng kê, chưa có quan sát kiểm từng kiện tại điểm đó.
7. Chưa được kết luận nơi phát sinh chênh lệch vì các bàn giao trước đó chưa kiểm đếm cấp kiện. Cần giữ danh sách khai báo gốc, quan hệ chứa theo thời gian, mọi xác nhận bàn giao, tình trạng/niêm phong, lịch sử thay đổi hợp lệ, kết quả kiểm 11 kiện và hồ sơ ngoại lệ cần xác minh.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện giữ liên kết đơn hàng/vận đơn gốc sau chia chuyến, thay nhãn hoặc đổi phương thức; không sinh đơn mới để che lịch sử.
- [ ] Tuyến có đủ chặng đường bộ nối cảng, sân bay hoặc bãi đường sắt; mỗi đầu nối có bên giữ và điểm bàn giao xác định.
- [ ] Bảng kê mỗi bàn giao có phiên bản, tập dự kiến, tập được nhận, từ chối/chưa xuất trình/chờ xác minh và hàng ngoài danh sách không bù trừ.
- [ ] Kết quả nhận phân biệt rõ cấp kiện và cấp đơn vị chứa; thông tin khai báo không bị trình bày thành kiểm đếm trực tiếp.
- [ ] Kiện chỉ nhận trạng thái khởi hành sau khi đối chiếu với tập thực xếp hợp lệ của đúng chuyến, không lan từ toàn bộ đặt chỗ.
- [ ] Thử nhận một phần cho thấy chỉ đúng tập được xác nhận chuyển bên giữ; phần còn lại có vị trí, đầu mối và phương án tiếp theo.
- [ ] Thử gửi lại quét, bàn giao và POD sau mất kết nối không tăng số kiện, số lần giao hoặc số tiền; vẫn tra được nhật ký gửi lại.
- [ ] Thử đồng bộ sai thứ tự giữ cả giờ xảy ra/giờ nhận và không kéo lùi trạng thái tin cậy; bản mâu thuẫn được đưa ra xác minh.
- [ ] Thử đổi chuyến giữ phiên bản cũ, phạm vi được duyệt, dự kiến giao mới; không còn hai chỉ dẫn lấy cùng kiện cùng hiệu lực.
- [ ] POD chỉ rõ kiện và lần giao cuối; giao một phần dùng phân bổ COD đã thỏa thuận, không dùng khối lượng hay số chặng để tự chia tiền.
- [ ] Đối soát tính riêng phải thu, đã thu, phải nộp, thực nộp và khấu trừ được phép; lệch tiền không xóa POD hợp lệ.
- [ ] Mỗi đối tác chỉ thấy thông tin cần cho chặng của mình; hiệu chỉnh có người duyệt, lý do và tham chiếu bản gốc, không xóa bằng chứng.

## Kết luận

Chuyển phương thức không làm thay đổi danh tính kiện hoặc xóa nghĩa vụ còn dang dở của vận đơn. Mô hình nghiệp vụ đáng tin cậy phải giữ được liên kết giữa hàng vật lý, chặng thực tế, đối tác giữ hàng, bằng chứng bàn giao, lần giao cuối và tiền thu hộ. Khi các lớp này tách rõ, hệ thống mới xử lý được chia chuyến, nhận một phần, quét trùng, đồng bộ muộn và lệch COD mà không tạo ra một hành trình đẹp nhưng sai sự thật.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ đối chiếu thuật ngữ và chuẩn trao đổi dữ liệu; quy trình nhận hàng, thời hạn và COD của tình huống vẫn phải được các bên thống nhất riêng. Không dùng ví dụ trong bài như hướng dẫn pháp lý hay mặc định mọi đối tác đã triển khai cùng chuẩn.

1. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Tra cứu nhóm mô hình dữ liệu và thông điệp vận tải đa phương thức để thống nhất đối tượng lô hàng, chặng, phương tiện và các bên khi nối đường bộ, biển, sắt, hàng không.
2. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình chia sẻ sự kiện truy xuất và liên kết đơn vị hàng/đơn vị chứa; dùng để rà soát nội dung sự kiện, nguồn và bằng chứng theo thời gian.
3. [IATA — ONE Record, qua cổng tài liệu IATA](https://www.iata.org/): Tra cứu chương trình ONE Record cho trao đổi dữ liệu hàng không giữa các bên; đối chiếu danh tính hàng và thông tin chặng hàng không, không suy diễn từ đặt chỗ thành thực xếp.
4. [DCSA — Tiêu chuẩn Track & Trace](https://dcsa.org/): Tra cứu bộ tiêu chuẩn theo dõi container và sự kiện vận chuyển biển; hỗ trợ tách sự kiện phương tiện, đơn vị chứa và kết quả bàn giao trong chuỗi nối chặng.
