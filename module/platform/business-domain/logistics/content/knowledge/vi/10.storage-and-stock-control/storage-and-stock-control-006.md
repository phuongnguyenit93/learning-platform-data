# Di chuyển nội bộ và bàn giao trách nhiệm giữa các khu vực

> Di chuyển một thùng từ khu lưu trữ sang khu lấy hàng không làm tăng lượng hàng trong kho, cũng không tự chứng minh khu đích đã nhận đúng phần hàng. Phải giữ được nguồn, đích thực tế, người đang giữ, điều kiện được phép di chuyển và bằng chứng chấp nhận của từng chặng; một lệnh đã giao hoặc một lượt quét tại cửa không thay thế được chuỗi đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt yêu cầu di chuyển, thực lấy, thực nhận và điều kiện đóng một công việc nội bộ.
2. Xác định phần hàng, vị trí thực tế, người nhận giữ và bằng chứng cần có qua từng chặng bàn giao.
3. Tính phân bố hàng và sức chứa sau nhận một phần, chuyển qua điểm đệm hoặc đổi đích có thẩm quyền.
4. Thiết kế quy tắc xử lý quét trùng, sự kiện đến muộn, mất mạng và hiệu chỉnh vị trí mà không nhân đôi lượng.
5. Viết tiêu chí nghiệm thu phân biệt hoàn tất di chuyển với giải phóng chất lượng, giao khách và đối soát COD.

Kho thường cần dọn khu tiếp nhận, bổ sung vị trí lấy hàng, đổi khu chờ xuất khi xe đổi cửa, đưa phần hàng chờ kiểm sang khu phù hợp hoặc chuyển hàng giữa các bộ phận. Nếu chỉ sửa trường “vị trí” trên hồ sơ, người vận hành sẽ không biết hàng đã rời nguồn hay chưa, đang trên phương tiện nội bộ nào, ai phải tìm khi thiếu và việc xuất hàng nào đang bị ảnh hưởng.

Bài học tập trung vào phân tích nghiệp vụ logistics của những lần chuyển đó, không hướng dẫn cấu hình phần mềm hay điều khiển thiết bị. Các mã, số lượng, thời điểm, sức chứa và chính sách bên dưới đều là dữ liệu giả định dùng để học; điều kiện thực tế phải được doanh nghiệp và các bên có thẩm quyền chấp thuận.

## 1. Tách các loại thay đổi trước khi đặt trạng thái

Một thao tác được gọi chung là “chuyển kho” có thể mang nhiều nghĩa. Cần hỏi cái gì thực sự đổi và bằng chứng nào cho phép đổi, thay vì chọn ngay một biểu mẫu.

| Thay đổi | Ví dụ | Điều cần xác nhận | Không được mặc định |
|---|---|---|---|
| Đổi vị trí trong cùng khu và cùng nhóm giữ hàng | Từ ô A01 sang A02 | Đúng hàng, vị trí và lượng thực đặt | Có thay đổi chủ sở hữu hoặc quyền xuất |
| Chuyển giữa hai khu, có nhóm tiếp nhận riêng | Từ lưu trữ sang khu lấy hàng | Bên giao, bên nhận, phạm vi và kết quả từng phần | Giao việc cho người vận chuyển là khu đích đã nhận |
| Chuyển qua điểm đệm hoặc người vận chuyển nội bộ | A01 → T01 → B01 | Các mốc rời nguồn, đang giữ và nhận đích | Hàng chỉ có thể nằm tại nguồn hoặc đích cuối |
| Đưa sang khu chờ kiểm | Khu nhận → Q01 | Vị trí và người giữ mới, lý do chặn còn hiệu lực | Đến Q01 là đã kiểm xong hoặc bị kết luận hỏng |
| Chuyển giữa hai kho độc lập | Kho HN → kho BN | Giao xuất, chặng vận chuyển và nhận kho đích | Áp nguyên luồng đổi ô trong cùng kho |
| Sửa vị trí ghi nhầm | Sửa A01 thành A02 theo kiểm chứng | Hồ sơ sai, căn cứ sửa và kết quả dẫn xuất | Một lần di chuyển vật lý mới thực sự đã xảy ra |

Một bước di chuyển có thể đổi **vị trí**, **nhóm nhận giữ** hoặc cả hai. Trong cùng một đội, người thực hiện có thể tự xác nhận nguồn và đích nếu quy trình cho phép; khi qua hai nhóm, cần xác định ai chấp nhận thay cho khu đích. Không bắt buộc mọi kho phải có hai chữ ký tay, nhưng không được bỏ trống cơ chế chứng minh việc chuyển nhận giữ.

Quyền sở hữu hàng thường không thay đổi chỉ vì đổi khu. Tương tự, hàng được đưa từ khu chờ kiểm đến vị trí lưu chính chỉ được cấp dùng khi những điều kiện chất lượng và quyền sử dụng đã đạt; sự di chuyển không tự xóa một lệnh chặn.

## 2. Xác định đối tượng và phần lượng được phép di chuyển

Một lệnh có thể yêu cầu di chuyển theo đơn vị vật lý nguyên vẹn hoặc theo lượng sản phẩm. Hai cách này cần mức kiểm và quy tắc bảo toàn khác nhau.

- **Nguyên thùng, kiện hoặc pallet:** giữ mã đơn vị và danh sách thành phần có hiệu lực. Quét pallet không tự chứng minh đã mở kiểm mọi thùng bên trong.
- **Một phần lượng của thùng:** phải biết có được mở, tách hoặc đóng lại không; lượng lấy ra, lượng còn lại và đơn vị tính phải đối chiếu được. Không sửa nội dung thùng cũ như thể chưa từng bị tách.
- **Hàng có lô hoặc số sê ri:** kết quả phải giữ đúng lô, cá thể và chủ hàng được yêu cầu, không chỉ khớp tổng số món.
- **Kiện đang chuyển tiếp:** quản lý nhận giữ theo mã kiện, không tự nhập các sản phẩm kê khai bên trong thành tồn có thể cấp cho đơn mới.
- **Hàng đã được dành cho công việc khác:** phải xét ảnh hưởng đến lệnh lấy, đóng gói hoặc xuất đã tạo; có quyền đổi vị trí không đồng nghĩa có quyền giải phóng cam kết hàng.

| Đối tượng | Vai trò trong chuyển nội bộ | Quan hệ phải giữ |
|---|---|---|
| Yêu cầu di chuyển | Nêu lý do, nguồn, đích đề nghị và hạn cần xong | Có thể sinh một hoặc nhiều lượt thực hiện |
| Dòng di chuyển | Phạm vi cụ thể theo hàng, chủ, lô, lượng hoặc tập mã | Kết quả từng phần, phần chưa làm và lý do |
| Đơn vị vật lý | Thùng, kiện, pallet hay đơn vị nhận diện thực tế | Thành phần, vị trí và mức kiểm đã xác nhận |
| Lượt/chặng thực hiện | Một lần lấy hoặc bàn giao cụ thể | Người thực hiện, điểm giao/nhận và sự kiện |
| Đơn hàng | Nghĩa vụ thương mại có thể dùng hàng sau đó | Không tự hoàn thành vì hàng đến khu lấy |
| Vận đơn | Phạm vi dịch vụ vận chuyển khi hàng đi ra mạng | Không được sinh trùng từ mỗi lần chuyển trong kho |
| Lần giao | Công việc giao cho người nhận theo dịch vụ | Độc lập với lần bàn giao giữa hai khu nội bộ |

Ví dụ, chuyển 30 cuốn vở từ lưu trữ sang khu lấy không tạo ra “30 kiện”. Nếu sau đó đóng thành hai kiện cho một đơn, cần một nghiệp vụ lấy và đóng gói có quan hệ đến lượng nguồn. Mã thùng lưu trữ, mã kiện giao và mã vận đơn có thể khác nhau, không được dùng một mã để thay tất cả các cấp.

Trước khi giao việc, một dòng cần có tối thiểu: chủ hàng, mã hàng, đơn vị tính, lô/cá thể nếu áp dụng, tập mã đơn vị vật lý hoặc lượng, nguồn đã được xác nhận, đích đề nghị, mục đích và các điều kiện giữ/chặn. Khi một dữ kiện chưa chắc, ghi rõ trạng thái chờ xác minh thay vì mặc định theo vị trí trên màn hình.

## 3. Lệnh di chuyển không phải bằng chứng đã chuyển hàng

Một vòng đời có thể thiết kế theo các mốc sau. Đây là mô hình tham khảo cho tình huống trong bài, không phải bộ trạng thái bắt buộc của mọi sản phẩm WMS.

| Mốc | Điều đã có căn cứ | Bên phải hành động tiếp | Điều chưa được kết luận |
|---|---|---|---|
| Đề nghị | Có nhu cầu cùng phạm vi dự kiến | Người duyệt/điều phối | Nguồn đủ hàng hoặc đích đủ chỗ |
| Được duyệt | Phương án và thẩm quyền hợp lệ | Điều phối, bên nguồn và bên đích | Hàng đã rời nguồn |
| Đã dành nguồn/đích | Có lượng hoặc chỗ được giữ cho công việc | Người thực hiện | Hàng đã hiện diện tại đích |
| Đã nhận từ nguồn | Người vận chuyển nội bộ xác nhận đúng phần hàng | Người đang giữ | Khu đích đã nhận hoặc kiểm đạt |
| Đang di chuyển/chờ tại điểm đệm | Có mốc gần nhất cùng người giữ | Người giữ và điều phối | Lấy vị trí đích kế hoạch làm vị trí thực tế |
| Đích chấp nhận một phần | Có kết quả cho tập mã hoặc lượng cụ thể | Người giữ phần còn lại | Đóng toàn bộ dòng và toàn bộ chỗ đã dành |
| Đích chấp nhận đủ phạm vi được duyệt | Đủ bằng chứng của các phần bắt buộc | Người chốt công việc | Tự gỡ chặn chất lượng hoặc ghi giao khách |
| Hoàn tất công việc | Lượng, nhận giữ, chỗ và ngoại lệ đã xử lý đúng điều kiện | Bộ phận theo dõi nghiệp vụ liên quan | Mọi nghĩa vụ của đơn hay COD đã xong |

Có thể gom một số mốc cho thao tác đơn giản, nhưng vẫn cần lưu được sự khác nhau giữa **ý định**, **thực lấy**, **thực nhận** và **điều kiện đóng**. Một hệ thống cho phép ghi hoàn thành tức thời phải làm rõ căn cứ nào chứng minh cả nguồn và đích, không được giải quyết bằng cách bỏ thông tin đang di chuyển.

```mermaid
flowchart TD
    A["Đề nghị chuyển đúng phần hàng"] --> B["Kiểm nguồn, quyền và công việc liên quan"]
    B --> C["Kiểm điều kiện và sức chứa đích"]
    C --> D["Duyệt phương án, dành nguồn và chỗ"]
    D --> E["Người thực hiện nhận đúng hàng tại nguồn"]
    E --> F["Theo dõi người giữ và điểm đệm"]
    F --> G{"Đích chấp nhận phạm vi nào?"}
    G -->|"Đủ"| H["Xác nhận vị trí, lượng và bên nhận"]
    G -->|"Một phần"| I["Giữ phần còn lại và mở ngoại lệ"]
    G -->|"Không nhận"| I
    I --> J["Duyệt đích khác hoặc trả về nguồn"]
    J --> F
    H --> K["Đối chiếu lượng, chỗ và công việc liên quan"]
    K --> L["Chốt phần đạt, giữ hồ sơ chưa rõ"]
    L --> M["Bảo toàn lịch sử và theo dõi nghĩa vụ riêng"]
```

Điểm quay lại trong sơ đồ là **một phương án mới có người duyệt**, không phải quyền tự chọn vị trí bất kỳ. Khi nguồn hoặc đích thay đổi, cần kiểm lại ràng buộc và giữ liên hệ với yêu cầu gốc.

## 4. Kiểm điều kiện trước khi rời nguồn

Một yêu cầu nội bộ ít rủi ro vẫn có thể gây xuất nhầm hàng hoặc làm nghẽn cửa kho nếu chỉ quan tâm số lượng. Người phân tích cần chuyển điều kiện vận hành thành các cổng ra quyết định rõ ràng.

| Nhóm điều kiện | Câu hỏi cần chốt | Khi chưa đạt |
|---|---|---|
| Danh tính và lượng | Có đúng chủ, hàng, lô, mã và đơn vị? Lượng nào còn chưa chắc? | Khoanh phần tranh chấp, không dùng tổng để che sai mã |
| Quyền tác nghiệp | Người lấy, người nhận và người duyệt có quyền đối với khu/phần hàng này? | Giao người có quyền, không chỉ đổi tài khoản ghi nhận |
| Trạng thái hàng | Có chặn chất lượng, kiểm kê, tranh chấp hoặc yêu cầu giữ nào? | Giữ hiệu lực chặn; xin quyết định phù hợp |
| Công việc đã cam kết | Lượng đang dành cho đơn/lệnh khác có được chuyển? Công việc nào phải đổi nguồn? | Không để cả lệnh cũ và lệnh mới cùng dùng một lượng |
| Sức chứa và điều kiện đích | Đủ vị trí, tải, thể tích, cách lưu và khả năng tiếp nhận trong thời gian thực hiện? | Giữ chờ hoặc phương án khác được duyệt |
| Lộ trình và điểm đệm | Có điểm chờ phù hợp, người giữ và giới hạn thời gian? | Không tạo một vùng “đang chuyển” không có người chịu trách nhiệm |
| Nhận tách | Được phép chuyển một phần không? Đơn vị vật lý có được mở/tách? | Chặn phần không đủ điều kiện; không tự chia hàng |
| Bằng chứng | Cần quét gì, đếm gì, xác nhận ở cấp nào? Khi ngoại tuyến làm thế nào? | Ghi kết quả chưa đủ căn cứ, không tự đánh dấu nhận đủ |

Sức chứa đích phải phân biệt **thực chiếm**, **đã dành** và **còn có thể cam kết**. Khi một thùng đã rời nguồn, có thể giải phóng vị trí nguồn cho một công việc mới theo chính sách. Tuy nhiên, nếu dữ liệu nhận từ nguồn chưa rõ, không được cấp cùng thùng cho hai lệnh chỉ vì vị trí vẫn hiển thị còn hàng.

Ngược lại, đặt hàng xuống điểm đệm không tự giải phóng chỗ ở đích cuối. Chỗ đã dành chỉ được dùng lại theo một quyết định có hiệu lực, ví dụ khu đích từ chối phần hàng và điều phối chấp nhận hủy chỗ cho phần đó. Phải quy định cách xử lý giữ chỗ hết hạn khi hàng đã được lấy, tránh cả hai tình huống đích bị đặt trùng hoặc người đang vận chuyển không còn nơi giao.

Với hàng đã gắn công việc lấy xuất, không tự sửa riêng vị trí rồi để nhân viên khác tiếp tục đến ô cũ. Phương án phải thể hiện công việc bị ảnh hưởng, ai tiếp nhận chỉ dẫn, thời điểm hiệu lực và cách xử lý nếu lệnh cũ đã có thực hiện ngoại tuyến. Khả năng phần mềm cho phép di chuyển hàng đã dành còn phụ thuộc thiết kế và cấu hình của từng hệ thống; tài liệu Microsoft minh họa việc phải quản lý quyền và giới hạn của công việc liên quan, không phải một quyền di chuyển tùy ý. [Nguồn tham khảo](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/move-inventory-associated-work).

## 5. Bằng chứng bàn giao và nguyên tắc bảo toàn

Một hồ sơ di chuyển nên trả lời được năm câu: **chuyển phần nào, từ đâu, ai nhận giữ, đích nào chấp nhận và phần nào chưa xong**. Không cần biến mỗi lượt nội bộ thành một bộ giấy lớn, nhưng thông tin tối thiểu phải có nghĩa nghiệp vụ đủ rõ.

| Thành phần | Nội dung cần giữ | Ví dụ minh họa |
|---|---|---|
| Liên kết công việc | Mã yêu cầu, dòng, phiên bản và chặng | DC-96, dòng D1, phương án V1 |
| Phạm vi thực hiện | Tập mã hoặc lượng đúng đơn vị, chủ và lô | K1–K4, 40 cuốn, CH-A/L12 |
| Nguồn và đích | Đề nghị, thực lấy, thực đặt, điểm đệm nếu có | A01 → T01 → B01 |
| Chủ thể | Bên giao, người đang giữ, bên nhận và người quyết định ngoại lệ | NV-A, M, NV-B, quản lý ca |
| Kết quả từng phần | Được nhận, chưa nhận, từ chối, bảo lưu | K1–K3 nhận; K4 chờ quyết định |
| Mốc thời gian | Phát sinh, hệ thống nhận, được chấp nhận hoặc hiệu chỉnh | Lấy 09:10, tải lên 09:35 |
| Căn cứ | Quét/kiểm đếm/biên bản/ảnh theo mức yêu cầu | Phiếu BG-96-01, ảnh thùng K4 |
| Theo sau | Phần còn mở, người xử lý và điều kiện đóng | M giữ K4 tại T01, chờ Q01 xác nhận |

**Bảo toàn lượng theo vị trí** trong một phạm vi đóng có thể diễn đạt:

`Lượng đầu kỳ + lượng nhận ngoài phạm vi − lượng xuất ngoài phạm vi = lượng còn ở các khu + lượng đang do người/điểm trung gian giữ có căn cứ`.

Một lần chuyển nội bộ từ A sang B không xuất hiện ở cả “nhận ngoài” và “xuất ngoài” của toàn kho. Nó chỉ đổi phân bố. Tuy nhiên, ở báo cáo riêng của khu A và khu B, đó là luồng ra/vào của từng khu. Vì vậy phải nêu ranh giới báo cáo trước khi so tổng.

Cùng một phần hàng không được tính thực chiếm tại hai vị trí. Nếu hệ thống giữ số “đã dành” ở nguồn trong khi hàng đang đi, báo cáo phải giải thích đó là **cam kết hoặc tham chiếu công việc**, không cộng thành một bản sao hàng vật lý. Với lượng đã tách, cần ghi rõ phần nào tại nguồn, phần nào đang đi và phần nào đến đích.

**Bảo toàn trách nhiệm** không có nghĩa luôn biết chắc vị trí hiện tại. Khi thiếu chứng cứ, phải giữ rõ người nhận giữ cuối đã xác nhận, vị trí quan sát cuối, nội dung hai bên khai và người phải xác minh. Không gán lỗi tổn thất cho người đó chỉ vì tên họ là mốc cuối; trách nhiệm vận hành để tìm hàng khác với kết luận gây thiệt hại hoặc bồi thường.

GS1 EPCIS là nguồn tham khảo cho mô hình hóa thông tin đối tượng, địa điểm, thời gian và bối cảnh sự kiện. Trong bài này, tên trường và phiếu là thiết kế giả định; không coi một mã bước chuẩn là bằng chứng đầy đủ để tự chuyển trách nhiệm. [GS1 EPCIS ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent).

## 6. Ví dụ hoàn chỉnh: chuyển một phần từ lưu trữ sang khu lấy hàng

### 6.1. Đầu vào và các chính sách đã chốt

Kho W1 đang giữ hàng thông thường của chủ CH-A. Có sáu thùng K1–K6, mỗi thùng chứa 10 cuốn vở SKU-V, lô L12; mỗi thùng nặng 4 kg và chiếm 0,04 m³. Tổng là **60 cuốn, 24 kg, 0,24 m³**. Mã K là mã đơn vị lưu trữ; chưa có nghĩa mỗi thùng sẽ trở thành một kiện giao cho khách.

- Cả sáu thùng đã được xác nhận ở A01, do nhóm lưu trữ quản lý; tất cả ban đầu đạt điều kiện cấp dùng.
- Yêu cầu DC-96 bổ sung khu lấy B01 bằng **K1–K4 nguyên thùng**, tổng 40 cuốn/16 kg/0,16 m³. K5–K6 không thuộc yêu cầu.
- B01 đủ sức chứa cho bốn thùng và đã dành 0,16 m³ cho DC-96. Không phát sinh lệnh xuất cho 40 cuốn này trong lúc chuyển.
- Người M nhận giữ khi nhóm A xác nhận bàn giao đúng các mã thực tế. Nhóm B chỉ nhận phần hàng có kiểm đối chiếu tại B01; M chịu trách nhiệm theo dõi phần chưa được đích nhận.
- T01 là điểm đệm có vị trí cụ thể; để hàng tại đó không tự chuyển nhận giữ cho một “nhóm T01” chưa được chỉ định.
- Có bất thường ngoại quan thì giữ lại phần liên quan, chụp bằng chứng theo quy trình và xin quyết định. Chưa có kết luận hỏng hàng bên trong.
- Được chuyển một phần theo nguyên thùng. Việc đổi đích của K4 phải do quản lý ca duyệt, khu Q xác nhận chỗ và chấp nhận nhận giữ. Đến Q01 chưa phải đạt chất lượng.

### 6.2. Nhật ký sự việc và dữ liệu đến hệ thống

| Mốc phát sinh | Sự việc/căn cứ | Kết quả đúng phạm vi | Điều không được ghi |
|---|---|---|---|
| 09:00 | V1 được duyệt, A và B xác nhận khả năng thực hiện | K1–K4 được giao cho DC-96, B01 dành 0,16 m³ | B01 đã có 40 cuốn |
| 09:10 | Nhóm A cùng M kiểm đủ K1–K4, xác nhận BG-96-01; thiết bị M tạm mất mạng | A còn K5–K6; M nhận giữ K1–K4 | M chỉ cần gửi danh sách là B nhận |
| 09:15 | M đến T01, thấy góc vỏ K4 bị biến dạng; chưa mở kiểm | M giữ K4 tại T01 và đề nghị xử lý; không tự kết luận hỏng 10 cuốn | Xóa K4 khỏi lịch sử hoặc coi hàng mất |
| 09:20 | Nhóm B chấp nhận K1–K2, xác nhận đúng mã/tình trạng | B01 có 20 cuốn; M còn K3–K4 | Đóng cả DC-96 là 40 cuốn đã đến |
| 09:30 | Nhóm B chấp nhận K3 | B01 có 30 cuốn; M còn K4 tại T01 | K4 đã được B nhận vì chung lệnh |
| 09:32 | Quản lý duyệt V2: K4 chuyển Q01; Q xác nhận chỗ cho 0,04 m³ | Đích có hiệu lực của K4 là Q01; hủy phần chỗ B01 chưa dùng cho K4 | Q đã nhận K4 hoặc đã kiểm đạt |
| 09:35 | Sự kiện lấy 09:10 và vị trí T01 09:15 được tải lên, trong đó bản lấy gửi lặp một lần | Nối lịch sử; một kết quả nhận K1–K4, không tạo lần lấy thứ hai | K1–K3 quay lại trên xe M theo thứ tự máy chủ nhận |
| 09:45 | M và nhóm Q đối chiếu K4, Q chấp nhận BG-96-03 có bảo lưu ngoại quan | Q01 giữ K4/10 cuốn; M hết phần hàng của DC-96 | K4 được cấp dùng hoặc hàng đã hoàn trả CH-A |
| 09:50 | Đối chiếu phiếu A, B, Q và giữ chỗ | DC-96 xong phần di chuyển theo V2; hồ sơ kiểm K4 vẫn mở | Đóng luôn kết quả chất lượng hoặc nghĩa vụ đơn hàng |

Sự kiện lấy được tải lên sau sự kiện nhận tại B không phải lý do phủ nhận hàng đang được B giữ có căn cứ. Cần kiểm định danh, quan hệ công việc, chứng từ hai bên và thời điểm sự việc; nếu dữ liệu chưa đủ, trạng thái là chờ xác minh trong phạm vi tương ứng, không dùng quy tắc “bản tin đến sau luôn đúng”.

### 6.3. Sản phẩm đầu ra: bảng kết quả và nhận giữ

| Mốc xét sự việc | A01 | M/điểm đệm | B01 | Q01 | Tổng trong W1 |
|---|---:|---:|---:|---:|---:|
| Trước 09:10 | 60 cuốn | 0 | 0 | 0 | 60 |
| Sau lấy 09:10 | 20 | 40 | 0 | 0 | 60 |
| Sau nhận 09:20 | 20 | 20 | 20 | 0 | 60 |
| Sau nhận 09:30 | 20 | 10 | 30 | 0 | 60 |
| Sau nhận Q01 09:45 | 20 | 0 | 30 | 10 | 60 |

Đây là bảng theo diễn biến đã được chứng minh sau khi nhận đủ dữ liệu. Nếu báo cáo được chốt lúc 09:25 mà chưa có BG-96-01 đồng bộ, phải thể hiện phần dữ liệu chưa nhận đủ; không giả rằng hệ thống lúc đó đã biết mọi mốc chỉ vì sau này có thể dựng lại lịch sử.

Kết quả lưu trong phiếu chốt:

| Phần hàng | Kết quả yêu cầu | Vị trí/bên nhận giữ cuối | Điều kiện còn mở |
|---|---|---|---|
| K1–K3, 30 cuốn/12 kg/0,12 m³ | Đến đích ban đầu B01 | Nhóm B, có ba thùng được chấp nhận | Không tự có kết quả giao khách |
| K4, 10 cuốn/4 kg/0,04 m³ | Đến đích thay thế Q01 theo V2 | Nhóm Q, có bảo lưu | Kiểm chất lượng và quyền cấp dùng còn chờ |
| K5–K6, 20 cuốn/8 kg/0,08 m³ | Không thuộc DC-96 | Nhóm A tại A01 | Không thay đổi bởi lệnh này |

Đối chiếu lượng: `60 = 20 tại A + 30 tại B + 10 tại Q`. Đối chiếu khối lượng: `24 = 8 + 12 + 4 kg`. Đối chiếu thể tích hàng đang chiếm: `0,24 = 0,08 + 0,12 + 0,04 m³`.

Tại B01, giữ chỗ ban đầu 0,16 m³ trở thành 0,12 m³ thực chiếm và 0,04 m³ được giải phóng theo V2. Không được vừa giữ nguyên 0,16 m³ dành cho DC-96 vừa cộng 0,12 m³ như một khoản yêu cầu thêm. K4 chiếm tại Q01 theo xác nhận thực nhận, không đồng thời chiếm B01 trên sổ vận hành.

### 6.4. Vì sao phương án cần các quyết định riêng?

1. **Tách nhận nguồn với nhận đích:** tránh khoảng trống không ai theo dõi K3–K4 sau khi A giao nhưng B chưa nhận. M là đầu mối thực hiện và xác minh, không phải mặc định người gây ra bất thường.
2. **Nhận từng thùng và cho phép phần đạt đi tiếp:** K4 không làm mất dấu ba thùng B đã nhận; ngược lại, ba thùng đạt không che K4 đang chờ.
3. **Đổi đích có phiên bản:** Q01 cần đủ chỗ và người nhận trước khi K4 được chuyển tiếp; B01 phải biết phần chỗ nào được hủy, không chỉ nhận một tin “đổi kế hoạch”.
4. **Giữ chặn tách khỏi vị trí:** kết thúc di chuyển của K4 chỉ xác nhận Q nhận giữ, chưa chứng minh 10 cuốn đạt hoặc được xuất.
5. **Ghi thời điểm và chống kết quả trùng:** bản lấy tải muộn vẫn bổ sung được lịch sử, nhưng không tăng tổng tồn hay ghi nhận M lấy thêm 40 cuốn.

**Nhánh ngoại lệ độc lập:** giả sử ở 09:45 Q chỉ xác nhận nhìn thấy K4 nhưng chưa chấp nhận nhận giữ do thiếu người được quyền ký. Khi đó DC-96 chưa đủ điều kiện đóng; phải ghi ai thực tế đang giữ K4, tại đâu và ai cần hoàn tất xác nhận. Không tự “trả” K4 về A01 bằng dữ liệu, không sửa mốc 09:32 thành Q đã nhận. Nếu sau đó quyết định trả về A, đó là chặng mới có giao/nhận thật và quan hệ đến ngoại lệ cũ.

## 7. Nối với xuất hàng, bằng chứng giao và COD mà không nhập nhằng

Sau khi DC-96 đã xong, kho được giao đơn DH-901 lấy **15 cuốn** từ phần 30 cuốn tại B01. Nghiệp vụ lấy/đóng riêng tạo hai kiện giao P1 chứa 10 cuốn và P2 chứa 5 cuốn, cùng vận đơn VD-901. Chính sách giả định cho giao theo từng kiện; giá trị thu hộ là 20.000 đồng/cuốn, không có phí cộng vào COD.

Khi xuất đúng 15 cuốn, các thùng lưu trữ đã mở phải được cập nhật thành phần theo lần lấy tương ứng; không tiếp tục coi cả K1–K3 đều nguyên 10 cuốn ở B. Lịch sử DC-96 vẫn giữ bằng chứng đã đưa 30 cuốn đến B, không bị sửa thành chỉ đưa 15 cuốn để làm khớp tồn hiện tại.

| Phạm vi sau xuất | Lượng | Căn cứ và ý nghĩa |
|---|---:|---|
| A01 | 20 cuốn | K5–K6 chưa di chuyển |
| B01 | 15 cuốn | 30 đã nhận trừ 15 xuất có căn cứ |
| Q01 | 10 cuốn | K4 chờ xử lý riêng |
| Đã ra ngoài W1 | 15 cuốn | P1/P2 thuộc VD-901, chưa tự đồng nghĩa khách đã nhận |
| Tổng theo dõi | 60 cuốn | 45 còn trong W1 + 15 đã xuất |

Ngày D1, lần giao LG-1 có POD hợp lệ cho P1 và thu 200.000 đồng; P2 giao không thành công, chưa thu. Ngày D2, LG-2 giao P2 có POD và thu 100.000 đồng. Kết quả P1 xuất hiện hai dòng do một lần gửi lại; cùng với dòng P2, báo cáo thô có ba dòng. Chỉ có một khoản thu P1, nên **thực thu cả hai kiện là 300.000 đồng**, không phải 500.000 đồng theo ba dòng báo cáo.

Bảng kê nộp tiền xác nhận thực nhận quỹ 290.000 đồng, nên mở chênh **10.000 đồng** với đầu mối phải nộp theo quy tắc đã chốt. Không được điều chỉnh giảm lượng chuyển DC-96, giảm COD của P2 hay xóa POD P1 để cân bảng kê. Cũng không kết luận chủ hàng đã được chuyển trả tiền chỉ vì nhân viên đã thu khách.

Chuỗi liên kết đúng là: `phần hàng nguồn → di chuyển nội bộ → lấy/đóng → kiện giao → vận đơn/lần giao → POD/khoản thu → bảng kê nộp`. Các bước có liên quan để truy vết nhưng có điều kiện hoàn tất riêng. Một lần bàn giao giữa hai khu trong kho không phải một “lần giao khách” và không phát sinh khoản COD mới.

## 8. Xử lý ngoại lệ và sửa sai không viết lại sự việc

| Tình huống | Điều cần kiểm | Cách quyết định đúng phạm vi |
|---|---|---|
| Nguồn thiếu một thùng so với lệnh | Đã bị lấy cho việc khác, sai vị trí hay thiếu thực? | Chuyển phần có căn cứ nếu được phép; giữ lượng thiếu với người xử lý, không giảm nhu cầu gốc để che lệch |
| Đích hết chỗ khi hàng đã rời nguồn | Chỗ đã dành còn hiệu lực, có công việc khác chiếm nhầm hay điều kiện đích thay đổi? | Người có quyền chốt đích/điểm chờ thay thế; giữ rõ người đang nhận giữ và hạn xử lý |
| Hàng đến đích có mã khác | Đổi nhãn đã được duyệt hay lấy nhầm vật thể? | Dừng kết luận phần tranh chấp; đối chiếu quan hệ mã với bằng chứng, không sửa mã để ép khớp |
| Đích nhận một phần | Tập thực nhận, tập từ chối và tập chưa xuất trình | Chốt phần đạt, duy trì phần còn lại và giữ chỗ tương ứng theo quyết định |
| Có hai lệnh cho cùng hàng | Cùng ý định được gửi lại hay hai yêu cầu thật? | Một phần lượng chỉ có quyền thực hiện hợp lệ theo chính sách; kết quả cũ được tham chiếu, không xuất hai lần |
| Mất mạng khi bàn giao | Chứng từ ngoại tuyến, nguồn thời gian, định danh sự kiện và phiên bản chỉ dẫn | Ghi nhận chưa rõ nếu thiếu căn cứ; đồng bộ không nhân đôi, chuyển cấp khi chỉ dẫn xung đột |
| Quét nhầm đích đã được phát hiện sau đó | Vị trí thực, người đã nhận và công việc sử dụng kết quả cũ | Tạo hiệu chỉnh liên kết bản sai và cập nhật kết quả dẫn xuất; không tạo chuyến trả giả |
| Hủy sau khi nguồn đã giao | Người giữ hiện tại, phạm vi dừng có thể thực hiện, đích/đường trả | Hủy phần chưa thực hiện; phần đã cầm giữ cần phương án mới và bàn giao thật |

Khi sửa sai, giữ được bản gốc, lý do, người duyệt, phạm vi bị rút hiệu lực và kết quả đúng thay thế. Nếu một lệnh xuất đã được tạo theo vị trí sai, việc sửa vị trí phải đi kèm xử lý lệnh đó. Không coi “đã sửa dữ liệu” là “nhân viên ngoài hiện trường đã nhận chỉ dẫn” hoặc “hàng đã được chuyển lại”.

Nếu có hai nguồn khai nhận giữ mâu thuẫn, không chọn người gửi bản tin sau làm bên đúng. Khoanh phạm vi, giữ bằng chứng nguồn, kiểm chứng vật thể và liên hệ đúng người phụ trách. Phần hàng khác đã xác minh vẫn có thể tiếp tục theo quyết định có thẩm quyền; không cần khóa toàn kho chỉ vì một thùng chưa rõ, nhưng cũng không được tự cho phần tranh chấp đi tiếp.

## 9. Bộ quy tắc và tiêu chí nghiệm thu

Các tiêu chí dưới đây dùng cho nghiệp vụ giả định của bài. Khi đưa vào đặc tả, cần điền chính sách, người có quyền và căn cứ thật của kho.

| Mã | Dữ kiện đầu vào và thao tác | Kết quả cần quan sát |
|---|---|---|
| NT-01 | Tạo lệnh 40 cuốn từ A sang B nhưng chưa có lấy | Tổng W1 và phân bố vật lý không đổi; B chỉ có giữ chỗ nếu đã duyệt |
| NT-02 | Nguồn và M xác nhận K1–K4 | A không còn khả dụng phần này cho lệnh khác; M có phạm vi nhận giữ, B chưa tự nhận |
| NT-03 | B nhận K1–K2 | Chỉ 20 cuốn ở B, phần K3–K4 còn theo M/điểm thực tế |
| NT-04 | Gửi lặp cùng sự kiện lấy | Không tăng lượng lấy, không sinh lần bàn giao/khoản nghĩa vụ thứ hai |
| NT-05 | Sự kiện nguồn tới sau sự kiện B nhận | Giữ lịch sử hợp lệ, không kéo hàng đã nhận về M chỉ theo thứ tự tiếp nhận dữ liệu |
| NT-06 | Đổi đích K4 sang Q theo V2 | K1–K3 không đổi; chỗ B của K4 được xử lý rõ, Q chưa tự có thực chiếm |
| NT-07 | Q nhận K4 có bảo lưu | Đổi nhận giữ/vị trí cho K4; chặn chất lượng không tự biến mất |
| NT-08 | Người không có quyền nhận khu Q xác nhận | Kết quả không đủ căn cứ đóng bàn giao; có người xử lý, không bỏ dấu vết khai báo |
| NT-09 | Hủy công việc sau nguồn đã giao | Không khôi phục vật lý A bằng một thao tác hủy; cần bàn giao hoàn/đổi đích thực tế |
| NT-10 | Phát hiện nhập nhầm B02 thay vì B01 | Lưu hiệu chỉnh và căn cứ; không tạo lượng chuyển thêm hoặc mất lịch sử |
| NT-11 | Sau xuất 15 cuốn khỏi W1 | Đối chiếu 60=45 còn kho+15 ngoài kho, không sửa hồi tố lượng DC-96 |
| NT-12 | POD hoặc bảng kê COD có bản trùng/chênh | Xử lý theo kiện/lần giao/khoản thu riêng; không dùng điều chỉnh tồn để làm khớp tiền |

Một màn hình điều hành hữu ích cần cho biết công việc nào chưa lấy, phần nào đang do ai giữ, đích nào chưa nhận và ngoại lệ nào đang quá thời hạn xử lý. Chỉ có cột “đang xử lý” sẽ không đủ để kho quyết định tìm ở nguồn, hỏi người vận chuyển hay gọi khu đích.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đổi vị trí toàn bộ khi giao lệnh | Hệ thống báo B có hàng trong khi hàng vẫn ở A | Tách lệnh/dành chỗ khỏi xác nhận lấy và nhận đích |
| Cộng hàng đang di chuyển vào cả A lẫn B | Tồn toàn kho tăng giả, hai đội cùng có thể dùng | Có trạng thái/phạm vi nhận giữ trung gian; đối chiếu tổng theo ranh giới kho |
| Coi quét pallet là đã kiểm từng sản phẩm | Thiếu hàng bên trong bị che, cấp sai lượng | Lưu quan hệ thành phần và mức kiểm; chỉ kết luận điều đã thực sự xác nhận |
| Đích nhận một thùng thì đóng cả lệnh | Phần còn trên xe không có người theo dõi | Ghi kết quả theo tập mã/lượng, phần còn lại cùng đầu mối và điều kiện đóng |
| Chuyển hàng đã dành mà không xử lý lệnh lấy cũ | Nhân viên đến ô sai hoặc lấy cùng lượng hai lần | Xét quyền di chuyển hàng cam kết, cập nhật công việc liên quan và xác nhận chỉ dẫn |
| Đưa hàng vào khu khác rồi tự gỡ chặn | Hàng chưa đạt có thể bị cấp cho đơn | Tách vị trí/nhận giữ khỏi chất lượng, quyền dùng và quyết định giải phóng |
| Hủy lệnh sau lấy rồi khôi phục tồn nguồn | Sổ ghi A có hàng nhưng vật thể đang ở M hoặc Q | Hủy phần chưa thực hiện; phần đã đi cần chặng trả/đổi đích có thật |
| Dùng lần bàn giao kho như lần giao COD | Tăng giả số lần giao hoặc tiền phải thu | Giữ định danh và điều kiện riêng của chuyển nội bộ, giao khách và đối soát tiền |

## Bài thực hành

Các bài dưới đây là tình huống độc lập, không cộng số liệu vào ví dụ DC-96.

### Bài 1 — Chuyển một phần qua người vận chuyển nội bộ

A đang có tám thùng C1–C8, mỗi thùng 5 món. Lệnh T1 yêu cầu C1–C5 nguyên thùng sang B. A và nhân viên N xác nhận N đã nhận C1–C4; C5 chưa xuất trình. B chấp nhận C1–C3, còn C4 vẫn trên xe N. Không có biến động khác.

Hãy lập bảng lượng tại A, N và B; tách kết quả của yêu cầu gốc với phần N đã nhận. Nêu hai điều kiện còn thiếu trước khi có thể đóng T1, và giải thích có được sửa yêu cầu thành bốn thùng để báo hoàn thành không.

### Bài 2 — Đích đóng cửa sau khi hàng đã lấy

Lệnh T2 chuyển D1/D2, mỗi thùng 0,06 m³, từ A sang B. B đã dành 0,12 m³. Lúc 10:00 N nhận đủ hai thùng từ A. Lúc 10:05 B bị tạm ngừng tiếp nhận; N đang ở điểm đệm T. Khu C có 0,08 m³ trống và được phép giữ loại hàng này nhưng chưa được giao nhận. Không được mở thùng hoặc xếp vượt sức chứa.

Hãy nêu những kết luận phải chặn, đề xuất hai phương án có điều kiện để điều phối chọn, và liệt kê bằng chứng phải có nếu chỉ chuyển D1 sang C còn D2 tiếp tục chờ. Giải thích cách xử lý phần chỗ B đã dành.

### Bài 3 — Sự kiện muộn, sửa sai và nghĩa vụ tiền độc lập

Kho có 50 sản phẩm. Sau một lệnh chuyển nội bộ, bằng chứng hợp lệ xác nhận 20 sản phẩm ở A và 30 tại B. Một bản tin “đã nhận 30 từ A” tải lên muộn, được gửi lại hai lần; không có lấy mới. Sau đó có xuất ngoài 10 sản phẩm từ B, đóng hai kiện E1/E2, mỗi kiện 5 sản phẩm. COD mỗi kiện là 150.000 đồng. E1 được giao trong L1 và xác nhận đã thu 150.000 đồng; E2 được giao trong L2 và xác nhận đã thu 150.000 đồng. Cùng kết quả E1 xuất hiện hai dòng trên báo cáo. Quỹ xác nhận nhận 290.000 đồng.

Hãy tính phân bố hàng còn trong kho, lượng đã xuất và tổng kiểm soát; xác định thực thu, tổng báo cáo thô, chênh nộp và phần chưa được kết luận. Một người đề nghị tăng lượng chuyển nội bộ thêm 10 để “bù thiếu tiền”. Hãy bác bỏ bằng căn cứ nghiệp vụ, không chỉ nói thao tác đó sai.

### Bài 4 — Thiết kế nghiệm thu khi thay phạm vi và có chỉ dẫn cũ

A có I1–I3, mỗi thùng 4 món và chiếm 0,03 m³. V1 yêu cầu chuyển cả ba thùng nguyên vẹn sang B; B dành 0,09 m³. N nhận I1/I2 từ A, còn I3 chưa lấy. Quản lý có thẩm quyền duyệt V2: hủy phần I3 chưa thực hiện, đổi I2 sang Q để chờ kiểm; Q xác nhận dành 0,03 m³. B sau đó nhận I1 hợp lệ; Q nhận I2 hợp lệ có bảo lưu, N không giữ thùng nào nữa. Chưa có kết quả kiểm chất lượng.

Thiết bị ngoại tuyến tải lên một khai báo theo V1 rằng I2 ở B. Người thao tác xác nhận đã quét mã đích kế hoạch, chưa giao I2 cho B; không có xác nhận nhận giữ từ B. Không có lấy, xuất hoặc thu tiền khác. Giả định các thùng có cùng chủ, lô và điều kiện lưu phù hợp ở mỗi khu được duyệt.

Hãy tạo sản phẩm đặc tả gồm: (a) bảng phân bố lượng và nhận giữ cuối; (b) bảng xử lý thực chiếm/giữ chỗ tại B và Q; (c) quyết định đối với khai báo cũ và điều kiện đóng V2 so với nghĩa vụ kiểm chất lượng; (d) ít nhất bốn tiêu chí dạng “Cho trước – Khi – Thì”, bao phủ gửi trùng, chỉ dẫn cũ, người nhận không có quyền và đóng di chuyển khi kiểm chất lượng còn mở. Giải thích vì sao không được xóa I3 khỏi lịch sử V1 hoặc ghi I2 tại cả B và Q.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **Bài 1:** A còn C5–C8, tức 20 món; N giữ C4, 5 món; B nhận C1–C3, 15 món. Tổng 40 món không đổi. T1 còn C5 chưa lấy và C4 chưa nhận đích; cần hoàn tất hoặc có quyết định xử lý từng phần còn mở, không tự sửa nhu cầu gốc thành lượng đã làm. Nếu người có quyền chấp nhận hủy C5, phải có bản quyết định và phiên bản, không viết lại như C5 chưa từng thuộc lệnh.

2. **Bài 2:** Không được ghi B nhận đủ, chuyển cả 0,12 m³ sang C hoặc hủy rồi coi A đã nhận lại. Có thể xin C nhận một thùng và giữ thùng còn lại tại T với người giữ/hạn xử lý; hoặc giữ cả hai tại điểm chờ phù hợp để chờ B/phương án khác, nếu điểm chờ có điều kiện được duyệt. Cần quyết định đổi đích đúng mã, C xác nhận khả năng/chấp nhận D1, bằng chứng N giao D1 và phạm vi N còn giữ D2. Chỗ B chỉ được giải phóng hay duy trì theo quyết định có hiệu lực, không dựa riêng vào việc C đang còn trống.

3. **Bài 3:** Sau xuất, A20+B20=40 sản phẩm còn kho; 10 đã xuất nên tổng kiểm soát vẫn 50. Bản tin lấy cũ gửi lại không đổi phân bố. Hai khoản thu có căn cứ là E1 150.000 và E2 150.000, thực thu 300.000; ba dòng thô cộng 450.000 do E1 trùng 150.000. Quỹ 290.000 tạo thiếu nộp 10.000 cần người xử lý, chưa chứng minh đã chuyển đủ cho chủ hàng hay có gian lận. Tăng chuyển nội bộ tạo lượng không có bằng chứng và vẫn không làm quỹ nhận thêm tiền; phải sửa báo cáo trùng cùng đối soát khoản tiền, giữ nguyên lịch sử hàng đúng.

4. **Bài 4:** Bảng cuối là A/I3 = 4 món, B/I1 = 4 món, Q/I2 = 4 món và N = 0; tổng 12 món không đổi. Mỗi thùng có đúng một bên nhận giữ được chứng minh. B có 0,03 m³ thực chiếm, giải phóng 0,06 m³ dành cho I2/I3 theo V2; Q có 0,03 m³ thực chiếm. Chỗ dành riêng cho công việc này ở cả B và Q còn 0 sau khi chuyển thành thực chiếm/giải phóng, không cộng hai lần. Lưu V1, quyết định V2 và phạm vi hủy I3; I3 vẫn ở A, không tạo chặng trả giả. Khai báo cũ được giữ cùng lý do hiệu chỉnh và căn cứ bác bỏ vị trí B cho I2, không ghi thành một lần bàn giao thật. Có thể đóng di chuyển theo V2 sau đối chiếu bằng chứng, phạm vi hủy, chỗ và ngoại lệ dữ liệu; hồ sơ chất lượng I2 vẫn mở, chưa được cấp dùng. Các tiêu chí mẫu:
   - **Cho trước** I1 đã được B nhận và sự kiện đó có định danh; **Khi** cùng sự kiện được gửi lại; **Thì** B vẫn có I1/4 món, không thêm bàn giao hoặc thực chiếm.
   - **Cho trước** V2 cùng bằng chứng Q nhận I2 có hiệu lực; **Khi** khai báo V1 tải muộn như đầu bài; **Thì** ghi quan hệ khai báo sai/hiệu chỉnh, giữ I2 tại Q và không phục hồi giữ chỗ B.
   - **Cho trước** một nhánh kiểm thử độc lập trong đó Q chưa có người nhận được quyền; **Khi** người không có quyền gửi xác nhận nhận I2; **Thì** không dùng khai báo đó để đóng bàn giao, phải giữ rõ người đang giữ thực tế và đầu mối xác minh.
   - **Cho trước** V2 đã được thực hiện đúng phạm vi, I3 được hủy có thẩm quyền và chỗ được đối chiếu; **Khi** chốt di chuyển trong lúc chất lượng I2 chưa xong; **Thì** chỉ đóng nghĩa vụ di chuyển, giữ lệnh chặn cùng công việc kiểm I2. Các tiêu chí tách riêng vì vị trí, nhận giữ, phiên bản chỉ dẫn và chất lượng cần các căn cứ khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Một yêu cầu di chuyển đã được duyệt nhưng chưa có bàn giao nguồn làm thay đổi lượng vật lý tại đích chưa? Vì sao?
2. Người nhận giữ cuối đã được xác nhận có tự động là người phải bồi thường nếu hàng chưa tìm thấy không?
3. Vì sao “đã dành chỗ ở B” và “đã thực chiếm ở B” không được cộng như hai lượng hàng?
4. Nếu sự kiện nhận đích đến máy chủ trước sự kiện lấy nguồn, có được kéo hàng về trạng thái do người vận chuyển giữ chỉ theo thứ tự nhận bản tin không?
5. Hủy lệnh sau khi người vận chuyển đã nhận hàng khác gì hủy phần chưa lấy về mặt bàn giao vật lý?
6. Vì sao POD của kiện giao, khoản COD và biên nhận nộp quỹ không thay thế được bằng chứng chốt một lệnh chuyển nội bộ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Chưa.** Phê duyệt cho phép tổ chức thực hiện và có thể giữ chỗ; chỉ bằng chứng thực lấy/thực nhận đúng phạm vi mới xác nhận thay đổi phân bố vật lý.
2. **Không.** Đây là đầu mối nhận giữ đã chứng minh để truy tìm và xác minh, không phải kết luận lỗi, thiệt hại hay nghĩa vụ bồi thường khi chưa có căn cứ tương ứng.
3. **Giữ chỗ là cam kết sức chứa, thực chiếm là hàng đã hiện diện có căn cứ.** Khi nhận hàng phải chuyển phần cam kết tương ứng sang thực chiếm; cộng cả hai như hàng vật lý sẽ nhân đôi lượng và làm sai khả năng tiếp nhận.
4. **Không.** Cần kiểm danh tính sự kiện, thời điểm phát sinh, phiên bản và chứng từ liên quan; thời điểm máy chủ nhận chỉ cho biết dữ liệu đến lúc nào, không chứng minh hàng di chuyển ngược lại.
5. **Phần chưa lấy có thể dừng mà chưa phát sinh chặng trả; phần đã lấy phải được theo dõi ở người đang giữ.** Muốn trả nguồn hoặc đổi đích cho phần này cần phương án có quyền và bàn giao thật, không khôi phục nguồn bằng trạng thái hủy.
6. **Các chứng từ thuộc nghĩa vụ và đối tượng khác nhau.** POD xác nhận giao khách, khoản thu gắn kiện/lần giao và biên nhận quỹ xác nhận tiền nộp; chúng không chứng minh thùng nào đã được khu đích nhận trong lệnh nội bộ. Cần liên kết truy vết, không dùng thay điều kiện hoàn tất của nhau.

</details>

## Checklist nghiệm thu

- [ ] Xác định ranh giới kho, đơn vị tính, chủ hàng/lô và tập mã thuộc từng dòng di chuyển.
- [ ] Tách nguồn/đích kế hoạch khỏi nguồn thực lấy, đích thực nhận và người đang giữ từng phần.
- [ ] Chỉ cho rời nguồn khi đủ quyền, điều kiện hàng, sức chứa và phương án điểm đệm cần thiết.
- [ ] Chứng minh nhận một phần không đóng phần chưa lấy/chưa nhận, đồng thời giữ đầu mối và điều kiện xử lý.
- [ ] Đối chiếu tổng lượng trước/sau, không tính cùng hàng ở hai vị trí hoặc cộng giữ chỗ thành tồn vật lý.
- [ ] Kiểm thử đổi đích/hủy phạm vi có phiên bản và xử lý chỗ tại cả đích cũ lẫn đích mới.
- [ ] Kiểm thử gửi trùng, ngoại tuyến và sự kiện đến sai thứ tự không nhân đôi hoặc đảo ngược phân bố đúng.
- [ ] Giữ bản sai, lý do và căn cứ hiệu chỉnh; xác nhận công việc lấy/xuất bị ảnh hưởng nhận được chỉ dẫn mới.
- [ ] Tách hoàn tất nhận giữ khỏi kết quả chất lượng, quyền cấp dùng và kết luận lỗi/bồi thường.
- [ ] Liên kết được đơn, kiện, vận đơn và lần giao nhưng không tạo POD/COD từ bàn giao nội bộ; xử lý lệch tiền riêng.

## 10. Ghi nhớ khi đặc tả luồng di chuyển

Bắt đầu từ **phần hàng và người đang giữ**, không bắt đầu từ tên trạng thái trên ứng dụng. Mỗi thay đổi vị trí cần có nguồn, đích, điều kiện, thẩm quyền và căn cứ đủ cho đúng mức kết luận. Khi qua điểm đệm, nhận một phần, đổi đích hoặc mất mạng, phần chưa xong vẫn phải có đầu mối và đường xử lý rõ ràng.

Trong phạm vi toàn kho, di chuyển nội bộ chỉ đổi phân bố. Quyền cấp dùng, công việc xuất, bằng chứng giao khách và COD là các nghĩa vụ liên quan nhưng độc lập. Chốt được một lệnh di chuyển không phải lý do đóng tất cả chúng, còn sửa dữ liệu không được tạo ra một lần vận chuyển, một lượng hàng hoặc một khoản tiền chưa từng có.

## Tài liệu tham khảo

1. [Microsoft Learn — Transfer physical inventory within the warehouse](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/tasks/transfer-physical-inventory-within-warehouse): tham khảo cách một hệ thống biểu diễn nguồn, đích và giao dịch của việc đổi vị trí trong cùng kho; không coi thao tác ghi sổ là bằng chứng vật lý cho mọi mô hình kho.
2. [Microsoft Learn — Movement of inventory with associated work in Warehouse management](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/move-inventory-associated-work): tra cứu các tình huống đổi khu, di chuyển hàng có công việc liên quan và nhu cầu kiểm soát quyền; giới hạn sản phẩm cần kiểm lại khi chọn hệ thống thực tế.
3. [GS1 — EPCIS and CBV Linked Data Model, ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu khái niệm đối tượng, địa điểm, thời điểm và bối cảnh khi xây dựng nhật ký sự kiện, không thay thế quy tắc bàn giao hay COD của doanh nghiệp.
