# Đổi địa điểm giao trong ngày và cập nhật ảnh hưởng đến phí

> **Trọng tâm bài học:** phân tích yêu cầu đổi điểm giao như một thay đổi đồng thời về phạm vi kiện, chỉ dẫn vận hành và nghĩa vụ thanh toán, không phải chỉ sửa địa chỉ. **Nguyên tắc cốt lõi:** chỉ áp dụng phương án khi quyền yêu cầu, báo phí, hiện trạng hàng và xác nhận của bên thực hiện cùng hợp lệ; giữ nguyên bằng chứng của phần đã giao và tách tiền hàng COD khỏi phí phát sinh.

## Mục tiêu học tập

- Phân định phạm vi đổi điểm theo đơn hàng, vận đơn, mã kiện và lần giao, kể cả khi đã giao một phần.
- Thiết kế điều kiện chuyển trạng thái từ tiếp nhận đến áp dụng, phân biệt đồng ý phí với xác nhận vận hành.
- Tính tổng phí dịch vụ, phần phí còn phải trả và số phải thu tại từng lần giao mà không thu trùng COD.
- Đối chiếu nhật ký quét, POD và bảng kê COD để xử lý gửi trùng, cập nhật sai thứ tự và mất kết nối.
- Xây dựng tiêu chí nghiệm thu chứng minh điểm giao, trách nhiệm giữ hàng và khoản phải thu cùng phiên bản hiệu lực.

## 1. Bản chất nghiệp vụ: thay nơi giao, không chỉ sửa một dòng địa chỉ

Đổi địa điểm giao trong ngày là yêu cầu đưa hàng đang được tổ chức giao đến một điểm nhận khác, với mong muốn vẫn hoàn tất trong ngày vận hành hiện tại. Thay đổi có thể làm tăng quãng đường, đổi tuyến, đổi tài xế phụ trách, thay khung giờ tiếp cận hoặc phát sinh một lần bàn giao hàng. Vì vậy, ghi nhận địa chỉ mới chưa đồng nghĩa với việc đã chấp nhận đổi điểm, cam kết giao trong ngày hay chấp thuận mức phí mới.

Trong phân tích nghiệp vụ logistics, cần trả lời đồng thời bốn câu hỏi:

1. **Hàng nào được đổi điểm?** Toàn bộ vận đơn hay chỉ các kiện chưa giao?
2. **Ai đang giữ hàng và có thể thực hiện thay đổi?** Tài xế hiện tại, điều phối hay một bưu cục khác?
3. **Đổi điểm có còn khả thi trong ngày không?** Xét vị trí hàng, tuyến, năng lực và điều kiện tại điểm nhận.
4. **Phát sinh bao nhiêu tiền, ai chịu và ai thu?** Tách phí vận chuyển khỏi tiền hàng thu hộ.

Bài học này sử dụng hàng hóa thông thường và các chính sách, mã định danh, số tiền giả lập. Các mức phí dưới đây chỉ phục vụ phân tích, không phải bảng giá thị trường. Mốc vận hành, quyền phê duyệt và cách tính phí phải được thống nhất cho dịch vụ cụ thể trước khi áp dụng.

### 1.1. Những việc dễ bị gọi nhầm là đổi địa điểm

| Tình huống | Cách phân loại cần làm rõ | Hệ quả nghiệp vụ |
|---|---|---|
| Bổ sung hướng dẫn vào cổng nhưng không đổi điểm nhận thực tế | Bổ sung chỉ dẫn giao | Có thể không đổi tuyến, nhưng vẫn cần lưu ai cập nhật và nội dung nào tài xế đã nhận |
| Chuyển sang một tòa nhà khác trên cùng tuyến | Đổi điểm giao | Cần đánh giá khoảng cách, khả năng tiếp cận, thời gian và phí theo chính sách |
| Chuyển sang địa bàn ngoài vùng phục vụ trong ngày | Đổi điểm không đáp ứng cam kết hiện tại | Không tự xác nhận giao trong ngày; có thể đề xuất ngày khác hoặc dịch vụ khác để khách quyết định |
| Khách không nghe máy tại địa chỉ cũ rồi mới yêu cầu đổi | Có sự kiện giao chưa thành công và một yêu cầu đổi điểm | Giữ riêng kết quả lần giao trước, không xóa để làm đẹp lịch sử |
| Đã có bằng chứng giao hợp lệ, sau đó khách muốn chuyển hàng tiếp | Nhu cầu vận chuyển mới hoặc xử lý sau giao | Không sửa hồi tố điểm giao của lần giao đã hoàn tất |

“Trong ngày” cần được hiểu theo ngày vận hành, múi giờ và thời điểm chốt điều phối của dịch vụ. Không mặc định mọi yêu cầu gửi trước nửa đêm đều có thể hoàn tất trong ngày đó.

## 2. Xác định đúng đối tượng và phạm vi thay đổi

### 2.1. Không gộp đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong yêu cầu đổi điểm | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu xuất hàng của chủ hàng | Sửa địa chỉ đơn hàng không tự động sửa mọi hoạt động giao đã phát sinh |
| Kiện hàng | Đơn vị vật lý có mã để quét và bàn giao | Hai kiện cùng đơn hàng không chắc đang ở cùng tài xế hoặc cùng trạng thái |
| Vận đơn | Hồ sơ dịch vụ vận chuyển liên kết các kiện thuộc phạm vi chuyên chở | Một vận đơn không nhất thiết chỉ có một kiện hoặc một lần giao |
| Lần giao | Một lần thực hiện giao được nhận diện riêng, có phạm vi kiện và kết quả | Gửi lại cập nhật không phải một lần giao mới; đổi điểm cũng không mặc nhiên làm tăng số lần giao |
| Yêu cầu đổi điểm | Hồ sơ đề nghị, đánh giá, báo phí, đồng ý và áp dụng thay đổi | Trạng thái “đã tiếp nhận” không chứng minh địa điểm vận hành đã đổi |

Ví dụ, đơn `DH-620` liên kết vận đơn `VD-620`, gồm `K-620-1` và `K-620-2`. Nếu `K-620-1` đã giao còn `K-620-2` vẫn trên xe, yêu cầu đổi điểm chỉ có thể áp dụng cho phần hàng còn lại đủ điều kiện. Báo cáo cấp vận đơn phải thể hiện đã giao một phần và phần còn lại đổi điểm, thay vì thay toàn bộ lịch sử bằng địa chỉ mới.

Mô hình có thể giữ cùng vận đơn hoặc tạo vận đơn nối tiếp khi chuyển đơn vị vận hành. Đó là quy tắc của dịch vụ, không phải hệ quả bắt buộc của việc sửa địa chỉ. Nếu có mã nối tiếp, phải truy được vận đơn gốc, kiện liên quan, nghĩa vụ thu hộ và các lần bàn giao, không tạo hai nghĩa vụ thu tiền cho cùng phần hàng.

### 2.2. Phiên bản địa điểm và ảnh chụp dữ liệu của lần giao

Một lần giao cần biết địa điểm nào đã được giao cho tài xế tại thời điểm xuất phát hoặc nhận cập nhật. Tối thiểu nên có:

- Mã điểm giao và phiên bản địa điểm đang có hiệu lực.
- Phạm vi mã kiện áp dụng.
- Mã lần giao đang hoạt động, tài xế hoặc đơn vị giữ hàng hiện tại.
- Phiên bản tuyến hoặc phân công gắn với thay đổi.
- Yêu cầu đổi điểm đã tạo ra phiên bản mới.
- Thời điểm được duyệt, thời điểm tài xế xác nhận đã nhận chỉ dẫn và thời điểm thay đổi có hiệu lực.

Không ghi đè địa điểm cũ trên bằng chứng giao, nhật ký quét hoặc lần giao đã đóng. Hồ sơ hiện tại có thể hiển thị điểm mới, nhưng lịch sử phải trả lời được: “Lúc thực hiện sự kiện này, tài xế đang được giao điểm nào và đã biết thay đổi chưa?”.

## 3. Luồng xử lý từ đề nghị đến thực hiện

### 3.1. Các vai trò và quyền quyết định

| Vai trò | Trách nhiệm chính | Giới hạn cần thể hiện trong yêu cầu |
|---|---|---|
| Người đề nghị | Cung cấp điểm nhận mới, phạm vi kiện và thời gian có thể nhận | Không mặc nhiên có quyền đổi người trả phí hoặc thay đổi số tiền hàng |
| Chăm sóc khách hàng | Xác minh quyền yêu cầu, ghi nhận đúng nội dung và giải thích điều kiện | Không tự cam kết tuyến hoặc miễn phí ngoài thẩm quyền |
| Điều phối | Kiểm tra vị trí hàng, tuyến, thời gian còn lại; quyết định phương án vận hành | Không coi khách đã đồng ý phí chỉ vì tuyến thực hiện được |
| Tài xế đang giữ hàng | Xác nhận khả năng nhận chỉ dẫn và thực hiện; ghi nhận quét, giao, thu tiền | Không tự thỏa thuận thêm khoản thu ngoài phương án đã duyệt |
| Người có quyền chấp thuận phí | Đồng ý khoản tăng, cách trả hoặc phương án miễn giảm | Cần xác định theo hợp đồng hoặc ủy quyền, không suy từ người gọi điện |
| Đối soát | Kiểm tra phí ghi nhận, tiền hàng, số thực thu và bàn giao tiền | Không sửa trạng thái giao để ép số liệu tiền khớp nhau |

Quyền đổi điểm, quyền đổi người nhận và quyền chịu thêm phí là ba quyền có thể thuộc các bên khác nhau. Yêu cầu chuyển điểm không được ngầm coi là đã cho phép đổi cả người nhận và chủ thể trả tiền.

### 3.2. Trạng thái của yêu cầu đổi điểm

Có thể dùng luồng tham chiếu sau, tách biệt với trạng thái hàng hóa:

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và phạm vi kiện"] --> B["Đánh giá quyền, hiện trạng hàng và tuyến"]
    B --> C{"Có phương án đủ điều kiện?"}
    C -->|Không| D["Từ chối có lý do hoặc đề xuất phương án khác"]
    C -->|Có| E["Lập báo phí và thời hạn hiệu lực"]
    E --> F["Chờ đồng ý phí hoặc cơ sở không thu thêm"]
    F -->|Đồng ý hợp lệ| G["Chờ bên giữ hàng xác nhận chỉ dẫn"]
    F -->|Hết hạn hoặc khách hủy| H["Đóng yêu cầu chưa áp dụng"]
    G --> I{"Hiện trạng và phiên bản còn khớp?"}
    I -->|Không| B
    I -->|Có| J["Áp dụng điểm, nhiệm vụ và khoản phải thu cùng phiên bản"]
    J --> K["Thực hiện giao và ghi nhận POD"]
    K --> L["Đối chiếu tiền hàng, phí và bàn giao tiền"]
```

Nếu không tăng phí, bước đồng ý vẫn cần ghi nhận cơ sở: biểu phí cho phép không thu thêm hoặc phê duyệt miễn phí hợp lệ. Không bỏ qua kiểm tra khả thi và xác nhận vận hành.

Trong luồng tham chiếu của bài này:

- **Tiếp nhận:** chỉ chứng minh đề nghị đã vào hệ thống.
- **Đang đánh giá:** xác minh quyền, vị trí kiện, kết quả giao hiện có và năng lực tuyến.
- **Chờ đồng ý phí:** đã có phương án và báo phí có thời hạn, chưa thay nghĩa vụ thanh toán.
- **Chờ xác nhận vận hành:** người có quyền đã đồng ý, nhưng chưa xác nhận tài xế nhận và thực hiện được chỉ dẫn mới.
- **Đã áp dụng:** phạm vi kiện, điểm giao, phân công và phần phí liên quan đã được chuyển sang phiên bản hiệu lực thống nhất.
- **Từ chối, hết hạn, khách hủy:** không tự đổi địa điểm hoặc tăng khoản phải thu. Nếu đã áp dụng rồi mới xin hủy, phải mở thay đổi tiếp theo để đánh giá, không xóa lịch sử.

Khi tài xế mất kết nối, không hứa rằng điểm cũ đã ngừng được thực hiện chỉ vì tổng đài đã tiếp nhận yêu cầu. Có thể phát lệnh tạm dừng giao theo quy trình, nhưng chỉ coi đã dừng khi có xác nhận phù hợp. Nếu không bảo đảm được, khách phải được thông báo rằng thay đổi đang chờ xử lý và việc giao theo chỉ dẫn cũ vẫn có thể xảy ra.

### 3.3. Trình tự nghiệp vụ đề xuất

1. **Ghi nhận đề nghị:** tạo mã yêu cầu, mã vận đơn, mã kiện, điểm cũ, điểm mới và kênh yêu cầu. Kiểm tra xem có yêu cầu cùng nội dung đang xử lý không.
2. **Xác minh quyền:** kiểm tra người đề nghị theo quy tắc dịch vụ. Nếu đổi người nhận, thực hiện thêm xác minh tương ứng, không dùng việc biết mã vận đơn làm bằng chứng duy nhất.
3. **Chụp hiện trạng:** lấy vị trí và lần quét gần nhất, người đang giữ hàng, kết quả giao đã có, tiền đã thu và phiên bản địa điểm hiện hành. Sự kiện quá cũ cần được xác nhận lại.
4. **Đánh giá điểm mới:** chuẩn hóa đủ để điều phối, xác định vùng phục vụ, khả năng tiếp cận, thời gian nhận và ảnh hưởng đến các điểm còn lại trên tuyến.
5. **Lập phương án và báo phí:** nêu phần hàng được đổi, có giữ được trong ngày không, khoản tăng hoặc giảm, người chịu phí và cách thu. Nêu thời hạn và điều kiện còn hiệu lực của báo phí.
6. **Ghi nhận đồng ý:** lưu người có quyền, thời điểm, phiên bản báo phí và nội dung đã đồng ý. Nếu phương án thay đổi, xin đồng ý lại phần bị thay đổi.
7. **Xác nhận vận hành và áp dụng:** kiểm tra chưa có sự kiện mới làm mất hiệu lực; nhận xác nhận từ bên giữ hàng; cập nhật đồng bộ điểm giao, tuyến, nhiệm vụ và khoản phải thu áp dụng.
8. **Thực hiện và đối soát:** thu đúng số tiền trên nhiệm vụ hiệu lực, lưu bằng chứng theo điểm thực tế, đối chiếu quét mã, giao hàng và bảng kê COD trước khi đóng hồ sơ tài chính.

Nếu đổi điểm cần chuyển tài xế, phải có bàn giao theo từng mã kiện: bên giao, bên nhận, số lượng thực nhận và thời điểm. Một thao tác phân công lại trên màn hình không chứng minh hàng đã chuyển sang người giữ mới. Không thu “phí đổi tài xế” nếu biểu phí hoặc phê duyệt không quy định khoản đó.

## 4. Đánh giá tính khả thi trong ngày

Đánh giá không chỉ dựa trên khoảng cách từ địa chỉ cũ đến địa chỉ mới. Cần xét vị trí thực tế của hàng và năng lực còn lại của tuyến.

| Nhóm kiểm tra | Câu hỏi nghiệp vụ | Kết quả cần lưu |
|---|---|---|
| Phạm vi phục vụ | Điểm mới thuộc vùng nào, có giới hạn nhận hàng hoặc điều kiện tiếp cận nào? | Đủ điều kiện, cần bổ sung thông tin hoặc không phục vụ |
| Vị trí và quyền giữ hàng | Kiện còn ở bưu cục, đã lên xe hay đang bàn giao? Dữ liệu quét có đủ mới không? | Nguồn xác nhận và người đang chịu trách nhiệm |
| Lịch trình | Thời gian còn lại có đủ cho di chuyển và xử lý giao không? Điểm nhận đóng cửa lúc nào? | Khoảng thời gian dự kiến, điều kiện kèm theo |
| Tác động tuyến | Đổi điểm có gây trễ các nhiệm vụ đã cam kết khác không? Có cần điều phối lại? | Phương án tuyến được chấp thuận hoặc lý do từ chối |
| Tình trạng giao | Có kiện đã giao, đã từ chối, đang giao hoặc đang xử lý ngoại lệ không? | Tập kiện đủ điều kiện thay đổi |
| Tiền và chứng từ | Đã thu tiền chưa? Có chứng từ nào đã chốt? Ai có quyền chấp nhận phần tăng? | Khoản có thể cập nhật và khoản cần điều chỉnh riêng |
| Khả năng nhận chỉ dẫn | Tài xế đã xác nhận điểm mới và số tiền phải thu chưa? | Xác nhận phiên bản cụ thể hoặc tiếp tục chờ |

Ví dụ, điểm mới gần điểm cũ nhưng chỉ tiếp nhận hàng đến cuối buổi sáng, trong khi xe chưa đến khu vực đó. Khoảng cách nhỏ không đủ để chấp nhận giao trong ngày. Ngược lại, điểm mới xa hơn nhưng nằm đúng phần tuyến còn lại có thể khả thi, tùy chính sách và năng lực thực tế.

Khi không thể giữ cùng ngày, kết quả phải là một đề xuất rõ ràng: giữ điểm cũ, đổi sang ngày khác, hoặc chọn phương án khác nếu dịch vụ hỗ trợ. Không tự chuyển ngày giao rồi trả khách thông báo “đã đổi điểm thành công”.

## 5. Cách phân tích ảnh hưởng đến phí và tiền thu hộ

### 5.1. Tách bốn loại số tiền

| Số tiền | Bản chất | Có tự thay đổi khi đổi điểm không? |
|---|---|---|
| Phí dịch vụ vận chuyển | Giá của dịch vụ giao hàng và các thành phần phí được chấp thuận | Có thể được tính lại theo chính sách, không tự mặc định tăng |
| Tiền hàng COD | Tiền hàng thu thay chủ hàng cho phần được giao | Không tự tăng chỉ vì đổi điểm |
| Số phải thu tại lần giao | Phần tiền hàng và phần phí người nhận phải trả ở lần giao đó, sau khi trừ các khoản đã thanh toán được xác nhận | Chỉ đổi khi có cơ sở cập nhật hợp lệ và không thu trùng |
| Số thực thu và đã bàn giao | Tiền đã nhận từ khách và tiền đã nộp, có chứng từ đối chiếu | Là sự kiện thực tế; không sửa bằng cách thay biểu phí |

Một bảng kê có thể hiển thị tổng tiền tài xế cần nộp, nhưng vẫn phải phân rã được tiền hàng và phí. Cùng một tổng tiền có thể che giấu việc thu thiếu COD nhưng thu thừa phí.

### 5.2. Chọn rõ phương pháp tính lại

Có hai cách thường gặp trong thiết kế chính sách; phải chọn và mô tả cách áp dụng của dịch vụ:

- **Tính lại tổng phí:** tính tổng phí dịch vụ sau thay đổi, so với tổng phí đã được chấp thuận trước đó để ra chênh lệch. Cần quy định phần dịch vụ đã thực hiện có được tính lại không.
- **Giữ phí cũ, thêm hoặc giảm thành phần xác định:** giữ phí gốc, chỉ ghi phần điều chỉnh được phép như đổi vùng hoặc điều phối lại. Không đồng thời cộng thêm một tổng phí mới như một chuyến vận chuyển độc lập nếu đó không phải chính sách đã thỏa thuận.

Ký hiệu cho một phạm vi tính phí đã xác định:

```text
F_trước = Tổng phí dịch vụ đã được chấp thuận ngay trước thay đổi
F_sau   = Tổng phí dịch vụ sau thay đổi theo cùng phạm vi và cơ sở giá
ΔF      = F_sau - F_trước

Phải thu ở lần giao = COD hàng đủ điều kiện thu trong lần giao
                    + Phí người nhận phải trả trong lần giao
                    - Khoản đã thanh toán được phân bổ và xác nhận cho lần giao
```

Cần thống nhất các số phí cùng bao gồm hoặc cùng chưa bao gồm thuế; quy tắc làm tròn và đơn vị tiền phải nhất quán. Nếu chênh lệch âm, chính sách phải nói rõ có giảm khoản chưa thu, hoàn tiền đã thu hay không hoàn cho phần dịch vụ đã thực hiện. Không tự ép `ΔF` về 0 nếu dịch vụ chưa chốt quy tắc.

Trường hợp miễn phần tăng, vẫn lưu mức tính theo biểu phí, mức được miễn, người duyệt và số khách thực trả. Không đổi biểu phí gốc thành 0 để che khoản miễn.

### 5.3. Ví dụ A: đổi toàn bộ phần hàng chưa giao

Giả định cho riêng ví dụ này:

- Chưa kiện nào được giao và chưa thu COD.
- Phí hiện tại là 36.000 đồng, gồm phí giao 30.000 đồng và phí dịch vụ COD 6.000 đồng; chủ hàng đã thanh toán đủ 36.000 đồng.
- Chính sách giữ nguyên phí cũ, cộng 12.000 đồng cho phương án đổi điểm đã được điều phối chấp thuận. Không có khoản điều chỉnh khác.
- Người nhận được phép chấp thuận và chịu riêng khoản tăng 12.000 đồng.
- Tiền hàng COD là 1.200.000 đồng. Mọi số phí trong ví dụ dùng cùng cơ sở thuế và không có giảm giá.

Khi thay đổi được áp dụng:

| Chỉ tiêu | Trước đổi | Sau đổi |
|---|---:|---:|
| Tổng phí dịch vụ | 36.000 | 48.000 |
| Phần phí chủ hàng đã trả | 36.000 | 36.000 |
| Phần phí người nhận còn trả | 0 | 12.000 |
| Tiền hàng COD chưa thu | 1.200.000 | 1.200.000 |
| Số tài xế phải thu ở lần giao | 1.200.000 | 1.212.000 |

Không hiển thị tiền hàng COD thành 1.212.000 đồng. Đó là **tổng phải thu**, gồm 1.200.000 đồng tiền hàng và 12.000 đồng phí. Cũng không thu lại 36.000 đồng chủ hàng đã thanh toán hoặc cộng 48.000 đồng vào COD như toàn bộ phí chưa từng được trả.

Nếu người nhận không đồng ý khoản tăng, yêu cầu vẫn chưa được áp dụng. Điều phối có thể tìm phương án khác hoặc bên có quyền phê duyệt miễn phí; tài xế không được tự giao đến điểm mới rồi yêu cầu khách trả mức tăng chưa chấp thuận.

### 5.4. Ví dụ B: giao một phần rồi đổi điểm cho kiện còn lại

Đây là ca độc lập, không cộng số liệu với ví dụ A. Giả định vận đơn `VD-620` có hai kiện; dịch vụ cho phép giao một phần và đã có phân bổ tiền hàng hợp lệ:

| Kiện | Tiền hàng được phân bổ | Hiện trạng |
|---|---:|---|
| `K-620-1` | 700.000 | Đã giao tại điểm cũ, POD hợp lệ, đã thu đủ 700.000 |
| `K-620-2` | 500.000 | Chưa giao, tài xế đang giữ hàng |

Chủ hàng đã trả tổng phí gốc 36.000 đồng của vận đơn. Chính sách của ca này giữ nguyên phí gốc; chỉ cộng 8.000 đồng cho việc đổi điểm `K-620-2`, do người nhận trả và đã đồng ý. Sau khi áp dụng:

- Tổng phí dịch vụ của vận đơn là 44.000 đồng; trong đó 36.000 đồng đã do chủ hàng trả và 8.000 đồng còn phải thu người nhận.
- Lần giao `K-620-1` vẫn giữ điểm cũ, số tiền đã thu 700.000 đồng và bằng chứng gốc.
- Lần giao tiếp theo cho `K-620-2` phải thu 508.000 đồng, gồm 500.000 đồng tiền hàng và 8.000 đồng phí.
- Tổng người nhận trả qua hai lần là 1.208.000 đồng, không phải 1.708.000 hay 1.216.000 đồng.

Không lấy tổng COD 1.200.000 đồng áp lại cho kiện còn lại. Cũng không chia đôi tiền hàng chỉ vì có hai kiện: phân bổ phải theo dữ liệu được chủ hàng và dịch vụ chấp thuận. Nếu chưa biết tiền hàng gắn với phần giao nào, phải làm rõ trước khi cho phép thu tiền ở phương án giao một phần.

Nếu dịch vụ không cho phép tách điểm giao trong cùng vận đơn, quy trình phải chặn thay đổi trực tiếp và chuyển sang phương án được hỗ trợ. Không bỏ qua giới hạn chỉ vì màn hình có thể sửa địa chỉ từng kiện.

## 6. Dữ liệu và bằng chứng để xác định thay đổi hợp lệ

### 6.1. Nội dung tối thiểu của hồ sơ đổi điểm

| Nhóm dữ liệu | Nội dung cần có | Mục đích |
|---|---|---|
| Định danh | Mã yêu cầu, vận đơn, đơn hàng liên quan, danh sách kiện và lần giao | Tránh áp dụng sai phạm vi |
| Địa điểm | Điểm cũ, điểm mới, phiên bản, vùng phục vụ, chỉ dẫn tiếp cận cần thiết | Chứng minh tài xế nhận đúng điểm và điều phối đúng vùng |
| Quyền yêu cầu | Vai trò người yêu cầu, kết quả xác minh, quyền đổi điểm và quyền đồng ý phí | Không suy đồng ý từ một cuộc gọi không được xác minh |
| Hiện trạng hàng | Quét gần nhất, người giữ hàng, trạng thái kiện, bằng chứng giao đã có | Không thay đổi phần hàng đã hoàn tất |
| Báo phí | Phiên bản, thành phần phí, chênh lệch, người trả, cách thu, thời hạn, điều kiện | Không dùng lại báo phí của điểm nhận hoặc tập kiện khác |
| Phê duyệt | Người đồng ý, thời điểm, kênh và bằng chứng được tham chiếu | Chứng minh khoản thu có cơ sở |
| Áp dụng | Thời điểm hiệu lực, xác nhận của tài xế, phân công/tuyến và khoản phải thu mới | Đảm bảo chỉ dẫn vận hành và tiền cùng một phiên bản |
| Kết quả | Nhật ký quét, POD, khoản thực thu, bàn giao tiền, ngoại lệ và quyết định xử lý | Đối soát và giải quyết tranh chấp |

Địa chỉ chi tiết, số liên hệ và ảnh bằng chứng chỉ hiển thị cho vai trò cần thực hiện công việc. Bài tập và báo cáo dùng mã giả hoặc dữ liệu đã che thông tin cá nhân. Nhật ký nghiệp vụ nên lưu tham chiếu bằng chứng trong kho có kiểm soát, không sao chép ảnh, số điện thoại hay nội dung xác minh ra mọi bảng theo dõi.

### 6.2. Đọc chéo ba nguồn bằng chứng

**Nhật ký quét mã** cho biết kiện đã được ghi nhận tại đâu, bởi ai và trong ngữ cảnh nào. Một lần quét lên xe không chứng minh đã giao khách. Một lần quét trùng không chứng minh có thêm kiện hoặc thêm lượt giao.

**Bằng chứng giao hàng (POD)** cần liên kết đúng kiện, lần giao, điểm giao thực tế và kết quả giao. Hình thức bằng chứng như ký nhận, ảnh hoặc mã xác nhận tùy chính sách. Không dùng một ảnh không gắn mã lần giao để kết luận mọi kiện cùng đơn đã giao tại điểm mới. Sai khác vị trí chỉ là tín hiệu cần kiểm tra, không tự đủ để kết luận khách hay tài xế gian lận.

**Bảng kê COD** cần có mã kiện hoặc cơ sở phân bổ, lần giao, tiền hàng phải thu, phí phải thu người nhận, số thực thu, tham chiếu thu tiền và trạng thái nộp tiền. Tiền khách đã trả qua kênh khác chỉ được trừ khi được xác nhận và gắn đúng nghĩa vụ, không chỉ dựa vào ảnh thông báo do khách cung cấp.

Khi ba nguồn không khớp, hệ thống cần mở ngoại lệ có chủ sở hữu và thời hạn xử lý. Không tự đổi trạng thái “đã giao” thành “chưa giao” chỉ vì bảng kê thiếu tiền; đây có thể là giao thành công nhưng thu thiếu hoặc chưa nộp tiền.

## 7. Quy tắc chuyển trạng thái trong các trường hợp khó

### 7.1. Áp dụng thay đổi phải nhất quán

Tại thời điểm áp dụng, kiểm tra lại ít nhất các điều kiện sau:

- Tập kiện vẫn chưa phát sinh kết quả giao hoặc bàn giao làm thay đổi tính khả thi.
- Điểm hiện hành, phiên bản báo phí và phân công vẫn đúng với dữ liệu đã được đồng ý.
- Báo phí còn hạn và người đồng ý có đúng quyền cho khoản phát sinh.
- Tài xế hoặc đơn vị thực hiện đã xác nhận nhận chỉ dẫn cần thiết.
- Phần phí tăng, giảm và số phải thu không trùng khoản đã ghi nhận.

Kết quả áp dụng phải thống nhất giữa nhiệm vụ giao, điểm hiện hành và khoản tiền phải thu. Nếu một bên chưa cập nhật được, thể hiện “đang chờ áp dụng” hoặc ngoại lệ, không báo hoàn tất cho khách. Cách triển khai kỹ thuật có thể khác nhau, nhưng không để tài xế dùng điểm mới với số tiền của phiên bản cũ mà không có cảnh báo và cách xử lý.

### 7.2. Gửi trùng và quét trùng

Một người có thể gọi tổng đài rồi bấm lại yêu cầu trên ứng dụng. Cần nhận diện một yêu cầu lặp theo mã yêu cầu gốc hoặc kiểm tra nghiệp vụ tương đương: cùng vận đơn, cùng tập kiện, cùng điểm mới và cùng yêu cầu đang mở. Không chỉ dựa vào địa chỉ giống nhau vì đó có thể là một lần thay đổi mới ở thời điểm khác.

Với cùng một lần áp dụng, gửi lại thông điệp hoặc quét lại kiện không được:

- Tạo phiên bản đổi điểm mới không có quyết định tương ứng.
- Cộng phụ phí lần thứ hai.
- Tạo thêm lần giao hoặc nhân đôi dòng COD.
- Tạo thêm một lần bàn giao hàng chỉ vì nhận lại cùng sự kiện quét.

Lưu dấu lần gửi lại để tra soát, nhưng chỉ ghi nhận tác động nghiệp vụ một lần. Nếu hai yêu cầu khác nhau cùng tranh cập nhật một kiện, chỉ một yêu cầu được áp dụng trên phiên bản hiện tại; yêu cầu còn lại phải đánh giá và báo phí lại nếu cần.

### 7.3. Cập nhật sai thứ tự

Thời điểm sự kiện xảy ra và thời điểm máy chủ nhận được là hai dữ kiện khác nhau. Ví dụ, trạng thái “đang giao đến điểm cũ” được tạo trước khi đổi điểm, nhưng đến hệ thống sau khi điểm mới đã có hiệu lực. Không cho sự kiện đến muộn tự khôi phục địa điểm cũ hoặc hạ trạng thái của lần giao đã hoàn tất.

Cần xem sự kiện thuộc kiện nào, lần giao nào, phiên bản điểm và phân công nào. Sự kiện cũ vẫn được giữ trong lịch sử, nhưng chỉ được tác động lên hiện trạng khi thỏa quy tắc nghiệp vụ. Không áp dụng nguyên tắc “bản tin đến sau luôn thắng”.

### 7.4. Mất kết nối và POD tải lên muộn

Tình huống minh họa độc lập:

| Mốc | Sự kiện |
|---|---|
| 14:01 | Thiết bị tài xế ghi nhận giao tại điểm cũ khi mất kết nối |
| 14:03 | Điều phối đang xử lý yêu cầu đổi điểm; chưa nhận được POD trên |
| 14:08 | Thiết bị kết nối lại và gửi POD cùng thông tin thu tiền |

Theo luồng tham chiếu, không được đánh dấu đổi điểm “đã áp dụng” chỉ dựa vào thao tác điều phối khi chưa có xác nhận vận hành. Nếu POD được xác minh là hợp lệ và giao thực tế đã xảy ra trước khi thay đổi có hiệu lực, không sửa điểm của lần giao đó. Yêu cầu đổi điểm cần kết thúc hoặc đánh giá lại theo kết quả thực tế; khoản tăng chưa áp dụng không được tự thu.

Nếu hồ sơ đã bị đánh dấu áp dụng do sai quy trình, mở ngoại lệ để đối chiếu thời điểm, độ tin cậy của đồng hồ thiết bị, nội dung tài xế đã nhận và chứng cứ thu tiền. Khôi phục nghĩa vụ đúng bằng điều chỉnh có dấu vết, không xóa POD hoặc lặng lẽ viết lại lịch sử.

Nếu giao tại điểm cũ sau khi đã xác nhận nhận chỉ dẫn mới, đó là ngoại lệ thực hiện cần điều tra theo bằng chứng. Không tự chấp nhận là giao đúng, cũng không tự kết luận giao thất bại chỉ vì tọa độ khác. Giữ riêng kết quả giao vật lý, trách nhiệm vận hành và kết quả thu tiền cho đến khi có quyết định.

### 7.5. Lệch số tiền sau khi đổi điểm

Với ví dụ A, nhiệm vụ hiệu lực phải thu 1.212.000 đồng. Nếu bằng chứng giao đủ kiện hợp lệ nhưng thực thu 1.200.000 đồng, ghi nhận:

- Kết quả hàng hóa: đã giao đủ theo bằng chứng.
- Tiền hàng: đã thu đủ 1.200.000 đồng.
- Phí người nhận: còn thiếu 12.000 đồng.
- Hồ sơ đối soát: mở ngoại lệ thu thiếu phí, xác định bên xử lý theo chính sách.

Không ghi thiếu 12.000 đồng tiền hàng và không sửa tổng phí thành 36.000 đồng để hết lệch. Nếu thu thừa, cần xác định số tiền thừa và quy trình hoàn hoặc xử lý có phê duyệt. Nếu khách chỉ nhận một phần hàng, tính lại nghĩa vụ theo chính sách giao một phần và báo phí tương ứng; không dùng công thức chia đều thiếu cơ sở.

## 8. Tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây dùng chính sách tham chiếu của bài; khi triển khai cần thay bằng quyền, điều kiện và thời hạn thật của dịch vụ.

| Mã | Điều kiện và hành động | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | Yêu cầu hợp lệ, chưa giao, điểm mới đủ điều kiện, không tăng phí | Lưu cơ sở không tăng phí; chỉ đổi điểm sau xác nhận vận hành; không tạo thêm khoản thu |
| AC-02 | Đổi điểm phát sinh phí, người có quyền chưa đồng ý | Yêu cầu ở trạng thái chờ; địa điểm và số tiền hiệu lực chưa thay đổi; không thông báo đổi thành công |
| AC-03 | Đồng ý đúng báo phí và tài xế xác nhận thực hiện được | Điểm, phạm vi kiện, nhiệm vụ và khoản phải thu cùng phiên bản; truy được người đồng ý và thời điểm áp dụng |
| AC-04 | Người nhận đồng ý điểm mới nhưng không có quyền chấp thuận khoản tăng do chủ hàng chịu | Chưa áp dụng khoản tăng; yêu cầu chuyển đúng bên có quyền, không gán nợ cho chủ hàng |
| AC-05 | Báo phí còn thời gian nhưng tập kiện hoặc điểm giao đã thay đổi | Không áp dụng báo phí cũ; đánh giá lại và lấy đồng ý cho phương án bị thay đổi |
| AC-06 | Không đủ khả năng giao trong ngày | Thông báo rõ không bảo đảm cùng ngày và đưa phương án để khách chọn; không tự đổi ngày |
| AC-07 | Một kiện đã giao, một kiện được phép đổi điểm | Chỉ kiện còn đủ điều kiện đổi; POD, tiền đã thu và điểm của kiện đã giao giữ nguyên; COD lần tiếp theo đúng phần còn lại |
| AC-08 | Cùng sự kiện áp dụng hoặc cùng lần quét được gửi hai lần | Chỉ một tác động đổi điểm, một khoản điều chỉnh phí và một nghĩa vụ thu tiền; giữ dấu gửi lặp |
| AC-09 | Sự kiện cũ của phiên bản địa điểm trước đến muộn | Không khôi phục điểm cũ hoặc hạ trạng thái hiện hành; giữ lịch sử và kiểm tra ngoại lệ nếu có xung đột |
| AC-10 | Tài xế mất kết nối, chưa xác nhận chỉ dẫn mới | Không hiển thị đổi điểm đã áp dụng; không phát sinh khoản phải thu mới trên nhiệm vụ cũ; thể hiện rõ việc chờ xác nhận |
| AC-11 | POD cũ tải lên muộn cho thấy đã giao trước khi thay đổi có hiệu lực | Xác minh bằng chứng và xử lý xung đột; không sửa hồi tố điểm giao, không thu phụ phí không còn cơ sở |
| AC-12 | Giao hợp lệ nhưng thu thiếu khoản tăng phí | Kết quả giao và ngoại lệ tiền tách biệt; bảng kê chỉ đúng phần thiếu, không sửa tiền hàng để bù |
| AC-13 | Cần chuyển hàng cho tài xế khác | Có xác nhận giao nhận theo từng kiện; truy được người giữ hàng; không xem phân công trên màn hình là bàn giao vật lý |
| AC-14 | Khách hủy sau khi thay đổi đã áp dụng | Tạo xử lý thay đổi tiếp theo; giữ lịch sử phí và chỉ dẫn cũ; không tự xóa lần áp dụng trước |

### Ba kịch bản đối chiếu chi tiết

**Kịch bản 1: số phải thu sau đổi điểm.** Cho dữ kiện ví dụ A, khi yêu cầu được áp dụng hợp lệ, nhiệm vụ giao phải hiển thị 1.212.000 đồng với hai thành phần 1.200.000 và 12.000 đồng. Gửi lại cùng xác nhận áp dụng không đổi tổng phí 48.000 đồng và không đổi số phải thu 1.212.000 đồng. Đây là kiểm tra vừa đúng giá vừa chống thu trùng.

**Kịch bản 2: giao một phần.** Cho dữ kiện ví dụ B, khi đổi điểm `K-620-2`, hệ thống vẫn truy được POD của `K-620-1` tại điểm cũ và 700.000 đồng đã thu. Nhiệm vụ của `K-620-2` chỉ thu 508.000 đồng. Sau khi thu đủ, tổng tiền hàng của hai kiện là 1.200.000 đồng; phí người nhận là 8.000 đồng; không còn nghĩa vụ thu tiền cho kiện đã giao.

**Kịch bản 3: xung đột phiên bản.** Khi báo phí được lập trên điểm phiên bản 3 nhưng trước lúc áp dụng đã có yêu cầu khác đưa điểm hiện hành lên phiên bản 4, yêu cầu cũ không được ghi đè. Kết quả phải là chờ đánh giá lại hoặc từ chối có lý do; không âm thầm dùng điểm của yêu cầu thứ hai với phí và đồng ý của yêu cầu thứ nhất.

## 9. Theo dõi vận hành

Các chỉ số nên xem cùng nhau:

- Tỷ lệ yêu cầu đổi điểm được áp dụng trong ngày trên tổng yêu cầu hợp lệ, kèm nhóm lý do không thực hiện được. Không chỉ tính các yêu cầu đã được chọn để nhận xử lý.
- Thời gian từ tiếp nhận đến có quyết định và từ đồng ý đến tài xế xác nhận chỉ dẫn. Tách thời gian chờ khách khỏi thời gian chờ vận hành.
- Tỷ lệ giao thành công trong ngày sau khi đã áp dụng đổi điểm; tách trường hợp chỉ đổi một phần kiện.
- Số trường hợp giao tại điểm cũ sau khi thay đổi có hiệu lực, phân biệt chỉ dẫn đến muộn, cập nhật sai thứ tự và thực hiện sai chỉ dẫn.
- Phụ phí được chấp thuận, số thực thu, khoản miễn và khoản lệch chưa xử lý. Không coi tổng phí đã báo là tiền đã thu.
- Tỷ lệ yêu cầu bị gửi lặp, quét lặp và số vụ thu trùng. Một bản tin lặp đã được xử lý đúng không phải một lần đổi điểm mới.

Các chỉ số cần công bố đơn vị đếm: yêu cầu, vận đơn, kiện hay lần giao. Nếu một vận đơn đổi điểm cho một trong ba kiện, không báo rằng ba kiện đều được đổi thành công. Khi xem tỷ lệ giao trong ngày, cần chờ hết cửa sổ giao và xử lý các sự kiện tải lên muộn trước khi chốt số liệu.

## Sản phẩm mẫu: hồ sơ đổi điểm từ tiếp nhận đến đối soát

### Bối cảnh và dữ kiện đầu vào

Hồ sơ mẫu dưới đây hoàn thiện **ví dụ B**, không cộng số liệu với ví dụ A. Đơn `DH-620`, vận đơn `VD-620` có hai kiện hàng thông thường. `K-620-1` đã giao tại điểm A, có POD hợp lệ và đã thu 700.000 đồng; `K-620-2` còn trên xe tài xế `TX-620`, tiền hàng còn phải thu là 500.000 đồng. Cùng tài xế đã thực hiện lần giao thứ nhất. Điểm A và điểm B là hai địa điểm minh họa; dịch vụ cho phép tách điểm giao của phần kiện còn lại.

Chủ hàng đã trả phí gốc 36.000 đồng. Chính sách giữ phí gốc và cộng 8.000 đồng cho việc đổi điểm kiện còn lại, người nhận có quyền chấp thuận và chịu khoản tăng này. Điều phối xác nhận điểm B nằm trong khả năng phục vụ của tuyến trong ngày vận hành hiện tại. Không có khoản thanh toán khác, miễn phí hoặc điều chỉnh thuế. Yêu cầu `DC-620` chỉ áp dụng cho `K-620-2`, từ điểm A phiên bản 1 sang điểm B phiên bản 2.

### Bộ hồ sơ đầu ra hoàn chỉnh

| Bước | Quyết định và bằng chứng bắt buộc | Kết quả trong hồ sơ mẫu |
|---|---|---|
| 1. Tiếp nhận | Xác minh người đề nghị, mã kiện và hiện trạng giữ hàng | Mở `DC-620`; phạm vi chỉ có `K-620-2`; giữ nguyên POD, điểm A và 700.000 đồng của lần giao `LG-620-1` |
| 2. Đánh giá | Đối chiếu quét gần nhất với xác nhận của `TX-620`, kiểm tra điểm B và tuyến | Tài xế vẫn giữ kiện chưa giao; điều phối chấp thuận phương án trong ngày, không phát sinh bàn giao tài xế |
| 3. Báo phí | Lập `BG-620-v1`, ghi hạn hiệu lực trước thời điểm chốt tuyến; quyền và bằng chứng đồng ý | Tổng phí 44.000 đồng, tăng 8.000 đồng do người nhận trả; chấp thuận được ghi nhận khi báo phí còn hạn |
| 4. Áp dụng | Tài xế xác nhận nhận chỉ dẫn dự kiến phiên bản 2 và số phải thu; kiểm tra lại kiện chưa giao | `DC-620` chuyển “đã áp dụng” một lần; nhiệm vụ `LG-620-2` dùng điểm B phiên bản 2, phải thu 508.000 đồng |
| 5. Giao và thu | Quét đúng kiện, lưu `POD-620-2` gắn `LG-620-2`, điểm B và phiên bản chỉ dẫn | Giao thành công `K-620-2`; thu 500.000 đồng tiền hàng và 8.000 đồng phí, không thu lại phí gốc |
| 6. Đối soát | Bảng kê `BK-620` chỉ chứa hai lần giao của ca mẫu; có chứng từ tài xế nộp đủ tiền | Thu và nộp 1.208.000 đồng, gồm 1.200.000 đồng tiền hàng và 8.000 đồng phí; khớp POD và không còn lệch tiền |

Bảng kết quả chốt của ca mẫu:

| Lần giao | Kiện | Điểm thực tế | Tiền hàng đã thu | Phí người nhận đã trả | Tổng thực thu |
|---|---|---|---:|---:|---:|
| `LG-620-1` | `K-620-1` | A, phiên bản 1 | 700.000 | 0 | 700.000 |
| `LG-620-2` | `K-620-2` | B, phiên bản 2 | 500.000 | 8.000 | 508.000 |
| **Tổng** | **2 kiện** | **Giữ lịch sử hai điểm** | **1.200.000** | **8.000** | **1.208.000** |

Tổng phí dịch vụ là 44.000 đồng: 36.000 đồng chủ hàng đã trả riêng và 8.000 đồng trong bảng kê người nhận. Không cộng 36.000 đồng vào tiền tài xế phải nộp của hai lần giao này. Hồ sơ đổi điểm giữ dấu vết “đã áp dụng”; kết quả thực hiện và đối soát được ghi hoàn tất bằng các bằng chứng tương ứng, không dùng riêng trạng thái yêu cầu để suy ra đã giao hoặc đã nộp tiền.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Chọn mã kiện làm phạm vi thay đổi:** chỉ `K-620-2` có thể nhận chỉ dẫn mới, vì `K-620-1` đã hoàn tất. Nhờ vậy, việc cập nhật địa điểm hiện tại không sửa hồi tố POD hoặc tạo nghĩa vụ thu lại 700.000 đồng.
2. **Gắn đồng ý với báo phí và điều kiện cụ thể:** `BG-620-v1` gắn đúng điểm, tập kiện và người chịu 8.000 đồng. Nếu điểm B hoặc tập kiện đổi, phải đánh giá lại thay vì dùng một lời đồng ý chung cho mọi phương án.
3. **Chỉ chuyển hiệu lực sau xác nhận vận hành:** kiểm tra lại hiện trạng ngay trước bước 4 tránh trường hợp giao đã xảy ra nhưng dữ liệu chưa tải lên. Tài xế nhận cả điểm lẫn số tiền, nên không phải tự đoán khoản thu khi đến nơi.
4. **Tách ba kết quả:** giao thành công, thu đúng và nộp đủ là ba kết luận có bằng chứng riêng. POD chứng minh giao; bảng kê và chứng từ tiền mới chứng minh trách nhiệm tài chính đã khép lại.

**Ngoại lệ trước áp dụng:** nếu ở bước 4 tài xế chưa xác nhận vì mất kết nối, giữ yêu cầu chờ xác nhận, không đưa 8.000 đồng vào khoản phải thu hiệu lực. Nếu sau đó POD hợp lệ cho thấy `K-620-2` đã giao tại A trước khi thay đổi có hiệu lực, chốt theo lần giao thực tế và không tự thu khoản tăng chưa áp dụng; nếu thời điểm chưa đáng tin, mở ngoại lệ xác minh trước khi kết luận.

**Ngoại lệ sau áp dụng:** nếu có POD hợp lệ tại B nhưng tài xế chỉ thu 500.000 đồng, hàng vẫn đã giao; tiền hàng đủ, phí thiếu 8.000 đồng. Mở ngoại lệ phí với người phụ trách xử lý, không sửa COD hoặc xóa phần phí để bảng kê hết lệch. Gửi lại cùng xác nhận áp dụng không làm tổng phí vượt 44.000 đồng và không sinh lần giao thứ ba.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tổng đài nhận yêu cầu rồi báo ngay “đã đổi thành công” | Gộp tiếp nhận với áp dụng; tài xế có thể vẫn đang giao theo điểm cũ | Sai: nhận cuộc gọi → đổi điểm hiệu lực. Đúng: tiếp nhận → kiểm tra quyền, tuyến, phí → xác nhận bên giữ hàng → áp dụng |
| Sửa địa chỉ chung của vận đơn, kể cả kiện đã giao | Không khoanh phạm vi kiện; POD lịch sử trở nên mâu thuẫn và dễ phát sinh thu lại | Chỉ chuyển phiên bản điểm cho tập kiện đủ điều kiện; khóa ảnh chụp điểm của lần giao đã đóng |
| Đổi COD từ 1.200.000 thành 1.212.000 đồng trong ví dụ A | Trộn tiền hàng với phí; báo cáo nghĩa vụ trả chủ hàng sai bản chất | Giữ COD 1.200.000 đồng; ghi riêng phí 12.000 đồng và tổng phải thu 1.212.000 đồng |
| Dùng báo phí còn hạn dù điểm hoặc tập kiện đã thay đổi | Chỉ kiểm tra thời gian, bỏ qua phiên bản và cơ sở đồng ý; khoản tăng có thể không được chấp thuận | So cả phiên bản điểm, tập kiện, phân công và người trả; đánh giá và xin đồng ý lại phần bị đổi |
| Nhận hai xác nhận hoặc quét trùng rồi cộng phí hai lần | Nhầm bản tin với sự kiện nghiệp vụ mới; tạo khoản phải thu và bảng kê trùng | Đối chiếu mã sự kiện, yêu cầu, lần áp dụng và nghĩa vụ gốc; giữ dấu gửi lại nhưng chỉ tác động một lần |
| Sự kiện “đang đến điểm A” tới muộn ghi đè điểm B đang hiệu lực | Dùng thứ tự nhận dữ liệu thay thứ tự nghiệp vụ; tài xế và tổng đài thấy chỉ dẫn khác nhau | Giữ sự kiện cũ trong lịch sử, so lần giao và phiên bản; không tự hạ trạng thái hoặc khôi phục điểm A |
| Chuyển “đã giao” về “chưa giao” khi thiếu 8.000 đồng phí | Dùng trạng thái hàng để xử lý lệch tiền; che kết quả vật lý và làm sai số lần giao | Giữ kết quả theo POD hợp lệ; ghi thiếu đúng thành phần phí, giao trách nhiệm tra soát và điều chỉnh có phê duyệt |

## Bài thực hành

Các bài độc lập, không cộng tiền hoặc sự kiện giữa các bài. Mọi hàng hóa, mã và khoản phí đều giả lập. Dùng đồng Việt Nam, cùng cơ sở thuế; không có thanh toán khác ngoài dữ kiện được nêu.

### Bài 1. Phân biệt báo phí với khoản phải thu hiệu lực

Vận đơn `VD-B1` có một kiện chưa giao, COD 850.000 đồng. Chủ hàng đã trả phí gốc 28.000 đồng. Đổi điểm được phép cộng 7.000 đồng do người nhận có quyền chấp thuận. Tuyến mới khả thi nhưng người nhận chưa đồng ý phí, tài xế cũng chưa xác nhận chỉ dẫn.

1. Xác định trạng thái yêu cầu và địa điểm còn hiệu lực ở thời điểm hiện tại.
2. Tính tổng phí dự kiến, khoản phải thu hiện tại và khoản phải thu sau khi đủ điều kiện áp dụng; tách các thành phần.
3. Nêu hai bằng chứng còn thiếu để chuyển sang áp dụng, ngoài dữ kiện tuyến đã khả thi.

### Bài 2. Gửi lặp và sự kiện cũ đến muộn

Yêu cầu `DC-B2` cho một kiện đã được áp dụng hợp lệ lên điểm B phiên bản 2. Phí gốc 30.000 đồng do chủ hàng đã trả; khoản tăng duy nhất 9.000 đồng do người nhận trả; COD chưa thu 450.000 đồng. Nhật ký tiếp tục nhận bốn bản tin:

| Bản tin | Nội dung |
|---|---|
| E1 | Gửi lại cùng mã sự kiện áp dụng `AP-B2`, cùng yêu cầu và phiên bản 2 |
| E2 | Quét lên xe `SCAN-B2` đã xử lý trước đó, không phải quét giao khách |
| E3 | Trạng thái đang đến A, được tạo trước lúc áp dụng, thuộc phiên bản 1 nhưng tới muộn |
| E4 | POD hợp lệ tại B cho lần giao đang hoạt động; thu đủ 459.000 đồng, tách tiền hàng 450.000 đồng và phí 9.000 đồng |

1. Lập bảng quyết định một dòng cho mỗi E1–E4: giữ lịch sử gì và có được đổi hiện trạng hoặc tiền không?
2. Tính tổng phí dịch vụ, tổng thực thu và kết quả hàng sau E4. Có đủ bằng chứng kết luận tài xế đã nộp tiền chưa?

### Bài 3. Giao một phần và tài xế mất kết nối

Một vận đơn có hai kiện, tiền hàng được phân bổ 400.000 đồng và 600.000 đồng. Kiện thứ nhất đã giao và thu đủ. Chủ hàng đã trả toàn bộ phí gốc 32.000 đồng. Kiện thứ hai được đề nghị chuyển điểm; chính sách cho phép giữ phí gốc và cộng 10.000 đồng do người nhận trả. Người nhận có quyền đã đồng ý nhưng tài xế đang mất kết nối và chưa xác nhận chỉ dẫn mới.

1. Yêu cầu có được hiển thị “đã áp dụng” chưa?
2. Nếu sau đó được áp dụng hợp lệ, nhiệm vụ giao kiện thứ hai phải thu bao nhiêu và gồm những khoản nào?
3. Tổng phí dịch vụ và tổng tiền người nhận trả qua hai lần là bao nhiêu khi cả hai lần đều thu đủ sau áp dụng hợp lệ?
4. Nếu thay vào đó POD của kiện thứ hai tại điểm cũ tải lên muộn, cần xem những bằng chứng nào trước khi xử lý khoản tăng?

### Bài 4. Thiết kế nghiệm thu đổi điểm có bàn giao và lệch phí

Vận đơn `VD-B4` gồm ba kiện: `B4-A` có COD 200.000 đồng đã giao ở điểm cũ và thu đủ; `B4-B` có COD 300.000 đồng và `B4-C` có COD 500.000 đồng còn ở tài xế T1. Chủ hàng đã trả phí gốc 45.000 đồng. Dịch vụ cho phép giao một phần và tách điểm; phương án chuyển B, C sang điểm mới trong ngày đã được bên có quyền chấp thuận, cần bàn giao cho T2.

Chính sách ca này chỉ cộng một lần 15.000 đồng, phân bổ cố định 5.000 đồng cho B và 10.000 đồng cho C do người nhận trả. Chỉ thu tiền hàng và phần phí của kiện khi giao thành công; phần chưa giao còn treo, không bị hủy. Sau bàn giao hợp lệ và xác nhận chỉ dẫn, phương án được áp dụng. B có POD hợp lệ nhưng thực thu 300.000 đồng tiền hàng, không thu phí; C giao không thành công, không thu tiền. Chưa có chứng từ T2 nộp tiền.

1. Lập danh sách bằng chứng đủ để xác nhận chuyển trách nhiệm giữ hai kiện từ T1 sang T2, phân biệt với thao tác phân công.
2. Lập bảng nghĩa vụ và kết quả theo A, B, C: COD đã thu, phí đã thu, phí thiếu do đã giao, khoản chưa đến điều kiện thu vì chưa giao. Tính tổng phí dịch vụ và tổng thực thu của vận đơn.
3. Viết bốn tiêu chí Given–When–Then riêng cho phạm vi giao một phần, quét bàn giao trùng, sự kiện phân công cũ đến muộn và thu thiếu phí. Mỗi tiêu chí phải nêu điều kiện quan sát được, không chỉ nói “xử lý đúng”.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Đáp án Bài 1

1. Yêu cầu đang chờ đồng ý phí, chưa đủ để áp dụng. Điểm cũ vẫn hiệu lực vì tính khả thi của tuyến không thay thế sự đồng ý và xác nhận của tài xế.
2. Tổng phí dự kiến là 35.000 đồng, chưa phải tổng phí hiệu lực mới. Hiện tại phí đã chấp thuận vẫn là 28.000 đồng đã trả; nhiệm vụ cũ chỉ phải thu COD 850.000 đồng. Sau áp dụng hợp lệ, tổng phí 35.000 đồng và nhiệm vụ mới thu 857.000 đồng, gồm COD 850.000 và phí tăng 7.000; không thu lại 28.000 đồng.
3. Cần bằng chứng người có quyền đồng ý đúng báo phí còn hạn và bằng chứng tài xế nhận đúng chỉ dẫn điểm, phiên bản và số phải thu mới. Trước áp dụng vẫn phải kiểm tra lại hàng chưa giao và hiện trạng chưa đổi, vì hai bằng chứng này không giữ nguyên tính khả thi mãi mãi.

### Đáp án Bài 2

1. Bảng xử lý bản tin:

| Bản tin | Lịch sử và tác động được phép |
|---|---|
| E1 | Giữ dấu gửi lại `AP-B2`; không tạo thêm lần áp dụng, phiên bản hoặc khoản phí 9.000 đồng |
| E2 | Giữ dấu quét lặp; không thêm kiện, bàn giao hoặc lần giao; quét lên xe không chứng minh giao khách |
| E3 | Giữ thời điểm xảy ra, thời điểm nhận và phiên bản 1; không khôi phục điểm A vì sự kiện thuộc chỉ dẫn cũ |
| E4 | Ghi nhận giao thành công tại B theo đúng kiện, lần giao và POD; ghi thực thu 450.000 đồng COD cùng 9.000 đồng phí |

2. Tổng phí dịch vụ 39.000 đồng; tổng thực thu tại lần giao 459.000 đồng; kiện đã giao. Không cộng lại 9.000 đồng từ E1 và không thu phí gốc đã trả. Chưa thể kết luận đã nộp tiền vì E4 chỉ chứng minh thu; còn thiếu chứng từ bàn giao/nộp tiền và đối chiếu bảng kê.

### Đáp án Bài 3

1. Chưa. Theo luồng tham chiếu, đang chờ xác nhận vận hành; đồng ý phí không thay thế xác nhận nhận chỉ dẫn.
2. Sau khi áp dụng hợp lệ và chưa có thanh toán khác, phải thu 610.000 đồng: 600.000 đồng tiền hàng và 10.000 đồng phí. Kiện thứ nhất đã giao nên không đưa 400.000 đồng vào nhiệm vụ mới.
3. Tổng phí dịch vụ là 42.000 đồng, gồm 32.000 đồng chủ hàng đã trả và 10.000 đồng người nhận trả. Tổng người nhận trả hai lần là 1.010.000 đồng, gồm 1.000.000 đồng tiền hàng và 10.000 đồng phí; không cộng phí gốc do chủ hàng trả vào khoản này.
4. Xem mã kiện, lần giao, điểm và phiên bản chỉ dẫn, thời điểm xảy ra so với thời điểm nhận dữ liệu, độ tin cậy của đồng hồ, xác nhận tài xế đã nhận thay đổi, POD và tiền thực thu. Nếu giao hợp lệ trước khi thay đổi có hiệu lực, không thu khoản tăng chỉ vì khách từng đồng ý báo phí. Khi bằng chứng mâu thuẫn, mở ngoại lệ xác minh, không tự xóa POD hoặc đánh dấu áp dụng để hợp thức hóa khoản tăng.

### Đáp án Bài 4

1. Cần mã bàn giao, đúng danh sách B và C, T1 giao và T2 nhận, xác nhận quét/thực nhận từng mã kiện, số lượng, tình trạng kiện cùng thời điểm xảy ra và ghi nhận. Nếu thiếu kiện phải ghi chênh lệch và người xử lý. Phân công trên màn hình chỉ tạo nhiệm vụ, chưa chứng minh T2 thực giữ hàng; xác nhận chỉ dẫn điểm mới và tiền phải thu là điều kiện riêng trước áp dụng.
2. Bảng kết quả, đơn vị đồng:

| Kiện | COD đã thu | Phí đã thu | Phí thiếu của kiện đã giao | Nghĩa vụ chưa đến điều kiện thu vì chưa giao |
|---|---:|---:|---:|---|
| A | 200.000 | 0 | 0 | Không còn |
| B | 300.000 | 0 | 5.000 | Không còn COD; 5.000 đồng là ngoại lệ thiếu phí, không phải nghĩa vụ chờ giao |
| C | 0 | 0 | 0 | COD 500.000 và phí 10.000 |

Tổng phí dịch vụ đã chấp thuận là 60.000 đồng, gồm phí gốc 45.000 và phần tăng 15.000. Tổng thực thu người nhận qua các lần giao là 500.000 đồng; đã giao A, B và chưa giao C. Thiếu 5.000 đồng phí của B cần xử lý riêng; 510.000 đồng của C còn treo, không được gọi là tiền T2 đã thu thiếu ở lần giao thất bại. Không kết luận T2 đã nộp tiền khi chưa có chứng từ. Tổng tiền chưa hoàn tất nghĩa vụ người nhận là 515.000 đồng, nhưng phải phân biệt hai bản chất trên để giao đúng trách nhiệm.
3. Bốn tiêu chí mẫu:
   - **AC-B4-1:** Given A đã có POD và B, C chưa giao; When đổi điểm được áp dụng sau bàn giao và xác nhận chỉ dẫn; Then chỉ B, C dùng điểm mới, POD và 200.000 đồng đã thu của A không thay đổi.
   - **AC-B4-2:** Given sự kiện bàn giao B, C từ T1 sang T2 đã được xác nhận; When gửi lại cùng mã sự kiện quét; Then người giữ hàng vẫn là T2, không tạo bàn giao thứ hai, không cộng thêm 15.000 đồng phí và giữ dấu gửi lặp.
   - **AC-B4-3:** Given T2 đã nhận hàng và nhiệm vụ mới hiệu lực; When bản tin phân công cũ cho T1 tới muộn; Then không đổi người giữ hàng về T1 hoặc khôi phục điểm cũ, lưu phiên bản cũ trong lịch sử để tra soát.
   - **AC-B4-4:** Given B có POD hợp lệ và phải thu 305.000 đồng; When thực thu được xác nhận là 300.000 đồng tiền hàng; Then B vẫn đã giao, COD đủ, mở thiếu phí 5.000 đồng có người xử lý, không sửa COD, không báo T2 đã nộp tiền và không thu thay 10.000 đồng phí của C.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quyền yêu cầu đổi điểm không mặc nhiên bao gồm quyền thay đổi người chịu phí?
2. Yêu cầu đã áp dụng có chứng minh khách đã nhận hàng hoặc tài xế đã nộp tiền không? Vì sao?
3. Thế nào là một lần gửi lại và thế nào có thể là yêu cầu đổi điểm mới, dù địa chỉ đích giống nhau?
4. Vì sao không thể chỉ lấy khoảng cách từ điểm cũ đến điểm mới để cam kết giao trong ngày?
5. Khi phí tính lại thấp hơn phí đã chấp thuận, vì sao không tự đặt chênh lệch bằng 0 hoặc tự hoàn ngay?
6. Một sự kiện tới sau có được ghi đè hiện trạng không? Cần kiểm tra những chiều dữ liệu nào trước khi quyết định?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Hai quyền ảnh hưởng hai trách nhiệm khác nhau: chỉ dẫn giao hàng và nghĩa vụ tài chính. Người nhận có thể được đổi điểm nhưng không được gán khoản tăng cho chủ hàng; phải xác minh quyền theo hợp đồng hoặc ủy quyền và ghi nhận bên chấp thuận phí cụ thể.
2. Không. “Đã áp dụng” chỉ chứng minh phương án mới đã có hiệu lực thống nhất. Giao cần POD đúng phạm vi; thu cần chứng từ thực thu; nộp tiền cần chứng từ bàn giao và đối soát. Không dùng một trạng thái thay thế ba loại bằng chứng.
3. Gửi lại cùng sự kiện hoặc yêu cầu đang mở có cùng phạm vi, phiên bản và quyết định thì chỉ tác động một lần. Cùng địa chỉ nhưng sau một lần áp dụng khác hoặc trên tập kiện/điều kiện mới có thể là yêu cầu mới; cần xem mã gốc, lịch sử và hiện trạng, không gộp chỉ bằng chuỗi địa chỉ.
4. Hàng có thể ở xa cả hai điểm, người nhận có giờ đóng cửa, tuyến còn nhiều cam kết hoặc tài xế chưa nhận được chỉ dẫn. Vì vậy phải xét vị trí thực tế, năng lực, cửa sổ nhận và xác nhận vận hành, không chỉ chênh lệch địa lý.
5. Phần dịch vụ đã thực hiện và điều khoản hoàn/giảm có thể khác phần chưa thu. Cần xác định phạm vi tính lại, khoản đã thanh toán, chính sách giảm hoặc hoàn và thẩm quyền duyệt; sửa số cho hết lệch sẽ che nghĩa vụ thật.
6. Không mặc định. Phải so mã kiện, lần giao, thời điểm xảy ra và thời điểm nhận, độ tin cậy thời gian, phiên bản điểm, phân công và bằng chứng liên quan. Sự kiện đến muộn được giữ lịch sử nhưng không tự đảo ngược một quyết định hiệu lực mới hơn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu có mã riêng, quyền đề nghị được xác minh và phạm vi mã kiện xác định; không sửa phần kiện đã hoàn tất.
- [ ] Phương án cùng ngày có căn cứ về vị trí hàng, cửa sổ nhận, năng lực tuyến và điều kiện tiếp cận; không chỉ dùng khoảng cách.
- [ ] Báo phí ghi cơ sở tính, phạm vi, phiên bản, thời hạn, người trả và phần tăng/giảm/miễn tách bạch.
- [ ] Bằng chứng đồng ý thuộc đúng người có quyền và đúng phiên bản; đổi điểm hoặc tập kiện làm mất hiệu lực báo phí cũ được kiểm tra lại.
- [ ] Chỉ chuyển “đã áp dụng” sau xác nhận của bên thực hiện và kiểm tra lại hiện trạng; điểm, nhiệm vụ và khoản phải thu cùng phiên bản.
- [ ] Nếu đổi tài xế, từng kiện có xác nhận giao/nhận vật lý và chênh lệch được ghi nhận; phân công không thay thế bằng chứng giữ hàng.
- [ ] COD, phí người nhận và tổng phải thu hiển thị riêng; khoản chủ hàng đã trả không bị thu lại.
- [ ] Kịch bản giao một phần giữ nguyên POD và tiền đã thu của phần đã giao; tiền phần còn lại theo phân bổ đã chấp thuận.
- [ ] Gửi lại cùng yêu cầu, lần áp dụng hoặc quét không sinh thêm phụ phí, lần giao, dòng COD hay bàn giao.
- [ ] Sự kiện sai thứ tự không khôi phục điểm hoặc phân công cũ; nhật ký giữ cả thời điểm xảy ra lẫn thời điểm nhận.
- [ ] Mất kết nối và POD tải muộn có trạng thái chờ/ngoại lệ rõ ràng; không tự thu phụ phí chưa có hiệu lực hoặc xóa bằng chứng cũ.
- [ ] POD, bảng kê COD và chứng từ nộp tiền đối chiếu được theo kiện/lần giao; thiếu phí, thiếu COD và chưa nộp tiền có kết luận riêng, người xử lý và dấu vết điều chỉnh.

## Ghi nhớ

Một yêu cầu đổi điểm chỉ hoàn chỉnh khi hàng, trách nhiệm giữ hàng, chỉ dẫn giao và nghĩa vụ thanh toán cùng phản ánh một phương án được chấp thuận. Địa chỉ mới trên màn hình không thay thế được chuỗi bằng chứng đó.

## Tài liệu tham khảo

Các nguồn hãng vận chuyển dưới đây dùng để tra cứu chính sách thực tế theo quốc gia và gói dịch vụ, không xác nhận các mức phí giả lập hoặc cam kết cùng ngày của bài. Khi áp dụng cần tìm đúng điều khoản hiện hành từ trang chính thức.

1. [UPS — trang chính thức, tra cứu Delivery Intercept và thay đổi giao hàng](https://www.ups.com/). Tra cứu điều kiện yêu cầu đổi địa chỉ, giới hạn thực hiện và khoản phí liên quan; dùng để đối chiếu bước đề nghị với kết quả được chấp nhận.
2. [FedEx — trang chính thức, tra cứu thay đổi địa chỉ và quản lý giao hàng](https://www.fedex.com/). Tra cứu quyền yêu cầu, điều kiện đổi điểm và ảnh hưởng đến giao hàng/phí theo dịch vụ; không mặc định yêu cầu nào cũng đổi được trong ngày.
3. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cứu mô hình sự kiện truy xuất hàng hóa, địa điểm và thời gian; hỗ trợ thiết kế nhật ký quét, bàn giao và đối chiếu sự kiện đến muộn, không dùng chuẩn này như một bảng giá vận chuyển.
