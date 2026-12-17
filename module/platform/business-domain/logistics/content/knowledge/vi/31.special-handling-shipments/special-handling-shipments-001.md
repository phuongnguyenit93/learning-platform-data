# Xác định luồng xử lý riêng cho hàng dễ vỡ và hàng giá trị cao

> **Trọng tâm bài học:** Phân luồng hàng dễ vỡ và hàng giá trị cao ở cấp kiện, từ tiếp nhận đến bàn giao, giao một phần và đối soát COD. **Nguyên tắc cốt lõi:** Chỉ cho kiện đi tiếp khi đủ điều kiện và bằng chứng của công đoạn; không dùng một lần quét, một POD hay một khoản nộp tiền để thay thế toàn bộ chuỗi trách nhiệm.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để gắn đúng điều kiện xử lý, POD và COD.
- Lập bảng quyết định áp dụng đồng thời yêu cầu dễ vỡ và giá trị cao, kể cả khi COD bằng 0.
- Xác định cổng giữ, người được quyết định và bằng chứng chấp nhận trách nhiệm qua từng bàn giao.
- Kiểm chứng trạng thái khi quét trùng, sự kiện đến sai thứ tự hoặc thiết bị mất kết nối.
- Tính COD phát sinh và chênh lệch bàn giao khi giao một phần, rồi viết tiêu chí nghiệm thu cho nhánh ngoại lệ.

Một bộ cốc gốm và một bức tranh đóng khung có thể đi cùng tuyến giao nhận nhưng không thể chỉ được đánh dấu chung là “hàng đặc biệt”. Người nhận hàng tại kho cần biết kiểm tra gì; nhân viên chia chọn cần biết kiện nào không được đi qua một công đoạn nhất định; người bàn giao cần biết ai được nhận; nhân viên giao hàng cần biết bằng chứng nào đủ để kết thúc lần giao. Nếu các yêu cầu này chỉ nằm trong ghi chú tự do của đơn hàng, chúng rất dễ mất tác dụng khi đơn được tách kiện hoặc chuyển qua một kho khác.

Bài học này tập trung vào cách phân tích luồng nghiệp vụ logistics cho hàng tiêu dùng thông thường, không nguy hại: đồ gốm, đồ trang trí và tranh đóng khung. Các mức tiền và quy tắc trong ví dụ là chính sách giả định để học cách đặc tả, không phải tiêu chuẩn áp dụng chung cho mọi đơn vị vận chuyển. Phạm vi không bao gồm hàng nguy hiểm, hàng sinh học hoặc hàng bị hạn chế pháp lý.

Sau bài học, người học cần xác định được điểm tách luồng, điều kiện nhập lại luồng chung, trách nhiệm qua từng bàn giao và bằng chứng để nghiệm thu. Trọng tâm là vận hành kho và giao nhận, không phải lựa chọn công nghệ hay nhắc lại kỹ thuật BA cơ bản.

## 1. Phân loại đúng đối tượng trước khi vẽ luồng

### 1.1. Bốn đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong bài toán | Ảnh hưởng đến luồng riêng |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người mua với người bán, gồm các dòng hàng | Quyết định có được giao một phần, giá trị phải thu và cách phân bổ khoản trả trước |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và bàn giao | Là đối tượng cần phân loại dễ vỡ, kiểm tra bao bì, ghi nhận tình trạng và xác định bên đang giữ |
| Vận đơn | Hồ sơ vận chuyển có mã theo dõi, gắn với một hoặc nhiều kiện theo mô hình của doanh nghiệp | Chứa cam kết dịch vụ, tuyến, danh sách kiện và tổng hợp tiến độ vận chuyển |
| Lần giao | Một lần nhân viên thực hiện việc giao cho người nhận | Có kết quả riêng theo từng kiện, bằng chứng giao hàng và khoản thực thu; giao lại phải có mã lần giao mới |

Không mặc định một đơn hàng bằng một vận đơn, một vận đơn bằng một kiện hoặc một kiện chỉ có một lần giao. Khi khảo sát, phải xác nhận quan hệ thực tế của doanh nghiệp. Trong ví dụ của bài, một đơn hàng có một vận đơn gồm hai kiện; một lần giao có thể kết thúc thành công cho một kiện và chưa thành công cho kiện còn lại.

“Đã giao đơn hàng” là kết quả tổng hợp. Nó không được dùng để suy ra rằng mọi kiện đã có bằng chứng giao hàng hợp lệ. Tương tự, hoàn thành giao nhận vật lý không đồng nghĩa với đã đối soát xong tiền thu hộ.

### 1.2. Hàng dễ vỡ và hàng giá trị cao là hai thuộc tính độc lập

- **Dễ vỡ:** có nguy cơ hư hại do tác động cơ học trong điều kiện xử lý thông thường. Cần kiểm soát bao bì, cách xếp dỡ, công đoạn chia chọn và tình trạng tại bàn giao.
- **Giá trị cao:** thuộc nhóm cần kiểm soát trách nhiệm, người được phép tiếp nhận và bằng chứng theo chính sách giá trị của doanh nghiệp. Căn cứ có thể là giá trị khai báo đã được xác nhận và danh mục hàng của dịch vụ.
- **Đồng thời dễ vỡ và giá trị cao:** phải thỏa cả hai tập yêu cầu. Không chọn một nhãn để thay thế nhãn còn lại.

Một kiện có COD bằng 0 vẫn có thể là hàng giá trị cao vì đã trả trước. Một kiện có COD cao chưa chắc có giá trị hàng hóa tương ứng nếu số tiền đó chứa khoản khác theo hợp đồng. Phải tách riêng:

| Giá trị | Câu hỏi mà nó trả lời |
|---|---|
| Giá trị hàng/giá trị khai báo theo hồ sơ | Hàng nào thuộc chính sách kiểm soát giá trị? |
| COD dự kiến của kiện | Cần thu bao nhiêu khi giao thành công theo phương án đã thống nhất? |
| Phí dịch vụ | Người nào trả phí vận chuyển, đóng gói hoặc dịch vụ bổ sung? |
| Số tiền thực thu và đã bàn giao | Tiền đang được ai giữ, đã khớp với nghĩa vụ chưa? |

Ngưỡng giá trị cao cần được xác định rõ áp dụng theo kiện, vận đơn hay đơn hàng; dùng nguồn giá trị nào; tại thời điểm nào; theo phiên bản chính sách nào. Không để nhân viên tự hiểu từ một con số trên màn hình. Việc chấp nhận vận chuyển cũng không tự chứng minh rằng đã có bảo hiểm hoặc mọi tổn thất đều được bồi thường theo giá trị khai báo.

## 2. Từ khai báo đến quyết định tiếp nhận

### 2.1. Điểm quyết định phải nằm trước công đoạn gây rủi ro

Luồng riêng bắt đầu từ lúc tiếp nhận thông tin, không phải khi phát hiện kiện hỏng. Cần làm rõ ít nhất ba cổng:

1. **Trước khi nhận hàng:** dịch vụ và tuyến dự kiến có nhận loại hàng này không; điểm nhận và các điểm chuyển tiếp có đủ khả năng xử lý không?
2. **Trước khi nhập luồng khai thác:** kiểm tra thực tế có khớp khai báo; bao bì và nhãn có đáp ứng yêu cầu đã thống nhất không?
3. **Trước mỗi bàn giao quan trọng:** kiện có được phép rời khu vực hiện tại; bên nhận có đúng vai trò và đủ điều kiện tiếp nhận không?

Nếu thông tin thiếu hoặc có mâu thuẫn, kết quả phải là “chờ làm rõ/chờ xử lý”, không tự mặc định luồng thường. Nếu tuyến hoặc điểm nhận không đủ năng lực, phải giữ tại điểm được phép và chuyển người có thẩm quyền quyết định đổi phương án hoặc từ chối tiếp nhận. Không chuyển tiếp rồi mới bổ sung phê duyệt sau.

### 2.2. Bảng quyết định phân luồng minh họa

Giả sử doanh nghiệp có chính sách nội bộ: một kiện có giá trị khai báo đã xác nhận từ 3.000.000 đồng trở lên thuộc nhóm giá trị cao. Ngưỡng này chỉ dùng trong bài. Điều kiện dễ vỡ được xác định riêng theo loại hàng và kết quả kiểm tra tiếp nhận.

| Dễ vỡ? | Giá trị cao? | Bao bì đạt? | Tuyến/điểm xử lý đủ năng lực? | Quyết định |
|---|---|---|---|---|
| Không | Không | Có | Có | Luồng thông thường của dịch vụ |
| Có | Không | Có | Có | Luồng bảo vệ hàng dễ vỡ |
| Không | Có | Có | Có | Luồng kiểm soát hàng giá trị cao |
| Có | Có | Có | Có | Luồng kết hợp, áp dụng đủ yêu cầu của hai nhóm |
| Bất kỳ | Bất kỳ | Không | Bất kỳ | Chờ khắc phục bao bì hoặc xử lý theo thỏa thuận; chưa đưa vào chia chọn |
| Bất kỳ | Bất kỳ | Có | Không/chưa rõ | Chờ xác nhận phương án, không tự chuyển sang tuyến thường |
| Chưa rõ | Chưa rõ | Chưa rõ | Chưa rõ | Bổ sung dữ liệu và xác minh; chưa được coi là đã đủ điều kiện |

Đây là bảng quyết định nghiệp vụ, không phải hướng dẫn quy định một vật liệu đóng gói cụ thể cho mọi loại hàng. Tiêu chí bao bì cần được đội vận hành xác nhận theo loại hàng và dịch vụ đã cung cấp.

### 2.3. Dữ liệu tối thiểu cần mang theo kiện

- Mã kiện, liên kết tới vận đơn và dòng hàng liên quan; số lượng kiện dự kiến và thực nhận.
- Loại hàng và hai cờ phân loại độc lập: dễ vỡ, giá trị cao; nguồn khai báo và người xác nhận.
- Giá trị dùng để phân loại, đơn vị tiền và phiên bản chính sách áp dụng; giới hạn quyền xem thông tin giá trị theo vai trò.
- Tình trạng bao bì lúc nhận, kết quả kiểm tra, bằng chứng phù hợp và yêu cầu xử lý đã được duyệt.
- Điểm giữ hàng hiện tại, bên đang chịu trách nhiệm, điểm nhận tiếp theo và tình trạng chấp nhận bàn giao.
- Điều kiện giao một phần, COD đã phân bổ theo kiện và cách xử lý nếu người nhận từ chối một kiện.
- Mã ngoại lệ đang mở, người được giao xử lý và điều kiện giải phóng khỏi trạng thái giữ.

Nhãn trên kiện giúp nhận biết ngoài hiện trường, nhưng không thay được hồ sơ và quy tắc điều phối. Nếu nhãn không khớp dữ liệu, cần ghi nhận mâu thuẫn và xác minh trước khi tiếp tục. Khi đóng lại hoặc đổi mã kiện, phải giữ được liên kết cũ mới và trách nhiệm kiểm kê; không làm mất dấu các bằng chứng đã có.

## 3. Thiết kế luồng xuyên suốt kho, trung chuyển và giao nhận

### 3.1. Giữ luồng chung, thêm cổng và nhánh có mục đích

Không nhất thiết tạo hai quy trình hoàn toàn tách biệt. Có thể giữ các mốc chung và bổ sung kiểm tra, khu vực, người chịu trách nhiệm tại những điểm rủi ro.

```mermaid
flowchart TD
    A["Khai báo hàng và yêu cầu dịch vụ"] --> B{"Tuyến và điểm xử lý đủ năng lực?"}
    B -->|Chưa rõ hoặc không| C["Giữ tại điểm được phép; xin quyết định phương án"]
    C -->|Phương án mới đã duyệt| B
    C -->|Không tiếp nhận| X["Kết thúc tiếp nhận theo thỏa thuận"]
    B -->|Có| D["Nhận kiện; kiểm tra bao bì và phân loại"]
    D --> E{"Đủ điều kiện nhập luồng?"}
    E -->|Không| F["Giữ xử lý; ghi lý do và người phụ trách"]
    F -->|Khắc phục được duyệt| D
    E -->|Có| G["Lưu kho và chia chọn theo yêu cầu của kiện"]
    G --> H["Bàn giao xuất kho và vận chuyển"]
    H --> I{"Điểm đến chấp nhận kiện và tình trạng?"}
    I -->|Có sai lệch| J["Giữ kiểm tra; mở hồ sơ sai lệch"]
    I -->|Đủ điều kiện| K["Chuẩn bị giao; bàn giao nhân viên được phân công"]
    K --> L{"Kết quả lần giao theo từng kiện"}
    L -->|Thành công, đủ bằng chứng| M["Chấp nhận POD; ghi COD thực thu nếu có"]
    L -->|Chưa giao hoặc từ chối| N["Ghi lý do; bàn giao nhận lại theo quy trình"]
    N --> J
    J -->|Giải phóng giữ và duyệt giao lại| K
    J -->|Có chỉ dẫn hoàn hợp lệ| P["Theo dõi chiều hoàn đến xác nhận nhận cuối"]
    M --> Q["Đối soát chứng từ, trách nhiệm và tiền"]
    P --> Q
```

Mỗi nhánh “giữ xử lý” phải có đầu ra cụ thể. Ví dụ: bổ sung bằng chứng, kiểm tra lại bao bì sau khi khắc phục, xác nhận người có quyền nhận hàng, hoặc phê duyệt phương án giao lại. Không dùng một trạng thái “ngoại lệ” kéo dài mà không xác định ai phải làm gì tiếp theo.

### 3.2. Ma trận khác biệt theo chặng

| Chặng | Bổ sung cho hàng dễ vỡ | Bổ sung cho hàng giá trị cao | Bằng chứng cần nối với hồ sơ |
|---|---|---|---|
| Tiếp nhận | Kiểm tra dấu hiệu bất thường bên ngoài và bao bì theo tiêu chí dịch vụ | Xác nhận cơ sở phân loại và thẩm quyền tiếp nhận | Biên nhận, kết quả kiểm tra, mã người/điểm tiếp nhận |
| Lưu kho | Bố trí vị trí và cách lưu phù hợp hướng dẫn xử lý | Bố trí khu vực và quyền tiếp cận theo quy định nội bộ | Sự kiện nhập vị trí, chuyển vị trí, người xác nhận |
| Chia chọn | Chỉ đưa qua công đoạn được phép với loại kiện; tránh xử lý trái nhãn | Giữ truy vết qua công đoạn và người chịu trách nhiệm | Quét mã kiện tại công đoạn, lý do đổi tuyến nếu có |
| Xuất kho | Kiểm tra bao bì trước khi đưa lên phương tiện | Xác nhận người giao, người nhận và bảng kê được duyệt | Bảng kê có danh sách kiện, tình trạng và xác nhận hai phía |
| Nhập trung chuyển | So khớp kiện thực nhận với bảng kê, ghi nhận bất thường | Xác nhận tiếp nhận trách nhiệm, không chỉ nhận tổng số | Danh sách đủ/thiếu/thừa theo mã kiện và hồ sơ sai lệch |
| Chuẩn bị giao | Kiểm tra còn đủ điều kiện đưa đi giao | Giao đúng nhân viên được phân công, kiểm tra hồ sơ giao | Bảng kê giao, danh sách kiện, COD theo kiện |
| Tại người nhận | Ghi nhận tình trạng và kết quả nhận/từ chối theo quy trình | Xác minh người được nhận theo phương thức đã thỏa thuận | POD theo kiện và lần giao, thông tin thu tiền nếu có |
| Giao lại/hoàn | Kiểm tra lại trước khi tái nhập luồng | Duy trì chuỗi trách nhiệm cả chiều hoàn | Quyết định xử lý, quét nhận lại, tình trạng và người nhận bàn giao |

Với kiện thuộc cả hai nhóm, mọi cổng bắt buộc của hai cột đều có hiệu lực. Nếu các yêu cầu xung đột với khả năng tuyến, phải giải quyết trước khi điều phối. Không cho một nhãn “ưu tiên” bỏ qua kiểm tra bao bì hoặc xác nhận người nhận.

### 3.3. Phân biệt quét di chuyển và chấp nhận trách nhiệm

Một lần quét “đã xếp xe” có thể chứng minh công đoạn xuất hàng nhưng chưa đủ chứng minh điểm đến đã nhận đủ, đúng và nguyên trạng. Cần mô tả rõ:

- Ai đang giữ kiện trong giai đoạn vận chuyển và ai chịu trách nhiệm xử lý ngoại lệ tại giai đoạn đó?
- Sự kiện nào là đề nghị bàn giao, sự kiện nào là bên nhận chấp nhận?
- Bên nhận xác nhận từng kiện hay xác nhận bảng kê có danh sách kiện chi tiết?
- Nếu chỉ nhận một phần bảng kê, kiện nào đã chuyển trách nhiệm, kiện nào vẫn chưa được xác nhận?
- Tình trạng bên ngoài thay đổi được ghi ở đâu, và người có quyền quyết định tiếp tục là ai?

Không suy ra bên nào có lỗi chỉ vì người đó là người quét cuối. Nhật ký cho biết điểm đã có bằng chứng và khoảng trống cần điều tra; kết luận trách nhiệm tổn thất cần quy trình xem xét riêng.

## 4. Đặc tả trạng thái và sự kiện để chịu được dữ liệu thực tế

### 4.1. Không ép mọi ý nghĩa vào một trạng thái duy nhất

Một kiện có thể đã về kho đích nhưng đang bị giữ kiểm tra; một kiện khác đã giao thành công nhưng tiền COD chưa khớp. Cần phân biệt ít nhất các chiều sau, dù giao diện có thể tổng hợp thành nhãn dễ đọc:

| Chiều theo dõi | Ví dụ giá trị | Điều kiện chuyển tiêu biểu |
|---|---|---|
| Tiến trình vật lý | Đã nhận, đang trung chuyển, tại kho đích, đang đi giao, đã giao, đã nhận hoàn | Có sự kiện thực hiện hợp lệ theo tuyến và đối tượng |
| Điều kiện xử lý | Đủ điều kiện, giữ kiểm tra, chờ khắc phục, được phép tiếp tục | Có kết quả kiểm tra hoặc quyết định xử lý hợp lệ |
| Bàn giao trách nhiệm | Chờ bên nhận xác nhận, đã chấp nhận, có sai lệch | Danh sách kiện và xác nhận các bên đáp ứng quy tắc |
| Kết quả lần giao | Chưa thực hiện, thành công, không thành công, kết quả hỗn hợp | Có kết quả theo từng kiện, lý do và bằng chứng bắt buộc |
| Đối soát COD | Chưa phát sinh phải thu, đã thu chờ nộp, đã nộp chờ khớp, khớp, lệch | Dựa trên giao nhận tiền và bảng kê, không chỉ dựa trên POD |

“Đã nhận hoàn” chỉ được ghi khi có bằng chứng bên có thẩm quyền nhận lại kiện ở điểm kết thúc chiều hoàn. Quyết định cho hoàn hoặc việc xuất hoàn chưa phải hoàn tất hoàn hàng.

### 4.2. Hợp đồng dữ liệu của một sự kiện quét mã

Một bản ghi phục vụ truy vết nên có các trường nghiệp vụ tương đương:

```text
event_id             Mã sự kiện không đổi khi gửi lại
parcel_id            Kiện bị tác động
waybill_id           Vận đơn liên quan tại thời điểm phát sinh
operation_type       Nhập kho / xuất kho / nhận bàn giao / kết quả giao
transfer_id          Mã bàn giao nếu có
attempt_id           Mã lần giao nếu có
occurred_at          Thời điểm thực hiện tại hiện trường
received_at          Thời điểm hệ thống nhận dữ liệu
site_or_route        Điểm khai thác hoặc tuyến
actor_role           Vai trò thực hiện, kèm định danh theo phân quyền
source_reference     Thiết bị/phiếu/bảng kê làm nguồn đối chiếu
condition_result     Kết quả kiểm tra hoặc mã bất thường
proof_reference      Liên kết bằng chứng phù hợp
processing_result    Đã chấp nhận / trùng / chờ đối chiếu / bị từ chối
```

Đây là dữ liệu nghiệp vụ cần thống nhất, không phải yêu cầu thiết kế một nền tảng kỹ thuật cụ thể. Tác động cần quan sát được tại kho là nhân viên có biết kiện đã được ghi nhận chính thức hay còn đang chờ, và có thể tiếp tục công đoạn nào.

### 4.3. Quy tắc chống quét trùng

Gửi lại cùng `event_id` sau mất kết nối không tạo thêm lần chuyển trạng thái, thêm POD hoặc thêm tiền thu. Hệ thống vẫn có thể ghi nhận số lần truyền để hỗ trợ kiểm tra, nhưng chỉ có một tác động nghiệp vụ.

Nếu hai máy tạo hai mã sự kiện khác nhau cho cùng một bàn giao, chỉ so `event_id` là chưa đủ. Phải đối chiếu thêm kiện, loại nghiệp vụ, mã bàn giao/lần giao và bên thực hiện. Không tự xóa vì hai bản ghi gần nhau về thời gian: chúng có thể là hai hành động thật hoặc hai lần kiểm tra hợp lệ. Trường hợp chưa xác định được được đưa vào danh sách chờ xác minh, không cộng đôi kết quả.

### 4.4. Quy tắc với cập nhật sai thứ tự

Không dùng thứ tự dữ liệu đến máy chủ làm thứ tự duy nhất của hành trình. Một bản quét nhập kho có thể đến sau bản quét xuất kho vì thiết bị mất kết nối. Tuy nhiên, cũng không được tin tuyệt đối vào đồng hồ thiết bị.

- Giữ cả thời điểm thực hiện và thời điểm nhận dữ liệu.
- Đối chiếu mã bàn giao, tuyến, người thực hiện và bằng chứng liên quan để xác lập quan hệ trước sau.
- Sự kiện chưa đủ điều kiện tiền nhiệm ở trạng thái chờ đối chiếu, có lý do và người xử lý; không âm thầm bỏ mất.
- Khi đủ căn cứ, bổ sung sự kiện vào lịch sử đúng vị trí và tính lại trạng thái tổng hợp theo quy tắc đã duyệt.
- Sự kiện cũ được bổ sung không làm kiện “quay lại kho” nếu đã có kết quả giao hợp lệ phía sau.
- Mâu thuẫn không giải được bằng chứng phải được xử lý như ngoại lệ, không tự sửa thời gian cho khớp.

### 4.5. Mất kết nối phải có phương án vận hành được phê duyệt

Cần quyết định theo từng công đoạn liệu có được tiếp tục khi mất kết nối hay phải dừng ở điểm giữ. Quyền ghi nhận offline không tự tạo quyền tiếp nhận, quyền giao hàng hoặc quyền bỏ qua cổng kiểm soát hàng giá trị cao.

Nếu công đoạn cho phép offline, phải xác định nguồn danh sách kiện đã được phê duyệt, cách xác nhận tại chỗ, cách lưu bằng chứng tạm, thời hạn chuyển dữ liệu và nơi xử lý sự kiện bị từ chối sau đồng bộ. Nhân viên phải thấy rõ “đã ghi tại thiết bị, chờ xác nhận” khác với “đã chấp nhận vào hồ sơ”. Nếu không bảo đảm điều kiện bắt buộc, dùng phương án dừng/giữ và liên hệ đầu mối theo quy trình nội bộ.

## 5. Giao một phần, POD và tiền thu hộ

### 5.1. POD phải trả lời được đã giao kiện nào

POD là bằng chứng giao hàng. Tùy dịch vụ, bộ bằng chứng có thể gồm xác nhận người nhận, thời điểm, kết quả từng kiện và chứng từ điện tử được chấp nhận. BA cần xác nhận bộ nào bắt buộc cho hàng dễ vỡ, bộ nào bổ sung cho hàng giá trị cao, ai được xem và thời gian lưu theo chính sách áp dụng.

Một ảnh kiện trước cửa không mặc nhiên chứng minh người nhận đã nhận. Một chữ ký gắn với vận đơn cũng không đủ để suy ra tất cả kiện đã được giao nếu biên nhận không thể hiện danh sách thực nhận. Bằng chứng phải gắn đúng mã kiện và lần giao; thiếu thành phần bắt buộc thì kết quả cần chờ hoàn thiện/xử lý theo chính sách, chưa tự chuyển thành công.

Chỉ thu thập thông tin người nhận và hình ảnh cần thiết theo quy trình được phép. Tránh đưa giá trị hàng hoặc thông tin cá nhân không cần thiết lên nhãn công khai và màn hình của vai trò không liên quan.

### 5.2. Quy tắc giao một phần cần có trước khi ra tuyến

Cần xác nhận cùng người gửi hoặc chủ sở hữu đơn hàng theo thỏa thuận dịch vụ:

- Có được giao một phần hay phải giao đủ bộ?
- Phân tách được theo kiện nguyên vẹn hay được mở kiện theo quy trình riêng? Không tự cho phép mở kiện chỉ vì người nhận muốn lấy một món.
- Mỗi kiện gắn những dòng hàng và nghĩa vụ thu nào?
- Phí vận chuyển và phí dịch vụ có thay đổi khi giao thiếu hoặc giao lại không, ai xác nhận?
- Kiện không giao được sẽ về điểm nào, ai nhận và ai quyết định giao lại/hoàn?

Nếu không cho giao một phần, một kiện không đủ điều kiện có thể làm cả lượt giao phải dừng theo chính sách đã thống nhất. Nếu cho giao một phần, kết quả phải lưu riêng: kiện A thành công, kiện B bị từ chối/chưa giao. Đơn hàng và vận đơn hiển thị giao một phần, không đóng toàn bộ.

### 5.3. COD phải khớp với kết quả giao thực tế

Không chia COD theo số kiện, trọng lượng hoặc giá trị hàng nếu chưa có quy tắc phân bổ được xác nhận. Các khoản trả trước, giảm giá và phí có thể làm cách chia đó sai.

Với một kỳ đối soát:

```text
COD phải thu phát sinh = Tổng COD đã được chốt của các kiện giao thành công
Tiền đã thu           = Các khoản thu hợp lệ gắn với kiện/lần giao
Tiền đã bàn giao       = Các khoản có xác nhận bên nhận tiền
Chênh lệch thu         = Tiền đã thu - COD phải thu phát sinh
Chênh lệch bàn giao    = Tiền đã bàn giao - Tiền phải nộp theo quy định kỳ đó
```

Hai chênh lệch có ý nghĩa khác nhau. Thu thiếu của người nhận khác với đã thu đủ nhưng bàn giao thiếu. Khi so sánh phải cùng kỳ, cùng tiền tệ, cùng phạm vi và tách các khoản điều chỉnh được phê duyệt. Trong ví dụ tiếp theo không có phí hay điều chỉnh khấu trừ, toàn bộ tiền mặt đã thu phải nộp trong kỳ.

Lệch COD tạo hồ sơ đối soát, có người phụ trách và bằng chứng. Không đổi một kiện đã giao thật thành “chưa giao” để làm khớp tiền. Cũng không sửa giảm COD gốc hoặc tạo lần thu thứ hai chỉ vì bản ghi thu được gửi lại.

## 6. Sản phẩm mẫu: hai kiện thuộc hai luồng kiểm soát

### 6.1. Dữ kiện đã chốt

Đơn hàng **DH-3101**, vận đơn **VD-3101**, có đúng hai kiện. Người gửi đã cho phép giao riêng từng kiện nguyên vẹn. Giá trị và phần trả trước dưới đây đã được xác nhận theo từng kiện, không phải người học tự phân bổ.

| Kiện | Hàng bên trong | Giá trị khai báo | Trả trước phân bổ | COD khi giao thành công | Phân loại |
|---|---|---:|---:|---:|---|
| K-3101-A | Một bộ cốc gốm | 1.200.000 đ | 200.000 đ | 1.000.000 đ | Dễ vỡ |
| K-3101-B | Một tranh in trang trí đóng khung kính | 4.800.000 đ | 800.000 đ | 4.000.000 đ | Dễ vỡ và giá trị cao |
| Tổng | Hai kiện | 6.000.000 đ | 1.000.000 đ | 5.000.000 đ | Theo dõi riêng từng kiện |

Cả hai đã đạt kiểm tra bao bì tại kho đầu, tuyến và kho đích được phép xử lý cả hai loại. Mỗi bàn giao có danh sách kiện và xác nhận theo chính sách. Ca giao được phép ghi nhận offline trên tuyến đã được phê duyệt nếu đủ kiểm tra và xác nhận tại chỗ; dữ liệu offline vẫn phải được đối chiếu khi gửi về. Không có phí thu thêm hay khoản được trừ vào tiền phải nộp trong kỳ này.

### 6.2. Nhật ký cần đọc theo nghiệp vụ, không theo thứ tự nhận dữ liệu

Các mốc sau cùng một ngày. Những bản ghi liên quan K-3101-B có đủ hồ sơ xác nhận tại chỗ, nhưng thiết bị ở kho đích mất kết nối nên một số bản ghi được gửi chậm.

| Sự kiện | Thời điểm thực hiện | Hệ thống nhận | Nội dung |
|---|---|---|---|
| E-A01 | 12:10 | 12:11 | Kho đích chấp nhận K-3101-A, kiểm tra ngoài đạt |
| E-B01 | 12:12 | 15:20 | Kho đích chấp nhận K-3101-B, kiểm tra ngoài đạt, ghi nhận offline |
| E-B02 | 13:00 | 15:10 | Bàn giao K-3101-B cho nhân viên giao theo bảng kê BG-31 đã duyệt |
| E-A02 | 13:05 | 13:06 | Bàn giao K-3101-A cho cùng tuyến giao theo bảng kê BG-31 |
| E-B03 | 13:50 | 15:11 | Lần giao LG-31: người nhận từ chối K-3101-B vì thấy bao bì móp, chưa nhận hàng, chưa thu tiền |
| E-A03 | 14:00 | 14:01 | LG-31: giao thành công K-3101-A, POD đủ; ghi nhận thu tiền mặt 1.000.000 đ qua giao dịch TH-31-A |
| E-A03 gửi lại | 14:00 | 14:02 | Cùng mã sự kiện và giao dịch TH-31-A, không phải lần giao hay lần thu mới |
| E-B04 | 16:00 | 16:01 | Kho đích nhận lại K-3101-B từ nhân viên giao, ghi nhận bao bì móp và giữ chờ kiểm tra |
| E-T01 | 17:00 | 17:01 | Khi đối soát TH-31-A, bên nhận tiền xác nhận tiền mặt thực nhận chỉ 980.000 đ |

Bằng chứng móp bao bì không đủ để kết luận tranh bên trong đã hỏng hoặc quy trách nhiệm ngay cho một bên. K-3101-B cần hồ sơ ngoại lệ, kiểm tra theo thẩm quyền và quyết định tiếp theo. Không tự mở kiện hoặc quyết định hoàn tiền thay cho quy trình đã thỏa thuận.

### 6.3. Kết quả đúng cần rút ra

**Tại 14:02:** K-3101-A chỉ có một kết quả giao thành công và một khoản thu 1.000.000 đồng. Việc gửi lại không làm thu tăng thành 2.000.000 đồng. Kiện B chưa có kết quả thành công, nên vận đơn chưa được đóng giao đủ.

**Tại 15:11:** dữ liệu E-B02 và E-B03 đã đến nhưng E-B01 chưa đến. Phải hiển thị chúng là chờ đối chiếu chuỗi nhập kho/bàn giao nếu quy tắc yêu cầu E-B01. Không tự giả lập quét nhập kho, không xóa hai sự kiện và không lấy trạng thái cuối cùng theo thời điểm nhận để kết luận hành trình hợp lệ.

**Sau 15:20:** khi E-B01 đến và được xác minh hợp lệ với hồ sơ liên quan, chuỗi B được xác lập theo thời điểm nghiệp vụ: nhận kho đích → bàn giao đi giao → giao không thành công. E-B01 là bổ sung lịch sử, không làm mất kết quả lần giao lúc 13:50.

**Sau 16:01:** vị trí và bên giữ B đã chuyển về kho đích theo xác nhận E-B04. Trạng thái điều kiện là giữ kiểm tra; kết quả LG-31 của B vẫn không thành công. Đây là nhận lại từ tuyến giao, chưa phải hoàn tất hoàn về người gửi. Muốn giao lại phải có quyết định giải phóng giữ và một lần giao mới; muốn hoàn phải có chỉ dẫn hợp lệ và theo dõi chiều hoàn.

**Sau 17:01:**

- K-3101-A: đã giao thành công, POD hợp lệ. COD phải thu phát sinh là 1.000.000 đồng, ghi nhận đã thu 1.000.000 đồng.
- K-3101-B: chưa giao, COD phải thu theo kết quả hiện tại bằng 0; 4.000.000 đồng vẫn là nghĩa vụ dự kiến nếu giao thành công sau này, không phải khoản đã phát sinh phải nộp kỳ này.
- Tổng COD phát sinh kỳ này: 1.000.000 đồng, không phải tổng COD dự kiến 5.000.000 đồng của cả vận đơn.
- Tiền thực nhận bàn giao: 980.000 đồng. Chênh lệch bàn giao = 980.000 − 1.000.000 = **−20.000 đồng**.
- Đơn hàng và vận đơn: giao một phần. Đối soát tiền: còn lệch. Hồ sơ giữ kiểm tra B và hồ sơ lệch tiền là hai việc riêng, đều chưa được đóng.

Cần đối chiếu chứng từ thu, người nộp, người nhận và thời điểm bàn giao để làm rõ 20.000 đồng. Không tự kết luận mất tiền, tự điều chỉnh khoản phải thu hoặc lấy giá trị kiện B bù vào chênh lệch.

### 6.4. Bảng kết quả và quyết định tác nghiệp hoàn chỉnh

Bảng dưới là đầu ra chốt tại sau 17:01, sau khi chuỗi sự kiện B đã được xác minh. Nó nối kết quả vận hành với hồ sơ còn mở, thay vì chỉ ghi một nhãn trạng thái cho cả VD-3101.

| Đối tượng | Trạng thái được chấp nhận | Căn cứ | Việc tiếp theo và bên phụ trách theo chức năng |
|---|---|---|---|
| K-3101-A / LG-31 | Đã giao; COD phát sinh và đã thu 1.000.000 đ, không có ngoại lệ hàng hóa được nêu | E-A03 và POD đủ; TH-31-A chỉ ghi nhận một lần | Bộ phận COD tiếp tục làm rõ khoản nộp; không mở lại kết quả giao vì lệch tiền |
| K-3101-B / LG-31 | Lần giao không thành công; kho đích đang giữ kiểm tra; COD phát sinh 0 đ | E-B01 → E-B02 → E-B03; E-B04 xác nhận nhận lại | Kho đích giữ kiện, đầu mối xử lý ngoại lệ xem xét bao bì và xin quyết định; chưa tự giao lại hoặc ghi hoàn tất hoàn |
| DH-3101 / VD-3101 | Giao một phần; COD dự kiến còn có thể phát sinh của B là 4.000.000 đ | A thành công, B chưa giao; người gửi đã cho giao riêng kiện | Điều phối theo dõi quyết định cho B, không đóng giao đủ toàn bộ vận đơn |
| Đối soát khoản thu TH-31-A trong kỳ | Phải nộp 1.000.000 đ; thực nhận 980.000 đ; lệch −20.000 đ | Khoản thu hợp lệ và xác nhận E-T01 | Bộ phận COD đối chiếu chứng từ với bên nộp/bên nhận; hồ sơ lệch chưa được đóng |

**Bốn lựa chọn thiết kế và lý do:**

1. **Phân loại hai cờ ở cấp kiện:** B vừa dễ vỡ vừa giá trị cao, nên cổng kiểm tra bao bì không bị thay bằng cổng xác nhận thẩm quyền. A vẫn có đầy đủ kiểm soát hàng dễ vỡ dù dưới ngưỡng giá trị.
2. **Tách sự kiện với trạng thái tổng hợp:** E-B01 đến muộn được bổ sung đúng chuỗi đã xác minh, không làm B mất kết quả LG-31. Sự kiện chờ phải có người xử lý; không tự tạo bản quét còn thiếu.
3. **Tách kết quả giao với dòng tiền:** A được giữ kết quả giao hợp lệ trong khi bảng kê lệch −20.000 đ còn mở. COD dự kiến 4.000.000 đ của B không được ghi thành tiền thiếu nộp hoặc bù cho A.
4. **Giải phóng giữ là quyết định có bằng chứng:** nếu B được duyệt giao lại, phải kiểm tra đạt, có quyết định của người có thẩm quyền, xác nhận lại điều kiện giao và bàn giao đúng người; kết quả tiếp theo thuộc một lần giao mới, không sửa LG-31.

**Nhánh ngoại lệ và giới hạn kết luận:** tình trạng móp bao bì chỉ mở yêu cầu kiểm tra, chưa chứng minh tranh hỏng hoặc ai gây ra. Hồ sơ xem xét dùng biên nhận/hình ảnh tình trạng ngoài tại các mốc, bảng kê giao/nhận có danh sách kiện và xác nhận, nhật ký di chuyển và bằng chứng người nhận từ chối. Khoảng trống bằng chứng phải được ghi rõ; chỉ thu thập dữ liệu liên quan theo quyền truy cập, không quy lỗi từ người quét cuối. Không tự đặt thêm chính sách hai người giám sát mọi thao tác hoặc một loại phương tiện riêng khi dữ kiện không yêu cầu.

## 7. Chuyển các điểm quyết định thành tiêu chí nghiệm thu

Tiêu chí phải thể hiện được tác động tại kho, ở lần giao và trong bảng kê COD. Ví dụ dưới đây dùng chính sách của tình huống, không áp dụng ngầm cho mọi dịch vụ.

| Mã | Điều kiện và hành động | Kết quả quan sát được |
|---|---|---|
| AC-01 | Tiếp nhận kiện đồng thời dễ vỡ và giá trị cao | Hồ sơ kiện có cả hai thuộc tính, tuyến được kiểm tra với cả hai nhóm; không mất một cờ khi gắn cờ kia |
| AC-02 | Kiện dễ vỡ chưa đạt kiểm tra bao bì, nhân viên yêu cầu nhập chia chọn | Công đoạn bị giữ theo quy tắc; có lý do, bên xử lý và điều kiện kiểm tra lại; không phát sinh bản ghi “đủ điều kiện” tự động |
| AC-03 | Điểm trung chuyển không xác nhận được năng lực xử lý loại kiện | Chưa xuất theo phương án đó; hồ sơ chờ xác nhận/đổi phương án có người quyết định |
| AC-04 | Bảng kê có hai kiện nhưng bên nhận chỉ xác nhận một kiện | Chỉ kiện được xác nhận mới hoàn tất bàn giao; kiện còn lại có sai lệch và bên chịu trách nhiệm theo giai đoạn vẫn truy được |
| AC-05 | Cùng E-A03 và TH-31-A được gửi hai lần | Một kết quả giao, một POD và một khoản thu 1.000.000 đ; bản gửi lại không thay đổi tổng tiền |
| AC-06 | Hai thiết bị tạo mã khác nhau cho cùng một lần xác nhận bàn giao | Phát hiện xung đột theo mã bàn giao và kiện; chưa tạo hai lần chuyển trách nhiệm; hồ sơ giữ đủ hai nguồn để xác minh |
| AC-07 | E-B02/E-B03 đến trước E-B01 | Không tự sinh dữ liệu thiếu; bản ghi có trạng thái chờ và lý do. Khi E-B01 hợp lệ đến, lịch sử được nối đúng mà không lùi mất kết quả lần giao |
| AC-08 | Thiết bị mất kết nối tại công đoạn không được phép offline | Không cho coi là đã hoàn tất cổng bắt buộc; hướng nhân viên về phương án giữ và đầu mối xử lý đã quy định |
| AC-09 | A giao thành công, B bị từ chối; cho phép giao riêng kiện | Lưu kết quả theo từng kiện; vận đơn giao một phần; COD phát sinh chỉ 1.000.000 đ |
| AC-10 | Người thao tác chọn thành công cho B nhưng thiếu bằng chứng bắt buộc | Chưa chấp nhận kết quả thành công chính thức; có lý do thiếu và cách chuyển xử lý, không đóng vận đơn |
| AC-11 | Nhận E-T01 với tiền thực nhận 980.000 đ | Tạo chênh lệch −20.000 đ trong đối soát; không sửa POD của A, không đổi COD gốc, không gán lỗi tự động |
| AC-12 | Kho đích đã nhận lại B sau lần giao không thành công | B ở kho đích và bị giữ kiểm tra; chưa ghi hoàn về người gửi. Chỉ có thể giải phóng giữ bằng quyết định hợp lệ |
| AC-13 | Sau xử lý, B được duyệt giao lại | Tạo lần giao mới, giữ lịch sử LG-31; không sửa LG-31 từ thất bại thành thành công để thay cho lần giao mới |
| AC-14 | Có người yêu cầu sửa một kết quả kiểm tra đã xác nhận | Lưu bản điều chỉnh, lý do, người có quyền và liên kết bản cũ; không mất lịch sử làm căn cứ bàn giao |

Các kiểm thử này phải được đối chiếu cả trên màn hình tác nghiệp lẫn nhật ký và bảng kê. Nếu màn hình chỉ báo “thành công” nhưng không tìm được kiện, lần giao và bằng chứng tương ứng, việc nghiệm thu chưa chứng minh được luồng thực tế.

## 8. Chốt phạm vi nghiệp vụ trước khi triển khai

Trước khi chốt luồng, cần thống nhất với các bên trực tiếp vận hành, không chỉ với người đặt yêu cầu:

- **Tiếp nhận và chủ dịch vụ:** tiêu chí phân loại, nguồn giá trị, trường hợp không nhận, người quyết định khi khai báo khác thực tế.
- **Kho và điều phối:** công đoạn được phép, điểm giữ, điều kiện bàn giao, xử lý lệch bảng kê và năng lực của mọi điểm trên tuyến kể cả chiều hoàn.
- **Đội giao nhận:** điều kiện nhận tuyến, quy tắc giao một phần, bộ POD, nhận lại kiện chưa giao, phương án offline và quyền hạn khi phát hiện bất thường.
- **Bộ phận tiền thu hộ:** COD theo kiện/lần giao, xác nhận tiền thực nhận, kỳ nộp, cách treo lệch và quy trình điều chỉnh có dấu vết.
- **Xử lý khiếu nại và người quản lý dữ liệu:** bằng chứng cần giữ, quyền xem, điều kiện điều tra và ai được đóng hồ sơ ngoại lệ.

Một bộ đầu ra đủ dùng cho bài toán này gồm bảng phân loại và quyết định tiếp nhận, luồng theo chặng, ma trận trách nhiệm bàn giao, quy tắc trạng thái/sự kiện, yêu cầu POD và COD, cùng tiêu chí nghiệm thu cho các ngoại lệ. Mỗi tài liệu phải thống nhất ở cấp kiện; nếu một nơi theo đơn hàng còn nơi khác theo vận đơn, cần chỉ rõ cách quy đổi và tổng hợp.

Có thể theo dõi hiệu quả bằng tỷ lệ bàn giao có đủ bằng chứng, tỷ lệ kiện bị giữ do sai phân loại/bao bì, thời gian chờ xử lý ngoại lệ, số sự kiện chờ đối chiếu quá hạn và tỷ lệ bảng kê COD bị lệch. Khi so sánh phải cùng loại kiện, tuyến, kỳ và cách tính. Không coi giảm thời gian xử lý là thành công nếu kết quả đạt được bằng cách bỏ cổng kiểm tra hoặc đóng sớm ngoại lệ.

**Điểm cần nhớ:** luồng riêng có giá trị khi trả lời được với từng kiện: được đi đâu, phải qua kiểm tra nào, ai đang chịu trách nhiệm, bằng chứng nào cho phép đi tiếp và điều kiện nào mới được đóng việc. Dễ vỡ và giá trị cao quyết định kiểm soát; quét mã cung cấp dấu vết; POD xác nhận kết quả giao; bảng kê COD xác nhận nghĩa vụ và dòng tiền. Bốn phần đó phải nối được với nhau nhưng không được thay thế cho nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn một nhãn “hàng đặc biệt” cho cả vận đơn | Không biết kiện nào cần cổng nào; B có thể mất yêu cầu dễ vỡ khi gắn nhãn giá trị cao | Sai: một cờ cho VD-3101 → Đúng: hai thuộc tính độc lập trên từng kiện, tổng hợp lên vận đơn chỉ để hiển thị |
| Dùng COD để xác định hàng giá trị cao | Hàng trả trước có COD 0 bị bỏ kiểm soát; thu hộ và giá trị hàng bị trộn | Dùng giá trị đã xác nhận và phiên bản chính sách; giữ COD, phí và giá trị khai báo thành các dữ liệu riêng |
| Coi nhãn “dễ vỡ” là đủ để đưa vào tuyến thường | Nhãn không chứng minh bao bì đạt hoặc điểm trung chuyển xử lý được | Chặn trước chia chọn nếu kiểm tra chưa đạt; chỉ giải phóng khi có kết quả kiểm tra lại và phương án tuyến hợp lệ |
| Quét xuất bảng kê là chuyển trách nhiệm cho cả hai kiện | Bên nhận có thể chưa xác nhận một kiện; khoảng trống trách nhiệm bị che | Gắn xác nhận từng mã kiện hoặc danh sách chi tiết; kiện chưa nhận có hồ sơ sai lệch và bên giữ theo giai đoạn |
| Gửi lại cùng kết quả giao làm phát sinh thêm khoản thu | Nhầm lần truyền dữ liệu với hành động thực tế, khiến COD tăng đôi | Giữ mã sự kiện và giao dịch không đổi khi gửi lại; hai mã khác nhau nghi cùng nghiệp vụ phải đối chiếu trước khi cộng thêm tác động |
| Lấy bản tin đến cuối làm trạng thái hiện tại | Sự kiện nhập kho gửi muộn có thể kéo lùi kiện đã đi giao; mất kết nối bị hiểu là thiếu hành động | Giữ cả hai thời điểm, kiểm tra quan hệ bàn giao và bằng chứng; nối lịch sử hợp lệ, không tự tạo bản quét tiền nhiệm |
| Một POD làm toàn bộ vận đơn thành công và phải nộp toàn bộ COD dự kiến | Bỏ mất kết quả theo kiện khi giao một phần; yêu cầu nộp cả tiền chưa phát sinh | Gắn POD với kiện/lần giao; chỉ cộng COD đã chốt của kiện giao thành công theo chính sách, giữ vận đơn giao một phần |
| Đánh dấu B đã hoàn hoặc sửa POD của A để đóng lệch tiền | Nhầm nhận lại ở kho đích với nhận hoàn cuối; trộn ngoại lệ hàng hóa và tiền | Giữ B chờ quyết định, theo dõi chiều hoàn nếu được duyệt; mở riêng lệch COD −20.000 đ, không sửa kết quả giao hợp lệ |

## Bài thực hành

Năm bài dưới đây độc lập với nhau và với DH-3101. Mỗi bài dùng chính sách giả định được nêu ngay trong đề; không cộng số tiền, sự kiện hay quyền offline giữa các bài. Chỉ xét đồ gốm và tranh trang trí thông thường, không nguy hại.

### Bài 1. Phân loại và gắn đúng đối tượng

**Đầu vào:** DH-T1 có VD-T1 gồm hai kiện nguyên vẹn. P-T1-A là bộ bát gốm, giá trị đã xác nhận 900.000 đ, trả trước 200.000 đ, COD 700.000 đ. P-T1-B là tranh trang trí đóng khung kính, giá trị 3.600.000 đ, đã trả trước đủ, COD 0 đ. Cả hai dễ vỡ, bao bì đạt và tuyến đủ năng lực. Chính sách phân loại giá trị cao từ 3.000.000 đ mỗi kiện; người gửi cho giao riêng kiện. LG-T1 mới là lần giao dự kiến, chưa thực hiện.

**Đầu ra:** lập hai dòng phân loại kiện, luồng kiểm soát và COD dự kiến; lập bảng ánh xạ bốn loại đối tượng vào mã tương ứng. Nêu có được dùng COD 0 để miễn kiểm soát giá trị cao hoặc ghi “đã giao” không, kèm lý do.

### Bài 2. Nhận một phần bảng kê và nghi trùng bàn giao

**Đầu vào:** BG-T2 liệt kê hai kiện gốm P-T2-X và P-T2-Y do bên vận chuyển đang giữ. Chính sách chuyển trách nhiệm cần bên nhận xác nhận từng kiện. E-T2-X1 đã được chấp nhận, chứng minh kho đích nhận X, bao bì đạt. Một máy khác gửi E-T2-X2 cũng ghi nhận X với cùng BG-T2 và cùng loại nhận bàn giao, nhưng chưa đủ căn cứ phân biệt bản ghi trùng với lần kiểm tra khác. Chưa có xác nhận nhận Y. Không có sự kiện giao người nhận hay thu tiền nào.

**Đầu ra:** lập bảng tác động được chấp nhận cho X, Y và cách xử lý X2; xác định ai đang giữ trách nhiệm đã được xác nhận. Viết hai tiêu chí nghiệm thu: không chuyển trách nhiệm hai lần cho X và không nhận khống Y.

### Bài 3. Dữ liệu offline đến sai thứ tự

**Đầu vào:** P-T3 là kiện gốm đã được chấp nhận dịch vụ. Công đoạn nhập kho và bàn giao đi giao trên tuyến này được phép offline nếu có danh sách, người được phân công và xác nhận tại chỗ; các điều kiện đó đều đủ. E-T3-01 nhập kho thực hiện 09:00, hệ thống nhận 10:30. E-T3-02 bàn giao đi giao thực hiện 09:20, hệ thống nhận 10:00. Để chấp nhận E-T3-02 chính thức, hệ thống cần nối được xác nhận nhập kho E-T3-01. Hồ sơ hai sự kiện khớp khi đối chiếu. Chưa có kết quả giao hay POD.

**Đầu ra:** mô tả trạng thái xử lý dữ liệu lúc 10:00 và 10:30; phân biệt điều đã thực hiện offline với điều hệ thống đã chấp nhận. Viết quy tắc nếu đồng hồ thiết bị mâu thuẫn với hồ sơ bàn giao thay vì tự sửa thời điểm cho thuận chuỗi.

### Bài 4. Giao một phần và lệch tiền nộp

**Đầu vào:** VD-T4 cho phép giao riêng hai kiện. LG-T4 giao thành công P-T4-A là bộ cốc gốm, POD đủ, COD đã chốt 600.000 đ và thu tiền mặt đủ qua TH-T4-A. P-T4-B là tranh đóng khung, COD dự kiến 2.400.000 đ, bị người nhận từ chối, chưa nhận hàng và chưa thu tiền. Thiết bị gửi lại đúng mã sự kiện giao A và TH-T4-A một lần nữa. Trong kỳ, bên nhận tiền xác nhận đã nhận 570.000 đ. Không có phí, điều chỉnh, khoản khấu trừ hay giao dịch khác; toàn bộ tiền mặt đã thu phải nộp kỳ này.

**Đầu ra:** lập bảng COD phát sinh từng kiện, tổng thu hợp lệ, chênh lệch thu và chênh lệch bàn giao theo công thức mục 5.3. Nêu trạng thái vận đơn, khoản dự kiến của B và hồ sơ nào còn mở; không đổi POD để cân tiền.

### Bài 5. Thiết kế giải phóng giữ và giao lại

**Đầu vào:** P-T5 là tranh trang trí đóng khung kính trị giá đã xác nhận 4.200.000 đ, trả trước đủ; chính sách phân loại từ 3.000.000 đ mỗi kiện. LG-T5-1 không giao được vì bao bì móp; người nhận chưa nhận kiện. Kho đích đã xác nhận nhận lại qua E-T5-R1 và đang giữ kiểm tra. Chưa có kiểm tra theo thẩm quyền hoặc quyết định giải phóng giữ. Chính sách yêu cầu kiểm tra đạt, người có thẩm quyền của dịch vụ duyệt, điều kiện người nhận được xác nhận lại và bàn giao cho nhân viên được phân công trước khi giao lại. Cổng giải phóng giữ không được phép offline.

**Đầu ra:** viết bốn tiêu chí Given–When–Then cho: giữ khi thiếu phê duyệt; xử lý mất kết nối ở cổng giải phóng; được giao lại sau khi đủ điều kiện với lần giao mới; tiếp tục giữ khi kết quả kiểm tra chưa đạt. Liệt kê ít nhất ba nhóm bằng chứng liên quan để xem xét bao bì móp và phân công chức năng giữ hàng, quyết định, điều phối. Không kết luận hàng bên trong hỏng hoặc quy lỗi từ người quét cuối.

## Đáp án gợi ý

<details>
<summary>Đáp án 5 bài thực hành</summary>

### Bài 1

| Kiện | Dễ vỡ | Giá trị cao | Luồng | COD dự kiến |
|---|---|---|---|---:|
| P-T1-A | Có | Không | Bảo vệ dễ vỡ | 700.000 đ |
| P-T1-B | Có | Có | Kết hợp đủ hai nhóm kiểm soát | 0 đ |

| Loại đối tượng | Mã trong đề | Vai trò |
|---|---|---|
| Đơn hàng | DH-T1 | Điều kiện giao riêng, các dòng hàng và khoản trả trước |
| Kiện hàng | P-T1-A, P-T1-B | Vật lý, phân loại, kiểm tra và bàn giao |
| Vận đơn | VD-T1 | Liên kết hai kiện và tổng hợp tiến độ vận chuyển |
| Lần giao | LG-T1 dự kiến | Chưa có kết quả thực hiện; sau này cần ghi kết quả theo từng kiện |

B vẫn thuộc kiểm soát giá trị cao vì tiêu chí là giá trị đã xác nhận, không phải số còn thu. Cả hai chưa được ghi đã giao vì đề chưa có hành động giao hoặc POD; trả trước chỉ giải thích COD bằng 0, không chứng minh giao nhận vật lý.

### Bài 2

| Đối tượng/bản ghi | Kết quả chấp nhận và việc xử lý |
|---|---|
| X / E-T2-X1 | Một lần nhận kho đích hợp lệ; kho đích là bên nhận trách nhiệm đã xác nhận |
| E-T2-X2 | Chờ đối chiếu, giữ nguồn dữ liệu và lý do; chưa tạo thêm chuyển trách nhiệm hoặc thêm số kiện |
| Y | Chưa có xác nhận của kho đích; vẫn truy bên vận chuyển theo giai đoạn, mở sai lệch thiếu xác nhận/thiếu kiện cần kiểm tra |

- **AC trùng:** Given X1 đã chấp nhận, When X2 cùng X/BG-T2 đến nhưng ý nghĩa chưa rõ, Then có một tác động nhận X, X2 chờ xác minh; nếu xác định chỉ là kiểm tra bổ sung thì gắn đúng nghiệp vụ, không cộng lần bàn giao.
- **AC nhận thiếu:** Given BG-T2 có X và Y, When kho chỉ xác nhận X, Then bảng kê có một kiện đã nhận và Y còn thiếu xác nhận, không đóng nhận đủ hai kiện.

Không suy từ số dòng quét ra số kiện thực nhận. Hai mã khác nhau chưa đủ kết luận có hai hành động; đồng thời thiếu quét Y cũng chưa chứng minh chắc chắn mất hàng, nên cần hồ sơ sai lệch thay vì tự quy lỗi.

### Bài 3

- **Lúc 10:00:** đã có bản ghi bàn giao offline nhưng E-T3-02 còn chờ nối tiền nhiệm trong hồ sơ hệ thống; hiển thị lý do chờ đối chiếu. Không giả lập nhập kho. Việc người tại chỗ được tiếp tục dựa trên phương án offline đã duyệt, không phải do hệ thống đã chấp nhận toàn chuỗi.
- **Lúc 10:30:** nhận và xác minh E-T3-01 với hồ sơ phù hợp, nối chuỗi nhập kho 09:00 → bàn giao đi giao 09:20 rồi chấp nhận các tác động hợp lệ. Trạng thái tiến trình là đã bàn giao đi giao, chưa phải đã giao thành công; bản tin nhập kho đến cuối không kéo kiện lùi về kho.
- **Nếu đồng hồ mâu thuẫn:** giữ nguyên thời điểm thực hiện/nhận, đối chiếu mã bàn giao, bên xác nhận và chứng từ. Chưa giải được thì giữ chờ và giao người có thẩm quyền xử lý; mọi điều chỉnh cần dấu vết. Không tự sửa giờ vì thứ tự hợp lý về hình thức chưa chứng minh được hành động thật.

### Bài 4

| Nội dung | Kết quả |
|---|---:|
| COD phát sinh A | 600.000 đ |
| COD phát sinh B | 0 đ |
| Tổng COD phát sinh | 600.000 đ |
| Tiền thu hợp lệ, không đếm bản gửi lại | 600.000 đ |
| Chênh lệch thu = thu − phải thu phát sinh | 0 đ |
| Tiền phải nộp trong kỳ | 600.000 đ |
| Tiền bàn giao có xác nhận | 570.000 đ |
| Chênh lệch bàn giao = đã bàn giao − phải nộp | −30.000 đ |

Vận đơn giao một phần; A đã giao và giữ POD hợp lệ, B chưa giao. 2.400.000 đ của B còn là COD dự kiến nếu giao thành công về sau, không là tiền thiếu nộp trong kỳ này. Mở hồ sơ đối soát thiếu 30.000 đ và theo dõi phương án cho kiện B chưa giao; không tự quy nguyên nhân thiếu tiền. Cùng mã sự kiện và giao dịch gửi lại chỉ có một tác động, nếu không sẽ làm sai cả tổng thu và tiền phải nộp.

### Bài 5

1. **Thiếu duyệt:** Given P-T5 đang giữ và chưa có quyết định giải phóng, When yêu cầu xuất đi giao, Then cổng không chấp nhận, lưu lý do và bên xử lý. COD 0 không miễn điều kiện vì giá trị hàng và rủi ro vật lý vẫn còn.
2. **Mất kết nối:** Given cổng giải phóng không được offline, When không kiểm chứng được phê duyệt do mất kết nối, Then tiếp tục giữ theo quy trình và chuyển đầu mối, không coi thao tác trên thiết bị là đã được duyệt.
3. **Đủ điều kiện:** Given kiểm tra đạt, người có thẩm quyền duyệt, đã xác nhận lại điều kiện người nhận và phân công người giao, When thực hiện bàn giao đi giao lại hợp lệ, Then tạo lần giao mới có mã riêng, giữ nguyên kết quả LG-T5-1 và gắn bằng chứng giải phóng. Lịch sử cũ cần giữ để truy được nguyên nhân giao lại.
4. **Kiểm tra chưa đạt:** Given kết quả kiểm tra chưa đạt dù đã có yêu cầu giao lại, When điều phối xin xuất kiện, Then kiện vẫn giữ, ghi hướng khắc phục/chờ quyết định và chưa tạo tác động xuất hợp lệ. Yêu cầu giao lại không thay được điều kiện an toàn xử lý.

Ba nhóm bằng chứng phù hợp: biên nhận và hình ảnh tình trạng ngoài tại các mốc; bảng kê/chấp nhận bàn giao theo mã kiện; nhật ký di chuyển cùng bằng chứng từ chối tại LG-T5-1. Chỉ thu thập nội dung liên quan được phép, đánh dấu mốc thiếu chứng cứ thay vì mặc định nguyên vẹn. Kho đích giữ và ghi nhận; người có thẩm quyền dịch vụ quyết định sau kiểm tra; điều phối chỉ lập phương án và bàn giao sau khi được giải phóng. Nhận lại ở kho đích chưa phải hoàn tất hoàn về người gửi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai thuộc tính “dễ vỡ” và “giá trị cao” phải độc lập thay vì chọn một nhãn ưu tiên?
2. Quét “đã xếp xe” khác với bên nhận chấp nhận trách nhiệm ở điểm nào?
3. Vì sao lưu cả thời điểm thực hiện và thời điểm nhận vẫn chưa đủ để tự quyết định thứ tự của mọi sự kiện?
4. POD hợp lệ chứng minh điều gì, và vì sao nó không tự chứng minh tiền COD đã nộp đủ?
5. Kiện về kho đích sau một lần giao không thành công khác gì với hoàn tất hoàn về người gửi?
6. Nếu dịch vụ không cho giao một phần nhưng một kiện thiếu bằng chứng bắt buộc tại lần giao, có được đánh dấu cả vận đơn thành công không?

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Một kiện có thể đồng thời chịu cả rủi ro hư hại và yêu cầu kiểm soát giá trị; chọn một nhãn sẽ làm mất cổng của nhóm kia. Phân loại theo từng kiện giúp áp dụng đủ điều kiện khi tách/chuyển kiện qua các điểm.
2. Quét xếp xe ghi công đoạn ở phía giao; bên nhận còn phải kiểm tra danh sách, tình trạng và xác nhận nhận theo quy tắc. Không thể dùng bằng chứng một phía để suy ra đã nhận đủ hoặc đã chuyển toàn bộ trách nhiệm.
3. Thời điểm nhận có thể muộn do offline, còn đồng hồ thiết bị có thể sai. Cần nối với mã bàn giao, quan hệ công đoạn, người xác nhận và chứng từ; xung đột chưa giải được phải chờ xử lý thay vì sắp xếp máy móc theo một cột thời gian.
4. POD chứng minh kết quả giao cho đúng kiện/lần giao khi đủ bộ bằng chứng đã thỏa thuận. Nộp COD là bàn giao tiền riêng cần số thực nhận và xác nhận trong kỳ, nên có thể giao đúng nhưng đối soát vẫn lệch.
5. Nhận lại tại kho đích chỉ đổi vị trí/bên giữ và tiếp tục xử lý lần giao thất bại. Hoàn tất hoàn đòi chỉ dẫn hợp lệ, chuỗi chiều hoàn và xác nhận nhận ở điểm cuối đã quy định; không được đóng sớm chỉ vì kiện đã rời tuyến giao.
6. Không. Phải xử lý theo điều kiện giao đủ bộ và nhánh thiếu bằng chứng đã thỏa thuận; không tự biến thành giao riêng hoặc thành công toàn bộ. Vẫn lưu đúng những hành động, kết quả thực tế theo kiện để không che mất sai lệch cần xử lý.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện liên kết đúng đơn hàng, vận đơn và các lần giao; dữ liệu không mặc định bốn đối tượng là một.
- [ ] Hai thuộc tính dễ vỡ/giá trị cao độc lập, có nguồn xác nhận và phiên bản chính sách; ca COD 0 vẫn được kiểm thử đúng.
- [ ] Bảng quyết định bao phủ bao bì chưa đạt, dữ liệu chưa rõ và tuyến/điểm xử lý chưa đủ năng lực, không tự rơi về luồng thường.
- [ ] Mỗi điểm giữ có lý do, người xử lý, bằng chứng và thẩm quyền giải phóng; chưa đủ điều kiện thì không xuất tiếp.
- [ ] Bàn giao có danh sách mã kiện và xác nhận bên nhận; nhận thiếu không đóng toàn bộ bảng kê, truy được bên giữ theo giai đoạn.
- [ ] Gửi lại cùng sự kiện/giao dịch không tăng tác động hoặc tiền; nghi trùng khác mã có kết quả đối chiếu riêng, không xóa nguồn.
- [ ] Sự kiện đến muộn nối được bằng chứng và không làm lùi mất kết quả mới; dữ liệu mâu thuẫn có trạng thái chờ và người xử lý.
- [ ] Quy tắc offline được duyệt theo từng công đoạn; màn hình phân biệt ghi tạm/chấp nhận, cổng không cho offline có phương án giữ.
- [ ] POD gắn kiện/lần giao; giao một phần tổng hợp đúng vận đơn và COD, đồng thời đã thử nhánh không cho giao riêng.
- [ ] Bảng kê tách COD dự kiến, phát sinh, thực thu và thực nộp; lệch tiền không làm sửa POD, có hồ sơ chưa khớp và người phụ trách.
- [ ] Giao lại dùng lần giao mới, chiều hoàn chỉ đóng khi xác nhận nhận cuối; ảnh và dữ liệu người nhận chỉ lưu/xem theo quyền cần thiết.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu yêu cầu và câu hỏi khảo sát, không biến chính sách minh họa thành quy định của hãng vận chuyển. Ngưỡng 3.000.000 đ, cách cho offline, phân bổ COD và tiêu chí nghiệm thu trong bài đều phải được doanh nghiệp phê duyệt trước khi áp dụng.

1. [GS1 — EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/): Tra cấu trúc sự kiện truy vết, thời điểm sự kiện và thời điểm ghi nhận, điểm đọc/địa điểm nghiệp vụ để rà dữ liệu qua các bàn giao. Đây là nguồn đối chiếu ngữ nghĩa, không yêu cầu triển khai EPCIS cho bài tập.
2. [DHL Express Vietnam — Guide to shipping delicate items from Vietnam](https://www.dhl.com/discover/en-vn/logistics-advice/import-export-advice/shipping-delicate-items): Tra riêng phần artwork và dishware để hình thành câu hỏi kiểm tra bao bì, điều kiện xử lý cho tranh trang trí và đồ gốm; không mở rộng sang các nhóm hàng ngoài phạm vi bài.
3. [FedEx Vietnam — How To Keep Your High-Value Shipments Safe And Secure](https://www.fedex.com/en-vn/business-insights/tech-innovation/how-to-ensure-safe-delivery-of-high-value-shipments.html): Tra các khía cạnh bảo vệ bao bì, theo dõi và phương án dự phòng cho hàng giá trị cao; chỉ phân tích tác động đến kiểm tra, giữ và điều phối, không mặc định phải mua một công nghệ cụ thể.
