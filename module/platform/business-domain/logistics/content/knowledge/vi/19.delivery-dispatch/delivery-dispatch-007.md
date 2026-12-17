# Bổ sung, rút hoặc chuyển kiện giữa các tuyến trong ngày

> **Trọng tâm bài học:** Phân tích việc bổ sung, rút và chuyển từng kiện trong ca để kế hoạch tuyến, người giữ hàng và nghĩa vụ thu hộ không lệch nhau. **Nguyên tắc cốt lõi:** Chỉ thay đổi trách nhiệm đã xác nhận khi có đúng căn cứ nghiệp vụ; đổi tuyến, gửi thông báo hay quét một phía không tự chứng minh đã bàn giao hàng hoặc tiền.

## Mục tiêu học tập

- Phân biệt bổ sung, rút, chuyển kiện với thay đổi người giữ hàng và kết quả của một lần giao.
- Thiết kế điều kiện chấp thuận, giữ chỗ năng lực và chốt điều chỉnh theo từng kiện.
- Tính tải tuyến ở cả bước trung gian và cuối cùng, không trừ kiện chưa bàn giao khỏi tải thực tế.
- Kiểm chứng quy tắc bằng nhật ký quét, POD, phiên bản bảng kê và bảng kê COD khi giao một phần.
- Viết kết quả nghiệm thu cho quét trùng, cập nhật sai thứ tự, mất kết nối và xung đột điều chỉnh.

Trong ca giao hàng, kế hoạch xuất phát thường không còn khớp hoàn toàn với thực tế: có kiện đến kho muộn, khách hẹn lại, một tuyến quá tải hoặc nhân viên giao hàng phải dừng ca. Điều phối cần thay đổi danh sách kiện nhưng vẫn phải trả lời được ba câu hỏi: **kiện thuộc tuyến nào, ai đang giữ kiện và ai chịu trách nhiệm cho bước tiếp theo?**

Bài học này tập trung vào cách phân tích các thay đổi trong ngày đối với hàng hóa thông thường: bổ sung kiện vào tuyến, rút kiện khỏi tuyến và chuyển kiện sang tuyến khác. Mục tiêu không chỉ là đổi một ô “mã tuyến”, mà là thiết kế quy tắc nghiệp vụ để kế hoạch, hàng thực tế, bằng chứng bàn giao và nghĩa vụ thu hộ luôn khớp nhau.

## 1. Phạm vi của ba loại điều chỉnh

| Điều chỉnh | Ý nghĩa nghiệp vụ | Ví dụ | Không đồng nghĩa với |
|---|---|---|---|
| Bổ sung kiện | Giao thêm trách nhiệm xử lý một kiện cho tuyến đã lập | Kiện phân loại xong sau giờ xuất phát được giao cho tuyến ghé điểm nhận bổ sung | Tự động xác nhận nhân viên đã nhận hàng |
| Rút kiện | Chấm dứt việc tiếp tục phục vụ kiện trên một tuyến theo quyết định được phép | Khách hẹn ngày mai, kiện được đưa về điểm lưu giữ | Hủy đơn hàng, giao thành công hay tự động nhập lại kho |
| Chuyển kiện | Chuyển trách nhiệm phục vụ từ tuyến nguồn sang tuyến đích, có hoặc không kèm chuyển người giữ hàng | Nhân viên tuyến A bàn giao một nhóm kiện cho nhân viên tuyến B | Chỉ đổi mã tuyến trên hệ thống |

“Trong ngày” là phạm vi vận hành của một ca/ngày nghiệp vụ. Nếu ca qua nửa đêm, cần dùng ngày nghiệp vụ và mã ca, không suy ra chỉ từ ngày trên điện thoại. Việc điều chỉnh không được tự gia hạn cam kết dịch vụ hoặc thay đổi thỏa thuận với khách.

Một tuyến có thể chưa xuất phát, đang hoạt động hoặc đã kết thúc. Quy tắc điều chỉnh phải căn cứ trạng thái này. Tuyến đã kết thúc không được mở lại chỉ để che một lần bàn giao thiếu chứng cứ; phải có quy trình xử lý sau ca hoặc mở chuyến mới theo thẩm quyền.

## 2. Phân biệt đúng đối tượng trước khi viết quy tắc

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

- **Đơn hàng** ghi nhận nhu cầu thương mại. Một đơn có thể được đóng thành nhiều kiện và có thể có điều kiện riêng về giao một phần.
- **Kiện hàng** là đơn vị vật lý được nhận diện, quét mã và bàn giao. Một lần chuyển tuyến phải chỉ rõ các mã kiện thực sự được chuyển.
- **Vận đơn** là hồ sơ vận chuyển. Tùy mô hình dịch vụ, một vận đơn liên kết một hoặc nhiều kiện. Chuyển một kiện không được mặc nhiên chuyển tất cả các kiện cùng vận đơn.
- **Lần giao** ghi nhận một lượt thực hiện giao cho người nhận, gồm kết quả, lý do, thời điểm và chứng cứ. Điều chỉnh tuyến không tự tạo ra kết quả giao.

Một đơn có hai kiện không có nghĩa một lần quét mã đơn đủ chứng minh đã bàn giao cả hai kiện. Nếu thiết bị quét vận đơn để chọn hàng loạt, hệ thống phải hiển thị danh sách kiện và yêu cầu xác nhận ngoại lệ, không âm thầm coi kiện thiếu là đã có mặt.

### 2.2. Những trạng thái cần tách riêng

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ giá trị |
|---|---|---|
| Kế hoạch phục vụ | Tuyến nào được giao phục vụ kiện? | Chờ gán, gán tuyến A, đang điều chỉnh, gán tuyến B |
| Giữ hàng thực tế | Kiện đang ở đâu, do ai giữ? | Kho K1, nhân viên A, điểm bàn giao C, nhân viên B |
| Giao nhận | Việc giao cho khách đã đến đâu? | Chưa giao, đang thực hiện lần giao, giao không thành công, giao thành công |
| Thu hộ | Khoản phải thu và tiền đã thu đang được quản lý thế nào? | Chưa thu, đã thu chờ nộp, đã nộp, đang đối soát chênh lệch |

Ví dụ, kiện có thể “đã gán tuyến B” về kế hoạch nhưng vẫn nằm tại kho, chờ nhân viên B nhận. Giao diện phải thể hiện rõ “chưa nhận hàng”, không hiển thị như kiện đang ở trên xe B.

### 2.3. Các bất biến nghiệp vụ

1. Một kiện chỉ có **một phân công phục vụ có hiệu lực tại cùng thời điểm**. Có thể lưu phân công dự kiến nhưng không để hai tuyến đồng thời có quyền giao kiện đó.
2. Một kiện chỉ có một bên giữ hàng được xác nhận; nếu chưa rõ, phải thể hiện là đang xác minh, không tự chọn người giữ theo bản ghi đến sau cùng.
3. Chuyển tuyến không làm kiện biến mất, không nhân đôi kiện và không thay đổi lịch sử giao đã phát sinh.
4. Rút khỏi tuyến không đồng nghĩa kho đã nhận lại. Trách nhiệm giữ hàng chỉ thay đổi khi có bằng chứng phù hợp.
5. Khoản COD gốc không tăng hoặc giảm chỉ vì thay tuyến. Tiền đã thu không được chuyển thành “chưa thu” để người khác thu lại.
6. Không đóng thành công một điều chỉnh khi còn kiện chưa có kết quả bàn giao hoặc ngoại lệ chưa được xác nhận.

## 3. Dữ liệu cần có để đưa ra một quyết định hợp lệ

Một phiếu điều chỉnh cần đủ thông tin để kiểm tra được, không chỉ có lời nhắn “chuyển giúp sang tuyến B”.

| Nhóm dữ liệu | Nội dung tối thiểu | Dùng để quyết định |
|---|---|---|
| Định danh | Mã điều chỉnh, mã từng kiện, liên kết đơn/vận đơn | Chống nhầm hàng, kiểm tra giao một phần |
| Phân công | Tuyến nguồn/đích, ca, người thực hiện, phiên bản phân công hiện tại | Phát hiện thay đổi đồng thời |
| Vị trí và trách nhiệm | Bên giữ hàng hiện tại, điểm dự kiến bàn giao, chứng cứ nhận gần nhất | Biết có phải chuyển hàng thực hay chỉ sửa kế hoạch |
| Tình trạng giao | Lần giao đang mở, lần giao gần nhất, hẹn khách, POD nếu có | Tránh gián đoạn lượt giao hoặc chuyển kiện đã giao |
| Khả năng phục vụ | Trọng lượng, thể tích, giới hạn xe, thời gian còn lại, số điểm dừng, khung giờ khách | Không điều phối được về mặt dữ liệu nhưng không làm được ngoài hiện trường |
| Thu hộ | Số tiền phải thu theo phạm vi được phép, số đã thu, tiền đang do ai giữ | Tránh thu lặp, thất lạc trách nhiệm tiền |
| Kiểm soát | Lý do, người yêu cầu/phê duyệt, hạn hiệu lực, người nhận thông báo | Truy vết và xử lý yêu cầu hết hạn |

Phải tách “dữ liệu chắc chắn” và “dự kiến”. Chẳng hạn, vị trí GPS gần kho không chứng minh kiện đã nhập kho; một tin nhắn đồng ý nhận không thay thế việc quét đúng kiện theo quy trình bàn giao.

## 4. Luồng điều chỉnh chung

### 4.1. Tiếp nhận và phân loại yêu cầu

Điều phối chọn loại điều chỉnh và danh sách kiện cụ thể. Hệ thống trả lại trạng thái hiện tại của từng kiện, không chỉ trạng thái đã lưu lúc mở màn hình. Một yêu cầu gồm nhiều kiện có thể chứa cả kiện đủ và không đủ điều kiện; phải xác định ngay chính sách:

- **Toàn bộ hoặc không:** chỉ thực hiện khi mọi kiện đều hợp lệ, thường phù hợp với nhóm kiện bắt buộc đi cùng nhau.
- **Theo từng kiện:** cho phép thực hiện phần hợp lệ, nhưng kết quả phải nêu rõ từng kiện thành công, đang chờ hoặc bị từ chối.

Không được chọn xử lý từng kiện chỉ vì dễ lập trình nếu khách hàng yêu cầu giao đủ bộ.

### 4.2. Kiểm tra điều kiện và giữ chỗ năng lực

Trước khi chấp nhận yêu cầu, kiểm tra:

- Người yêu cầu có quyền thay tuyến và có cần cấp khác phê duyệt không.
- Kiện chưa giao thành công, chưa bị khóa bởi một điều chỉnh khác hoặc quy trình kiểm soát ngoại lệ.
- Tuyến đích đang nhận thêm việc, đúng khu vực và đủ năng lực còn lại tại thời điểm nhận bổ sung.
- Có phương án lấy hàng/bàn giao khả thi, gồm điểm, người và thời gian.
- Không vi phạm cam kết giao, khung giờ nhận hàng, điều kiện bảo quản hoặc điều kiện đi cùng nhóm.
- Dữ liệu COD và lần giao đang mở không mâu thuẫn với đề nghị chuyển.

Nếu điều chỉnh đã được chấp thuận nhưng chưa bàn giao, cần giữ chỗ năng lực tuyến đích và quy định thời hạn. Hết hạn không có nghĩa kiện đã quay lại kho; chỉ giải phóng phần dự kiến, còn trách nhiệm giữ hàng phải theo chứng cứ thực tế.

### 4.3. Thông báo và xác nhận sẵn sàng

Thông báo cho nhân viên tuyến nguồn, tuyến đích và kho/điểm bàn giao khi có liên quan. Cần phân biệt:

- Đã gửi thông báo.
- Thiết bị đã nhận.
- Nhân viên đã xem hoặc chấp nhận nhiệm vụ.
- Nhân viên đã nhận đúng kiện.

Bốn trạng thái này không thay thế cho nhau. Thay đổi làm khách phải đổi hẹn hoặc có nguy cơ trễ cần đi qua quy trình chăm sóc khách phù hợp; không để phần mềm âm thầm điều chỉnh lời hứa.

### 4.4. Thực hiện và chốt

Khi có thay đổi người giữ hàng, cần đối chiếu mã kiện và bằng chứng bàn giao. Chỉ sau khi đạt điều kiện xác nhận mới kích hoạt quyền giao của bên nhận. Việc chốt phải đồng bộ về nghĩa nghiệp vụ giữa phân công, bảng kê nguồn, bảng kê đích và trách nhiệm giữ hàng.

```mermaid
flowchart TD
    A["Đề nghị và chọn từng mã kiện"] --> B["Đọc lại phân công, POD, COD và năng lực"]
    B --> C{"Đủ điều kiện điều chỉnh?"}
    C -->|Không| D["Từ chối hoặc chờ quyết định có thẩm quyền"]
    C -->|Có| E["Chấp thuận, giữ chỗ và thông báo hai tuyến"]
    E --> F["Chờ thực hiện và thu bằng chứng từng kiện"]
    F --> G{"Đủ căn cứ chốt theo hình thức điều chỉnh?"}
    G -->|Có| H["Chốt phân công, người giữ và bảng kê liên kết"]
    G -->|Chưa đủ hoặc mâu thuẫn| I["Lưu sự kiện, dừng quyền chưa được xác nhận"]
    I --> J["Người phụ trách xác minh ngoại lệ"]
    J --> F
    H --> K{"Mọi kiện đã có kết quả cuối hợp lệ?"}
    K -->|Có| L["Đóng phiếu và đối chiếu cuối ca"]
    K -->|Không| F
```

Hủy hoặc hết hạn chỉ được đưa các phần chưa thực hiện về trạng thái phù hợp. Nếu đã có bàn giao vật lý thì không thể chỉ “hủy phiếu” để quay lại dữ liệu cũ; cần một giao dịch xử lý tiếp có truy vết.

## 5. Quy tắc riêng cho từng loại điều chỉnh

### 5.1. Bổ sung vào tuyến

**Kiện còn tại kho:** có thể đưa vào danh sách dự kiến của tuyến, nhưng chỉ tính là hàng nhân viên đã nhận sau bước xuất bàn giao. Trường hợp tuyến đã rời kho, phải có điểm và người nhận bổ sung xác định. Không giao thêm chỉ bằng một thông báo trên ứng dụng.

**Kiện đang do chính nhân viên đó giữ:** có thể chỉ cần điều chỉnh phân công nếu không đổi người giữ. Tuy nhiên vẫn phải xác nhận đúng kiện, năng lực và lý do kiện chưa thuộc tuyến. Không tạo thêm một lần nhận hàng giả chỉ để đủ trạng thái.

**Kiện đang thuộc tuyến khác:** phải dùng nghiệp vụ chuyển, không bổ sung đè lên phân công cũ. Nếu không, hai bảng kê có thể cùng coi kiện là trách nhiệm của mình.

**Kiện khách hẹn giờ:** phải đánh giá thời gian đến sau khi thêm điểm dừng và thời gian phục vụ, không chỉ kiểm tra địa chỉ cùng phường. Nếu không đáp ứng, từ chối hoặc xin xử lý ngoại lệ theo quyền đã định.

### 5.2. Rút khỏi tuyến

| Thời điểm rút | Xử lý kế hoạch | Xử lý hàng thực tế |
|---|---|---|
| Trước khi kho giao hàng | Bỏ khỏi danh sách xuất tuyến, giải phóng năng lực đã giữ | Kiện tiếp tục do kho giữ; kiểm tra không còn trên xe/bảng kê đã ký |
| Đã có mặt trên xe | Dừng quyền giao sau điểm kiểm soát an toàn | Nhân viên vẫn giữ đến khi giao lại tại điểm được phép |
| Đang có lượt giao | Chờ kết quả hoặc hủy lượt theo quy trình có lý do trước khi rút | Không vừa cho giao khách vừa cho rút về kho |
| Đã giao thành công | Từ chối thao tác rút thông thường | Nếu dữ liệu sai, xử lý sửa sai có thẩm quyền; nếu khách trả, dùng luồng hoàn/thu hồi phù hợp |

Khi rút vì khách hẹn lại, không tự tạo lý do “khách vắng” nếu chưa có lượt giao thực tế. Nếu đã giao không thành công, giữ nguyên lịch sử lần giao và tạo kế hoạch tiếp theo. Việc kiện ở lại trên xe đến cuối ca phải có trạng thái và người chịu trách nhiệm rõ ràng.

### 5.3. Chuyển giữa hai tuyến

Có ba hình thức cần phân biệt:

1. **Chỉ đổi kế hoạch, kiện vẫn tại kho:** cập nhật tuyến nhận trong kế hoạch xuất, kho vẫn giữ hàng cho đến lúc bàn giao.
2. **Chuyển trực tiếp giữa hai người giao:** bên nguồn và bên nhận đối chiếu tại điểm được phép; nhật ký thể hiện rõ hai phía và mã kiện.
3. **Chuyển qua điểm trung gian:** có hai lần chuyển giữ hàng độc lập, từ người giao A sang kho/điểm C, rồi từ C sang người giao B. Không ghi trực tiếp A → B khi C thực sự giữ hàng giữa chặng.

Nếu cùng một nhân viên phụ trách cả tuyến nguồn và đích, việc đổi tuyến có thể không làm thay đổi người giữ hàng. Vẫn phải chuyển phân công và số liệu bảng kê, nhưng không được bịa thêm hai chữ ký bàn giao của hai người khác nhau.

Đối với chuyển trực tiếp, lời xác nhận “đã giao” của bên nguồn chưa đủ kết thúc trách nhiệm nếu bên nhận chưa xác nhận theo quy trình. Trong khoảng chờ, hệ thống phải ghi nhận hai sự kiện riêng và giữ trạng thái chưa hoàn tất. Nếu hai bên không khớp số lượng, chuyển sang ngoại lệ để xác minh ngay; không để tác vụ hết hạn xóa mất dấu vết kiện đã rời bên nguồn.

## 6. Kiểm tra năng lực tuyến bằng một tình huống cụ thể

Giả sử tại thời điểm điều chỉnh, tải đã được xác nhận còn trên xe như sau. Các giới hạn dưới đây là dữ liệu minh họa, không phải chuẩn áp dụng chung.

| Tuyến | Tải hiện tại | Giới hạn trọng lượng | Thể tích hiện tại | Giới hạn thể tích |
|---|---:|---:|---:|---:|
| A | 42 kg | 60 kg | 0,28 m³ | 0,45 m³ |
| B | 25 kg | 45 kg | 0,18 m³ | 0,30 m³ |

Có kiện X nặng 8 kg, thể tích 0,06 m³ tại kho cần bổ sung vào A. Đồng thời cần chuyển kiện Y nặng 6 kg, thể tích 0,04 m³ từ A sang B. Các kiện này đã nằm đúng trong số liệu: Y có trong tải A, X chưa có trong tải tuyến nào.

Sau khi mọi bàn giao hoàn tất:

```text
A: 42 + 8 - 6 = 44 kg; 0,28 + 0,06 - 0,04 = 0,30 m³
B: 25 + 6     = 31 kg; 0,18 + 0,04        = 0,22 m³
Tổng tải hai tuyến: 67 + 8 = 75 kg
```

Đây mới là kiểm tra tải cuối cùng. Cần kiểm tra cả trình tự thực hiện:

- Nếu A nhận X trước khi giao Y cho B, A đạt 50 kg và 0,34 m³ ở thời điểm trung gian, vẫn trong giới hạn minh họa.
- Nếu một phương án khác vượt giới hạn ở bước trung gian, không được phê duyệt chỉ vì tải cuối cùng hợp lệ.
- B phải đến được điểm nhận Y và còn đủ thời gian giao. Tải nhẹ không bảo đảm tuyến khả thi.
- Hai kiện giao cùng một địa chỉ có thể chỉ thêm một điểm dừng, nhưng vẫn tăng thời gian bốc dỡ và xác nhận. Không quy đổi cứng một kiện thành một điểm dừng.
- Năng lực đã giữ cho yêu cầu khác phải được tính vào phần khả dụng. Hai điều phối viên không được cùng sử dụng một khoảng trống tải còn lại.

Khi chuyển chỉ mới được đề nghị, tải thực tế của A vẫn bao gồm Y. Có thể hiển thị tải dự kiến sau điều chỉnh riêng, nhưng không trừ Y khỏi tải thực tế trước khi có xác nhận bàn giao.

## 7. Bàn giao, quét mã và bảng kê phiên bản mới

### 7.1. Bộ bằng chứng tối thiểu

Một sự kiện quét/bàn giao nên gắn với:

- Mã sự kiện và mã điều chỉnh.
- Mã kiện; loại thao tác nhận, giao hoặc kiểm đếm.
- Bên giao, bên nhận và địa điểm thực hiện.
- Thời điểm thiết bị ghi nhận và thời điểm hệ thống tiếp nhận.
- Thiết bị/người thực hiện, phiên bản phân công liên quan.
- Kết quả đối chiếu và chứng cứ bổ sung theo quy định của đơn vị.

Ảnh hoặc vị trí hỗ trợ điều tra nhưng không được mặc nhiên coi là bằng chứng nhận đủ kiện. Phải xác định loại bằng chứng nào bắt buộc cho từng hình thức bàn giao.

### 7.2. Bảng kê không được mất dấu lịch sử

Bảng kê ban đầu cần được giữ nguyên lịch sử. Khi thay đổi trong ngày, tạo phiên bản hoặc phần điều chỉnh liên kết:

| Kiện | Bảng kê nguồn | Bảng kê đích | Trạng thái thực hiện |
|---|---|---|---|
| X | Kho K1 xuất bổ sung | A, phiên bản mới | Đã nhận bổ sung |
| Y | A ghi chuyển ra, kèm mã điều chỉnh | B ghi chuyển vào, cùng mã điều chỉnh | Đã đối chiếu đủ |

Bảng kê nguồn cần giải thích vì sao kiện đã nhận đầu ca không còn phải giao trên tuyến. Bảng kê đích cần cho biết kiện đến từ đâu. Việc xóa Y khỏi danh sách A mà không có dòng chuyển ra sẽ làm thiếu dấu vết khi cuối ca kiểm đếm.

Mỗi kiện trong phiếu nhiều kiện phải có kết quả riêng. Ví dụ bên nhận chỉ quét được 2/3 kiện thì hai kiện có thể được chốt nếu chính sách cho phép; kiện còn lại phải giữ trạng thái chờ/ngoại lệ và trách nhiệm riêng. Không ghi “hoàn tất 3 kiện” dựa trên xác nhận tổng số bằng tay mà thiếu căn cứ được chấp nhận.

### 7.3. Số lượng phải đối chiếu theo cùng phạm vi

Với một tuyến, có thể đối chiếu theo phương trình luồng kiện trong ca:

```text
Đầu ca do tuyến giữ + nhận bổ sung + nhận chuyển đến
= giao khách + trả về kho/điểm + chuyển đi + cuối ca còn giữ
```

Mỗi vế tính số kiện vật lý theo cùng ca và cùng mốc chốt. Quét trùng không tăng số kiện. Kiện giao không thành công nhưng vẫn trên xe nằm trong “cuối ca còn giữ”, không tính như đã giao khách. Khi có khoảng chờ bàn giao chưa xác minh, phải trình bày riêng phần đang tranh chấp, không ép phương trình cân bằng bằng cách sửa số lượng.

## 8. COD và giao một phần khi điều chỉnh

### 8.1. Chuyển trách nhiệm thu, không tự chuyển tiền đã thu

Khi một kiện chưa giao và chưa thu tiền được chuyển sang tuyến B, trách nhiệm thu hợp lệ tiếp theo có thể chuyển sang B cùng phân công. Tuy nhiên:

- Số tiền phải thu phải lấy từ nguồn nghĩa vụ thu hiện hành, không nhập lại tùy ý trên phiếu chuyển tuyến.
- Nếu A đã thu tiền, tiền vẫn được theo dõi theo người thực thu cho đến khi có chứng từ nộp/chuyển tiền hợp lệ.
- Bảng kê hàng và bảng kê COD phải liên kết, nhưng không coi bàn giao hàng là bằng chứng bàn giao tiền.
- Nếu nhận một sự kiện thu tiền đến muộn trong lúc chuyển, phải kiểm tra xung đột, không cho B tiếp tục thu cùng khoản chỉ vì thiết bị B chưa cập nhật.

### 8.2. Ví dụ đơn nhiều kiện

Đơn O-58 có hai kiện P-58A và P-58B, tổng COD 200.000 đồng. Giả sử hợp đồng cho phép giao một phần và có phân bổ đã được xác nhận: P-58A thu 120.000 đồng, P-58B thu 80.000 đồng.

- A đã giao P-58A, có POD hợp lệ và đã thu 120.000 đồng.
- P-58B chưa giao, đang do A giữ và được chuyển sang B.
- Sau bàn giao, B có nghĩa vụ thu 80.000 đồng khi giao P-58B, không phải 200.000 đồng.
- A vẫn có trách nhiệm với 120.000 đồng đã thu. Việc chuyển P-58B không chuyển khoản tiền đó sang trách nhiệm nộp tiền của B.
- Đơn vẫn có tình trạng giao một phần cho đến khi P-58B được xử lý xong; không gán toàn đơn “giao thành công” theo POD của P-58A.

Nếu không có phân bổ COD được phép hoặc đơn yêu cầu giao đủ bộ, không tự chia tiền theo số kiện, trọng lượng hay giá trị ước tính. Cần giữ điều chỉnh ở trạng thái chờ quyết định hợp lệ. Việc chuyển tuyến vẫn có thể được xem xét ở cấp vận chuyển nếu không làm sai cam kết, nhưng không được phát sinh quyền giao/thu một phần trái điều kiện đơn.

Nếu phát hiện đã thu lệch, chuyển tuyến không phải cách làm sạch chênh lệch. Phải mở xử lý đối soát, giữ chứng cứ thu và ghi rõ người đang giữ tiền.

## 9. Xử lý quét trùng, sai thứ tự, mất kết nối và thao tác đồng thời

### 9.1. Quét trùng

Cần phân biệt hai tình huống:

- **Gửi lại cùng sự kiện:** thiết bị gửi lại vì chưa nhận được phản hồi. Hệ thống nhận diện cùng mã sự kiện và trả lại kết quả cũ, không tăng số kiện hay tạo thêm lần bàn giao.
- **Quét lại cùng kiện bằng sự kiện mới:** có thể là kiểm đếm lại hoặc sai thao tác. Hệ thống kiểm tra ngữ cảnh, loại thao tác và trạng thái hiện tại. Không coi mọi lần quét cùng mã kiện trong ngày là trùng, vì một kiện có thể hợp lệ đi qua nhiều điểm bàn giao.

Kết quả trên màn hình cần đủ rõ: “đã ghi nhận trước đó” khác với “kiện không thuộc phiếu”. Tránh phản hồi chung “thành công” khiến nhân viên tưởng đã nhận thêm một kiện khác.

### 9.2. Cập nhật sai thứ tự

Ví dụ thiết bị B gửi bản ghi nhận hàng trước khi hệ thống nhận bản ghi giao của A. Nếu quy trình yêu cầu đủ hai phía:

1. Lưu bằng chứng nhận của B ở trạng thái chờ ghép, không bỏ mất bản ghi.
2. Không tự hoàn tất điều chỉnh chỉ vì bản ghi này đến sau trên hệ thống.
3. Khi bản ghi A đến, đối chiếu cùng điều chỉnh, cùng kiện, cùng bên nhận và điều kiện bàn giao.
4. Nếu không khớp hoặc quá thời hạn, đưa vào hàng đợi ngoại lệ có người xử lý.

Thời gian điện thoại có thể sai. Thứ tự nghiệp vụ phải căn cứ liên kết sự kiện, phiên bản phân công và chứng cứ, không chỉ sắp xếp theo thời điểm thiết bị.

### 9.3. Mất kết nối

Chính sách ngoại tuyến phải được quyết định trước, chẳng hạn:

- Không cho chuyển trực tiếp khi một bên không thể xác thực quyền nhận hiện tại; dùng điểm bàn giao có kết nối.
- Hoặc cho phép thu thập bằng chứng ngoại tuyến theo một cơ chế đã được phê duyệt, nhưng hiển thị “chờ đồng bộ”, chưa khẳng định điều chỉnh đã hoàn tất trên hệ thống trung tâm.

Nếu cho phép ngoại tuyến, phải quy định quyền giao tiếp theo trong khoảng chờ, cách tránh cả hai người cùng phục vụ và cách xử lý khi đồng bộ bị từ chối. Không để nhân viên tự suy ra quyền thu COD từ dữ liệu cũ. Với mô hình yêu cầu xác nhận trung tâm trước khi giao tiếp, nhân viên nhận phải chờ xác nhận đó.

Khi kết nối trở lại, không dùng chiến lược “bản cập nhật đến cuối ghi đè tất cả”. Bản ghi không còn phù hợp được giữ để đối chiếu và xử lý sai lệch; không xóa bằng chứng vật lý chỉ vì lệnh điều phối đã hết hạn.

### 9.4. Hai điều phối viên sửa cùng kiện

Ví dụ D1 đề nghị A → B, D2 đồng thời đề nghị A → C. Yêu cầu phải mang phiên bản phân công mà người dùng đang xem. Khi một yêu cầu đã được chấp nhận giữ chỗ/khóa nghiệp vụ, yêu cầu còn lại phải được báo xung đột và yêu cầu đọc lại dữ liệu.

Không tự chọn theo tên người điều phối hoặc thời điểm bấm trên máy. Nếu A đã giao khách trong lúc lệnh chuyển đang chờ, một kết quả giao có bằng chứng hợp lệ phải được kiểm tra trước khi áp dụng chuyển; không để hai nhánh đều chốt. Khi có bằng chứng trái ngược, dừng quyền giao tiếp và xử lý ngoại lệ thay vì ghi đè POD.

## 10. Ma trận quy tắc làm việc với đội vận hành

| Điều kiện | Quyết định mặc định cần thiết kế | Bằng chứng/kết quả cần giữ |
|---|---|---|
| Kiện tại kho, chưa xuất cho A, chuyển kế hoạch sang B | Cho phép nếu B phù hợp | Lịch sử đổi phân công, kho vẫn là bên giữ |
| Kiện trên xe A, B đồng ý nhận nhưng chưa gặp | Chờ bàn giao, chưa cấp quyền giao cho B | Người giữ hiện tại, điểm hẹn, thời hạn |
| B quét sai mã kiện | Từ chối kiện sai, không sửa danh sách ngầm | Mã quét, phiếu liên quan, lý do |
| Kiện có dấu hiệu hư hỏng khi nhận chuyển | Dừng chốt kiện đó hoặc xử lý theo ngoại lệ đã quy định | Biên bản/ảnh, tình trạng, trách nhiệm đang chờ xác minh |
| Đã có POD giao thành công | Không chuyển/rút theo luồng thường | Lý do từ chối; nếu sai dữ liệu, liên kết hồ sơ sửa sai |
| Chưa rõ COD phải thu của kiện giao một phần | Chưa cho phát sinh giao/thu một phần | Vướng mắc cần phê duyệt, không tự chia tiền |
| Tuyến đích đủ tải nhưng không đạt giờ giao | Không chấp nhận như kế hoạch bình thường | Kết quả đánh giá và quyết định ngoại lệ nếu có |
| Chuyển nhiều kiện, thiếu một kiện | Kết quả từng kiện; toàn phiếu chưa hoàn tất nếu còn vướng | Kiện đã nhận, kiện thiếu, người giữ được xác minh gần nhất |

Các quyết định như ngưỡng phải phê duyệt, thời hạn bàn giao, mức quyền ngoại tuyến hoặc điều kiện đi cùng bộ phải được thống nhất theo mô hình kinh doanh. Không trình bày chúng thành quy định pháp lý hay chuẩn ngành cố định.

## 11. Tiêu chí nghiệm thu theo kết quả vận hành

### Ca 1: Bổ sung khi tuyến đã xuất phát

**Cho trước:** X tại kho K1, tuyến A đang hoạt động, đủ năng lực và có điểm nhận bổ sung được phép.

**Khi:** điều phối chấp thuận thêm X vào A.

**Thì:** X xuất hiện là nhiệm vụ chờ nhận; K1 vẫn giữ trách nhiệm hàng. Chỉ sau xác nhận xuất/nhận hợp lệ mới ghi A đang giữ X và cho thực hiện giao. Bảng kê A có dòng bổ sung liên kết phiếu điều chỉnh.

### Ca 2: Rút kiện đã ở trên xe

**Cho trước:** A đang giữ Y, chưa giao, khách hẹn lại.

**Khi:** yêu cầu rút Y được chấp nhận.

**Thì:** không tạo kết quả giao không thành công giả; Y chưa được tính là kho đã nhận. Sau khi kho quét nhận lại, trách nhiệm giữ hàng mới về kho; lịch sử A nhận và trả Y vẫn còn.

### Ca 3: Chuyển và gửi trùng bản ghi

**Cho trước:** Y thuộc A, có phiếu chuyển sang B.

**Khi:** đủ bằng chứng hai phía, thiết bị B gửi lại cùng sự kiện nhận ba lần.

**Thì:** chỉ một lần nhận có hiệu lực, một phân công cho B, một dòng chuyển ra của A và một dòng chuyển vào của B; không tăng số lượng hoặc COD ba lần.

### Ca 4: Bản ghi nhận đến trước bản ghi giao

**Cho trước:** quy trình đòi hỏi đối chiếu hai phía.

**Khi:** bản ghi B nhận Y đến trước, bản ghi A giao Y đến sau.

**Thì:** hệ thống giữ bằng chứng đầu tiên ở trạng thái chờ; sau khi ghép đúng cặp mới chốt. Nếu bản ghi A chỉ ra bên nhận khác, phiếu phải vào ngoại lệ, không hoàn tất tự động.

### Ca 5: Giao một phần và COD

**Cho trước:** đơn O-58 trong ví dụ, P-58A đã giao và thu 120.000 đồng; P-58B chưa giao.

**Khi:** P-58B được chuyển thành công sang B.

**Thì:** chỉ P-58B đổi phân công/giữ hàng; B thấy số phải thu 80.000 đồng; A vẫn có khoản 120.000 đồng đã thu chờ xử lý nộp. POD P-58A và trạng thái giao một phần của đơn không bị xóa.

### Ca 6: Xung đột điều chỉnh và giao thành công

**Cho trước:** một yêu cầu chuyển Y đang chờ, đồng thời có kết quả giao khách gửi về.

**Khi:** hệ thống tiếp nhận cả hai.

**Thì:** kiểm tra hiệu lực phân công và bằng chứng, không chốt cả “đã giao khách” lẫn “đã nhận chuyển sang B”. Trường hợp chưa đủ căn cứ được khóa xử lý tiếp để xác minh, có thông báo cho người phụ trách và lưu đầy đủ sự kiện.

### Ca 7: Bàn giao dở dang lúc mất mạng

**Cho trước:** A và B đang bàn giao, chính sách yêu cầu trung tâm xác nhận trước khi B giao tiếp.

**Khi:** B chỉ lưu được bằng chứng ngoại tuyến.

**Thì:** ứng dụng thể hiện chờ đồng bộ; B chưa được thu COD/giao tiếp từ lệnh này. Sau đồng bộ, hệ thống kiểm tra lại hiệu lực, không mặc nhiên coi thời điểm trên điện thoại là đủ quyền chốt.

## 12. Theo dõi ngoại lệ và kết ca

Cuối ca, không chỉ so sánh tổng số đã giao. Điều phối cần danh sách:

- Điều chỉnh đã duyệt nhưng chưa thực hiện hoặc đã quá hạn.
- Kiện có hai phía quét không khớp, thiếu một phía hoặc đang chờ đồng bộ.
- Kiện đã rút khỏi kế hoạch nhưng còn do nhân viên giữ.
- Kiện có tranh chấp giữa kết quả giao và kết quả chuyển tuyến.
- Khoản COD đã thu nhưng chưa rõ bảng kê nộp tiền hoặc có chênh lệch.

Mỗi ngoại lệ phải có người xử lý và bước tiếp theo. Không đổi tất cả thành “hoàn tất” để đóng ca. Có thể khóa sổ phần đã rõ và chuyển phần vướng sang danh sách theo dõi liên ca theo quy trình, nhưng trách nhiệm không được bỏ trống.

Các chỉ số hữu ích gồm tỷ lệ điều chỉnh hoàn tất có đủ chứng cứ, số kiện quá hạn chờ bàn giao, thời gian từ chấp thuận đến nhận thực tế và số chênh lệch COD có liên quan. Khi đo “số lần chuyển”, cần tách số phiếu, số kiện và số lần bàn giao; một phiếu ba kiện đi qua kho trung gian không tương đương một lần chuyển trực tiếp một kiện.

## Sản phẩm mẫu: chuyển kiện còn lại của một đơn giao một phần

### Bối cảnh và dữ kiện đầu vào

Đây là kịch bản hoàn chỉnh phát triển từ đơn O-58 ở mục 8, không cộng thêm tải X, Y trong ví dụ mục 6. Đơn có hai kiện P-58A và P-58B, được phép giao một phần; phân bổ COD đã duyệt lần lượt là 120.000 đồng và 80.000 đồng. A đã giao P-58A, có POD-A và chứng từ thu 120.000 đồng nhưng chưa nộp tiền. A vẫn đang giữ P-58B, kiện chưa có lần giao đang mở và chưa thu COD. Tuyến B còn đủ tải, thời gian và khu vực phục vụ để nhận riêng P-58B trong ca.

Điều phối lập phiếu H-58, chuyển trực tiếp P-58B từ A sang B tại điểm C được phép. Bảng kê hiện tại là A phiên bản 3 và B phiên bản 2. Chính sách tình huống yêu cầu trung tâm ghép đủ bằng chứng hai phía trước khi B được giao tiếp; sau khi chấp thuận và A xác nhận dừng giao P-58B, A không tiếp tục giao khách trong lúc chờ. A vẫn là người giữ được xác nhận gần nhất cho tới khi có căn cứ bàn giao hợp lệ. Phiếu có hiệu lực trong ca; quá hạn mà còn bằng chứng chưa ghép phải mở ngoại lệ, không tự xóa.

### Bộ quy tắc đầu ra để đội vận hành và kiểm thử sử dụng

| Mã | Điều kiện | Kết quả bắt buộc | Căn cứ lưu kèm |
|---|---|---|---|
| R1 | P-58B chưa giao, chưa thu; phiên bản phân công còn đúng; B đủ năng lực | Chấp thuận H-58 và giữ chỗ cho đúng P-58B; chưa ghi B đã giữ hàng | Người duyệt, lý do, phiên bản, điểm C, hạn hiệu lực |
| R2 | Chỉ có bằng chứng A giao hoặc B nhận | Ghi chờ ghép; không chốt chuyển và không cấp B quyền giao/thu | Mã sự kiện, bên thực hiện, kiện, H-58, hai loại thời điểm |
| R3 | Hai bằng chứng hợp lệ khớp P-58B, H-58, A, B và điểm C; không có xung đột mới | Chốt P-58B sang B đúng một lần; tạo A phiên bản 4 có dòng chuyển ra và B phiên bản 3 có dòng chuyển vào | Liên kết hai sự kiện; giữ nguyên các phiên bản cũ |
| R4 | Thiết bị gửi lại đúng mã sự kiện đã nhận | Trả kết quả đã ghi, không sinh dòng chuyển hoặc khoản thu mới | Liên kết lần gửi lại với sự kiện gốc |
| R5 | Chốt chuyển P-58B nhưng P-58A đã giao và thu tiền | B chỉ nhận nghĩa vụ thu 80.000 đồng chưa thu; 120.000 đồng vẫn do A chịu trách nhiệm nộp | Phân bổ COD đã duyệt, POD-A, chứng từ thu của A |
| R6 | B giao P-58B, có POD-B và chứng từ thực thu 80.000 đồng hợp lệ | Ghi kết quả lần giao P-58B; đơn O-58 đủ hai kiện đã giao; B có khoản đã thu chờ nộp | POD-B, lần giao mới, chứng từ thu liên kết nghĩa vụ |
| R7 | Có POD mâu thuẫn, số thực thu lệch hoặc bằng chứng bàn giao không khớp | Chặn kết quả chuyển/đối soát liên quan; giao người xác minh; không sửa chứng cứ gốc để khớp bảng kê | Hồ sơ ngoại lệ liên kết đúng kiện, sự kiện và khoản tiền |

### Nhật ký đầu-cuối và kết quả nghiệm thu

Các mã sự kiện sau là dữ liệu minh họa trong bài. “Đến trước” nói về thứ tự trung tâm tiếp nhận, không khẳng định thứ tự bàn giao thực tế.

| Bước | Dữ kiện phát sinh | Kết quả phải quan sát được |
|---|---|---|
| 1 | Điều phối gửi H-58 với phiên bản phân công hiện hành; kiểm tra hợp lệ | P-58B chờ chuyển; giữ chỗ B; chưa trừ khỏi tải thực tế A; P-58A không bị chọn theo |
| 2 | A xác nhận dừng giao, hai bên đối chiếu P-58B tại C | Không còn hai người đồng thời có quyền giao khách; hệ thống chờ bằng chứng bàn giao |
| 3 | Trung tâm nhận EV-58-R của B trước; EV-58-S của A đang chờ đồng bộ | Hiện B báo nhận chờ ghép; A là người giữ xác nhận gần nhất; chưa cấp B quyền giao/thu |
| 4 | EV-58-S đến và khớp đầy đủ EV-58-R; đọc lại không có POD/xung đột mới | P-58B do B giữ, thuộc tuyến B; giải phóng chỗ giữ dự kiến bằng tải đã nhận; hai bảng kê có cùng H-58 |
| 5 | Thiết bị B gửi lại EV-58-R hai lần | Chỉ một kết quả nhận có hiệu lực; số kiện và COD không đổi |
| 6 | B giao khách P-58B bằng một lần giao mới, có POD-B và thực thu 80.000 đồng | P-58B đã giao; đơn O-58 giao đủ; A giữ 120.000 đồng và B giữ 80.000 đồng chờ nộp riêng |
| 7 | Kết ca, đối chiếu hàng và tiền | Không còn kiện treo H-58; tổng đã thu là 200.000 đồng, nhưng chưa đánh dấu đã nộp khi chưa có chứng từ nộp |

Đầu ra cuối cùng cần đọc được mà không suy đoán:

| Đối tượng | Kết quả cuối kịch bản bình thường |
|---|---|
| Đơn O-58 | Hai kiện đã giao; lịch sử từng lần giao được giữ; không tạo đơn mới do chuyển tuyến |
| P-58A | Giữ nguyên POD-A và lịch sử do A giao; không có dòng chuyển H-58 |
| P-58B | Lịch sử A giữ → B giữ → giao khách; POD-B thuộc lần giao của B, không dùng làm chứng cứ A bàn giao |
| H-58 | Hoàn tất chuyển một kiện tại bước 4, liên kết hai sự kiện; không phải kết quả giao khách ở bước 6 |
| Bảng kê hàng | A phiên bản 4 chuyển ra một kiện; B phiên bản 3 nhận chuyển một kiện; phiên bản cũ còn tra được |
| Bảng kê COD | A đã thu/chờ nộp 120.000 đồng; B đã thu/chờ nộp 80.000 đồng; không còn nghĩa vụ thu mở của cùng hai khoản |

**Bốn điểm phân tích thiết kế:**

1. **Chọn kiện thay vì chọn cả đơn:** giữ P-58A ngoài H-58 để POD và khoản đã thu không bị kéo sang B. Đây là lý do cần liên kết đơn–kiện nhưng không gộp trạng thái của chúng.
2. **Tách chờ ghép khỏi hoàn tất:** bảo toàn bằng chứng đến sai thứ tự mà không cấp quyền giao sớm. Màn hình phải phân biệt người giữ xác nhận gần nhất với người báo nhận chờ xác minh.
3. **Giữ phiên bản hai bảng kê:** tạo cặp chuyển ra/chuyển vào cùng mã phiếu để kiểm đếm cuối ca giải thích được chênh lệch. Không xóa kiện khỏi bảng kê A như thể A chưa từng nhận.
4. **Tách trách nhiệm hàng và tiền:** B nhận nghĩa vụ chưa thu 80.000 đồng, không nhận khoản 120.000 đồng A đã thu. POD chứng minh kết quả giao phù hợp, không thay chứng từ thu/nộp tiền.

**Nhánh ngoại lệ có thể kiểm thử:** Nếu EV-58-S không đến trước hạn, giữ EV-58-R, chặn B giao/thu theo chính sách đã nêu, giao điều phối xác minh tại C và liên hệ hai người giao qua quy trình vận hành. Không tự khôi phục quyền giao cho A khi đã có báo nhận của B. Nếu hai bằng chứng khác điểm nhận hoặc khác bên nhận, không ghép theo mỗi mã kiện. Nếu sau khi chuyển hợp lệ, chứng từ của B chỉ ghi thực thu 70.000 đồng thay vì 80.000 đồng, ghi nhận đúng 70.000 đồng và mở chênh lệch thiếu 10.000 đồng; không ghi đủ tiền, không sửa phân bổ gốc hoặc tự chỉ đạo thu lại. Kết quả giao theo POD và kết quả đối soát tiền phải được theo dõi riêng, chỉ sửa sai theo hồ sơ có thẩm quyền.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đổi mã tuyến A thành B rồi hiển thị B đang giữ kiện | Gộp phân công với giữ hàng; hàng có thể còn trên xe A nhưng B bị quy trách nhiệm | Tách “chờ nhận” và “đã nhận”; chỉ cập nhật người giữ theo căn cứ bàn giao. Sai: B nhận khi duyệt phiếu → Đúng: B nhận khi đủ chứng cứ |
| Rút kiện bằng cách xóa dòng khỏi bảng kê A | Mất lịch sử nhận đầu ca, cuối ca không giải thích được thiếu hàng | Giữ phiên bản cũ và dòng rút/chuyển ra có mã phiếu; kho chỉ tăng hàng giữ khi quét nhận thực tế |
| Quét vận đơn có ba kiện rồi xác nhận đã chuyển đủ dù chỉ thấy hai | Dùng hồ sơ vận chuyển thay kiểm đếm vật lý; che mất kiện thiếu hoặc vi phạm điều kiện giao đủ bộ | Hiện từng mã kiện, đối chiếu từng kiện; chốt phần hợp lệ chỉ nếu chính sách cho phép; kiện còn lại vào ngoại lệ |
| Nhận bản ghi gửi lại như một lần nhận mới | Không phân biệt mã sự kiện với mã kiện; tăng sai số hàng nhận và nghĩa vụ COD | Cùng mã sự kiện trả kết quả cũ; quét lại bằng mã mới kiểm tra ngữ cảnh, không cộng số lượng mặc định |
| Dùng bản cập nhật đến sau ghi đè POD hoặc kết quả chuyển đã có | Nhầm thời gian tiếp nhận với hiệu lực nghiệp vụ; kiện có thể vừa “đã giao” vừa đang giao lại | Đọc phiên bản và bằng chứng; giữ sự kiện đến muộn để đối chiếu, khóa nhánh xung đột và chuyển người có quyền xác minh |
| Chuyển cả COD 200.000 đồng của O-58 sang B | Đồng nhất tổng đơn với khoản chưa thu của kiện còn lại; khách có thể bị thu lặp | Dùng phân bổ đã duyệt: B thu 80.000 đồng; A vẫn chịu trách nhiệm 120.000 đồng đã thu; bàn giao tiền cần chứng từ riêng |
| Phê duyệt vì tải cuối ca dưới giới hạn | Bỏ qua tải trung gian, thời gian di chuyển và năng lực đã giữ cho phiếu khác | Kiểm tra từng bước và tải dự kiến đã cam kết; đổi thứ tự bàn giao nếu an toàn/khả thi, nếu không thì từ chối phương án |
| Cho B giao tiếp vì đã bấm nhận khi mất mạng | Dữ liệu cũ không chứng minh quyền hiện hành; A và B có thể cùng giao/thu | Áp dụng chính sách ngoại tuyến đã duyệt; với chính sách xác nhận trung tâm, hiện chờ đồng bộ và chặn B giao/thu đến khi chốt |

## Bài thực hành

Các bài độc lập, dữ kiện không cộng dồn. Các giới hạn tải và chính sách dưới đây chỉ dùng để giải từng bài.

### Bài 1. Phân biệt kế hoạch với giữ hàng

K1 đang giữ kiện X; X đã nằm trong kế hoạch tuyến A nhưng chưa xuất kho. Tuyến A đã nhận và đang giữ riêng kiện Y, chưa mở lần giao. Điều phối được phép chuyển kế hoạch X sang B và rút Y vì khách hẹn ngày mai. Chưa có lần bàn giao vật lý nào sau hai quyết định này; quy định yêu cầu Y về K1 trước khi kết ca.

**Yêu cầu đầu ra:** Lập bảng cho X và Y gồm điều chỉnh, kế hoạch sau duyệt, bên giữ được xác nhận, bằng chứng còn thiếu để đổi người giữ. Nêu có được tạo lần giao không thành công cho Y chỉ từ việc khách đổi hẹn không.

### Bài 2. Kiểm tra tải theo trình tự

A đang giữ 54 kg, thể tích 0,38 m³; giới hạn 60 kg và 0,45 m³. B đang giữ 20 kg, 0,14 m³; giới hạn 45 kg và 0,30 m³. X tại kho nặng 10 kg, 0,08 m³ cần bổ sung vào A. Y đang thuộc tải A, nặng 8 kg, 0,05 m³ cần chuyển sang B. Không có chỗ giữ khác; cả hai tuyến còn đủ giờ phục vụ và điểm bàn giao được phép.

**Yêu cầu đầu ra:** Tính tải cuối cùng A, B; kiểm tra hai thứ tự “A nhận X rồi chuyển Y” và “A chuyển Y rồi nhận X”. Chọn trình tự hợp lệ và nêu lúc nào được trừ Y khỏi tải thực tế A.

### Bài 3. Ghép bằng chứng khi nhận sai thứ tự

Phiếu H-9 chuyển kiện Z từ A sang B; chính sách chỉ cho B giao/thu sau xác nhận trung tâm. Khi phê duyệt, A đã xác nhận dừng giao Z. Trung tâm nhận theo thứ tự: EV-R là B nhận Z tại C, H-9; EV-R gửi lại; sau đó EV-S là A giao đúng Z cho B tại C, H-9. Mỗi bản ghi có người thực hiện hợp lệ, hai loại thời điểm và đúng phiên bản; trước EV-S không có bằng chứng A giao trên trung tâm. Không có POD hay điều chỉnh cạnh tranh. Kiện chưa thu COD, nghĩa vụ thu hợp lệ là 90.000 đồng. Khoảng chờ giữa EV-R và EV-S là do thiết bị A mất kết nối.

**Yêu cầu đầu ra:** Viết bảng kết quả sau từng bản ghi, gồm trạng thái chuyển, số lần nhận có hiệu lực và quyền B giao/thu. Nêu cách hiển thị người giữ trong khoảng chờ và số tiền B được thu sau chốt; thêm một tiêu chí Given–When–Then cho bản ghi gửi lại.

### Bài 4. Tổng hợp phiếu nhiều kiện có xung đột

Một phiếu yêu cầu chuyển ba kiện M, N, Q từ A sang B. Cả ba ban đầu do A giữ, mỗi kiện có một mã riêng. Đơn chứa M và N cho phép giao một phần, có phân bổ COD hợp lệ. Dữ kiện phát sinh:

- B quét nhận M hợp lệ; cùng bản ghi này được gửi lại một lần.
- B chưa quét N, A báo chưa tìm thấy N khi kiểm đếm.
- Với Q, hệ thống nhận POD giao khách hợp lệ do A thực hiện trước khi quyền giao của A bị dừng.
- Phiếu cho phép xử lý theo từng kiện; quy trình chuyển trực tiếp yêu cầu đủ chứng cứ hai phía. Với M, bản ghi A giao và B nhận đã khớp.
- Điều phối ca là người tiếp nhận ngoại lệ thiếu kiện; chưa có kết luận về nguyên nhân N không có mặt.

**Yêu cầu đầu ra:** Lập bảng kết quả M, N, Q; xác định phiếu có thể hoàn tất toàn bộ không, ai tiếp tục xác minh N và hồ sơ nào không được sửa mất. Viết hai tiêu chí Given–When–Then: một cho quét trùng M, một cho POD của Q. Không tự đặt số COD khi đề chưa cho số tiền.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Kiện | Điều chỉnh và kế hoạch sau duyệt | Bên giữ xác nhận | Căn cứ còn thiếu |
|---|---|---|---|
| X | Chuyển kế hoạch từ A sang B, chờ B nhận | K1 | Bằng chứng K1 xuất và B nhận đúng X theo quy trình |
| Y | Rút khỏi nhiệm vụ giao hiện tại của A, chờ trả K1 để lập kế hoạch sau | A | Bằng chứng A trả và K1 nhận Y |

Không tạo lần giao không thành công cho Y vì chưa có lần giao thực tế. Khách đổi hẹn là căn cứ điều chỉnh kế hoạch, không phải bằng chứng nhân viên đã đi giao. Cả hai kiện đều chưa đổi người giữ chỉ nhờ quyết định trên hệ thống.

**Bài 2.** Tải cuối A là 54 − 8 + 10 = **56 kg**, 0,38 − 0,05 + 0,08 = **0,41 m³**; B là 20 + 8 = **28 kg**, 0,14 + 0,05 = **0,19 m³**. Tổng hai tuyến tăng từ 74 lên 84 kg, đúng bằng nhận thêm X từ kho.

- Nhận X trước: A đạt **64 kg, 0,46 m³**, vượt cả hai giới hạn; không phê duyệt trình tự này dù tải cuối đạt.
- Chuyển Y trước: A còn **46 kg, 0,33 m³**; B đạt 28 kg, 0,19 m³; sau đó A nhận X đạt 56 kg, 0,41 m³. Trình tự này hợp lệ với các giả định về thời gian/địa điểm của đề.
- Chỉ trừ Y khỏi tải thực tế A khi đủ căn cứ xác nhận chuyển giữ hàng; trước đó chỉ được tính tải dự kiến riêng. Nếu chưa chốt chuyển, A chưa được nhận X theo phương án đã duyệt này.

**Bài 3.**

| Sau bản ghi | Trạng thái chuyển | Số lần nhận có hiệu lực | Quyền B giao/thu |
|---|---|---:|---|
| EV-R lần đầu | Chờ ghép bằng chứng A giao | 0 lần chốt; có 1 bằng chứng nhận đang chờ | Chưa được |
| EV-R gửi lại | Vẫn chờ ghép, không có bằng chứng mới | 0 lần chốt; vẫn 1 bằng chứng nhận đang chờ | Chưa được |
| EV-S khớp | Hoàn tất chuyển Z sang B | 1 | Được giao và thu đúng 90.000 đồng khi đủ điều kiện giao khách |

Trong khoảng chờ phải hiện “A là người giữ xác nhận gần nhất; B báo nhận, chờ đối chiếu”, không khẳng định hàng chắc chắn còn trên xe A và cũng không coi chuyển đã hoàn tất. A không tự lấy lại quyền giao vì đã xác nhận dừng; khi có mâu thuẫn phải gọi xử lý ngoại lệ. Sau chốt, tiền chưa thu nên B nhận nghĩa vụ 90.000 đồng, không phải ghi đã thu.

Tiêu chí mẫu: **Given** EV-R đã được lưu chờ ghép, **When** thiết bị gửi lại đúng EV-R, **Then** trả kết quả hiện hành của sự kiện, chỉ giữ một bằng chứng nhận, không cấp quyền giao và không tăng nghĩa vụ COD. Mã gửi lại không đại diện cho thêm một kiện hay thêm một lần nhận.

**Bài 4.**

| Kiện | Kết quả xử lý | Trách nhiệm và căn cứ |
|---|---|---|
| M | Chốt sang B một lần | B nhận giữ hàng; bản ghi gửi lại không tăng kiện hay COD |
| N | Chưa chốt; mở ngoại lệ tìm kiếm/kiểm đếm | A là người giữ xác nhận gần nhất; điều phối ca tiếp nhận và phối hợp A kiểm tra, chưa kết luận mất hàng do ai |
| Q | Không thực hiện chuyển; ghi lý do đã giao khách hợp lệ | Giữ POD của A và kết quả giao, không đưa Q trở lại danh sách giao B |

Toàn phiếu không được ghi hoàn tất chuyển cả ba kiện vì N còn mở. Giữ lịch sử phân công, các bản ghi quét, bằng chứng hai phía, POD Q và nghĩa vụ COD tương ứng. Không sửa bảng kê để che thiếu kiện, không tự tạo phân bổ tiền ngoài dữ kiện.

Hai tiêu chí mẫu:

- **Given** M đã được chốt bằng cặp sự kiện hợp lệ, **When** bản ghi B nhận M được gửi lại cùng mã, **Then** vẫn một lần chuyển và một cặp dòng bảng kê, nghĩa vụ COD không tăng. Lý do: gửi lại là khôi phục thông tin, không phát sinh nghiệp vụ mới.
- **Given** Q có POD hợp lệ khi A còn quyền giao, **When** hệ thống đánh giá yêu cầu chuyển Q, **Then** từ chối chốt chuyển Q và giữ nguyên kết quả giao/POD. Lý do: không cấp lại quyền giao một kiện đã giao khách hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kiện xuất hiện trong danh sách tuyến B chưa chứng minh B đang giữ kiện?
2. Chuyển một kiện có được đổi phân công của toàn bộ vận đơn nhiều kiện không? Cần kiểm tra điều kiện nào?
3. Cùng mã sự kiện được gửi lại khác gì quét lại cùng mã kiện bằng một sự kiện mới?
4. Vì sao tổng tải cuối hợp lệ vẫn có thể dẫn đến từ chối phương án bổ sung/chuyển kiện?
5. POD giao một kiện và chứng từ thu COD có thay thế cho nhau không? Vì sao cần giữ riêng?
6. Phiếu chuyển hết hạn nhưng đã có bằng chứng nhận ngoại tuyến chưa đồng bộ thì có thể khôi phục dữ liệu cũ và đóng phiếu ngay không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Danh sách tuyến là phân công phục vụ, còn giữ hàng cần chứng cứ nhận thực tế. Kiện có thể vẫn ở kho hoặc do A giữ; phải hiển thị trạng thái chờ nhận cho B thay vì suy ra đã bàn giao.
2. Không mặc nhiên được. Phải chọn đúng mã kiện, kiểm tra quan hệ với vận đơn/đơn, điều kiện đi cùng bộ, giao một phần và phân bổ COD được phép; các kiện khác giữ nguyên nếu không thuộc phạm vi đã duyệt.
3. Gửi lại cùng mã phải cho cùng một hiệu lực nghiệp vụ. Sự kiện mới trên cùng kiện có thể là kiểm đếm hoặc bàn giao hợp lệ ở chặng khác, nên phải xét loại thao tác, phiếu và trạng thái, không chặn hết hoặc cộng hết chỉ theo mã kiện.
4. Tải có thể vượt ở bước nhận trước/chuyển sau; ngoài ra còn giới hạn thể tích, giờ khách, điểm bàn giao và năng lực đã giữ. Kiểm tra mỗi bước mới bảo đảm phương án thực hiện được, không chỉ cân bằng cuối cùng.
5. Không. POD dùng kiểm chứng kết quả giao và phạm vi kiện đã giao; chứng từ thu ghi nhận khoản tiền thực thu và người thu. Có POD không có nghĩa đã thu đủ COD hay đã nộp tiền, nên đối soát phải dùng đúng từng loại bằng chứng.
6. Không. Bằng chứng báo nhận có thể phản ánh hàng đã rời A; tự quay về dữ liệu cũ có thể cấp sai quyền giao và che hàng đang ở B. Giữ sự kiện, chặn quyền chưa được xác minh và giao người phụ trách đối chiếu; hết hạn chỉ giải phóng phần dự kiến chưa thực hiện theo quy tắc.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điều chỉnh xác định đúng mã kiện, loại bổ sung/rút/chuyển, tuyến nguồn/đích và ca nghiệp vụ; không chọn nhầm toàn đơn/vận đơn.
- [ ] Phân công phục vụ, người giữ hàng, lần giao và thu hộ được kiểm tra/hiển thị tách biệt; có trạng thái chờ nhận/chờ xác minh.
- [ ] Đọc lại phiên bản hiện hành và kiểm tra quyền trước khi chấp thuận; hai yêu cầu cạnh tranh không cùng có hiệu lực trên một kiện.
- [ ] Tải trọng, thể tích, năng lực đã giữ và giờ phục vụ đều đạt ở từng bước trung gian lẫn cuối phương án.
- [ ] Đã xác định bằng chứng đủ để chốt từng hình thức; tuyến đích không được giao/thu trước điểm cấp quyền đã thống nhất.
- [ ] Bảng kê nguồn có dòng chuyển ra/rút và bảng kê đích có dòng chuyển vào/bổ sung liên kết đúng phiếu; phiên bản cũ tra được.
- [ ] Gửi lại cùng mã sự kiện không tăng số kiện, số lần chuyển, nghĩa vụ COD hoặc khoản đã thu.
- [ ] Bằng chứng đến sai thứ tự được giữ chờ ghép; dữ liệu mâu thuẫn không bị bản cập nhật đến sau ghi đè mất.
- [ ] Chính sách mất kết nối chỉ rõ quyền giao/thu trong khoảng chờ và cách đồng bộ lại; có ca kiểm thử đồng bộ bị từ chối hoặc phiếu hết hạn.
- [ ] Giao một phần chỉ thực hiện khi được phép; POD theo kiện và khoản COD còn phải thu không bị suy ra từ tổng tiền cả đơn.
- [ ] Rút kiện trên xe chưa tăng tồn giữ của kho; người giữ gần nhất và bước trả hàng còn được theo dõi đến khi có xác nhận nhận lại.
- [ ] Đối chiếu kết ca có kết quả từng kiện, danh sách ngoại lệ có người xử lý và tiền thực thu/chênh lệch; không đóng thành công phiếu khi còn kiện chưa rõ.

## Kết luận

Điều chỉnh tuyến trong ngày là thay đổi có kiểm soát đối với **kế hoạch phục vụ, trách nhiệm giữ hàng và quyền thực hiện giao/thu hộ**. Một thiết kế đúng cho phép điều phối linh hoạt mà không đánh đổi khả năng truy vết: chọn đúng kiện, kiểm tra năng lực ở cả các bước trung gian, ghi nhận bàn giao thực tế, xử lý ngoại lệ theo từng kiện và giữ nguyên chứng cứ giao nhận cũng như tiền đã thu.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu chuẩn chia sẻ sự kiện truy vết hàng hóa, các chiều đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ; dùng để rà bộ dữ liệu quét/bàn giao, không suy ra chính sách cấp quyền giao của doanh nghiệp từ chuẩn.
- [GS1 — Core Business Vocabulary, tra trong danh mục Standards](https://www.gs1.org/standards): Tra cứu từ vựng nghiệp vụ CBV để thống nhất ý nghĩa các bước/sự kiện trong chuỗi bàn giao; quy tắc ghép hai phía và thời hạn điều chỉnh vẫn cần đặc tả riêng.
- [Universal Postal Union — mục Standards trên cổng UPU](https://www.upu.int/): Tra cứu hệ thống chuẩn nhận diện và trao đổi dữ liệu bưu gửi, đặc biệt danh mục chuẩn liên quan mã bưu gửi và sự kiện theo dõi; không coi mã đơn nội bộ tự động là mã kiện chuẩn ngành.
