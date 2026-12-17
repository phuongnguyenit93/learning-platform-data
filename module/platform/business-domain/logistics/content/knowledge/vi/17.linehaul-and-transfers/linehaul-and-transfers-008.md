# Xử lý thay đổi tuyến khi hàng đã nằm trên phương tiện

> **Trọng tâm bài học:** Phân tích việc đổi tuyến ở cấp kiện khi hàng đã có mặt trên xe, từ chốt phạm vi đến đối chiếu kết quả bàn giao. **Nguyên tắc cốt lõi:** Thay đổi kế hoạch không thay thế bằng chứng di chuyển hoặc nhận hàng; mỗi kiện phải luôn truy được tuyến hiệu lực, bên giữ hàng và phần ngoại lệ chưa giải quyết.

## Mục tiêu học tập

- Phân biệt tác động của đổi tuyến lên đơn hàng, kiện hàng, vận đơn, chuyến xe và lần giao cuối.
- Lập được phương án đổi một phần hàng trên xe có danh sách kiện chốt, phiên bản nguồn và xác nhận khả năng nhận của kho mới.
- Đặc tả điều kiện kích hoạt, xác nhận chỉ dẫn và chuyển trách nhiệm bằng các sự kiện quét, bảng kê và hồ sơ bàn giao.
- Xử lý được quét trùng, sự kiện sai thứ tự, thiết bị ngoại tuyến và hai yêu cầu cùng tác động một kiện mà không làm sai hiện trạng.
- Kiểm chứng tiêu chí nghiệm thu cho bàn giao một phần và đối soát COD mà không biến nhận kho thành giao thành công.

Một xe trung chuyển đã rời kho nhưng điểm nhận tiếp theo tạm ngừng hoạt động. Điều độ chuyển xe sang một điểm khác trên màn hình. Hàng có thể vẫn đi được, nhưng ba câu hỏi nghiệp vụ chưa được giải quyết: kiện nào thực sự bị đổi tuyến, ai đang chịu trách nhiệm giữ hàng, và kho mới sẽ đối chiếu hàng với bảng kê nào?

Thay đổi tuyến sau khi xếp hàng không chỉ là sửa một mã tuyến. Đó là thay đổi kế hoạch thực hiện đối với những kiện đã có vị trí và bên giữ hàng thực tế. Phân tích nghiệp vụ phải giữ được lịch sử kế hoạch cũ, lập được kế hoạch mới khả thi và không tạo ra những lần bàn giao chưa xảy ra.

Bài học tập trung vào hàng hóa thông thường trong mạng lưới kho, trung tâm trung chuyển và giao nhận. Những ngưỡng phê duyệt, thời hạn và quy tắc trong ví dụ là chính sách minh họa của một doanh nghiệp, không phải quy định chung áp dụng cho mọi đơn vị vận tải.

## 1. Nhìn đúng đối tượng đang bị thay đổi

### 1.1. Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài toán | Điều không được suy ra khi đổi tuyến |
|---|---|---|
| Đơn hàng | Nhu cầu giao nhận của khách, có thể gồm nhiều mặt hàng hoặc nhiều kiện | Một kiện đổi tuyến không có nghĩa toàn bộ đơn đã đổi tuyến hoặc đã giao xong |
| Kiện hàng | Đơn vị vật lý có mã nhận dạng để xếp, quét, kiểm đếm và bàn giao | Chuyển mã tuyến không làm kiện tự rời xe |
| Vận đơn | Hồ sơ vận chuyển gắn thông tin người gửi, người nhận, dịch vụ và các kiện thuộc phạm vi vận chuyển | Đổi điểm trung chuyển không tự thay người nhận, địa chỉ phát hay số tiền COD |
| Lần giao | Một lần thực hiện giao tại điểm nhận cuối, có kết quả và bằng chứng riêng | Lần điều chuyển giữa hai kho không phải một lần giao cho người nhận |
| Chuyến xe | Một lần thực hiện vận tải bằng phương tiện, có nhân sự và danh sách hàng thực tế | Đổi tuyến không nhất thiết tạo chuyến xe mới; đổi xe không chỉ là đổi tên tuyến |
| Chặng vận chuyển | Đoạn di chuyển giữa các điểm trong kế hoạch | Hủy một chặng tương lai không được xóa dấu vết chặng đã thực hiện |
| Bảng kê hàng | Danh sách kỳ vọng để xếp, chở hoặc nhận hàng trong một phạm vi xác định | Dòng hàng trên bảng kê không chứng minh đã có hàng thật |

Trong bài này, doanh nghiệp giả định mỗi kiện đang vận chuyển thuộc một vận đơn; một vận đơn có thể có nhiều kiện. Khi áp dụng vào hệ thống khác, BA phải xác nhận lại quan hệ này thay vì suy luận từ cách đặt mã.

Ví dụ, đơn DH-240 có vận đơn VD-240 gồm K240-1 và K240-2. K240-1 cần chuyển qua kho C, còn K240-2 vẫn tiếp tục đến kho B. Hệ thống phải mô tả được hai luồng kiện khác nhau, nhưng vẫn giữ nguyên quan hệ của cả hai kiện với VD-240. Không tạo một vận đơn mới chỉ để che đi việc chia luồng nếu quy trình không thực sự phát hành vận đơn thay thế.

### 1.2. Tách tuyến kế hoạch khỏi hiện trạng vận hành

Một bản ghi kiện cần trả lời riêng ít nhất các câu hỏi sau:

- **Kế hoạch hiện hành:** kiện dự kiến qua những điểm nào, theo phiên bản tuyến nào?
- **Hiện trạng vận hành:** kiện đã xếp xe, đang trên đường, đã tới cổng hay đã được kho nhận?
- **Vị trí xác nhận gần nhất:** vị trí nào được chứng minh bởi sự kiện hợp lệ gần nhất?
- **Bên giữ hàng:** người hoặc bộ phận nào đã nhận trách nhiệm vật lý và chưa bàn giao xong?
- **Ngoại lệ:** kiện có đang chờ đổi tuyến, chờ chuyển xe hoặc chờ đối soát thiếu thừa không?

Nếu K240-1 còn trên xe X-21, việc kích hoạt tuyến mới A–C–D chỉ thay đổi kế hoạch. Kiện vẫn ở trên X-21, do bên đang giữ hàng chịu trách nhiệm. Không được tự ghi “đã nhập kho C” hay “đã bàn giao kho C”.

### 1.3. Phân loại thay đổi trước khi thiết kế quy trình

| Loại thay đổi | Phạm vi tác động | Kiểm soát nghiệp vụ trọng tâm |
|---|---|---|
| Đổi đường đi nhưng giữ điểm bàn giao kế tiếp | Xe và thời gian dự kiến | Tính khả thi vận hành, thời gian đến, giờ tiếp nhận |
| Đổi điểm trung chuyển kế tiếp | Kiện, chặng, kho nhận và bảng kê | Kho mới có chấp nhận hàng, có năng lực xử lý và có luồng đi tiếp hay không |
| Chỉ đổi tuyến của một phần hàng trên xe | Từng kiện hoặc nhóm kiện xác định | Xác định đúng phạm vi, tránh chuyển nhầm cả chuyến |
| Chuyển sang phương tiện khác | Kiện, xe giao, xe nhận và bên giữ hàng | Bàn giao vật lý, quét hai đầu, đối chiếu thiếu thừa |
| Đổi thứ tự dừng | Các điểm chưa hoàn thành | Không làm mất điểm phải trả hàng, thu chứng từ hoặc nhận hàng đã được xác nhận |
| Đổi địa chỉ người nhận hoặc yêu cầu hoàn | Nhu cầu giao nhận của khách | Phải đi theo nghiệp vụ sửa yêu cầu hoặc hoàn hàng tương ứng, không xử lý như đổi tuyến trung chuyển đơn thuần |

Một yêu cầu có thể kết hợp nhiều loại. Khi đó phải liệt kê các thay đổi cụ thể, không dùng một lý do chung như “tối ưu tuyến” để bỏ qua kiểm soát của việc chuyển xe hay đổi điểm nhận.

## 2. Các bất biến cần giữ xuyên suốt

Các bất biến là điều phải luôn đúng, kể cả lúc xe mất kết nối hoặc các sự kiện tới hệ thống không đúng thứ tự.

1. **Không mất nhận dạng kiện.** Mã kiện và liên kết với vận đơn vẫn tồn tại sau khi đổi tuyến; lịch sử không bị ghi đè.
2. **Không bàn giao bằng ý định.** Phê duyệt đổi tuyến không đồng nghĩa hàng đã tới điểm mới, đã được dỡ hay đã được nhận.
3. **Một kiện chỉ có một phân công vận chuyển đang hiệu lực cho cùng một chặng thực hiện.** Bản kế hoạch đề xuất có thể cùng tồn tại với bản hiện hành nhưng chưa được dùng để xuất kho hay nhận trách nhiệm.
4. **Luôn xác định được bên giữ hàng theo bằng chứng.** Khi hai bên chưa khớp số lượng, phần tranh chấp phải hiện rõ, không tự chia trách nhiệm theo kế hoạch mới.
5. **Không tự đặt lại thời hạn dịch vụ.** Thời gian hứa giao ban đầu được giữ để đo chất lượng; thời gian dự kiến mới được cập nhật riêng.
6. **Không thay nghĩa của tiền và chứng từ.** COD phải thu, COD đã thu, chứng từ đang giữ và tiền đã bàn giao là những thông tin khác nhau.
7. **Không sửa quá khứ bằng cách xóa sự kiện.** Sai sót được điều chỉnh bằng bản ghi có lý do, người thực hiện và tham chiếu sự kiện gốc.
8. **Mỗi kiện đều có kết quả sau khi thực hiện thay đổi.** Có thể đã theo kế hoạch mới, tiếp tục kế hoạch cũ, bị giữ chờ xử lý hoặc có sai lệch cần đối soát; không để kiện biến mất giữa hai bảng kê.

Đây là cơ sở để đánh giá một thiết kế. Một màn hình đổi tuyến nhanh nhưng làm mất một trong các bất biến trên vẫn chưa đáp ứng nghiệp vụ.

## 3. Luồng xử lý từ đề xuất đến kết thúc thay đổi

### 3.1. Tiếp nhận yêu cầu và chốt phạm vi

Điều độ ghi nhận nguyên nhân, người đề nghị, chuyến đang chạy, phiên bản tuyến hiện hành và điểm cuối cùng đã xác nhận. Nguyên nhân có thể là điểm nhận chưa sẵn sàng, sự cố phương tiện, gián đoạn đường đi hoặc thay đổi năng lực xử lý của mạng lưới.

Phạm vi cần chỉ rõ bằng danh sách mã kiện hoặc bằng một nhóm có thể truy ra danh sách thành viên tại thời điểm xác nhận. “Toàn bộ hàng đi B” chưa đủ nếu xe có nhiều lô, một số kiện đã được dỡ hoặc danh sách vẫn tiếp tục thay đổi.

Nếu chọn theo bao, lồng hoặc pallet, cần lưu ảnh chụp logic của danh sách kiện thành viên. Khi nhóm còn niêm phong và quy trình cho phép nhận theo mã nhóm, phải truy được từ nhóm đến từng kiện. Nếu đã mở nhóm hoặc thành viên không khớp, không được dùng một lần quét mã nhóm để xác nhận mọi kiện bên trong.

### 3.2. Xác minh hiện trạng trước khi lập phương án

BA cần làm rõ nguồn xác nhận cho các dữ kiện:

- Những kiện nào đã được xếp lên xe và những kiện nào mới có trong kế hoạch?
- Xe đã rời điểm xuất phát chưa, có kiện nào đã được bàn giao ở điểm dừng trước không?
- Nhân viên đang giữ hàng có bản chỉ dẫn nào và đã biết yêu cầu thay đổi chưa?
- Điểm mới có tiếp nhận loại dịch vụ, kích thước, số lượng và khung giờ của lô hàng không?
- Năng lực xe, khu vực dỡ hàng và kết nối đi tiếp có phù hợp không?
- Có chứng từ, niêm phong hoặc tiền cần bàn giao cùng chuyến không?

Vị trí định vị của xe giúp ước tính vị trí, nhưng không thay thế bằng chứng kiểm đếm kiện. Khi dữ liệu cuối đã cũ, phương án phải thể hiện mức độ chưa chắc chắn và yêu cầu xác nhận trước khi thực hiện bước có ảnh hưởng vật lý.

### 3.3. Lập phương án có thể vận hành được

Một phương án cần chỉ ra:

- Điểm bàn giao mới và các chặng tiếp theo của từng nhóm kiện.
- Giữ nguyên xe hay chuyển xe; nếu chuyển thì tại điểm bàn giao được phép nào.
- Danh sách kiện giữ nguyên kế hoạch và danh sách bị ảnh hưởng.
- Dự kiến thời gian đến, giờ nhận hàng và nguy cơ lỡ chuyến nối tiếp.
- Tác động đến cam kết giao, chi phí phát sinh và đơn vị chịu xử lý ngoại lệ.
- Yêu cầu về bảng kê, chứng từ và niêm phong.
- Cách xử lý nếu điểm mới không nhận đủ hàng hoặc không thể thực hiện phương án.

Không chỉ so sánh thời gian xe chạy. Một đường đi ngắn hơn có thể làm kiện lỡ lượt chia chọn của kho mới và đến người nhận muộn hơn. Đối tượng cần tối ưu là hành trình hoàn tất nghĩa vụ giao nhận, trong các ràng buộc vận hành đã được cho phép.

### 3.4. Phê duyệt theo tác động, không chỉ theo lý do

Doanh nghiệp cần quy định ai được duyệt khi chỉ đổi đường đi, khi đổi kho nhận, khi chia một phần vận đơn, khi phát sinh chi phí hoặc khi có nguy cơ trễ cam kết. BA không tự đặt các ngưỡng này thành quy định chung.

Kho nhận mới phải được xác nhận khả năng tiếp nhận theo quy trình nội bộ trước khi phương án được kích hoạt. Sự im lặng của kho không được xem là đồng ý. Việc đồng ý tiếp nhận cũng chưa phải là xác nhận đã nhận hàng vật lý.

Nếu chưa đủ điều kiện, yêu cầu giữ ở trạng thái chờ hoặc bị từ chối có lý do. Kế hoạch đang hiệu lực chưa bị thay thế. Nhân viên vận hành làm theo chỉ dẫn hợp lệ hiện hành và quy trình an toàn của đơn vị, không phải theo một bản đề xuất chưa duyệt.

### 3.5. Kích hoạt phiên bản mới và xác nhận đã nhận chỉ dẫn

Khi kích hoạt, hệ thống phải thực hiện nhất quán các thay đổi liên quan: phiên bản tuyến hiệu lực, phân công kiện, trạng thái bảng kê cũ, bảng kê mới và phạm vi thông báo. Nếu một phần bắt buộc chưa thành công, không được hiển thị như toàn bộ thay đổi đã hoàn tất.

Cần phân biệt:

- **Đã kích hoạt:** doanh nghiệp đã xác định đây là kế hoạch hiệu lực.
- **Đã gửi chỉ dẫn:** thông tin đã được chuyển ra kênh vận hành.
- **Đã nhận và xác nhận:** người thực hiện đã xác nhận đúng phiên bản và phạm vi.
- **Đã thực hiện:** có sự kiện vật lý phù hợp với chỉ dẫn.

Nếu chưa có xác nhận, phải có cảnh báo và đường xử lý điều độ theo chính sách. Không gắn nhãn “tài xế đã đổi tuyến” chỉ vì gửi thông báo thành công.

### 3.6. Thực hiện bàn giao và kết thúc yêu cầu

Nếu không đổi xe, xe có thể tiếp tục giữ hàng cho tới điểm mới. Nếu có chuyển xe, các bước xuất khỏi xe cũ và nhận lên xe mới phải liên kết bằng cùng một hồ sơ bàn giao, có danh sách kiện thực nhận và sai lệch.

Kết thúc yêu cầu đổi tuyến chỉ khi đã xác định kết quả cho toàn bộ phạm vi. “Hoàn tất đổi tuyến” có thể nghĩa là mọi kiện đã được chuyển sang kế hoạch mới và các bàn giao cần thiết đã đối soát; nó không có nghĩa toàn bộ đơn hàng đã giao thành công cho người nhận.

## 4. Mô hình trạng thái và bằng chứng

### 4.1. Trạng thái yêu cầu khác trạng thái kiện

Một mô hình yêu cầu đổi tuyến minh họa:

```mermaid
flowchart TD
    A["Đề nghị và chốt phạm vi kiện"] --> B["Xác minh hiện trạng và năng lực điểm mới"]
    B --> C["Chờ phê duyệt phương án"]
    C --> D{"Đủ quyền duyệt và đúng phiên bản nguồn?"}
    D -->|Không| E["Chờ bổ sung hoặc từ chối có lý do"]
    E -->|Đánh giá lại khi đủ căn cứ| B
    D -->|Có| F["Đã phê duyệt"]
    F --> G["Kích hoạt tuyến và bảng kê mới"]
    G --> H["Xác nhận người thực hiện đã nhận chỉ dẫn"]
    H --> I["Thực hiện và đối chiếu từng kiện"]
    I --> J{"Mọi kiện đã có kết quả hợp lệ?"}
    J -->|Có| K["Hoàn tất yêu cầu"]
    J -->|Còn sai lệch| L["Mở hồ sơ ngoại lệ và giao người xử lý"]
    L -->|Bổ sung bằng chứng hoặc thay đổi nối tiếp| I
```

Trước kích hoạt, đề nghị có thể bị từ chối hoặc hủy với lý do; chờ bổ sung không đồng nghĩa đã được duyệt. Sau kích hoạt, muốn đổi kế hoạch tiếp phải tạo phiên bản hoặc yêu cầu nối tiếp. Bước xác nhận chỉ dẫn trong sơ đồ không tự xảy ra sau khi gửi tin; khi chưa nhận được xác nhận, điều độ phải xử lý tình trạng chưa liên lạc được theo mục 5.4 trước khi coi phương án đã được thực hiện.

“Hoàn tất có ngoại lệ” chỉ dùng nếu ngoại lệ còn lại đã có hồ sơ, chủ xử lý và hạn xử lý theo chính sách. Không dùng nhãn này để bỏ qua kiện thiếu mà không ai chịu trách nhiệm.

Trong khi yêu cầu đang thực hiện, các kiện có thể có hiện trạng khác nhau: đang trên xe gốc, chờ dỡ, đã kho nhận hoặc đã chuyển lên xe khác. Vì vậy không dùng trạng thái của yêu cầu để cập nhật hàng loạt hiện trạng vật lý của mọi kiện.

### 4.2. Bảng sự kiện và điều kiện chuyển trạng thái

| Sự kiện | Điều kiện được chấp nhận | Hệ quả hợp lệ | Hệ quả không được tự sinh |
|---|---|---|---|
| Phê duyệt phương án | Đúng quyền, đúng phạm vi và phiên bản nguồn | Cho phép kích hoạt phương án | Kiện đã tới kho mới |
| Kích hoạt tuyến mới | Kế hoạch nguồn chưa đổi; phương án còn khả thi | Tăng phiên bản, thay phân công tương lai của các kiện được duyệt | Hủy lịch sử xe đã xuất phát |
| Nhận chỉ dẫn | Người thực hiện xác nhận phiên bản đang hiệu lực | Ghi nhận đã hiểu chỉ dẫn của chuyến và phạm vi kiện | Bàn giao vật lý đã xong |
| Xe tới điểm mới | Có bằng chứng đến điểm theo quy trình | Ghi nhận chuyến đã tới điểm | Kho đã nhận đủ từng kiện |
| Quét dỡ khỏi xe | Kiện thuộc phạm vi bàn giao hoặc có xử lý hàng ngoài kê | Ghi nhận sự kiện dỡ và chờ đối chiếu tương ứng | Chốt kho nhận nếu còn thiếu bằng chứng nhận |
| Kho xác nhận nhận kiện | Có bằng chứng thực nhận và người nhận đủ quyền | Chuyển trách nhiệm đối với kiện đã nhận | Chuyển trách nhiệm các kiện chỉ có trên bảng kê |
| Bên nhận xác nhận thiếu hoặc thừa | Đối chiếu danh sách kỳ vọng với thực tế | Tạo sai lệch gắn hồ sơ bàn giao | Tự tạo sự kiện nhận cho kiện thiếu |
| Đồng bộ sự kiện cũ | Kiểm tra trùng và quan hệ với sự kiện đã có | Bổ sung lịch sử hoặc đưa vào đối soát | Hạ kiện từ trạng thái sau về trước chỉ vì sự kiện tới muộn |

Chi tiết “quét dỡ” và “kho nhận” có thể được gộp trong một thao tác ở một số doanh nghiệp. Nếu gộp, phải nói rõ ai có quyền thực hiện, bằng chứng nào chứng minh cả hai nghĩa và thời điểm trách nhiệm đổi bên. Không gộp chỉ để giảm số thao tác màn hình.

### 4.3. Nhật ký tối thiểu để truy nguyên

Mỗi sự kiện liên quan cần có mã sự kiện, mã kiện hoặc nhóm kiện, mã chuyến, điểm phát sinh, loại sự kiện, người ghi nhận và thiết bị hoặc nguồn ghi nhận. Đối với đổi tuyến, cần bổ sung:

- Mã yêu cầu và phiên bản tuyến mà người thực hiện đang dùng.
- Thời điểm thực tế phát sinh và thời điểm hệ thống nhận sự kiện, có quy ước múi giờ thống nhất.
- Bảng kê và hồ sơ bàn giao liên quan, gồm phiên bản hoặc bản chốt danh sách.
- Kết quả xử lý: chấp nhận, nhận là lịch sử, phát hiện trùng hay chờ đối soát; kèm lý do.
- Bằng chứng theo chính sách: xác nhận nhận hàng, ảnh tình trạng hoặc niêm phong, ghi nhận sai lệch, chứng từ liên quan.

Không cần thu dữ liệu vượt quá mục đích đối soát. Điều quan trọng là có thể giải thích được vì sao một sự kiện đã làm thay đổi trạng thái hoặc bị giữ lại.

## 5. Quy tắc cho các tình huống dễ sai

### 5.1. Đổi một phần hàng trên xe

Đổi tuyến tại cấp kiện. Khi một vận đơn bị chia luồng, giữ được tổng số kiện và trạng thái riêng của từng kiện. Báo cáo vận đơn nên thể hiện kết quả tổng hợp có ý nghĩa, chẳng hạn “đang vận chuyển, các kiện đi hai luồng”, thay vì ép tất cả về một điểm trung chuyển.

Điều kiện kiểm soát quan trọng:

- Chốt phạm vi trước kích hoạt, không tự đưa kiện mới vào theo một bộ lọc đã thay đổi.
- Nếu kiện thuộc nhóm niêm phong cần tách, ghi nhận việc mở nhóm theo thẩm quyền và tạo lại danh sách nhóm còn lại.
- Bảng kê cũ giữ lịch sử. Các dòng không còn được phép nhận theo kế hoạch cũ phải được đánh dấu đã thay thế, không bị xóa dấu vết.
- Một kiện không xuất hiện đồng thời như hàng phải trả ở hai điểm khác nhau trong cùng kế hoạch hiệu lực.
- Phần giữ nguyên vẫn có bảng kê hợp lệ, không bị hủy cùng phần đổi tuyến.

### 5.2. Quét trùng

Một sự kiện được đồng bộ lại với cùng mã sự kiện không được làm tăng số kiện nhận hoặc chuyển trách nhiệm lần thứ hai. Nếu thiết bị gửi hai mã sự kiện khác nhau cho cùng một hành động, cần đối chiếu thêm mã kiện, loại quét, hồ sơ bàn giao và ngữ cảnh vận hành.

Không loại bỏ mọi lần quét cùng một kiện chỉ vì mã kiện trùng nhau. Kiện có thể được nhận vào kho, xuất khỏi kho, quay lại xe hoặc kiểm đếm lại ở các thời điểm khác nhau. Hệ thống phải phân biệt “gửi lại cùng sự kiện” với “một hành động hợp lệ khác trên cùng kiện”.

### 5.3. Sự kiện đến sai thứ tự

Ví dụ, kho C đã xác nhận nhận kiện lúc 10:12, nhưng sự kiện xe rời A lúc 08:05 chỉ đồng bộ vào lúc 10:20. Sự kiện rời A vẫn là dữ kiện lịch sử cần giữ, không phải lý do để đổi hiện trạng kiện về “đang rời A”.

Thời điểm phát sinh cũng không đủ để tự giải quyết mọi xung đột vì đồng hồ thiết bị có thể sai. Cần xét loại sự kiện, chuyến, địa điểm, hồ sơ bàn giao và quan hệ trước sau. Nếu có hai bằng chứng không thể đồng thời đúng, giữ nguyên hiện trạng đã xác nhận theo quy tắc của doanh nghiệp và đưa xung đột ra đối soát; không âm thầm chọn bản đến sau.

### 5.4. Mất kết nối sau khi đã xếp hàng

Một thiết bị có thể chỉ biết tuyến phiên bản 4 trong khi trung tâm đã kích hoạt phiên bản 5. Quy trình phải quy định rõ:

- Cách nhân viên biết chỉ dẫn nào còn hiệu lực khi chưa đồng bộ.
- Trường hợp nào được tiếp tục theo chỉ dẫn đã xác nhận, trường hợp nào phải chờ điều độ xác minh qua kênh được phép.
- Cách lưu sự kiện tại chỗ cùng phiên bản đã sử dụng.
- Cách đối chiếu khi kết nối trở lại, nhất là khi hàng đã có chuyển động vật lý.

Không giả định hệ thống có thể thu hồi ngay chỉ dẫn cũ trên một thiết bị ngoại tuyến. Việc thu hồi phải có bằng chứng người thực hiện đã nhận thay đổi, hoặc có quy trình xử lý chưa liên lạc được. Nhân viên không phải vừa điều khiển phương tiện vừa xử lý xác nhận trên thiết bị; thao tác phải tuân thủ quy trình an toàn của đơn vị.

### 5.5. Hai yêu cầu đổi tuyến cùng tác động một kiện

Yêu cầu YC-11 và YC-12 đều được lập từ tuyến phiên bản 4. YC-11 đã kích hoạt phiên bản 5. Khi YC-12 được duyệt, hệ thống phải phát hiện nguồn đã thay đổi và yêu cầu đánh giá lại trên phiên bản 5. Không cho YC-12 ghi đè lặng lẽ lên kết quả của YC-11.

Cách kiểm soát này còn ngăn việc một điều độ viên đổi điểm nhận trong khi người khác vừa đưa cùng kiện sang chuyến xe khác.

### 5.6. Hàng thiếu, thừa hoặc điểm mới chỉ nhận một phần

Xe tới đúng kho không có nghĩa bàn giao đã thành công. Đối chiếu phải thể hiện ít nhất ba tập:

- Kiện kỳ vọng theo bảng kê có hiệu lực.
- Kiện bên giao xác nhận đã đưa ra bàn giao.
- Kiện bên nhận xác nhận thực nhận.

Chênh lệch giữa các tập phải có hồ sơ. Kiện vẫn còn trên xe tiếp tục thuộc bên giữ hàng hiện tại. Kiện chưa rõ vị trí bị đánh dấu sai lệch cần tìm kiếm, không tự coi là đã nhập kho và cũng không vội kết luận nguyên nhân mất hàng. Kiện ngoài kê không tự trở thành hàng hợp lệ của kho chỉ nhờ được quét; cần xác minh nguồn gốc, kế hoạch và quyền nhận.

### 5.7. COD, chứng từ và bằng chứng giao hàng

Với chặng đi giao, số COD phải thu là nghĩa vụ thu ở bước giao cho người nhận. Chuyển qua kho khác không tạo khoản đã thu và không đổi số phải thu. Nếu tuyến vận tải đang mang tiền thu hộ về đối soát, tiền phải được quản lý bằng bảng kê và bàn giao tiền riêng, dù xe cũng đang chở hàng.

Không đối chiếu tiền bằng số kiện xe đang có. Cần phân biệt:

| Dữ liệu | Đối chiếu với | Không thay thế bằng |
|---|---|---|
| COD phải thu | Hồ sơ vận đơn và quy tắc thu của dịch vụ | Số kiện đã nhập kho trung chuyển |
| COD đã thu | Kết quả lần giao, xác nhận thu và bằng chứng liên quan | Thông báo đổi tuyến |
| Tiền thực bàn giao | Bảng kê COD và xác nhận hai bên | Tổng COD danh nghĩa của mọi vận đơn trên xe |
| Hoàn tất giao hàng | Kết quả lần giao và bằng chứng giao hàng theo chính sách | Chữ ký nhận hàng của kho trung chuyển |

Nếu vận đơn có nhiều kiện và cho phép giao một phần, phải có quy tắc thu đã được doanh nghiệp xác nhận: thu theo từng phần, thu khi giao đủ hay cách khác. Không tự chia COD theo số kiện hoặc theo trọng lượng. Nếu không cho phép giao một phần, việc chia tuyến không làm phát sinh quyền giao một phần.

Khi tiền thực bàn giao lệch bảng kê, tạo hồ sơ đối soát tiền riêng, ghi số kỳ vọng, số thực tế, chênh lệch, bên đang giữ tiền và chứng từ. Không sửa kết quả giao hàng, đổi COD phải thu hoặc ghi kiện mất để làm khớp tiền.

## 6. Sản phẩm mẫu: chia luồng khi xe đã rời kho

### 6.1. Dữ kiện

Lúc 08:00, xe X-21 rời kho A theo tuyến phiên bản 4, chặng tiếp theo là A–B. Bảng kê BK-40 có sáu kiện đã được xác nhận xếp xe:

| Vận đơn | Các kiện trên xe | COD phải thu khi giao cho người nhận |
|---|---|---:|
| VD-240 | K240-1, K240-2 | 600.000 đồng cho toàn vận đơn |
| VD-241 | K241-1 | 0 đồng |
| VD-242 | K242-1, K242-2, K242-3 | 900.000 đồng cho toàn vận đơn |

Đến 08:20, B tạm ngừng nhận nhóm dịch vụ của VD-240 và VD-241 nhưng vẫn tiếp nhận VD-242. Kho C đồng ý nhận đúng ba kiện K240-1, K240-2, K241-1. Phương án là xe X-21 đi C trước rồi đi B, không chuyển xe. Hạn giao của các vận đơn vẫn giữ nguyên; thời gian dự kiến mới được tính riêng. Doanh nghiệp không cho phép giao một phần đối với VD-240 và VD-242.

### 6.2. Kế hoạch được kích hoạt

Yêu cầu YC-17 được duyệt và kích hoạt tuyến phiên bản 5. Phân công hiện hành là:

- K240-1, K240-2, K241-1: điểm bàn giao kế tiếp C, theo bảng kê BK-41.
- K242-1, K242-2, K242-3: vẫn bàn giao B, theo bảng kê BK-42.

BK-40 được lưu làm lịch sử chuyến xuất phát, có liên kết tới các bảng kê thay thế. Nhân viên không được dùng BK-40 để xác nhận B nhận cả sáu kiện. Tại thời điểm kích hoạt, cả sáu kiện vẫn đang trên X-21 và chưa có kho nào nhận thêm hàng.

Lúc 08:27, nhân viên phụ trách chuyến xác nhận đã nhận chỉ dẫn phiên bản 5. Sự kiện này không làm thay đổi số kiện đang trên xe.

### 6.3. Tại C chỉ nhận được hai kiện

Lúc 10:10, C xác nhận thực nhận K240-1 và K241-1. K240-2 được kiểm tra và xác nhận vẫn ở trên X-21. Không ghi nhận K240-2 là kiện mất. Theo chính sách bàn giao minh họa, trách nhiệm với hai kiện thực nhận chuyển sang C khi có xác nhận nhận hợp lệ; trách nhiệm K240-2 vẫn ở bên giữ hàng trên X-21.

Đối chiếu tại thời điểm đó:

| Nhóm | Số kiện | Hiện trạng và trách nhiệm |
|---|---:|---|
| C đã nhận | 2 | K240-1, K241-1 do C giữ |
| Chưa bàn giao C | 1 | K240-2 còn trên X-21, chờ xử lý theo YC-17 |
| Giữ luồng đi B | 3 | Các kiện VD-242 còn trên X-21 |
| Tổng đã xác định | 6 | Không có kiện biến mất khỏi phạm vi quản lý |

Một lần gửi lại sự kiện nhận K240-1 không làm số thực nhận tại C tăng từ 2 lên 3. Một sự kiện xuất A của K241-1 đồng bộ muộn cũng không kéo kiện này khỏi trạng thái đã được C nhận.

YC-17 chưa được kết thúc như đã hoàn tất toàn bộ. Điều độ ghi nhận ngoại lệ của K240-2 và lập cách xử lý tiếp theo có phê duyệt. Nếu giữ phương án nhận tại C, chỉ sau khi kiện thực sự được bàn giao bổ sung mới xác nhận hoàn tất phần đó. Nếu đổi phương án, tạo thay đổi nối tiếp; không sửa BK-41 để giả vờ ban đầu chỉ có hai kiện.

### 6.4. Trạng thái vận đơn và COD

VD-240 có một kiện ở C và một kiện còn trên xe. Vận đơn vẫn chưa giao thành công cho người nhận, không được tạo bằng chứng giao hàng từ xác nhận nhận kho C và không được thu riêng 300.000 đồng bằng cách chia đôi 600.000 đồng.

Tổng COD danh nghĩa của ba vận đơn là:

```text
600.000 + 0 + 900.000 = 1.500.000 đồng
```

Con số này là tổng nghĩa vụ thu của các vận đơn khi đủ điều kiện giao, không phải tiền đang nằm trên xe. Vì chưa phát sinh lần giao cho người nhận trong tình huống này, không có căn cứ ghi nhận khoản nào là COD đã thu chỉ từ hoạt động đổi tuyến.

Giả sử ở một nghiệp vụ độc lập, cùng xe đang chuyển một túi tiền thu hộ của các lần giao trước: bảng kê ghi 1.200.000 đồng nhưng bên nhận kiểm đếm 1.150.000 đồng. Chênh lệch là thiếu 50.000 đồng và phải có hồ sơ đối soát tiền riêng. Không cộng 1.500.000 đồng COD chưa thu của lô hàng vào túi tiền này, và không sửa COD của VD-240 để xóa chênh lệch.

### 6.5. Hoàn tất đầu-cuối và bộ đầu ra đã chốt

Để hoàn tất ca minh họa, giả định xe còn tại C và điều độ xác nhận tiếp tục bàn giao bổ sung K240-2 theo phương án phiên bản 5, không đổi đích hoặc chuyển xe. Lúc 10:25, C thực nhận K240-2 và hai bên đối chiếu bổ sung trên cùng hồ sơ gắn BK-41; bản ghi 10:10 vẫn giữ nguyên kết quả nhận hai kiện. Lúc 12:00, B xác nhận nhận đủ ba kiện VD-242 theo BK-42. Các thời điểm này chỉ là dữ kiện bổ sung của ví dụ, không phải thời hạn vận hành mặc định.

| Thành phần đầu ra | Kết quả hoàn chỉnh cần lưu |
|---|---|
| YC-17 | Nguồn phiên bản 4, kế hoạch kích hoạt phiên bản 5, kho C đã đồng ý, có người duyệt và xác nhận chỉ dẫn 08:27 |
| Lịch sử bảng kê | BK-40 xuất phát sáu kiện được bảo toàn; BK-41 ba kiện đi C, BK-42 ba kiện đi B có liên kết thay thế và phạm vi riêng |
| K240-1, K241-1 | C nhận lúc 10:10, mỗi kiện chỉ được tính nhận một lần dù có gửi lại sự kiện |
| K240-2 | 10:10 vẫn trên X-21; 10:25 C nhận bổ sung, hồ sơ ngoại lệ được khép bằng bằng chứng nhận và đối chiếu tương ứng |
| K242-1, K242-2, K242-3 | B nhận đủ lúc 12:00; trước mốc này không được suy ra đã nhận từ kế hoạch đi B |
| Kiểm kê cuối ca đổi tuyến | Sáu kiện ban đầu = ba kiện do C giữ + ba kiện do B giữ; không còn kiện chưa rõ kết quả trong YC-17 |
| Nghĩa vụ giao và tiền | Chưa có giao cho người nhận trong ca này; không tạo POD giao cuối hoặc COD đã thu. Hồ sơ thiếu tiền 50.000 đồng của túi tiền độc lập vẫn theo quy trình riêng |
| Điều kiện đóng YC-17 | Phạm vi đổi tuyến đã có kết quả và đối chiếu, bảng kê có thể truy nguyên; không dùng việc đóng YC-17 để đóng vận đơn hoặc xóa hồ sơ đối soát tiền độc lập |

### 6.6. Vì sao chọn thiết kế này?

1. **Chốt phạm vi theo mã kiện:** BK-41 và BK-42 phân hoạch đủ sáu kiện, ngăn bộ lọc “hàng đi B” thay đổi sau thời điểm phê duyệt làm đổi nhầm phạm vi. Quan hệ vận đơn không bị phá dù kiện nằm ở các nơi khác nhau trong quá trình thực hiện.
2. **Tách kế hoạch khỏi bằng chứng:** kích hoạt kế hoạch hoặc xác nhận chỉ dẫn lúc 08:27 không tạo nhận kho; trách nhiệm chỉ chuyển cho kiện có xác nhận hợp lệ. Vì thế ca nhận hai trên ba kiện có thể phản ánh đúng mà không phải khai mất K240-2.
3. **Giữ phiên bản và sự kiện gốc:** lịch sử BK-40 cùng kết quả bàn giao 10:10 không bị viết lại khi nhận bổ sung 10:25. Người đối soát giải thích được vì sao đã có cảnh báo thiếu bàn giao và căn cứ nào khép cảnh báo.
4. **Đóng đúng phạm vi nghĩa vụ:** đổi tuyến hoàn tất không phải giao cuối hoàn tất, nên không phát sinh POD hoặc tiền thu giả. Nếu C tiếp tục không nhận K240-2, giữ ngoại lệ với bên đang giữ hàng và yêu cầu nối tiếp được duyệt, không tự sửa số kỳ vọng xuống hai kiện.

## 7. Đặc tả nghiệp vụ cần bàn giao cho đội thực hiện

### 7.1. Dữ liệu của một yêu cầu đổi tuyến

| Nhóm dữ liệu | Nội dung cần làm rõ | Mục đích vận hành |
|---|---|---|
| Nhận dạng | Mã yêu cầu, chuyến, phương tiện, người đề nghị | Truy đúng hồ sơ và người điều phối |
| Căn cứ hiện trạng | Phiên bản nguồn, sự kiện xác nhận cuối, thời điểm xác nhận | Biết phương án được lập từ thông tin nào |
| Phạm vi | Danh sách kiện, vận đơn liên quan, nhóm chứa và thành viên | Không đổi nhầm hàng ngoài phạm vi |
| Phương án | Điểm cũ, điểm mới, xe giữ nguyên hay thay, chặng đi tiếp | Đủ để kho và vận tải thực hiện |
| Tác động | Thời gian dự kiến, cam kết gốc, năng lực, chi phí, chứng từ | Phê duyệt theo tác động thực tế |
| Quyết định | Người duyệt, lý do, thời điểm, điều kiện hiệu lực | Chứng minh thay đổi được cho phép |
| Triển khai | Phiên bản mới, bằng chứng nhận chỉ dẫn, bảng kê liên kết | Phân biệt đã gửi với đã thực hiện |
| Kết quả | Kiện thực nhận, kiện chưa xử lý, hồ sơ sai lệch, người phụ trách | Kết thúc đúng phạm vi hoặc tiếp tục ngoại lệ |

Không phải mọi dữ liệu đều cần nhân viên gõ lại. Những thông tin đã có phải được kế thừa từ hồ sơ gốc, nhưng vẫn cần lưu căn cứ tại thời điểm quyết định để có thể giải thích về sau.

### 7.2. Bảng quyết định rút gọn

| Điều kiện quan sát được | Kết quả mong đợi |
|---|---|
| Kiện thuộc chuyến, còn trên xe, kho mới đồng ý, đủ phê duyệt | Cho phép kích hoạt phương án hợp lệ |
| Kiện đã bàn giao xong trước thời điểm yêu cầu | Không đổi kế hoạch như thể kiện còn trên xe; yêu cầu xử lý từ hiện trạng mới |
| Kho mới chưa xác nhận khả năng nhận | Chưa cho kích hoạt việc chuyển điểm nhận |
| Phiên bản nguồn đã thay đổi | Dừng kích hoạt và đánh giá lại tác động, không ghi đè |
| Không liên lạc được người thực hiện | Hiện rõ chưa xác nhận chỉ dẫn; xử lý theo quy trình mất liên lạc, không báo đã thực hiện |
| Kho mới nhận ít hơn danh sách kỳ vọng | Chỉ ghi nhận số thực nhận; tạo ngoại lệ cho phần còn lại |
| Phát hiện sự kiện nhận trùng | Không tăng số lượng hoặc chuyển trách nhiệm lại |
| Có bằng chứng đã giao cuối nhưng yêu cầu đổi tuyến vẫn nhắm vào kiện đó | Chặn thực hiện trên hiện trạng cũ và đưa xung đột ra xác minh |

### 7.3. Tiêu chí nghiệm thu theo tình huống

**Đổi tuyến không làm thay vị trí thực tế**

- Cho trước K240-1 đã trên X-21 và chưa có sự kiện nhận tại C.
- Khi YC-17 kích hoạt phiên bản 5.
- Thì kế hoạch chỉ đến C, nhưng hiện trạng vẫn trên X-21; không phát sinh sự kiện kho nhận hay kết quả giao hàng.

**Chia luồng nhưng không mất kiện**

- Cho trước BK-40 gồm sáu kiện và phương án chia thành nhóm ba kiện đi C, ba kiện đi B.
- Khi kích hoạt thành công.
- Thì cả sáu kiện có phân công hiện hành, không kiện nào có hai điểm bàn giao kế tiếp; BK-40 và liên kết thay thế còn truy được.

**Bàn giao một phần**

- Cho trước BK-41 kỳ vọng ba kiện nhưng C chỉ xác nhận nhận hai.
- Khi hoàn tất đối chiếu lần bàn giao.
- Thì C chịu trách nhiệm hai kiện thực nhận theo chính sách; kiện còn trên xe vẫn được theo dõi ở bên giữ hàng, YC-17 còn phần chưa giải quyết.

**Quét trùng và cập nhật sai thứ tự**

- Khi một sự kiện nhận được gửi lại, tổng thực nhận không đổi.
- Khi sự kiện xuất phát hợp lệ đến muộn, lịch sử được bổ sung nhưng không ghi lùi hiện trạng đã được nhận ở C.
- Khi hai sự kiện thực sự mâu thuẫn, có kết quả chờ đối soát thay vì âm thầm ghi đè.

**Mất kết nối và chỉ dẫn cũ**

- Cho trước thiết bị đang lưu phiên bản 4 khi phiên bản 5 đã hiệu lực ở trung tâm.
- Khi thiết bị kết nối lại, các sự kiện đã ghi được giữ cùng phiên bản gốc và được đối chiếu.
- Hệ thống không tự xác nhận rằng người thực hiện đã nhận phiên bản 5 từ trước, và không sinh thêm bàn giao chỉ để khớp kế hoạch mới.

**Giữ đúng nghĩa COD**

- Khi chỉ thay điểm trung chuyển của VD-240, số COD phải thu vẫn là 600.000 đồng, số đã thu không tăng.
- Khi phát sinh chênh lệch tiền trong bảng kê thu hộ độc lập, hệ thống tạo đối soát tiền, không đổi trạng thái giao hoặc phân bổ lại COD theo số kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn “đổi tuyến chuyến” rồi chuyển mọi kiện sang C, dù chỉ hai vận đơn bị ảnh hưởng | Dùng chuyến xe thay cho phạm vi kiện; hàng vẫn được B tiếp nhận cũng bị đổi nhầm | Chốt danh sách mã kiện tại lúc duyệt và kiểm tra phần giữ nguyên. Sai: cả sáu kiện đi C → Đúng: BK-41 ba kiện đi C, BK-42 ba kiện đi B |
| Kích hoạt xong là đặt kiện thành “C đã nhận” | Nhầm kế hoạch với chuyển giao vật lý; làm mất bên chịu trách nhiệm khi kiện vẫn trên xe | Chỉ sửa phân công tương lai khi kích hoạt; nhận kho phải có bằng chứng riêng. Ví dụ K240-2 vẫn trên X-21 cho đến xác nhận nhận bổ sung |
| Hủy BK-40 bằng cách xóa toàn bộ dòng hoặc sửa số kỳ vọng BK-41 từ ba xuống hai | Làm mất căn cứ xuất phát và che thiếu bàn giao, không truy được lý do có sai lệch | Lưu bản chốt cũ, đánh dấu bị thay thế ở phạm vi cần thiết và liên kết bảng kê mới; nhận thiếu phải có hồ sơ ngoại lệ, không sửa ngược lịch sử |
| Mỗi lần thiết bị gửi lại sự kiện là cộng thêm một kiện đã nhận | Không phân biệt lần gửi tin với lần nhận vật lý; tồn kho và trách nhiệm bị tăng giả | Cùng mã sự kiện không áp dụng tác động lần hai; khác mã nhưng cùng hành động phải đối chiếu kiện, loại quét và hồ sơ. Không chặn mọi lần quét về sau chỉ vì cùng mã kiện |
| Lấy sự kiện tới hệ thống cuối cùng làm hiện trạng mới nhất | Thiết bị ngoại tuyến gửi bù hoặc đồng hồ lệch làm trạng thái bị lùi | Lưu cả thời điểm phát sinh và tiếp nhận; xét chuỗi nghiệp vụ và bằng chứng. Sự kiện xếp A đến sau nhận C được giữ làm lịch sử, xung đột thật đưa đối soát |
| Duyệt một yêu cầu lập từ phiên bản 4 sau khi một yêu cầu khác đã kích hoạt phiên bản 5 | Chỉ kiểm tra quyền duyệt mà không kiểm tra hiện trạng nguồn; hai người cùng ghi đè kế hoạch | Chặn kích hoạt từ nguồn đã cũ; đọc lại phiên bản 5, đánh giá phần kiện giao nhau và duyệt phương án điều chỉnh trước khi thực hiện |
| Báo “đã đổi tuyến” khi gửi tin thành công đến thiết bị đang ngoại tuyến | Không có bằng chứng người thực hiện đã nhận bản mới; trung tâm và người vận hành có thể dùng chỉ dẫn khác nhau | Tách đã kích hoạt, đã gửi, đã xác nhận và đã thực hiện. Gắn phiên bản vào xác nhận; điều độ xử lý chưa liên lạc được, không tự tạo xác nhận nhận chỉ dẫn (ACK) trong quá khứ |
| C nhận một trong hai kiện thì ghi đã thu nửa COD hoặc dùng COD chưa thu để bù thiếu túi tiền | Trộn nhận trung chuyển, giao cuối và bàn giao tiền; làm sai nghĩa vụ thu và che chênh lệch | Giữ COD phải thu theo vận đơn và chính sách giao một phần; chỉ ghi đã thu theo lần giao đủ bằng chứng. Tiền thực bàn giao phải đối chiếu bảng kê COD độc lập và mở sai lệch riêng |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập; không cộng số kiện hoặc tiền giữa các bài. Các quy tắc quyền duyệt và mốc giờ được nêu là dữ kiện bài tập, không phải quy định chung.

### Bài 1. Chốt phạm vi và bảo toàn hiện trạng

Xe X-10 đã rời A, chở đủ năm kiện theo BK-10 và tuyến phiên bản 1: VD-10 có T1, T2, T3; VD-11 có T4, T5. B ngừng nhận VD-10 nhưng vẫn nhận VD-11. C đã đồng ý tiếp nhận T1, T2, T3 theo phương án; người có quyền đã duyệt cho X-10 đi C trước B, không chuyển xe. Chưa kho nào nhận hàng sau khi xe rời A.

**Đầu ra yêu cầu:** lập bảng phân công sau kích hoạt phiên bản 2 cho cả năm kiện, gồm điểm kế tiếp, hiện trạng và bên giữ hàng; nêu cách lưu BK-10 và điều kiện còn thiếu để chuyển trách nhiệm sang C. Kiểm tra tổng số kiện trước và sau thay đổi.

### Bài 2. Đọc nhật ký ngoại tuyến và sự kiện đến muộn

Kiện Q1 thuộc chuyến X-18, được thiết bị xe ghi xếp A lúc 08:00 theo phiên bản 4 khi ngoại tuyến. Trung tâm kích hoạt tuyến phiên bản 5 lúc 09:00 để đi C. Nhật ký máy chủ cùng ngày, cùng múi giờ có các bản tin sau; xác nhận nhận C là bằng chứng hợp lệ theo chính sách của bài:

| Mã sự kiện | Hành động và thời điểm phát sinh | Thời điểm máy chủ nhận | Phiên bản trên nguồn ghi |
|---|---|---|---|
| E-20 | Kho C nhận Q1 lúc 09:40 | 09:41 | 5 |
| E-20 | Gửi lại nguyên sự kiện nhận Q1 lúc 09:40 | 09:45 | 5 |
| E-10 | Xếp Q1 lên X-18 tại A lúc 08:00 | 09:50 | 4 |

Không có bản ghi người phụ trách xe xác nhận đã nhận chỉ dẫn phiên bản 5. **Đầu ra yêu cầu:** ghi kết quả xử lý từng bản tin, số kiện C thực nhận, hiện trạng Q1 sau 09:50 và cách thể hiện khoảng trống bằng chứng nhận chỉ dẫn. Không được giả định đã có xác nhận chỉ vì kiện thực tế đến C.

### Bài 3. Đặc tả ranh giới COD và bàn giao hàng

VD-82 có F1, F2, COD phải thu 800.000 đồng, chỉ cho giao đủ cho người nhận và thu một lần khi giao đủ. Do đổi tuyến, C chỉ thực nhận F1; F2 được xác nhận còn trên X-82. Chưa phát sinh lần giao cuối. Trong một hồ sơ độc lập, xe này bàn giao túi tiền của các lần giao trước: bảng kê COD là 950.000 đồng, bên nhận đếm được 930.000 đồng.

**Đầu ra yêu cầu:** lập bảng kết quả cho hàng, giao cuối, COD phải thu, COD đã thu của VD-82 và chênh lệch túi tiền; viết hai tiêu chí Cho trước–Khi–Thì để ngăn thu nửa COD khi nhận một kiện và ngăn sửa nghĩa vụ vận đơn nhằm làm khớp tiền. Nêu chủ thể phải được lưu trong hồ sơ tiền, không tự kết luận ai gây thiếu tiền.

### Bài 4. Tổng hợp xung đột phiên bản và bàn giao một phần

Xe X-32 đang chở bốn kiện: vận đơn VD-310 gồm P1, P2 và vận đơn VD-311 gồm P3, P4. Cả bốn đã được quét xếp xe tại A. Tuyến hiện hành phiên bản 2 dự kiến giao hàng cho kho B. VD-310 có COD 400.000 đồng, chỉ thu khi giao đủ cho người nhận; VD-311 không có COD.

Điều độ lập yêu cầu đổi P1, P2 sang kho C, giữ P3, P4 đi B. C đã đồng ý nhận hai kiện. Trong lúc chờ duyệt, một điều độ viên khác kích hoạt phiên bản 3, thay điểm nhận P2 từ B sang kho D. Người lập yêu cầu đầu chưa nhìn thấy thay đổi này.

Sau khi xung đột được giải quyết bằng một phương án mới hợp lệ, giả sử P1 và P2 đều được chỉ định đi C. Tại C, P1 được nhận, P2 được xác nhận vẫn còn trên xe. Thiết bị gửi lại hai lần cùng một sự kiện nhận P1. Một sự kiện xếp P1 tại A đến hệ thống sau sự kiện nhận P1 tại C.

Hãy xác định:

1. Có được kích hoạt yêu cầu đầu trên phiên bản 2 ngay sau khi phiên bản 3 đã hiệu lực không? Vì sao?
2. Sau lần bàn giao tại C, cần thể hiện trạng thái và trách nhiệm của từng kiện thế nào?
3. C đã nhận mấy kiện sau hai lần gửi lại sự kiện nhận P1?
4. Sự kiện xếp P1 đến muộn có được xóa hay làm P1 quay về trạng thái trên xe không?
5. Có thể ghi 200.000 đồng đã thu cho VD-310 vì một trong hai kiện đã được C nhận không?
6. Cần những bằng chứng nào để kết thúc phần thay đổi tuyến của P2?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1. Chốt phạm vi và bảo toàn hiện trạng

| Kiện | Điểm kế tiếp theo phiên bản 2 | Hiện trạng ngay sau kích hoạt | Bên giữ hàng |
|---|---|---|---|
| T1, T2, T3 | C | Vẫn trên X-10 | Bên phụ trách giữ hàng trên X-10 |
| T4, T5 | B | Vẫn trên X-10 | Bên phụ trách giữ hàng trên X-10 |

Giữ BK-10 làm bản chốt xuất phát năm kiện, liên kết bảng kê mới có ba kiện đi C và hai kiện đi B; phần kế hoạch cũ không còn hiệu lực phải được đánh dấu thay thế, không xóa lịch sử. Tổng là 5 = 3 + 2, hai tập kiện không giao nhau. C đồng ý nhận mới là điều kiện của phương án; cần sự kiện thực nhận hợp lệ và đối chiếu bàn giao theo chính sách mới chuyển trách nhiệm từng kiện sang C, vì hàng chưa tự rời xe khi tuyến thay đổi.

### Bài 2. Đọc nhật ký ngoại tuyến và sự kiện đến muộn

| Bản tin | Kết quả xử lý | Lý do |
|---|---|---|
| E-20 nhận lúc 09:41 | Chấp nhận một lần nhận Q1 tại C | Có bằng chứng nhận hợp lệ, chuyển trách nhiệm theo chính sách |
| E-20 gửi lại lúc 09:45 | Ghi nhận là bản gửi trùng, không áp dụng tác động lần nữa | Cùng mã và nội dung sự kiện, không phải kiện thứ hai |
| E-10 tới lúc 09:50 | Kiểm tra ngữ cảnh rồi bổ sung lịch sử xếp A lúc 08:00, giữ phiên bản nguồn 4 | Hành động xảy ra trước lúc kích hoạt phiên bản 5 và không mâu thuẫn với nhận C sau đó |

C thực nhận **một kiện**; Q1 vẫn ở C sau 09:50. Hồ sơ tuyến ghi rõ “chưa có bằng chứng người phụ trách xe xác nhận phiên bản 5”, giao điều độ xác minh qua kênh được phép; không tạo ACK hồi tố. Bằng chứng nhận hàng giải thích hiện trạng vật lý, nhưng không chứng minh thời điểm người thực hiện đã nhận chỉ dẫn. Nếu xác minh phát hiện chỉ dẫn trái nhau, bổ sung hồ sơ đối soát thay vì viết lại sự kiện gốc.

### Bài 3. Đặc tả ranh giới COD và bàn giao hàng

| Nội dung | Kết quả đúng |
|---|---|
| Trách nhiệm hàng | C giữ F1 theo bằng chứng nhận; bên giữ hàng trên X-82 vẫn giữ F2 |
| Giao cuối VD-82 | Chưa giao cho người nhận; nhận kho C không tạo POD giao cuối |
| COD phải thu VD-82 | Giữ 800.000 đồng cho toàn vận đơn, không tự chia theo hai kiện |
| COD đã thu VD-82 trong ca này | 0 đồng, vì chưa phát sinh lần giao cuối và chưa có bằng chứng thu |
| Bàn giao tiền độc lập | Kỳ vọng 950.000 đồng, thực nhận 930.000 đồng, thiếu 20.000 đồng; mở hồ sơ đối soát riêng |

- **Tiêu chí A:** Cho trước VD-82 chỉ được giao đủ và C mới nhận F1 tại kho; khi hệ thống ghi nhận bàn giao F1; thì không tạo lần giao thành công, POD giao cuối hay khoản đã thu 400.000 đồng, và COD phải thu vẫn 800.000 đồng. Quy tắc này ngăn việc nhầm nhận trung chuyển với thực hiện nghĩa vụ giao cuối.
- **Tiêu chí B:** Cho trước bảng kê tiền 950.000 đồng và xác nhận kiểm đếm 930.000 đồng; khi chốt kết quả đối chiếu; thì lưu chênh lệch thiếu 20.000 đồng cùng tham chiếu bảng kê, người giao, người nhận, bên đang giữ tiền, bằng chứng và người xử lý; không sửa COD VD-82 hoặc trạng thái hàng để bù tiền. Chênh lệch cần xác minh nguyên nhân, chưa đủ căn cứ quy lỗi cho cá nhân.

### Bài 4. Tổng hợp xung đột phiên bản và bàn giao một phần

1. Không được ghi đè từ phiên bản 2. Phải đọc hiện trạng phiên bản 3, đánh giá lại P2 và xin quyết định phù hợp với phạm vi mới. Quyết định đầu không tự áp dụng cho một hiện trạng đã thay đổi.
2. P1 ở C theo xác nhận nhận hợp lệ; P2 vẫn trên X-32, chờ xử lý phần bàn giao chưa xong; P3 và P4 giữ phân công đi B và vẫn trên xe nếu chưa có sự kiện khác. VD-310 chưa được giao cho người nhận.
3. C chỉ nhận một kiện P1. Việc gửi lại cùng sự kiện không tạo nhận thêm.
4. Giữ sự kiện xếp A như lịch sử hợp lệ sau khi kiểm tra; không dùng thứ tự nhận tin để hạ hiện trạng của P1.
5. Không. Nhận tại kho trung chuyển không phải giao cuối, và quy tắc của VD-310 là thu 400.000 đồng khi giao đủ. Không có cơ sở tạo khoản thu 200.000 đồng.
6. Cần xác định cách xử lý được phép cho P2, chỉ dẫn hiệu lực và bằng chứng thực hiện tương ứng. Nếu bàn giao bổ sung tại C, phải có xác nhận thực nhận và đối chiếu khớp; nếu đổi sang phương án khác, phải có yêu cầu nối tiếp cùng liên kết lịch sử và kết quả của kiện. Chỉ đổi dòng kế hoạch không đủ để chứng minh đã bàn giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không dùng mã đơn hàng làm phạm vi mặc định cho mọi lần đổi tuyến?
2. “Kho mới đồng ý tiếp nhận”, “người thực hiện nhận chỉ dẫn” và “kho thực nhận” khác nhau ở điểm nào?
3. Khi nào một lần quét lại cùng mã kiện không nên bị loại là trùng?
4. Tại sao thời điểm phát sinh sớm hơn chưa đủ để tự kết luận một sự kiện là hợp lệ?
5. Đổi tuyến có làm đặt lại hạn giao cam kết hoặc tạo quyền giao một phần không?
6. Điều kiện nào giúp đóng yêu cầu đổi tuyến mà không vô tình đóng cả nghĩa vụ giao cuối hoặc hồ sơ COD độc lập?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Một đơn có thể gồm nhiều kiện với hiện trạng hoặc phương án khác nhau; phải chốt tập mã kiện bị ảnh hưởng rồi tổng hợp lên vận đơn, đơn hàng. Dùng mã đơn thay cho phạm vi cụ thể có thể đổi cả kiện đã bàn giao hoặc kiện vẫn cần đi luồng cũ.
2. Đồng ý tiếp nhận chứng minh năng lực/ý chí tiếp nhận cho phương án; nhận chỉ dẫn chứng minh người vận hành đã xác nhận đúng phiên bản và phạm vi; thực nhận chứng minh bàn giao vật lý theo chính sách. Chỉ bước có bằng chứng nhận hàng phù hợp mới chuyển trách nhiệm kiện, không thể dùng hai bước trước thay thế.
3. Khi đó là hành động nghiệp vụ khác, chẳng hạn kiện đã được nhận kho rồi xuất kho ở một hồ sơ khác, hoặc kiểm đếm lại có mục đích được phép. Phải xét mã sự kiện, loại hành động, thời điểm và hồ sơ bàn giao; mã kiện giống nhau chỉ là cùng đối tượng, không chứng minh cùng sự kiện.
4. Đồng hồ thiết bị có thể sai, mã chuyến hoặc địa điểm có thể không khớp, hoặc hai bằng chứng không thể cùng đúng. Phải kiểm tra quan hệ nghiệp vụ và nguồn bằng chứng, nếu xung đột thật thì đối soát thay vì sắp theo thời gian một cách máy móc.
5. Không. Hạn cam kết gốc vẫn là căn cứ đo chất lượng, còn ETA mới được cập nhật riêng; quyền giao một phần phải theo quy tắc dịch vụ đã xác nhận. Việc chia luồng trung chuyển không tự sửa nghĩa vụ với người nhận hay quy tắc COD.
6. Mỗi kiện trong phạm vi phải có kết quả truy nguyên được, các bàn giao cần thiết được đối chiếu; nếu chính sách cho đóng có ngoại lệ thì phải có hồ sơ, chủ xử lý và hạn rõ ràng. Việc đóng chỉ áp dụng cho YC đổi tuyến; giao cuối cần lần giao và POD riêng, tiền độc lập cần kết quả đối soát riêng nên không được đóng kéo theo.

</details>

## Checklist nghiệm thu

- [ ] Danh sách kiện bị đổi tuyến được chốt tại thời điểm quyết định, truy được từ nhóm chứa đến thành viên và tách khỏi phần giữ nguyên.
- [ ] Phiên bản nguồn được kiểm tra lại lúc kích hoạt; thử hai yêu cầu giao nhau cho thấy yêu cầu nguồn cũ không ghi đè kế hoạch mới.
- [ ] Kho mới đã xác nhận khả năng nhận đúng phạm vi, loại dịch vụ và điều kiện vận hành trước khi kích hoạt.
- [ ] Ngay sau kích hoạt, vị trí và bên giữ hàng không đổi nếu chưa có sự kiện vật lý hợp lệ; không sinh nhận kho hoặc POD giả.
- [ ] Tuyến, phân công và bảng kê thay thế nhất quán; tổng kiện được bảo toàn và mỗi kiện chỉ có một điểm bàn giao kế tiếp có hiệu lực.
- [ ] Bảng kê xuất phát, phiên bản cũ và các sự kiện điều chỉnh còn truy được; không giảm số kỳ vọng để che bàn giao thiếu.
- [ ] Có thể phân biệt đã gửi chỉ dẫn với người thực hiện xác nhận đúng phiên bản; tình trạng ngoại tuyến không bị tự coi là đã xác nhận.
- [ ] Thử nhận thiếu hoặc nhận hàng ngoài kê tạo đúng hồ sơ sai lệch; trách nhiệm chỉ đổi với kiện thực nhận đủ bằng chứng.
- [ ] Gửi lại cùng sự kiện không tăng số thực nhận; một hành động khác hợp lệ trên cùng kiện không bị loại chỉ vì trùng mã kiện.
- [ ] Sự kiện hợp lệ tới muộn được lưu lịch sử mà không kéo lùi hiện trạng; xung đột không giải thích được có đường đối soát và người xử lý.
- [ ] COD phải thu, COD đã thu và tiền thực bàn giao được kiểm tra riêng; chia tuyến hoặc nhận một phần ở kho không tự phân bổ COD hay tạo giao cuối.
- [ ] Điều kiện đóng YC xác định được kết quả mọi kiện và hồ sơ ngoại lệ còn mở; không tự đóng vận đơn, lần giao hay đối soát tiền ngoài phạm vi.

## 8. Kết luận vận dụng

Khi phân tích một ca đổi tuyến lúc hàng đã trên phương tiện, hãy bắt đầu từ từng kiện và bằng chứng gần nhất, không bắt đầu từ ô chọn tuyến. Một phương án tốt phải làm rõ được kế hoạch mới, trạng thái vật lý, bên giữ hàng và nghĩa vụ tiền/chứng từ mà không trộn các lớp này với nhau.

Điểm hoàn thành của thay đổi là mọi kiện trong phạm vi đều có kết quả truy nguyên được. Lịch sử quét, xác nhận bàn giao, bằng chứng giao hàng và bảng kê COD phải cùng giải thích được hành trình, thay vì được sửa cho giống với kế hoạch cuối cùng.

## Tài liệu tham khảo

- [GS1 — EPCIS (Electronic Product Code Information Services)](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện về đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ để đối chiếu quét hàng, thay đổi vị trí và lịch sử bàn giao; không coi EPCIS là quy định quyền duyệt đổi tuyến của doanh nghiệp.
- [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability): Tra cứu cách xác định các sự kiện theo dõi trọng yếu và dữ liệu cần giữ qua các bên trong chuỗi cung ứng, làm cơ sở rà soát tính truy nguyên khi đổi điểm trung chuyển.
- [ISO — ISO 9001:2015, hệ thống quản lý chất lượng](https://www.iso.org/): Tra cứu tên tiêu chuẩn và các mục 8.5.2 về nhận biết, truy xuất nguồn gốc; 8.5.6 về kiểm soát thay đổi; 8.7 về đầu ra không phù hợp, để xây dựng kiểm soát thay đổi tuyến và hồ sơ ngoại lệ. Liên kết dẫn đến trang chính thức của ISO để tìm tiêu chuẩn; không trích tiêu chuẩn thành chính sách nghiệp vụ COD cụ thể.
