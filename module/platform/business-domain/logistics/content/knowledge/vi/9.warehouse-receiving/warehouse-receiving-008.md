# Ghi nhận chủ sở hữu và điều kiện bảo quản khi nhập kho

> Hàng đã nằm trong kho chỉ chứng minh một vị trí và một phạm vi nhận giữ có căn cứ, không tự chứng minh kho là chủ sở hữu hoặc được phép xuất hàng cho bất kỳ khách nào. Mỗi kết quả nhập phải nối được phần hàng, chủ theo hồ sơ đã xác minh, điều kiện bảo quản được chấp thuận và trạng thái cho phép sử dụng; một mã hàng giống nhau không làm hàng của hai chủ trở thành một nguồn cấp chung.

## Mục tiêu học tập

- Phân biệt chủ theo hồ sơ, khách hợp đồng, bên nhận giữ và bên có quyền chỉ dẫn trên cùng một lần nhập.
- Lập hồ sơ lượng theo chủ, mã hàng, đơn vị, mức kiểm và bộ điều kiện có hiệu lực để ngăn cấp nhầm nguồn.
- Kiểm chứng sự khác nhau giữa điều kiện được yêu cầu, năng lực vị trí và bằng chứng đã thực hiện bảo quản.
- Xử lý chủ chưa rõ, chỉ dẫn thay đổi hoặc dữ liệu đến muộn mà không xóa lịch sử nhận giữ và cấp dùng.
- Đối chiếu lượng còn ở kho, hàng đã giao/đang hoàn và COD bằng các căn cứ riêng, không bù chéo quyền hàng với tiền.

Bài học tập trung vào kho logistics quản lý hàng cho nhiều bên. Mục đích là xây dựng hồ sơ nhập có thể dùng để bố trí hàng, chặn cấp nhầm chủ, theo dõi điều kiện và giải thích các thay đổi sau đó. Không suy quyền sở hữu pháp lý chỉ từ một nhãn kiện, hóa đơn hoặc trạng thái phần mềm; trường hợp tranh chấp phải chuyển người có thẩm quyền theo thỏa thuận và quy định áp dụng.

Các tên, mã, số lượng, thời điểm, điều kiện xếp và chính sách trong ví dụ là **dữ liệu giả định của kho học tập**. Ví dụ chỉ dùng vở giấy và túi vải thông thường, không nguy hiểm; các điều kiện minh họa không phải hướng dẫn bảo quản chung cho mọi sản phẩm.

## 1. Tách đúng các vai trò trước khi ghi một trường “chủ hàng”

Tại cửa nhận, một người có thể xuất trình danh sách của khách A, đi trên xe đối tác B, bàn giao cho kho C và yêu cầu xuất về sau cho người D. Không thể lấy tên người đưa chứng từ rồi điền đồng thời vào mọi vai trò.

| Vai trò cần phân biệt | Câu hỏi nghiệp vụ | Căn cứ cần giữ | Điều không được tự suy |
|---|---|---|---|
| Chủ sở hữu theo hồ sơ đã xác minh | Phần hàng đang được theo dõi thuộc chủ nào theo căn cứ đã được người có quyền chấp thuận? | Mã bên, chứng từ/căn cứ, phạm vi lượng và hiệu lực, người xác minh | Kho đang giữ hàng nên kho là chủ; bên trả phí luôn là chủ |
| Khách hàng hợp đồng dịch vụ kho | Bên nào thuê dịch vụ và chịu điều kiện thương mại đã thỏa thuận? | Hợp đồng dịch vụ, mã tài khoản, phạm vi phục vụ | Mọi hàng của tài khoản này đều có cùng chủ sở hữu |
| Người gửi hoặc bên giao thực tế | Ai đưa phần hàng đến và xác nhận nội dung bàn giao? | Vai trò, ủy quyền nếu có, biên bản và thời điểm | Có mặt tại cửa kho là có quyền chuyển chủ hoặc đổi điều kiện |
| Bên nhận giữ | Ai đã chấp nhận trách nhiệm giữ phần hàng, từ mốc nào? | Bằng chứng nhận đúng phạm vi, nơi nhận, bảo lưu | Nhận giữ đồng nghĩa mua hàng, đủ chất lượng hoặc cấp dùng được |
| Bên có quyền chỉ dẫn | Ai được yêu cầu xuất, chuyển vị trí, mở kiểm hay xử lý bất thường? | Quyền theo hành động, phần hàng và khoảng hiệu lực | Người liên hệ hoặc tài xế có toàn quyền định đoạt |
| Bên trả phí, bên hưởng COD | Nghĩa vụ tiền này ai trả, ai được hưởng? | Thỏa thuận phí/thu hộ và dòng tiền tương ứng | Bên hưởng COD của một đơn tự động là chủ của mọi hàng trong kho |

Ở đây, “chủ đã xác minh” là **kết quả quản lý dựa trên hồ sơ và thẩm quyền của quy trình**, không phải lời phân xử tranh chấp. Nếu tài liệu mâu thuẫn, hồ sơ phải chỉ rõ đang thiếu kết luận gì. Không dùng mã “khách vãng lai” hoặc mã kho làm chủ tạm chỉ để qua được màn hình.

Một trường hợp tham khảo thực tế là hàng ký gửi: tài liệu Dynamics 365 mô tả hàng thuộc nhà cung cấp nhưng nằm tại cơ sở của bên nhận, và phân biệt ghi nhận nhận vật lý với thay đổi chủ. Đây là ví dụ cho thấy hai nghiệp vụ có thể tách nhau, không phải quy tắc chuyển chủ áp dụng cho mọi hợp đồng logistics. [Microsoft Learn: Consignment](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/consignment).

### 1.1. Bốn đối tượng logistics vẫn phải có khóa riêng

- **Đơn hàng:** yêu cầu thương mại hoặc yêu cầu thực hiện, có thể gồm nhiều dòng và nhiều lần xuất.
- **Kiện hàng:** đơn vị vật lý được nhận, gắn nhãn, giữ hoặc bàn giao. Một kiện có thể chứa nhiều dòng hàng, nhưng không mặc định được mở kiểm toàn bộ.
- **Vận đơn:** phạm vi dịch vụ vận chuyển và các liên kết cần thiết với kiện. Một vận đơn không thay thế danh sách nội dung hoặc căn cứ chủ sở hữu.
- **Lần giao:** lượt thực hiện giao cuối cho phần hàng cụ thể. Kết quả một lần giao không xác nhận mọi kiện của đơn đã giao, cũng không tự đổi chủ của hàng còn trong kho.

Trong kho lưu hàng theo sản phẩm, còn cần khóa cho dòng nhận, mã hàng, lô hoặc sê ri khi áp dụng và đơn vị tính. Không dùng “vận đơn VD-1: 20” mà thiếu đơn vị; đó có thể là 20 kiện, 20 chiếc hoặc một số lượng khai báo chưa được kiểm.

### 1.2. Một khách hàng, nhiều chủ; một chủ, nhiều người gửi

Khách thuê kho có thể đại diện cho nhiều chủ; cùng một chủ có thể gửi hàng từ nhiều cơ sở hoặc qua nhiều đối tác. Vì vậy, nên chốt được quan hệ cụ thể:

**Khách hợp đồng → quyền đại diện → chủ theo hồ sơ → phần hàng → dịch vụ được phép.**

Ví dụ, tài khoản `KH-DAI-DIEN` chỉ được yêu cầu nhập và lưu hàng của `CSH-A`, nhưng không có quyền bán hay chuyển chủ. Khi tài khoản này yêu cầu đổi chủ sang `CSH-B`, đó là yêu cầu mới cần căn cứ và phê duyệt khác; không phải sửa thông tin liên hệ.

## 2. Gắn chủ và điều kiện với phần hàng nhỏ nhất có thể kiểm soát

Nếu chỉ đặt chủ trên đầu phiếu nhập, một xe chở hàng của A và B có thể bị ghi toàn bộ cho A. Nếu chỉ đặt điều kiện “khô ráo” trên mã hàng, yêu cầu riêng đã chấp thuận với B có thể bị bỏ qua.

### 2.1. Đơn vị quản lý cần đủ để không cấp nhầm

Hồ sơ lượng nên phân biệt ít nhất các chiều thực sự ảnh hưởng đến quyết định:

| Chiều phân biệt | Ví dụ giá trị | Rủi ro nếu bỏ |
|---|---|---|
| Chủ theo hồ sơ | `CSH-A`, `CSH-B`, chưa xác minh | Gộp tồn hoặc xuất hàng của chủ khác |
| Mã hàng và đơn vị | `VO-X`, chiếc | Cộng số thùng với số chiếc |
| Lô/sê ri khi được yêu cầu | `LA-08`, `LB-08` | Mất khả năng truy lô hoặc xuất nhầm cá thể |
| Đơn vị chứa/vật thể | `A1`, `B1`, pallet cụ thể | Có số tồn đúng nhưng không tìm đúng hàng |
| Mục đích nhận | Lưu kho thực hiện đơn; kiện chuyển tiếp | Kiện quá cảnh bị cộng vào tồn cấp đơn |
| Trạng thái được phép | Chờ xác minh, chờ kiểm, sẵn sàng | Hàng chưa đủ căn cứ bị xuất |
| Vị trí và bên nhận giữ | `KHO-L`, `DRY-A-01` | Không xác định ai phải tìm hoặc bảo quản |
| Bộ điều kiện áp dụng | `BQ-A-v3` | Xếp theo điều kiện cũ hoặc của khách khác |

Không phải triển khai bảng nào cũng dùng đúng tên trên. Yêu cầu cần bảo đảm việc **tìm, tổng hợp, giữ chỗ và xuất** đều không làm mất các chiều bắt buộc của phần hàng.

Ví dụ, `VO-X / CSH-A / LA-08 / sẵn sàng` có 30 chiếc và `VO-X / CSH-B / LB-08 / sẵn sàng` có 20 chiếc. Tổng vật lý là 50 chiếc, nhưng lệnh của A cần 35 chiếc không được tự lấy 5 chiếc của B. Thiếu 5 chiếc trong phạm vi của A vẫn là thiếu cho lệnh đó, dù kho có đủ số lượng cùng mã hàng.

### 2.2. Điều kiện chung và yêu cầu riêng phải thành một bộ tương thích

Một điều kiện bảo quản có thể đến từ quy cách sản phẩm, chỉ dẫn đã được phê duyệt của chủ, điều kiện dịch vụ hoặc giới hạn thực tế của vị trí. Người phân tích cần xác định nguồn nào có thẩm quyền và cách xử lý khi chúng không tương thích.

Bộ điều kiện được dùng phải làm rõ:

1. Áp dụng cho mã hàng, lô, kiện hay một khoảng thời gian nào.
2. Nội dung có thể kiểm được: khu kín, tránh nước, giới hạn chồng, tư thế theo nhãn, tách khỏi nguồn mùi hoặc điều kiện đo cụ thể nếu được yêu cầu.
3. Căn cứ và phiên bản, ai phê duyệt, hiệu lực từ khi nào.
4. Cách xác nhận vị trí đủ năng lực; ai kiểm tình trạng thực tế.
5. Bằng chứng trong quá trình lưu, chu kỳ kiểm nếu có và đầu mối xử lý bất thường.
6. Điều kiện dừng cấp dùng, chuyển chỗ hoặc giải phóng phần hàng đang bị giữ.

Không chọn ngẫu nhiên giá trị “chặt hơn” từ hai tài liệu mâu thuẫn rồi coi đã có một phương án được duyệt. Chẳng hạn, chỉ dẫn xếp đứng và chỉ dẫn phải đặt nằm có thể không cùng áp dụng được. Cần giữ đúng phiên bản, yêu cầu làm rõ và chặn công đoạn bị ảnh hưởng.

### 2.3. Điều kiện được ghi nhận khác với điều kiện đã được thực hiện

Ba phát biểu sau phải được trình bày riêng:

- **Yêu cầu:** chủ đã chấp thuận hàng cần ở khu khô, tối đa hai thùng chồng.
- **Năng lực:** vị trí dự kiến có thể đáp ứng trong phạm vi và khoảng lưu đã xét.
- **Thực hiện/bằng chứng:** tại mốc kiểm, hàng được đặt ở vị trí đó theo phương án; có kết quả kiểm hoặc số đo tương ứng.

Một dấu “đã nhập kho” chỉ chứng minh điều quy trình gắn với dấu đó. Nó không chứng minh toàn bộ thời gian trước đó đã được bảo quản đạt, hoặc điều kiện sẽ luôn đạt trong tương lai. Nếu cần theo dõi nhiệt độ/độ ẩm, phải có đơn vị, khoảng đo, thiết bị, phạm vi và quy tắc đánh giá đã xác định; không thay dữ liệu còn thiếu bằng một giá trị bình thường mặc định.

## 3. Hồ sơ nhập cần ghi gì để đưa hàng đến đúng nơi và đúng quyền

Nên thiết kế hồ sơ theo câu hỏi vận hành, không bắt đầu bằng một danh sách trường bắt buộc cho mọi loại hàng.

### 3.1. Nhóm nhận diện và căn cứ chủ

| Nhóm dữ liệu | Nội dung tối thiểu trong tình huống phù hợp | Cách kiểm |
|---|---|---|
| Dòng nhận | Mã lần nhận, dòng, vật thể/kiện, lượng và đơn vị, liên kết thông báo đến/chứng từ | Không trùng cùng một vật thể chỉ vì quét lại |
| Các bên | Khách hợp đồng, chủ theo hồ sơ, bên giao, bên nhận giữ, bên có quyền chỉ dẫn | Có vai trò; không suy từ một cột tên công ty |
| Xác minh chủ | Kết quả: đã xác minh/chờ làm rõ; loại và mã căn cứ; phạm vi; người kiểm | Tài liệu nói đúng phần hàng và người duyệt đúng quyền |
| Quan hệ nội dung | Kiện chứa dòng hàng nào; mã hàng/lô/sê ri và lượng theo mức kiểm thực tế | Phân biệt khai báo với lượng đã kiểm |
| Bảo lưu | Nội dung chưa được chấp nhận, ai đang giữ, hành động tiếp và hạn xử lý theo chính sách | Không để một dòng ghi chú bị hiểu là đã đạt |

Hồ sơ có thể bảo vệ dữ liệu thương mại bằng phân quyền. Nhân viên xếp hàng cần biết mã chủ và điều kiện của phạm vi được giao, nhưng không nhất thiết được xem giá mua hoặc toàn bộ hợp đồng. Báo cáo cho A không được lộ chi tiết tồn của B chỉ vì hai chủ cùng mã hàng hoặc cùng khu.

### 3.2. Nhóm điều kiện và quyết định vị trí

Cần lưu cả **điều kiện đã chọn** và **kết quả so với vị trí**. Ví dụ một dòng nhận gồm:

- `DONG-NHAN-08-01`: kiện A1, 10 chiếc `VO-X`, lô `LA-08`, chủ `CSH-A` đã xác minh.
- Căn cứ `BG-A-08` và chỉ dẫn `BQ-A-v3`; nguồn và người xác nhận có trong hồ sơ.
- Điều kiện: khu kín, khô, tránh ánh nắng trực tiếp, theo chiều bao bì, không quá hai thùng chồng; không dùng lẫn với hàng có mùi theo cấu hình đã duyệt.
- Nơi dự kiến `DRY-A-01`; kết quả so năng lực đạt lúc xét, đủ chỗ theo sơ đồ vị trí.
- Bên nhận giữ `KHO-L`; mốc chấp nhận có biên bản, không lấy mốc xe vào cổng.
- Trạng thái: đã nhận giữ, đã kiểm nội dung theo phạm vi được phép, sẵn sàng cho lệnh hợp lệ của A.

Nếu chỉ biết kiện đã vào khu `CHO-XAC-MINH-02`, không được điền `DRY-A-01` như đã hoàn tất cất hàng. Có thể giữ vị trí dự kiến riêng với vị trí thực tế; chúng trả lời hai câu hỏi khác nhau.

### 3.3. Mốc thời gian và dấu vết thay đổi

Tối thiểu cần phân biệt thời điểm sự việc, thời điểm tiếp nhận dữ liệu và mốc người có quyền chấp nhận kết luận. Bản báo cáo “theo dữ liệu đã biết lúc 09:00” khác với báo cáo hồi cứu sau khi đã nhận chứng từ lúc 10:30.

EPCIS phân biệt thời điểm sự kiện với thời điểm kho dữ liệu ghi nhận; các thông tin nguồn/đích cũng có thể mô tả loại chuyển giao khác nhau. Bài này dùng sự phân biệt đó để đặt yêu cầu giữ lịch sử, không coi EPCIS là cơ chế tự xác định chủ, tự phân xử chứng cứ hoặc tự bảo đảm điều kiện kho. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/).

Mỗi lần sửa chủ hoặc điều kiện cần có giá trị trước/sau, phạm vi, lý do, người quyết định, hiệu lực và những công việc bị ảnh hưởng. Đổi tên hiển thị của một bên khác với đổi mã chủ của 10 chiếc đang có lệnh giữ chỗ; không để hai thao tác này cùng đi qua nút “sửa thông tin” mà không kiểm tác động.

## 4. Luồng tiếp nhận và các cổng không được bỏ qua

```mermaid
flowchart TD
    A["Nhận thông báo đến và hồ sơ theo phần hàng"] --> B["Đối chiếu kiện, lượng và các bên"]
    B --> C{"Chủ và quyền chỉ dẫn đủ căn cứ?"}
    C -->|Chưa| D["Ghi nhận giữ tạm có phạm vi và người xử lý"]
    D --> E["Xác minh căn cứ và kiểm điều kiện giữ phù hợp"]
    E --> C
    C -->|Đủ| F["Chọn bộ điều kiện có phiên bản"]
    F --> G["So năng lực vị trí với điều kiện và chỗ trống"]
    G --> H{"Có phương án được chấp thuận?"}
    H -->|Chưa| I["Chặn cấp dùng, xin phương án hoặc từ chối dịch vụ"]
    H -->|Có| J["Chấp nhận nhận giữ đúng phần hàng và bảo lưu"]
    J --> K["Thực hiện kiểm và cất vào đúng vị trí"]
    K --> L["Xác nhận kết quả, trạng thái và bằng chứng"]
    L --> M["Theo dõi điều kiện và quyền xuất trong thời gian lưu"]
    I --> E
```

Sơ đồ không cho phép tiếp nhận an toàn mọi loại hàng bằng cách đặt vào khu chờ. Nếu hàng chưa rõ đặc tính hoặc có dấu hiệu không an toàn, nhân viên không tự mở/thử hay đưa vào luồng thường; phải chuyển bộ phận chuyên trách theo quy trình của cơ sở. “Giữ tạm” trong các ví dụ chỉ dùng cho hàng thông thường mà phương án giữ đã được phép.

### 4.1. Cổng xác minh chủ và quyền

Kết quả cổng không chỉ là có/không có một tệp. Phải biết người ký đại diện cho ai, nội dung thuộc đúng phần hàng và hiệu lực nào. Hàng có nhãn A nhưng phiếu yêu cầu B chưa chắc là hàng của B; cũng chưa chắc nhãn A đúng. Giữ nguyên hai nguồn, mở câu hỏi cần xác minh và quy định công đoạn bị chặn.

Không bắt buộc chặn mọi hàng trên xe nếu một kiện chưa rõ, miễn chính sách cho nhận tách và các kiện đạt có thể tách riêng an toàn, nhận diện rõ. Phạm vi biên bản, vị trí và tổng lượng phải thể hiện phần nào đã chấp nhận, phần nào giữ tạm và phần nào chưa bàn giao.

### 4.2. Cổng tương thích vị trí

Một vị trí có điều kiện phù hợp vẫn có thể hết chỗ. Một khu còn chỗ có thể không đáp ứng yêu cầu chống mùi hoặc giới hạn chồng. Vì vậy, kiểm điều kiện không được thay thế kiểm sức chứa, khả năng thực hiện và quyền dùng vị trí của kho.

Nếu hàng A và B có thể ở cùng khu, cấu hình giả định có thể cho phép nhưng vẫn yêu cầu ô/kệ, nhãn và thao tác truy xuất phân biệt được chủ. Nếu quy trình yêu cầu tách vật lý, trường chủ trên phần mềm không thay được việc tách đó. Ngược lại, không tự nói mọi hệ thống bắt buộc mỗi vị trí chỉ có một chủ; đây phải là quyết định được cấu hình và nghiệm thu cho kho cụ thể.

### 4.3. Cổng cho phép sử dụng hoặc xuất

Các chiều trạng thái cần độc lập:

| Câu hỏi | Ví dụ kết quả | Ai quyết định/kiểm |
|---|---|---|
| Kho đã nhận giữ chưa? | Đã nhận A3 có bảo lưu; B2 chỉ giữ tạm | Hai bên bàn giao theo phạm vi và quyền |
| Chủ đã đủ căn cứ chưa? | A3 là A; B2 chờ xác minh | Bộ phận hồ sơ/người duyệt được giao |
| Điều kiện và chất lượng đã được chấp nhận chưa? | A3 chờ kiểm; B1 đạt | Người kiểm và người giải phóng theo quy trình |
| Đã cất đúng vị trí chưa? | A1 ở DRY-A-01; A3 ở khu giữ | Người thực hiện và xác nhận vị trí |
| Có được cấp cho yêu cầu xuất này không? | A1 được cấp cho đơn A, không cấp cho B | Cổng kiểm chủ, quyền, lượng và trạng thái |

Trong Dynamics 365, tồn bị chặn vẫn có thể là lượng vật lý nhưng không được dùng cho các nghiệp vụ xuất tương ứng. Đó là minh họa cho yêu cầu tách **đang giữ** khỏi **được cấp dùng**, không phải hướng dẫn cấu hình phần mềm hoặc quy tắc mặc định của mọi WMS. [Microsoft Learn: Inventory statuses](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses).

## 5. Ví dụ hoàn chỉnh: cùng mã hàng, hai chủ và một kiện chưa rõ căn cứ

### 5.1. Dữ kiện và quy tắc đã chốt

Kho dịch vụ `KHO-L` tại `WH-09` lưu hàng cho hai chủ `CSH-A` và `CSH-B`. Khách hợp đồng và chủ trùng nhau trong ví dụ này, nhưng mã kho vẫn tách hai vai trò. Người giao là đối tác vận chuyển `VC-T`; nhân viên kho có quyền nhận giữ và đếm theo phạm vi đã được khách cho phép, không có quyền tự chuyển chủ.

Thông báo đến dự kiến sáu thùng vở giấy thông thường, cùng mã hàng `VO-X`:

| Kiện | Chủ theo hồ sơ đề nghị | Lô | Lượng khai báo | Bộ điều kiện được đề nghị |
|---|---|---|---:|---|
| A1, A2, A3, A4 | CSH-A | LA-08 | 10 chiếc/kiện, tổng 40 | BQ-A-v3 |
| B1, B2 | CSH-B | LB-08 | 10 chiếc/kiện, tổng 20 | BQ-B-v2 |

`BQ-A-v3` yêu cầu khu kín khô, tránh nắng trực tiếp, theo chiều bao bì, tối đa hai thùng chồng và tách khỏi nguồn mùi theo cấu hình. `BQ-B-v2` có cùng yêu cầu khu khô nhưng cho phép tối đa ba thùng chồng theo phương án đã chấp thuận. Đây là hai cấu hình minh họa đã được khách và kho duyệt, không phải định mức bảo quản vở giấy của ngành.

`DRY-A-01` và `DRY-B-01` đều còn chỗ và đáp ứng cấu hình tương ứng lúc xét. Khu giữ `GIU-01` đủ điều kiện khô cho phần hàng trong ví dụ, có vị trí con phân biệt từng kiện; hàng ở đây chưa được cấp dùng. Kho cho phép nhận từng phần và nhận giữ tạm hàng thông thường theo biên bản riêng.

Quy tắc khác:

- Quyền xuất của A chỉ áp dụng hàng có chủ A đã xác minh, đủ điều kiện và có lượng sẵn sàng trong phạm vi A. B tương tự.
- Lượng nội dung chỉ coi đã kiểm sau thao tác được phép và có kết quả; số “10 chiếc” trên bảng đề nghị chưa phải lượng kiểm thực nhận.
- Nhận giữ không làm đổi chủ. Không dùng tiền cước/COD làm căn cứ thay tên chủ.
- Bản quét gửi lại không tạo dòng nhận mới. Mỗi kết quả gắn kiện, lần nhận và loại sự việc.
- Phương án giữ, kiểm và đặt vị trí phải theo bộ điều kiện đã chọn; việc sửa chỉ dẫn không tự di chuyển vật thể.

### 5.2. Nhật ký tiếp nhận và xử lý

Mọi thời điểm dưới đây thuộc ngày D tại cùng múi giờ của kho.

| Mốc sự việc | Bằng chứng/diễn biến | Kết quả nhận giữ và chủ | Kết quả điều kiện/cấp dùng |
|---|---|---|---|
| 08:20 | Xe đến; trình A1, A2, A3, B1, B2; chưa xuất trình A4 | Có năm kiện quan sát tại cửa, chưa tự nhận đủ sáu | Chưa kết luận đã nhập hay có 60 chiếc sẵn sàng |
| 08:30 | A1, A2 và B1 được kiểm theo quyền; mỗi kiện đủ 10 chiếc, hồ sơ chủ khớp | Sẵn sàng chấp nhận ba kiện trong phạm vi tương ứng | Đủ kiểm nội dung, chờ xác nhận vị trí đúng |
| 08:35 | Góc ngoài A3 có dấu ẩm; chỉ dẫn không cho cấp trước kiểm bổ sung; nhãn và hồ sơ chủ A khớp | Đề nghị nhận A3 có bảo lưu, không kết luận vở bên trong hỏng | Chuyển khu giữ theo phương án, không cấp dùng |
| 08:36 | B2 có nhãn cũ A nhưng thông báo và phiếu đóng LB-08 đề nghị B; chưa đủ căn cứ chọn | Giữ nguyên hai nguồn mâu thuẫn; mở HS-CHU-B2 | Chỉ nhận giữ tạm riêng B2 tại GIU-01, chưa cộng vào tồn sẵn sàng của A hay B |
| 08:40 | Biên bản BG-01 chấp nhận A1, A2, A3, B1; GT-01 nhận giữ tạm B2; VC-T xác nhận A4 còn trên xe | Bốn kiện nhận dịch vụ kho, một kiện giữ tạm; năm kiện vật lý ở WH-09. A4 do VC-T giữ | A1/A2/B1 được cất đúng ô; A3 và B2 bị chặn cấp dùng |
| 09:05 | VC-T gửi lại EV-NHAN-A1, cùng mã sự kiện và cùng kết quả; sau đó bản quét xe đến mới tới | Không thêm A1 hay hạ kết quả đã nhận về “xe đến” | Không thay vị trí thực tế bằng vị trí trên bản tin cũ |
| 10:20 | A4 được xuất trình, kiểm đủ 10 chiếc, hồ sơ chủ A và điều kiện khớp; ký BG-02 | Nhận bổ sung một kiện A4, không sửa BG-01 thành nhận đủ từ 08:40 | Cất DRY-A-01 và cho cấp dùng theo quyền |
| 10:30 | Hồ sơ đóng gói gốc, định danh B2 và xác nhận được ủy quyền chứng minh nhãn A là nhãn cũ trên thùng tái sử dụng; kiểm nội dung đủ 10 chiếc LB-08 | Phê duyệt kết luận B2 thuộc phạm vi chủ B; chuyển từ giữ tạm sang nhận dịch vụ bằng BG-03 | Áp BQ-B-v2, cất DRY-B-01; giữ ảnh nhãn cũ và căn cứ xác minh |
| 10:50–11:10 | A3 được mở kiểm có quyền, đủ 10 chiếc đạt toàn bộ tiêu chí kiểm đã duyệt; đóng lại theo phương án, kiểm lại đạt và ghi vị trí | Chủ vẫn A, không sinh kiện nhập mới chỉ vì thay vỏ/nhãn theo dõi | Gỡ giữ sau phê duyệt; đưa về DRY-A-01, có dấu vết vị trí trước/sau |
| 11:30 | Chốt báo cáo từ hồ sơ đã chấp nhận | Sáu kiện nguồn đã được nhận dịch vụ, chủ A/B rõ theo phạm vi | Tổng 60 chiếc đã kiểm và sẵn sàng theo lệnh hợp lệ của đúng chủ |

Việc giải quyết B2 không phải là chuyển chủ từ A sang B. Trước 10:30, hồ sơ B2 chưa có kết luận chủ đủ căn cứ; nhãn cũ A là một nguồn cần xác minh, không phải kết luận được chấp nhận rồi đem bán/chuyển cho B. Lịch sử phải giữ được sự khác biệt này.

### 5.3. Sản phẩm đầu ra: phiếu lượng và điều kiện theo mốc

| Mốc chốt | Phần của A đã nhận dịch vụ | Phần của B đã nhận dịch vụ | Giữ tạm chưa giải chủ | Sẵn sàng đã kiểm | Phần chưa nhận |
|---|---:|---:|---:|---|---|
| 08:45 | A1/A2/A3: 3 kiện; 20 chiếc đã kiểm và 10 chiếc khai báo ở A3 chờ kiểm | B1: 1 kiện, 10 chiếc đã kiểm | B2: 1 kiện, 10 chiếc khai báo chưa cộng vào tồn của một chủ | A 20 chiếc; B 10 chiếc | A4: 1 kiện, 10 chiếc khai báo, VC-T giữ |
| 10:25 | Thêm A4, tổng 4 kiện; 30 chiếc đã kiểm và A3 10 chiếc chờ kiểm | Vẫn B1 | B2 còn giữ tạm | A 30 chiếc; B 10 chiếc | Không còn A4 chưa nhận; chưa được hiểu là B2 đã giải quyết |
| 10:35 | Không đổi | B1/B2: 2 kiện, 20 chiếc đã kiểm | 0 kiện | A 30 chiếc; B 20 chiếc | 0 kiện nguồn chưa vào kho |
| 11:30 | 4 kiện, 40 chiếc đã kiểm | 2 kiện, 20 chiếc đã kiểm | 0 kiện | A 40 chiếc; B 20 chiếc | 0 |

Kiểm soát số lượng theo vật thể tại 08:45: **6 kiện dự kiến = 4 nhận dịch vụ + 1 giữ tạm + 1 còn trên xe**. Năm kiện vật lý ở WH-09 không đồng nghĩa năm kiện đã có chủ và quyền cấp dùng hoàn chỉnh. Không lấy 20 + 10 + 10 + 10 + 10 thành “60 chiếc đã kiểm” khi A3, B2 và A4 còn khác mức bằng chứng.

Tại 11:30, cả sáu kiện đã được kiểm nội dung đủ căn cứ: **60 chiếc = 40 của A + 20 của B**. Cách cộng này chỉ đúng ở mốc sau cùng, không được ghi hồi tố vào báo cáo 08:45.

Bộ đầu ra cần có thêm:

- Dòng chủ và căn cứ cho từng phần; HS-CHU-B2 liên kết BG-03, ảnh nhãn cũ và người xác minh.
- Dòng điều kiện/vị trí A và B theo đúng phiên bản; lịch sử A3 đi qua GIU-01 rồi DRY-A-01.
- Hồ sơ A3 nêu quan sát ban đầu, phạm vi kiểm, phê duyệt đóng lại và gỡ giữ; không gọi là hàng hỏng nếu chưa có kết luận đó.
- Hai báo cáo khác nhau: “đã biết lúc 08:45” và “hồi cứu sau xử lý đủ lúc 11:30”; người đọc biết đang dùng loại nào.

### 5.4. Ba lựa chọn thiết kế và một cổng chặn cụ thể

**Tách chủ khỏi bên giữ:** khi xe bàn giao A4, bên giữ thay từ VC-T sang KHO-L nhưng chủ A không đổi. Nếu sửa cùng một trường, toàn bộ hàng có thể bị ghi thành hàng của kho ngay khi nhận.

**Tách nhận giữ khỏi cấp dùng:** A3 cần bảo toàn vật lý dù đang bị giữ kiểm; bỏ A3 khỏi mọi báo cáo sẽ làm mất đầu mối chịu trách nhiệm. Ngược lại, cộng A3 vào sẵn sàng từ 08:40 sẽ mở đường xuất hàng chưa đạt cổng kiểm.

**Ghi điều kiện theo phiên bản và phạm vi:** cùng VO-X nhưng A tối đa hai thùng chồng, B tối đa ba trong phương án minh họa. Không lấy cấu hình B làm mặc định chung chỉ vì cùng mã hàng hoặc vị trí gần nhau.

**Cổng chặn cấp nhầm chủ:** lúc 10:35, A cần 35 chiếc nhưng mới có 30 chiếc của A sẵn sàng. Hệ thống phải báo thiếu 5 trong phạm vi A, không lấy 5 của B dù kho có 50 chiếc sẵn sàng tổng cộng. Sau khi A3 được giải phóng lúc 11:10, mới đủ 40 chiếc của A để xét lệnh 35, nếu không vướng điều kiện khác.

### 5.5. Nối sang xuất kho, POD và COD mà không đổi nghĩa hồ sơ nhập

Sau mốc 11:30, chủ A duyệt xuất 20 chiếc từ A1/A2 cho đơn `DH-A-08`. Kho đóng thành hai kiện giao mới `KA-1`, `KA-2`, mỗi kiện 10 chiếc, liên kết vận đơn `VD-A-08`. Phải giữ quan hệ dòng nguồn với kiện xuất, không thay nhãn A1/A2 bằng số lần giao rồi mất dấu lượng đã lấy từ kho.

Sau bàn giao xuất hợp lệ, lượng còn giữ tại kho là **40 chiếc: A 20 và B 20**. Đây là lượng ở WH-09; 20 chiếc đã xuất còn được theo dõi trên hành trình, không được giữ nguyên trong tồn vật lý để xuất lần nữa.

Dịch vụ giả định cho phép giao từng kiện, COD 300.000 đồng/kiện, không gồm phí vận chuyển:

- `LG-1` giao KA-1 có POD hợp lệ và thu 300.000 đồng; KA-2 chưa giao vì người nhận vắng.
- Bản thu `THU-1` của KA-1 bị gửi lại nên bảng kê thô có hai dòng 300.000. Sau xác minh cùng khoản thu, thực thu vẫn 300.000, không phải 600.000 đồng.
- KA-2 được chủ hàng chấp thuận hoàn và còn đang trên đường về. Chưa có biên bản nhận hoàn thì chưa cộng 10 chiếc này trở lại WH-09 hoặc tồn sẵn sàng.
- Quỹ xác nhận nhận 290.000 đồng từ khoản thu KA-1: chênh nộp 10.000 đồng cần xử lý. Tiền COD 300.000 của phần KA-2 chưa giao là tiền chưa thu, không được cộng vào tiền thiếu nộp.

Truy theo lượng nguồn ở thời điểm này: **60 chiếc ban đầu = 40 còn ở WH-09 + 10 đã giao + 10 đang hoàn**. Đây là đối chiếu hành trình lượng, không kết luận ai có quyền sở hữu pháp lý đối với 10 chiếc đã giao; điều đó phụ thuộc căn cứ giao dịch tương ứng. POD không đổi chủ của 40 chiếc còn ở kho, và thiếu COD không cho phép lấy 10 chiếc của B để bù.

### 5.6. Nhánh độc lập: thay đổi chủ được phê duyệt

Xét một tình huống thay thế, không cộng dồn với luồng xuất/POD/COD ở trên. Sau 11:30, A và B cung cấp căn cứ hợp lệ để chuyển 10 chiếc thuộc A2 từ phạm vi A sang B; người có thẩm quyền duyệt hồ sơ `CSH-01`, hiệu lực D+1 09:00. Giả định này đã được xác minh theo hợp đồng và quy trình, không phải nhân viên kho tự suy từ yêu cầu chuyển vị trí.

Khi ghi nhận nghiệp vụ:

- Trước hiệu lực: A 40, B 20; sau hiệu lực được chấp nhận: A 30, B 30; tổng vẫn 60 chiếc.
- Nếu hàng không đổi ô, không tạo hai lần di chuyển vật lý giả; nếu điều kiện mới khác, phải kiểm phương án vị trí trước khi cho cấp theo cấu hình mới.
- Tách phần giữ chỗ/lệnh đang mở bị ảnh hưởng; không âm thầm đổi chủ khiến lệnh A lấy nhầm nguồn của B.
- Phiếu nhận ngày D vẫn ghi chủ và kết luận được chấp nhận tại ngày D. Lịch sử chuyển chủ bổ sung quan hệ mới, không viết lại rằng kho đã nhận A2 cho B từ đầu.

## 6. Ngoại lệ cần mô tả thành quyết định có phạm vi

| Tình huống | Việc được phép ghi | Việc cần chặn/chờ | Đầu mối và căn cứ đóng |
|---|---|---|---|
| Hai nguồn ghi hai chủ | Lưu hai nguồn, mã hồ sơ xác minh, vị trí/bên giữ được xác nhận | Không tự chọn chủ theo bản tin tới sau; không cấp dùng phần tranh chấp | Người xác minh được quyền; kết luận có phạm vi và nguồn |
| Thiếu chỉ dẫn bảo quản bắt buộc | Ghi thiếu gì, phạm vi nào, giữ tạm nếu đã có phương án được phép | Không điền điều kiện “thường” để cho qua; không nhận nếu chưa bảo đảm giữ phù hợp | Khách/người duyệt dịch vụ và quản lý kho |
| Vị trí đạt nhưng hết chỗ | Ghi nhu cầu và phương án chờ/điểm khác | Không ghi đã cất hoặc xếp vượt phương án | Điều phối kho; xác nhận vị trí thực tế và năng lực |
| Điều kiện thay khi hàng đã nhập | Lưu yêu cầu/phiên bản mới, đánh giá ảnh hưởng và công việc chuyển | Chưa kết luận đã áp dụng chỉ vì cập nhật hồ sơ | Người duyệt, người thực hiện và bằng chứng hoàn tất |
| Dấu ẩm hoặc số đo ngoài khoảng đã duyệt | Ghi quan sát/số đo đúng phạm vi, thời gian, giữ phần ảnh hưởng | Không kết luận mọi hàng hỏng hoặc tự gỡ giữ bằng một số đo sau bình thường | Kiểm chất lượng/chủ theo quyền và quyết định xử lý |
| Quét trùng hoặc nhận lại cùng thông điệp | Lưu lần truyền để tra soát, nối về cùng kết quả | Không tạo lượng nhập, lần kiểm hoặc chuyển chủ mới | Quy tắc nhận dạng sự kiện và kiểm đối tượng |
| Bản điều kiện cũ đến muộn | Giữ trong lịch sử, đối chiếu hiệu lực | Không hạ điều kiện hay trạng thái theo thứ tự tiếp nhận | Người xử lý phiên bản và bằng chứng chọn |
| Hàng trả về sau giao | Tạo lần nhận hoàn thực tế, nối dòng nguồn và kiểm lại | Không cộng tồn sẵn sàng ngay khi có yêu cầu hoàn | Bộ phận nhận hoàn/kiểm; bằng chứng đủ cổng |

Khi mất kết nối, nhân viên cần biết bộ chỉ dẫn nào đã được giao và phạm vi được thực hiện ngoại tuyến. Nếu quyền hoặc điều kiện có thể thay nhưng thiết bị chưa nhận được bản mới, không được báo chắc chắn “đã thu hồi tại hiện trường”. Hồ sơ cần phân biệt lệnh thu hồi đã phát hành với xác nhận người đang giữ hàng đã nhận và thực hiện.

Khi kết nối trở lại, bản tin cũ không được ghi đè điều kiện hiện tại. Nếu có khả năng hàng đã được đặt sai trong khoảng chưa biết, mở việc xác minh tác động trong đúng khoảng và phần hàng. Chuyển hàng sang chỗ đạt ở hiện tại chỉ giải quyết tương lai; nó không tự xóa khoảng điều kiện chưa được chứng minh trong quá khứ.

## 7. Quy tắc nghiệm thu quan sát được

Một bộ quy tắc tốt phải kiểm được từ hồ sơ, vật thể hoặc kết quả chặn, không chỉ là câu “quản lý theo chủ chính xác”. Có thể dùng các tiêu chí sau cho tình huống giả định:

1. **Cùng mã, khác chủ:** cho A 30 chiếc và B 20 chiếc VO-X sẵn sàng; khi lệnh A yêu cầu 35, hệ thống báo thiếu trong phạm vi A, không giữ chỗ 5 của B.
2. **Chưa rõ chủ:** B2 ở khu giữ tạm có mã vật thể và đầu mối; truy vấn lượng sẵn sàng của A/B không cộng B2 trước kết luận có quyền.
3. **Đúng mức kiểm:** A3 khai 10 chiếc nhưng chưa kiểm; báo cáo không gắn nhãn 10 chiếc “đã kiểm đạt” cho đến khi có kết quả thực hiện được chấp nhận.
4. **Nhận không chuyển chủ:** BG-02 đổi bên giữ A4 sang kho; mã chủ vẫn A và không phát sinh giao dịch đổi chủ từ việc nhận.
5. **Khác cấu hình chồng:** công việc cất ba thùng A theo chiều chồng bị chặn theo BQ-A-v3; phương án ba thùng B chỉ được xét nếu đáp ứng đủ điều kiện B và sức chứa vị trí.
6. **Gỡ giữ có quyền:** A3 không cấp được khi chỉ có ảnh sau đóng lại; cần đủ kết quả kiểm/duyệt đã định và xác nhận nơi đặt.
7. **Gửi lại không thêm lượng:** hai lần gửi EV-NHAN-A1 giữ đúng một kết quả nhận A1, không tăng số kiện hay số chiếc.
8. **Mốc dữ liệu rõ:** báo cáo 08:45 còn B2 chờ chủ; báo cáo hồi cứu sau 10:30 trình bày kết luận mới cùng lịch sử, không thay báo cáo đã biết thành sự thật biết trước.
9. **Điều kiện mới chưa thực hiện:** phát hành yêu cầu chuyển vị trí không đổi ngay vị trí thực; công việc còn mở có người nhận và hạn theo quy trình.
10. **Nhận hoàn không tự sẵn sàng:** KA-2 đang về không tăng tồn kho; khi có nhận thực tế vẫn phải qua cổng điều kiện và kiểm phù hợp.
11. **Tách tiền với quyền hàng:** bản thu COD gửi lại không tăng tiền, thiếu nộp không đổi chủ của hàng tồn hoặc tạo quyền lấy hàng khác bù.
12. **Phân quyền xem:** người dùng của A thấy đúng phần A được phép; không thấy chi tiết tồn/chứng từ B từ tìm theo mã VO-X.

Không nên chỉ kiểm màn hình tổng là “60 chiếc”. Cần kiểm cả một lệnh bị chặn đúng, một công việc chưa hoàn tất được thể hiện đúng và lịch sử không biến mất sau hiệu chỉnh. Những hành vi đó bảo vệ hàng và trách nhiệm khi dữ liệu thiếu hoặc đến muộn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy kho nhận làm chủ mặc định | Hàng khách bị đưa vào nguồn xuất của kho | Ghi bên giữ riêng; trạng thái chưa rõ chủ có hồ sơ xác minh, không gán chủ giả |
| Dùng tên khách hợp đồng cho mọi dòng trên xe | Lẫn chủ khi đại diện gửi thay hoặc xe gom nhiều khách | Ghi chủ/căn cứ theo dòng/kiện và xác định quyền đại diện |
| Gộp tồn cùng SKU, bỏ chủ/lô/trạng thái | Lệnh A lấy hàng B hoặc lấy phần đang giữ kiểm | Giữ các chiều cần thiết xuyên từ nhận đến giữ chỗ và xác nhận xuất |
| Copy điều kiện mã hàng làm đủ cho mọi khách | Bỏ yêu cầu đã chấp thuận riêng hoặc dùng bản hết hiệu lực | Chốt bộ điều kiện có phạm vi, phiên bản và căn cứ chọn; xử lý mâu thuẫn trước |
| Coi vị trí dự kiến là vị trí thực hoặc máy đo gần hàng là bằng chứng đủ | Không tìm được hàng hoặc kết luận sai khoảng bảo quản | Lưu thực hiện cất/di chuyển; số đo phải có đối tượng/vùng, khoảng thời gian và căn cứ liên kết |
| Gộp “đã nhận”, “đạt kiểm”, “sẵn sàng” trong một trạng thái | Hàng bị chặn biến mất hoặc bị cấp sớm | Tách nhận giữ, kết quả kiểm, quyền cấp dùng và công việc còn mở |
| Sửa nhãn/đổi chủ bằng ghi đè | Mất căn cứ trước đó, không xác định lệnh đã dùng nguồn nào | Phân biệt sửa nhận diện sai với nghiệp vụ chuyển chủ; lưu trước/sau, hiệu lực và tác động |
| Hàng đã giao/thu COD thì tự đóng mọi trách nhiệm kho | Không kiểm được lượng hoàn, thiếu nộp hoặc hàng còn giữ | Nối đơn–kiện–vận đơn–lần giao và dòng tiền, nhưng giữ kết quả độc lập theo phạm vi |

## Bài thực hành

Bốn bài dưới đây là tình huống độc lập, không cộng dồn với nhau hoặc với số liệu ví dụ chính. Mọi quy tắc được nêu riêng là giả định để luyện phân tích.

### Bài 1: Có đủ hàng tổng nhưng thiếu hàng đúng chủ

Kho có mã `TUI-VAI`, cùng đơn vị chiếc:

- Chủ A: 18 chiếc sẵn sàng tại ô A-01, 7 chiếc đang giữ kiểm tại ô GIU-A.
- Chủ B: 22 chiếc sẵn sàng tại ô B-01.
- Không có thỏa thuận chuyển chủ hoặc dùng thay nguồn. Lệnh xuất A yêu cầu 20 chiếc; lệnh B yêu cầu 15 chiếc.
- Quy tắc xuất chỉ lấy lượng sẵn sàng của đúng chủ; giữ kiểm chưa được giải phóng.

**Yêu cầu:** lập bảng lượng vật lý và lượng đủ điều kiện cho mỗi lệnh; quyết định số được giữ chỗ nếu chính sách cho giữ chỗ một phần; nêu kết quả phải chặn và hai tiêu chí nghiệm thu. Không giả định bảy chiếc giữ kiểm đã đạt.



### Bài 2: Điều kiện thay đổi trong lúc thiết bị chưa kết nối

Bốn kiện vở `K1–K4` của chủ C, mỗi kiện 10 chiếc, đã nhận giữ và kiểm đủ. Bản `BQ-C-v1` cho tối đa ba thùng chồng, khu kín khô. Lúc 09:00, kho và C chấp thuận `v2`, chỉ cho tối đa hai thùng chồng từ 09:15; người điều phối phát việc chia lại chồng cho bốn kiện, dự kiến hoàn tất trước 09:15. Thiết bị tổ kho ngoại tuyến từ 08:50 đến 09:30.

Lúc 09:10, tổ xác nhận cất K1–K3 thành một chồng theo v1, K4 riêng, bản tin chỉ tới lúc 09:30. Chưa có xác nhận tổ đã nhận v2. Lúc 09:40 có bằng chứng đã sắp lại hai chồng, mỗi chồng hai kiện theo v2. Quy trình giả định chặn xuất phần chưa chứng minh điều kiện đạt trong khoảng ảnh hưởng, và người quản lý chất lượng được giao xét giải phóng.

**Yêu cầu:** lập bảng tại 09:20, 09:35 và 09:45; tách yêu cầu, thực hiện và điều kiện cần xác minh; nêu chủ/bên giữ có thay không; chỉ ra căn cứ còn thiếu trước khi báo hàng sẵn sàng trở lại.



### Bài 3: Kiện chưa rõ chủ và nhận hoàn sau giao một phần

Kho tiếp nhận hai kiện `P1`, `P2`, mỗi kiện khai 5 túi vải. Phiếu hiện hành đề nghị chủ D; P1 có đầy đủ căn cứ và được kiểm đủ 5 chiếc, P2 mang nhãn cũ E chưa đối chiếu được. Kho được phép nhận giữ tạm P2 tại ô riêng, không cấp dùng. P1 được xuất thành kiện giao `G1` cho đơn `DH-D1`, COD 150.000 đồng, có POD hợp lệ và khoản thu `T1`. Bảng kê có hai dòng T1 giống hệt vì đồng bộ lại, quỹ chỉ nhận 140.000 đồng.

Hồ sơ xác minh ngày sau chứng minh P2 đúng là D; kiểm đủ 5 chiếc và giải phóng. Một bản tin “G1 yêu cầu hoàn” tới sau đó, nhưng chưa có chấp thuận hoàn, chưa có nhận hàng thực tế về kho. Không có bằng chứng thay đổi chủ sau bán trong dữ liệu bài này.

**Yêu cầu:** lập bảng hàng đang ở kho theo chủ/trạng thái tại ba mốc: sau nhận đầu, sau xuất P1 và sau giải phóng P2; tính COD thực thu/chênh nộp; nêu xử lý bản tin yêu cầu hoàn; cho biết điều gì chưa thể kết luận về chủ sở hữu pháp lý của phần đã giao.



### Bài 4: Chuyển chủ có hiệu lực nhưng điều kiện mới chưa được thực hiện

Kho đang giữ năm thùng túi vải cùng mã TV-4, mỗi thùng kiểm đủ bốn chiếc. F1/F2/F3 thuộc chủ F, tổng 12 chiếc; G1/G2 thuộc chủ G, tổng tám chiếc. Không có hàng hay tiền của ví dụ chính được cộng vào bài này. Lúc 09:50, lệnh O-F giữ chỗ tám chiếc từ F1/F2. F3 chưa có giữ chỗ. Điều kiện F cho chồng ba thùng, điều kiện G chỉ cho tối đa hai; các quy tắc đều là cấu hình giả định đã duyệt.

Hai chủ và người duyệt có thẩm quyền chấp thuận chuyển bốn chiếc trong F3 sang G từ 10:00. Quy trình cho ghi hiệu lực chủ theo căn cứ đã duyệt nhưng chặn cấp dùng phần chuyển cho đến khi có bằng chứng áp dụng điều kiện G và người có quyền giải phóng. Không có vận chuyển hay bàn giao kho mới. F3 đang ở chồng ba thùng theo điều kiện F, nên phải bố trí lại. Lúc 10:10, hệ thống nhận lại bản nhận hàng phát sinh 08:00 ghi 12 chiếc của F; đó là cùng kết quả nhận đã lưu, không phải lô mới. Lúc 10:20, có bằng chứng đã sắp F3 theo điều kiện G; lúc 10:30 người quản lý chất lượng chấp thuận kết quả và giải phóng phần chuyển. Không có xuất hàng hoặc COD trong bài.

Tại 10:05, O-F đề nghị tăng tổng lượng cần từ tám lên 10 chiếc, không tạo lệnh thứ hai; lệnh mới O-G cần 11 chiếc. Chính sách cho giữ chỗ một phần đúng chủ, không cho mượn nguồn khác chủ và không lấy phần đang chặn.

**Yêu cầu:** lập bảng tại 10:05 và 10:35 theo chủ, lượng vật lý, sẵn sàng, đang chặn, đã giữ chỗ và thiếu cho mỗi lệnh; phân biệt thiếu khi cấp một phần với thiếu nếu phải đủ 11 chiếc của G một lần. Giải thích xử lý bản nhận lại 10:10, chủ/bên giữ/vị trí trong hồ sơ trước–sau và ba tiêu chí nghiệm thu. Không ghi nhận một lần nhập hoặc di chuyển vật lý giả từ nghiệp vụ chuyển chủ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đúng chủ trước khi giữ chỗ:** tổng vật lý 47 chiếc, nhưng nguồn sẵn sàng của A chỉ 18. A có thể giữ chỗ 18 nếu cho phần, thiếu 2; không lấy từ B hay GIU-A. B có thể giữ 15 trong 22, còn 7 sẵn sàng chưa giữ. Bảy chiếc giữ kiểm của A vẫn có vị trí và đầu mối, không biến mất vì không cấp được. Gửi lại lệnh A cùng định danh không giữ thêm 18 lần nữa; khi gỡ giữ, phải xét lượng còn cần và các giữ chỗ đã có.

   | Phạm vi | Vật lý đang giữ | Sẵn sàng trước giữ chỗ | Giữ chỗ cho lệnh | Thiếu cho lệnh | Sẵn sàng chưa giữ sau đó |
   |---|---:|---:|---:|---:|---:|
   | A | 25 | 18 | 18 | 2 | 0 |
   | B | 22 | 22 | 15 | 0 | 7 |

   Hai tiêu chí nghiệm thu: lệnh A không được lấy hai chiếc từ B hoặc phần GIU-A khi chưa có giải phóng; gửi lại đúng lệnh A không giữ thêm lần nữa. Cả hai bảo vệ cùng phạm vi nghĩa vụ, thay vì chỉ làm tổng 47 chiếc có vẻ đủ.

2. **Bài 2 — Hiệu lực chỉ dẫn và bằng chứng thực hiện:** chủ vẫn C, bên giữ vẫn kho; không có chuyển chủ từ việc thay cấu hình. Tại 09:20 chưa có bằng chứng đã thực hiện v2, cần theo dõi việc còn mở và chặn theo quy tắc. Tại 09:35 đã biết kết quả 09:10 và có khả năng K1–K3 còn ở chồng ba sau 09:15; giữ lịch sử, xác minh đúng khoảng, không suy K4 cũng chồng sai. Tại 09:45, bố trí hiện tại đã có bằng chứng đạt v2, nhưng khoảng trước 09:40 chưa tự được xóa; cần quyết định của người có quyền về ảnh hưởng và giải phóng. Không tự kết luận 30 chiếc hỏng hoặc việc cất 09:10 vi phạm một bản chỉ có hiệu lực từ 09:15.

   | Mốc biết dữ liệu | Yêu cầu đã có hiệu lực | Thực hiện đã biết | Phần cần xác minh/quyết định |
   |---|---|---|---|
   | 09:20 | v2 từ 09:15 | Chưa có xác nhận áp dụng v2 | Giữ công việc và chặn phần chưa chứng minh theo quy tắc; không suy đã làm hoặc đã hỏng |
   | 09:35 | v2 | Đã biết thao tác 09:10 theo v1 | Xác minh K1–K3 trong khoảng từ 09:15; không kéo K4 vào kết luận chồng ba |
   | 09:45 | v2 | Bố trí hai chồng lúc 09:40 có căn cứ | Cần quyết định ảnh hưởng và giải phóng của quản lý chất lượng, không xóa lịch sử |

   Kho vẫn là bên nhận giữ cả 40 chiếc; C vẫn là chủ theo hồ sơ. Việc 09:10 thực hiện trước hiệu lực v2 không được đổi thành một hành vi vi phạm hồi tố chỉ vì bản tin tải lên sau.

3. **Bài 3 — Chưa rõ chủ và phần hoàn chưa về:** sau nhận đầu có 5 chiếc D đủ điều kiện và một kiện giữ tạm khai 5 chiếc, không gộp thành 10 chiếc D sẵn sàng. Sau xuất P1, không còn phần P1 trong tồn vật lý kho; P2 còn giữ tạm. Sau xác minh/kiểm P2, kho có 5 chiếc D sẵn sàng. COD thực thu 150.000, không phải 300.000; quỹ 140.000, chênh thiếu nộp 10.000. Yêu cầu hoàn không tăng tồn thêm 5, không đảo POD hợp lệ và không tự hoàn tiền. Không có đủ căn cứ để phân xử quyền sở hữu pháp lý sau bán; hồ sơ chỉ chứng minh chuỗi nguồn, xuất, giao và thu/nộp trong phạm vi đã cho.

   | Mốc | Lượng D sẵn sàng tại kho | Vật thể giữ tạm | Phần đã rời kho |
   |---|---:|---|---|
   | Sau nhận đầu | 5 chiếc trong P1 | P2 khai 5, chủ chưa kết luận | 0 |
   | Sau xuất P1 | 0 | P2 vẫn giữ tạm | 5 chiếc từ P1 trong G1 |
   | Sau xác minh/kiểm P2 | 5 chiếc trong P2 | Không còn | 5 chiếc đã giao trong G1, chưa có nhận hoàn |

   Không cộng lượng khai P2 thành lượng đã kiểm ở hai mốc đầu. Giữ T1 như một khoản thu có hai lần truyền để giải thích vì sao 150.000 thực thu trừ 140.000 quỹ nhận bằng 10.000 chênh; tiền ảo từ bản gửi lại không được tạo quyền bù vào hàng còn kho.

4. **Bài 4 — Tách hiệu lực chủ, điều kiện và giữ chỗ:** chuyển F3 có căn cứ làm lượng theo chủ thành F tám, G 12 chiếc từ 10:00; tổng vật lý tại kho vẫn 20. Bên giữ vẫn là kho. Tại 10:05, bốn chiếc chuyển đã thuộc phạm vi G trong hồ sơ nhưng chưa sẵn sàng; điều kiện vị trí chưa được chứng minh đạt. F1/F2 có tám chiếc đã giữ cho O-F nên không còn nguồn F để tăng thêm hai.

   | Mốc | Chủ | Vật lý theo chủ | Sẵn sàng gồm đã giữ | Đang chặn | Giữ chỗ sau xét lệnh | Thiếu so nhu cầu lệnh | Sẵn sàng chưa giữ |
   |---|---|---:|---:|---:|---:|---:|---:|
   | 10:05 | F | 8 | 8 | 0 | 8 cho O-F tổng cần 10 | 2 | 0 |
   | 10:05 | G | 12 | 8 | 4 trong F3 | 8 cho O-G cần 11 | 3 | 0 |
   | 10:35 | F | 8 | 8 | 0 | Vẫn 8 cho O-F | 2 | 0 |
   | 10:35 | G | 12 | 12 | 0 | Tổng 11 cho O-G, bổ sung đúng 3 | 0 | 1 |

   Nếu O-G bắt buộc giữ đủ 11 một lần, tại 10:05 chưa được chốt giữ đầy đủ: có tám đủ điều kiện nhưng thiếu ba; không được gọi bốn đang chặn là nguồn sẵn sàng. Trong chính sách giữ một phần của đề, tám đã giữ không được giữ lại lần nữa; sau 10:30 chỉ bổ sung ba, còn một chưa giữ.

   Bản nhận lại lúc 10:10 được nối về kết quả 08:00, không tăng 12 chiếc và không đưa F3 từ G trở lại F. Giữ lịch sử 08:00 F có 12 và quyết định chuyển bốn có hiệu lực 10:00; bản nhận không phải căn cứ phủ định quyết định sau. Không tạo dòng di chuyển ở 10:00 nếu vật thể chưa đổi vị trí. Thao tác sắp lại thực tế 10:20 có bằng chứng riêng; trạng thái cấp dùng chỉ gỡ theo quyết định 10:30.

   Ba tiêu chí nghiệm thu: (a) O-F chỉ giữ tám đúng chủ, không tự lấy G; (b) O-G không vượt tám trước giải phóng và tổng giữ đúng 11 sau đó; (c) gửi lại kết quả 08:00 không đổi tổng 20, hiệu lực chủ hoặc lịch sử vị trí. Các tiêu chí kiểm ba rủi ro độc lập: cấp nhầm chủ, cấp sớm và nhân đôi lượng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người đưa hàng, khách thuê kho và chủ theo hồ sơ có thể là ba bên khác nhau?
2. Một kiện chưa rõ chủ được giữ tạm có nên biến mất khỏi báo cáo hàng đang ở kho không?
3. Cùng SKU, đơn vị và trạng thái sẵn sàng, vì sao vẫn có thể không cấp được cho cùng một lệnh?
4. Điều kiện mới đã được chấp thuận có đủ để kết luận hàng đang được bảo quản theo điều kiện đó không?
5. Một bản nhận cũ đến sau quyết định chuyển chủ hợp lệ cần được xử lý thế nào?
6. POD hoặc thiếu nộp COD có tự quyết định chủ của hàng còn trong kho và lượng hoàn sẵn sàng không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Vai trò mô tả các quan hệ khác nhau: người giao thực hiện bàn giao, khách thuê mua dịch vụ, chủ theo hồ sơ gắn với phần hàng và căn cứ xác minh. Quyền của một vai trò không tự truyền sang vai trò khác; cần lưu phạm vi đại diện nếu có.
2. Không. Kho vẫn phải tìm được vật thể, vị trí, bên giữ và hồ sơ xác minh; chỉ không được tự gán vào nguồn sẵn sàng của A/B. Bỏ khỏi báo cáo nhận giữ làm mất trách nhiệm, còn gán chủ tạm có thể dẫn đến cấp sai.
3. Vì lệnh còn bị ràng buộc bởi chủ, quyền chỉ dẫn và các chiều bắt buộc như lô hoặc phạm vi hợp đồng. Tổng cùng mã hàng là một phép cộng báo cáo, không phải quyền sử dụng hàng của bên khác.
4. Chưa đủ. Phải phân biệt yêu cầu/hiệu lực, khả năng vị trí, việc thực hiện và bằng chứng xác nhận. Nếu có khoảng chưa rõ trước khi bố trí lại, chuyển chỗ hiện tại không tự chứng minh khoảng quá khứ đã đạt.
5. Lưu và nhận diện lại cùng kết quả cũ, đặt trong lịch sử đúng mốc; không phát sinh nhận mới hoặc ghi đè chủ hiện hành theo thứ tự tải lên. Nếu nội dung thực sự mâu thuẫn thì mở xác minh đúng phần hàng, không chọn bản đến sau làm đúng mặc định.
6. Không. POD xác nhận phạm vi giao được chấp nhận; tiền phải nối khoản thực thu/thực nộp riêng. Hàng đang hoàn chỉ cộng lượng nhận kho khi có bằng chứng nhận thực tế và qua cổng kiểm, không được lấy hàng của chủ khác để bù chênh tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phần lượng có chủ đã xác minh hoặc hồ sơ chưa rõ chủ với vị trí và người xử lý.
- [ ] Khách hợp đồng, bên giao, bên giữ, quyền chỉ dẫn và bên hưởng COD được lưu thành vai trò riêng.
- [ ] Tổng và giữ chỗ giữ đủ chiều chủ, mã hàng, đơn vị, lô/sê ri và trạng thái khi chúng ảnh hưởng quyết định.
- [ ] Mỗi bộ điều kiện được chọn có phạm vi, nguồn, phiên bản, thời điểm hiệu lực và người chấp thuận.
- [ ] Năng lực vị trí và bằng chứng cất/di chuyển được đối chiếu riêng; không thay thực tế bằng nơi dự kiến.
- [ ] Lượng giữ tạm/chờ kiểm vẫn xuất hiện trong nhận giữ nhưng bị chặn cấp đúng phạm vi.
- [ ] Gỡ giữ cần đủ kết quả và quyền; điều kiện hiện tại đạt không xóa khoảng quá khứ chưa có căn cứ.
- [ ] Chuyển chủ hoặc sửa nhận diện lưu trước/sau, căn cứ và tác động lên lệnh mở; không sinh di chuyển giả.
- [ ] Bản gửi lại hoặc đến muộn không thêm lượng, cấp lại quyền xuất hoặc làm mất lịch sử phiên bản.
- [ ] Báo cáo nối được lượng còn kho, đã xuất, đang hoàn và COD mà không đếm kép hoặc bù chéo chủ.

## 8. Ghi nhớ khi chốt hồ sơ nhập

Một hồ sơ nhập dùng được cần trả lời được **hàng nào, của chủ nào theo căn cứ nào, ai đang giữ, phải bảo quản thế nào và được phép làm gì tiếp**. Các câu trả lời có thể được hoàn tất ở những mốc khác nhau, nhưng phần chưa rõ phải có phạm vi, trạng thái chặn và người xử lý cụ thể.

Nhận giữ không tự chuyển chủ; cùng mã hàng không cho phép dùng thay nguồn; điều kiện đã nhập vào màn hình không tự chứng minh đã được thực hiện. Khi hàng hoặc dữ liệu đi qua nhiều bên, sự nhất quán đến từ định danh bền, bằng chứng bàn giao, phiên bản có hiệu lực và lịch sử điều chỉnh, không đến từ một nhãn “đã nhập” chung cho mọi kết quả.

## Tài liệu tham khảo

1. [Microsoft Learn: Set up consignment](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/consignment): tham khảo ví dụ tách nhận vật lý hàng của nhà cung cấp khỏi nghiệp vụ thay đổi chủ; không suy mô hình của sản phẩm thành quy định pháp lý hoặc quy trình chung của mọi kho.
2. [Microsoft Learn: Inventory statuses](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses): tra cứu minh họa phân loại lượng vật lý theo trạng thái và chặn sử dụng; các cổng nhận/kiểm/cấp trong bài là thiết kế giả định riêng.
3. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình sự kiện, nguồn/đích chuyển giao, địa điểm và sự phân biệt thời điểm xảy ra với thời điểm ghi nhận; không dùng chuẩn chia sẻ sự kiện thay cho căn cứ chủ hoặc thẩm quyền nghiệp vụ.
