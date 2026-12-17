# Nhận dạng bằng RFID và cách đối chiếu với kiểm đếm thực

> **Trọng tâm bài học:** Chuyển quan sát RFID thụ động tại điểm tác nghiệp được phép thành danh sách kiện để đối chiếu với bảng kê và kiểm đếm thực. **Nguyên tắc cốt lõi:** Chỉ bằng chứng bàn giao đáp ứng quy tắc và quyền xác nhận mới cho phép đổi trạng thái; số lần đọc hoặc tổng số bằng nhau không chứng minh đã nhận đủ hàng.

## Mục tiêu học tập

- Phân biệt sự kiện đọc, EPC, kiện hàng, đơn hàng, vận đơn và lần giao để chọn đúng đơn vị đối chiếu.
- Lập các tập dự kiến, RFID và kiểm thực; xác định đúng danh sách thiếu đọc, ngoài bảng kê và thiếu thực tế.
- Đặc tả quy tắc ánh xạ có hiệu lực, loại tác động lặp và xử lý dữ liệu đến muộn sau mất kết nối.
- Thiết kế bộ quyết định nhận đủ, nhận một phần hoặc giữ chờ kèm bằng chứng và người chịu trách nhiệm.
- Viết tiêu chí nghiệm thu tách biệt nhận dạng, xác nhận bàn giao, bằng chứng giao hàng và đối soát COD.

Trong logistics, câu hỏi quan trọng không phải là “cổng RFID đọc được bao nhiêu lần”, mà là “những kiện nào đã thực sự đi qua điểm bàn giao, có đủ theo bảng kê không và ai chịu trách nhiệm về phần chênh lệch?”. RFID có thể giúp thu thập nhận dạng hàng loạt, nhưng một lượt đọc không tự động chứng minh đã nhận đủ hàng, đã xếp đúng xe hay đã giao cho người nhận.

Bài này tập trung vào cách phân tích nghiệp vụ dùng **RFID thụ động cho hàng hóa thông thường**, tại những điểm đọc và phiên kiểm đếm được cho phép. Mục tiêu là thiết kế dữ liệu, quy tắc đối chiếu, xử lý ngoại lệ và tiêu chí nghiệm thu cho vận hành kho, trung chuyển và giao nhận. Không xem xét sao chép thẻ, giả mạo nhận dạng, can thiệp thiết bị, vượt kiểm soát hay theo dõi ngoài mục đích nghiệp vụ đã công bố.

## 1. RFID cho biết điều gì, và chưa cho biết điều gì?

Một hệ thống nhận dạng RFID thường gồm thẻ gắn với đối tượng cần quản lý, đầu đọc tại điểm tác nghiệp, phần mềm thu nhận sự kiện và hệ thống nghiệp vụ như WMS hoặc TMS. Thẻ RFID thụ động không dùng pin để tự phát liên tục; nó phản hồi khi được đầu đọc tương thích cấp năng lượng trong vùng hoạt động. Trong bài này, mã nhận dạng đọc từ thẻ được gọi là **EPC**, còn đối tượng nghiệp vụ được gọi bằng mã nội bộ như `parcel_id`.

Mã đọc được chỉ có ý nghĩa khi hệ thống biết nó đang đại diện cho đối tượng nào và việc đọc xảy ra trong ngữ cảnh nào. EPC không mặc nhiên là mã đơn hàng, mã kiện hay bằng chứng xác thực tuyệt đối.

| Quan sát từ RFID | Có thể dùng để hỗ trợ | Không được suy ra ngay |
|---|---|---|
| Một EPC được đầu đọc ghi nhận | Nhận dạng một thẻ tại một điểm đọc được cấu hình | Kiện chắc chắn đã vào kho hoặc đã lên đúng xe |
| Một EPC được đọc nhiều lần | Đánh giá dữ liệu lặp, chất lượng phiên đọc | Có nhiều kiện tương ứng với số lần đọc |
| Không ghi nhận EPC của một kiện dự kiến | Phát hiện ứng viên thiếu đọc hoặc thiếu hàng | Kiện chắc chắn thất lạc |
| Đọc được thẻ của pallet | Nhận biết pallet đó xuất hiện | Mọi kiện từng gắn với pallet vẫn còn bên trong |
| EPC của kiện được nhận tại điểm giao | Hỗ trợ xác định kiện hiện diện ở bước tác nghiệp | Người nhận đã chấp nhận hàng và đã thanh toán COD |

Khả năng đọc chịu ảnh hưởng bởi vật liệu hàng hóa, vị trí thẻ, cách xếp hàng, điều kiện vùng đọc và cấu hình thiết bị. Vì vậy, không đưa cam kết “đọc được 100% trong mọi điều kiện” vào yêu cầu nghiệp vụ. Cần khảo sát điều kiện vận hành thực tế và luôn có luồng xác minh khi kết quả không đủ tin cậy.

### Phân biệt đúng đơn vị quản lý

- **Đơn hàng:** yêu cầu mua hoặc yêu cầu thực hiện dịch vụ. Một đơn có thể tách thành nhiều kiện.
- **Kiện hàng:** đơn vị vật lý được đóng gói và bàn giao riêng, có mã kiện ổn định trong phạm vi quản lý.
- **Vận đơn:** hồ sơ vận chuyển theo mô hình của doanh nghiệp. Một vận đơn có thể quản lý nhiều kiện; không mặc định quan hệ một-một nếu chưa xác minh.
- **Lần giao:** một lần nhân viên hoặc đối tác thực hiện giao hàng. Một kiện có thể có nhiều lần giao.
- **Đơn vị gom:** bao, lồng hoặc pallet chứa nhiều kiện trong một khoảng thời gian. Quan hệ chứa phải có thời điểm hiệu lực và được cập nhật khi tháo hoặc đóng lại.

Nếu phiên nhận hàng kiểm theo kiện, tập dự kiến và kết quả thực đếm đều phải dùng mã kiện. Không so “25 thẻ” với “20 đơn hàng” rồi kết luận thừa 5 kiện.

## 2. Bắt đầu từ điểm bàn giao, không bắt đầu từ thiết bị

Trước khi mô tả màn hình hay tích hợp RFID, cần chốt một điểm tác nghiệp cụ thể. Ví dụ: nhận các kiện từ xe trung chuyển tại cửa nhận số 3 của kho B.

Những câu hỏi cần được vận hành và các bên bàn giao trả lời gồm:

1. **Đang kiểm cái gì?** Kiện, bao hay pallet? Có nhiều cấp thẻ cùng xuất hiện không?
2. **So với danh sách nào?** Bảng kê điều chuyển, danh sách dự kiến từ kho gửi hay danh sách phát sinh tại chỗ?
3. **Phạm vi phiên là gì?** Chuyến xe, cửa nhận, ca vận hành, hướng di chuyển và thời điểm mở/đóng phiên?
4. **Khi nào được coi là đã nhận?** Chỉ đọc được, đã đặt vào khu nhận, hay đã được người nhận xác nhận bàn giao?
5. **Ai có quyền giải quyết chênh lệch?** Người đếm lại, giám sát kho, điều phối hay đại diện bên giao?
6. **Hàng chưa rõ có được đi tiếp không?** Nếu có, chuyển sang khu chờ nào, ai chịu trách nhiệm và thời hạn xử lý?
7. **Bằng chứng nào được giữ?** Nhật ký RFID, quét mã vạch, phiếu kiểm đếm, biên bản bàn giao và lý do điều chỉnh?

Một phạm vi phiên phù hợp có thể được mô tả như sau:

> Phiên `RCV-028` kiểm nhận theo kiện cho chuyến `TR-028`, tại kho B, cửa nhận 3, hướng vào kho. Danh sách dự kiến dùng bản chốt số 2. Chỉ người được phân công nhận hàng và giám sát kho B được xác nhận kết quả theo quyền tương ứng. Kiện ngoài danh sách phải ở khu chờ xác minh, không tự nhập tồn khả dụng.

Các mã trong bài là dữ liệu minh họa độc lập, không đại diện cho một chuyến hàng có thật.

## 3. Từ sự kiện đọc đến kết quả kiểm nhận

Cần tách ít nhất bốn tầng để tránh biến dữ liệu thiết bị thành kết luận nghiệp vụ quá sớm:

```mermaid
flowchart TD
    A["Sự kiện RFID gốc từ nguồn được phép"] --> B["Kiểm tra cấu trúc, phiên và khóa sự kiện"]
    B --> C{"Đủ điều kiện tiếp nhận?"}
    C -->|Không| X["Lưu lý do loại hoặc chờ xác minh"]
    C -->|Có| D["Ánh xạ EPC có hiệu lực và gom theo kiện"]
    D --> E["Tập kiện RFID sơ bộ và EPC chưa rõ"]
    E --> F["Đối chiếu bảng kê với kiểm đếm thực"]
    F --> G{"Đủ bằng chứng và quyền chốt?"}
    G -->|Chưa đủ| H["Giữ chờ, giao người xử lý chênh lệch"]
    H --> F
    G -->|Đủ| I["Xác nhận bàn giao và lưu quyết định"]
    I --> J["Áp dụng trạng thái kiện, vận đơn và tồn kho"]
```

Sự kiện gửi lại chỉ dẫn về kết quả xử lý cũ; các quan sát khác nhau của cùng kiện vẫn tra cứu được nhưng không tăng số kiện. Nếu phiên đã chốt, dữ liệu mới đi vào lịch sử hoặc yêu cầu rà soát, không đi thẳng từ bước tiếp nhận sang giao dịch nhận hàng.

### 3.1. Lưu sự kiện gốc đủ để tra lại

Một sự kiện gốc có thể có các trường sau:

| Nhóm | Trường minh họa | Ý nghĩa nghiệp vụ |
|---|---|---|
| Định danh | `source_event_id`, `reader_id` | Nhận diện sự kiện trong phạm vi nguồn phát |
| Thẻ và đối tượng | `epc`, loại thẻ nếu biết | Dữ liệu đầu vào để tra ánh xạ, chưa phải kết luận số kiện |
| Vị trí tác nghiệp | `site_id`, `zone_id`, `session_id` | Gắn sự kiện với điểm bàn giao cụ thể |
| Thời gian | `observed_at`, `received_at` | Phân biệt lúc quan sát với lúc hệ thống nhận dữ liệu |
| Truyền nhận | `source_sequence`, `batch_id` nếu có | Hỗ trợ phát hiện gửi lại, mất đoạn hoặc đồng bộ muộn |
| Xử lý | kết quả kiểm tra, lý do loại/chờ | Biết vì sao sự kiện có hoặc không đóng góp vào kết quả |

Chỉ ghi “RFID đã nhận 100 kiện” sẽ không đủ để điều tra chênh lệch. Cần truy ngược được kiện nào, từ EPC nào, thuộc phiên nào và đã qua bước xác nhận nào.

Không phải thiết bị nào cũng cung cấp mọi trường. BA cần xác định trường bắt buộc, trường tùy chọn và cách xử lý khi thiếu, thay vì tự giả định hệ thống nguồn có sẵn. Nếu nguồn không có mã sự kiện ổn định, cần thống nhất cơ chế định danh ở tầng thu nhận; không dùng riêng EPC làm khóa của mọi sự kiện trong toàn bộ vòng đời.

### 3.2. Ánh xạ EPC sang kiện phải có hiệu lực thời gian

Bảng ánh xạ cần trả lời được: EPC này gắn với kiện nào **tại thời điểm tác nghiệp**?

Ví dụ, kiện `PK-105` có thẻ cũ không còn sử dụng và thẻ thay thế. Việc thay thẻ phải lưu người thực hiện, thời điểm hiệu lực, lý do và liên kết tới cùng mã kiện. Không xóa ánh xạ cũ khiến các sự kiện trước đó không thể giải thích được.

Các quy tắc tối thiểu:

- Một EPC đang có hiệu lực không được đồng thời đại diện cho hai kiện khác nhau trong cùng phạm vi quản lý.
- Một kiện có thể có lịch sử thay thẻ; nếu cho phép nhiều thẻ đang hoạt động trên cùng kiện, vẫn chỉ tính một kiện và phải nêu rõ lý do nghiệp vụ.
- Thẻ của kiện và thẻ của đơn vị gom phải được phân loại; không cộng cả pallet lẫn các kiện con thành số kiện.
- EPC chưa có ánh xạ hoặc có ánh xạ mâu thuẫn phải vào danh sách chờ xác minh, không tự tạo kiện mới.
- Khi lịch sử ánh xạ chưa đủ để giải thích sự kiện đồng bộ muộn, không đoán theo bản mới nhất; chuyển sang xử lý ngoại lệ.

Thay thẻ hợp lệ là cập nhật quan hệ nghiệp vụ có kiểm soát, không phải sao chép hoặc giả mạo mã thẻ.

### 3.3. Hai loại lặp khác nhau

**Lặp do truyền lại:** cùng một sự kiện nguồn được gửi lại sau lỗi mạng. Tầng tiếp nhận phải xử lý idempotent, nghĩa là nhận lại cùng sự kiện không tạo thêm tác động nghiệp vụ.

**Lặp do quan sát nhiều lần:** đầu đọc tạo nhiều sự kiện khác nhau cho cùng EPC khi kiện còn ở vùng đọc. Những sự kiện này có thể đều hợp lệ về mặt kỹ thuật, nhưng trong một phiên nhận theo kiện chỉ góp một phần tử vào tập kiện được ghi nhận.

Vì vậy, cần cả hai lớp kiểm soát:

```text
Nhận lại cùng (nguồn phát, source_event_id)
    → không tạo thêm bản ghi xử lý hoặc tác động bàn giao lặp.

Nhiều quan sát hợp lệ ánh xạ về cùng parcel_id trong một phiên
    → giữ khả năng tra cứu quan sát, nhưng chỉ đếm một kiện.
```

Không loại EPC vĩnh viễn sau lần đầu nhìn thấy. Cùng kiện sẽ hợp lệ khi xuất hiện trong một phiên khác ở kho tiếp theo hoặc tại lần giao khác.

## 4. Đối chiếu theo danh tính, không chỉ so tổng số

Quy ước cho một phiên kiểm nhận theo kiện:

- `E`: tập mã kiện dự kiến theo bản bảng kê đã chốt.
- `R`: tập mã kiện duy nhất từ quan sát RFID hợp lệ về cấu trúc và ánh xạ, được đưa vào đối chiếu phiên; đây chưa phải tập đã xác minh hiện diện thực.
- `P`: tập mã kiện được xác minh bằng kiểm đếm thực.
- `U`: tập EPC chưa ánh xạ hoặc đang mâu thuẫn, theo dõi riêng, chưa đưa vào `R`.

“Kiểm đếm thực” ở đây không chỉ là ghi một con số. Khi điều kiện cho phép, người tác nghiệp phải xác nhận danh tính từng kiện bằng nhãn nhìn thấy được hoặc quét mã vạch kết hợp quan sát vật lý. Một lần quét mã vạch không kèm hiện diện kiện cũng không tự động là bằng chứng kiểm đếm đáng tin cậy.

| Phép đối chiếu | Câu hỏi được trả lời |
|---|---|
| `E \ R` | Kiện dự kiến nào chưa được RFID ghi nhận? |
| `R \ E` | RFID ghi nhận kiện nào ngoài danh sách dự kiến? |
| `E \ P` | Sau xác minh thực, kiện dự kiến nào vẫn chưa tìm thấy? |
| `P \ E` | Kiện thực có nào nằm ngoài danh sách? |
| `P \ R` | Kiện thực có nào RFID bỏ sót? |
| `R \ P` | Kiện RFID ghi nhận nào chưa được xác nhận hiện diện thực? |

Hai tập có cùng số phần tử chưa có nghĩa là khớp. Dự kiến 10 kiện và đọc được 10 kiện vẫn có thể thiếu một kiện đúng chuyến và có thêm một kiện của chuyến khác.

### Không dùng hiệu số tổng thay cho danh sách thiếu/thừa

Nếu `|E| = 6`, `|R| = 6`, hệ thống chỉ biết hai tổng bằng nhau. Để cho phép đóng phiên không chênh lệch, cần kiểm tra danh tính, phạm vi phiên, chất lượng nguồn dữ liệu và điều kiện xác nhận đã được thống nhất. Không mặc định `|E| = |R|` là đủ.

Nếu chỉ kiểm đếm thủ công được số lượng mà không đọc được mã từng kiện, kết quả phải ghi rõ mức bằng chứng: “đã đếm 6 kiện, chưa xác minh đủ danh tính”. Không hiển thị thành “khớp 6/6 kiện” theo nghĩa đã khớp từng mã.

## 5. Sản phẩm mẫu: tổng bằng nhau nhưng bàn giao vẫn lệch

Kho B đang nhận chuyến `TR-028` theo phiên `RCV-028`. Bảng kê bản 2 chốt trước khi dỡ hàng có sáu kiện:

| Đơn hàng | Vận đơn | Kiện dự kiến |
|---|---|---|
| `OD-51` | `WB-51` | `PK-101`, `PK-102` |
| `OD-52` | `WB-52` | `PK-103`, `PK-104`, `PK-105` |
| `OD-53` | `WB-53` | `PK-106` |

Phiên có 48 quan sát RFID gốc. Sau kiểm tra và gom theo mã kiện, kết quả như sau:

| Mã kiện hoặc EPC | Số quan sát | Kết quả ánh xạ |
|---|---:|---|
| `PK-101` | 12 | Kiện dự kiến |
| `PK-102` | 8 | Kiện dự kiến |
| `PK-103` | 10 | Kiện dự kiến |
| `PK-104` | 6 | Kiện dự kiến |
| `PK-106` | 7 | Kiện dự kiến |
| `PK-199` | 4 | Kiện ngoài bảng kê |
| `EPC-X` | 1 | Chưa có ánh xạ hợp lệ |
| **Tổng** | **48** | **6 mã kiện đã ánh xạ và 1 EPC chưa rõ** |

Không được báo đã nhận 48 kiện hoặc đã nhận đủ 6 kiện dự kiến. Kết quả đúng ở thời điểm này là:

```text
E = {101, 102, 103, 104, 105, 106}
R = {101, 102, 103, 104, 106, 199}
U = {EPC-X}

Dự kiến chưa thấy qua RFID: {105}
Ngoài dự kiến qua RFID:    {199}
```

Các số ngắn trong tập tương ứng với hậu tố của mã kiện có tiền tố `PK-` trong bảng, không phải một bộ mã mới.

### Kiểm đếm thực

Nhân viên dỡ hàng và người nhận xác minh được sáu kiện nằm tại khu nhận của phiên:

```text
P = {101, 102, 103, 104, 105, 199}
```

Sau khi điều tra bằng vị trí thực tế và nhật ký tác nghiệp:

- `PK-105` có ở khu nhận nhưng thẻ không được đọc trong phiên. Nhãn kiện được kiểm tra và ghi nhận bằng luồng bổ sung có người xác nhận.
- `PK-106` được đọc từ hàng ở khu bên cạnh, không có trong lượng hàng thực bàn giao của phiên này. Không dùng quan sát đó để xác nhận nhận `PK-106`.
- `PK-199` thực sự được dỡ xuống nhưng không thuộc bảng kê. Kiện chuyển vào khu chờ xử lý hàng ngoài chuyến, chưa trở thành tồn khả dụng cho luồng chuẩn.
- `EPC-X` chưa đủ dữ liệu xác định là thẻ của đối tượng nào. Nó vẫn là ngoại lệ nhận dạng cần giải quyết, không được tự quy cho một kiện đang thiếu.

Khi ấy:

| Kết quả | Danh sách |
|---|---|
| Kiện dự kiến được xác minh đã nhận | `PK-101` đến `PK-105`: 5 kiện |
| Kiện dự kiến chưa nhận | `PK-106`: 1 kiện |
| Kiện ngoài bảng kê thực có | `PK-199`: 1 kiện |
| Kiện thực có nhưng RFID bỏ sót | `PK-105`: 1 kiện |
| Kiện RFID ghi nhận nhưng không thuộc hiện diện thực của phiên | `PK-106`: 1 kiện |
| EPC chưa xác định | `EPC-X`: 1 EPC, không tính thành kiện |

**Có sáu kiện vật lý tại khu nhận, nhưng chỉ năm kiện khớp bảng kê.** Đây là kết luận mà phép so tổng đơn thuần không thể cung cấp.

Nếu chính sách cho phép nhận một phần, phiên được chốt “nhận có chênh lệch” với năm kiện đúng bảng kê đã nhận, một kiện dự kiến chưa nhận và một kiện ngoài chuyến được giữ chờ. Nếu chính sách bắt buộc xử lý xong chênh lệch trước khi chốt, phiên vẫn ở trạng thái chờ. Dù theo phương án nào, không sửa bảng kê âm thầm để làm biến mất chênh lệch.

### Sản phẩm đầu ra: hồ sơ chốt phiên có chênh lệch

Để hoàn tất kịch bản này, chọn chính sách minh họa: giám sát kho B được duyệt nhận một phần sau kiểm thực; kiện ngoài chuyến phải ở khu chờ; EPC chưa rõ được theo dõi như ngoại lệ nhận dạng riêng và không làm tăng số kiện. Người nhận đã lập phiếu kiểm thực `COUNT-028` cho tập `P`; giám sát xác nhận kết quả và biên bản `HANDOVER-028` theo bảng sau. Các mã chứng từ là mã giả định của chính ví dụ.

| Đối tượng | Quyết định cuối | Bằng chứng và trách nhiệm tiếp theo |
|---|---|---|
| `PK-101`, `PK-102`, `PK-103`, `PK-104` | Nhận tại kho B, mỗi kiện đúng một giao dịch | `COUNT-028`, nhật ký quan sát và xác nhận `HANDOVER-028`; kho B nhận trách nhiệm từ mốc chốt |
| `PK-105` | Nhận tại kho B bằng kiểm thực bổ sung | `COUNT-028` ghi xác minh nhãn, người kiểm và lý do thiếu đọc; không sửa thành “RFID đã đọc” |
| `PK-106` | Chưa nhận trong phiên `RCV-028` | Biên bản ghi thiếu theo bảng kê; điều phối chuyến `TR-028` phối hợp bên giao làm rõ, chưa ghi chuyển trách nhiệm nhận sang kho B |
| `PK-199` | Giữ chờ hàng ngoài chuyến, không nhập tồn khả dụng chuẩn | Người nhận kho B chịu trách nhiệm bảo quản tại khu chờ; giám sát phối hợp điều phối xác định bàn giao đúng, không bù cho `PK-106` |
| `EPC-X` | Ngoại lệ nhận dạng còn mở, không quy thành kiện | Người quản trị dữ liệu được phân công kiểm tra ánh xạ với bằng chứng được phép; không tự gán mã kiện |
| Phiên và các vận đơn | Phiên “đã xác nhận có chênh lệch”; `WB-51`, `WB-52` đủ kiện tại bước nhận kho; `WB-53` chưa đủ | Lưu bản bảng kê 2, danh sách chênh lệch, người duyệt và mốc chốt; không suy thành giao cho khách hoặc hoàn tất COD |

`R` trong ví dụ là ảnh chụp dữ liệu đầu vào đối chiếu. Sau khi phát hiện `PK-106` bị đọc từ khu bên cạnh, hồ sơ phải gắn kết luận “không thuộc hiện diện thực của phiên” cho quan sát đó và loại nó khỏi căn cứ nhận; không xóa sự kiện gốc hoặc viết lại ảnh chụp để che mất nguyên nhân lệch.

Bộ quy tắc bàn giao dưới đây là một phần của sản phẩm BA, không phải mặc định của mọi kho:

| Điều kiện đã xác minh | Quyết định | Tác động bị cấm |
|---|---|---|
| Kiện thuộc `E ∩ P`, người chốt có quyền, chưa có cùng giao dịch nhận | Xác nhận nhận đúng mã kiện; ghi nguồn bằng chứng RFID hoặc bổ sung theo thực tế | Nhận hai lần vì nhiều quan sát hoặc nhiều thẻ |
| Kiện thuộc `E` nhưng không thuộc `P` sau kiểm thực hoàn tất | Ghi thiếu tại bước bàn giao, giao điều phối xử lý | Dùng tổng số hoặc một quan sát lẫn vùng để nhận bù |
| Kiện thuộc `P` nhưng ngoài `E` | Ghi hàng ngoài chuyến và người giữ hàng tại khu chờ | Sửa ngầm bảng kê để đưa vào số nhận đúng chuyến |
| EPC chưa rõ hoặc mâu thuẫn | Mở ngoại lệ nhận dạng với người xử lý | Tự sinh kiện hoặc coi là kiện đang thiếu |
| Sự kiện tới sau chốt hoặc yêu cầu xác nhận bị gửi lại | Bổ sung lịch sử/rà soát hoặc trả kết quả cũ theo loại sự kiện | Tự mở lại phiên hoặc tạo tác động tồn kho mới |

Ba tiêu chí nghiệm thu cụ thể cho bộ hồ sơ này:

- **Given** bảng kê 2 và `COUNT-028` như trên, **When** giám sát hợp lệ duyệt nhận một phần, **Then** chỉ `PK-101`, `PK-102`, `PK-103`, `PK-104`, `PK-105` đổi sang đã nhận tại kho B; `PK-106` còn thiếu và `PK-199` ở khu chờ.
- **Given** kết quả `HANDOVER-028` đã được ghi, **When** cùng yêu cầu xác nhận được gửi lại, **Then** trả kết quả đã chốt, không tạo thêm giao dịch nhận cho năm kiện.
- **Given** phiên đã chốt bằng kiểm thực cho `PK-105`, **When** sự kiện quan sát cũ của kiện đó mới đồng bộ, **Then** lưu hai mốc giờ và liên kết tới phiên đã chốt, không nhận thêm lần nữa; nếu bằng chứng mâu thuẫn thì tạo yêu cầu rà soát có người xử lý.

**Vì sao chọn thiết kế này:** (1) đối chiếu theo mã kiện giữ được danh tính phần thiếu/thừa dù tổng bằng nhau; (2) tách ảnh chụp quan sát và quyết định nhận cho phép giải thích đọc sót/lẫn vùng mà không sửa lịch sử; (3) ghi rõ người duyệt, người giữ hàng và người xử lý phần thiếu tránh khoảng trống trách nhiệm; (4) khóa tác động theo giao dịch bàn giao giúp đồng bộ lại không nhân đôi tồn kho. Nhánh ngoại lệ vẫn có lối xử lý nghiệp vụ mà không đòi hỏi sao chép thẻ hay can thiệp thiết bị.

## 6. Kiểm đếm thực cần được thiết kế như một quy trình bằng chứng

Không nên mặc định dữ liệu thủ công luôn đúng và thiết bị luôn sai, hoặc ngược lại. Kiểm đếm thực có thể nhầm nhãn, đếm hai lần hoặc lẫn hàng từ phiên khác. Một quy trình đủ rõ gồm:

1. **Cố định phạm vi:** xác định khu kiểm, danh sách phiên và trách nhiệm giữ hàng. Ghi nhận mọi di chuyển phát sinh trong lúc xác minh.
2. **Tạo danh sách cần kiểm:** ưu tiên các kiện thiếu đọc, ngoài bảng kê, chưa ánh xạ và các điểm nghi ngờ lẫn vùng đọc. Với phiên yêu cầu kiểm toàn bộ, danh sách phải bao phủ toàn bộ hàng của phiên.
3. **Xác minh từng kiện:** quan sát kiện, đọc hoặc quét nhãn kiện, ghi tình trạng bao bì nếu có dấu hiệu bất thường. Không suy ra đủ kiện con chỉ từ thẻ đơn vị gom.
4. **Lưu bằng chứng:** ai kiểm, lúc nào, vị trí, phương thức, mã kiện, lý do bổ sung hoặc loại khỏi kết quả RFID. Ảnh hoặc chứng từ được lưu khi chính sách yêu cầu.
5. **Kiểm tra độc lập khi cần:** chênh lệch ảnh hưởng bàn giao, tồn kho hoặc trách nhiệm phải được người có quyền xác nhận; người tự sửa số liệu không nên đồng thời tự phê duyệt ngoại lệ đó.
6. **Chốt kết quả:** giữ cả quan sát ban đầu và quyết định cuối, không thay bản gốc bằng số đã chỉnh.

Nếu nhãn không đọc được và chưa xác minh được danh tính, đánh dấu kiện chưa xác định tại khu chờ. Không gán mã của một kiện đang thiếu chỉ vì kích thước hoặc tổng số có vẻ phù hợp.

Trong trường hợp hàng bị tách hoặc đóng gói lại hợp lệ, cần quy trình tạo quan hệ kiện cũ - kiện mới, cập nhật bảng kê theo phiên bản và lưu lý do. RFID chỉ quan sát thẻ; nó không tự biết một kiện đã được tách thành hai.

## 7. Quy tắc chuyển trạng thái: nhận dạng chưa phải bàn giao

Nên tách trạng thái chất lượng quan sát, trạng thái phiên đối chiếu và trạng thái nghiệp vụ của kiện. Nếu dùng chung một trường “đã nhận”, hệ thống rất dễ chuyển sai khi dữ liệu đến muộn.

Một bộ trạng thái minh họa cho phiên:

| Trạng thái phiên | Ý nghĩa | Điều kiện chuyển đi |
|---|---|---|
| Mở | Được phép tiếp nhận quan sát cho phạm vi đã chốt | Người tác nghiệp yêu cầu đối chiếu hoặc đóng nhận |
| Đang đối chiếu | Đã có danh sách so sánh và ngoại lệ | Có kết quả xác minh hoặc cần bổ sung kiểm đếm |
| Chờ xử lý chênh lệch | Còn thiếu kiện, thừa kiện hoặc nhận dạng chưa rõ | Người có quyền giải quyết theo chính sách |
| Đã xác nhận không chênh lệch | Đủ điều kiện chốt, không còn ngoại lệ cản trở | Chỉ điều chỉnh bằng luồng có lưu vết |
| Đã xác nhận có chênh lệch | Chính sách cho phép chốt và đã ghi trách nhiệm phần lệch | Theo dõi xử lý ngoại lệ riêng, không xóa số lệch |

Trạng thái của một kiện chỉ chuyển từ “đang vận chuyển tới kho B” sang “đã nhận tại kho B” khi thỏa điều kiện nhận đã được phê duyệt, chẳng hạn:

```text
Đúng mã kiện và đúng điểm đến
AND thuộc bảng kê hiệu lực hoặc được tiếp nhận ngoại lệ có phê duyệt
AND hiện diện / bàn giao được xác minh theo phương thức được phép
AND phiên và người xác nhận hợp lệ
AND chưa áp dụng cùng giao dịch nhận trước đó.
```

Quy tắc thực tế có thể cho phép tự xác nhận với phiên đạt điều kiện kiểm soát chặt chẽ. Khi đó phải nêu rõ điều kiện tự động, loại ngoại lệ chặn và cơ chế kiểm tra thực được chấp thuận. Không đồng nhất “có công nghệ RFID” với “được bỏ toàn bộ bước xác minh”.

### Tổng hợp lên vận đơn và đơn hàng

Trong ví dụ, vận đơn `WB-51` có hai kiện đã nhận; `WB-52` có ba kiện đã nhận; `WB-53` còn `PK-106` chưa nhận. Hệ thống có thể tổng hợp `WB-51`, `WB-52` là đủ kiện tại bước nhận kho, còn `WB-53` chưa đủ. Không chuyển toàn bộ chuyến hoặc mọi đơn hàng thành “đã nhận đủ” vì tổng số kiện vật lý bằng tổng dự kiến.

Tại giao hàng chặng cuối, một vận đơn có ba kiện và mới bàn giao hai kiện có thể là giao một phần nếu chính sách cho phép. Cần biết hai kiện nào, lần giao nào, người nhận chấp nhận phần nào và bằng chứng giao hàng tương ứng. Không chỉ lưu “2/3” rồi mất danh tính phần còn lại.

### RFID không quyết định COD

Mã RFID của kiện xuất hiện tại điểm giao không chứng minh đã thu tiền. Kết quả giao phải đối chiếu với bằng chứng giao hàng; nghĩa vụ và số tiền COD phải theo quy tắc của đơn/vận đơn và bảng kê thu hộ.

Nếu cho phép giao một phần, BA phải làm rõ COD được thu toàn bộ, phân bổ theo phần được phép hay chưa được thu cho tới khi giao đủ. Không tự chia tiền theo số kiện bằng nhau. Khi bảng kê yêu cầu thu 600.000 đồng mà thực thu ghi nhận 400.000 đồng, hệ thống cần ngoại lệ lệch COD và trách nhiệm xử lý; một phiên RFID khớp không được tự đánh dấu “đã đối soát tiền”.

## 8. Những ngoại lệ cần có quy tắc trước khi triển khai

| Tình huống | Rủi ro nghiệp vụ | Cách xử lý cần đặc tả |
|---|---|---|
| Đọc lặp trong phiên | Tăng giả số lượng | Gom theo mã kiện của phiên, vẫn truy được quan sát gốc |
| Gửi lại dữ liệu sau lỗi mạng | Nhận hàng hoặc ghi tồn hai lần | Chặn tác động lặp theo khóa sự kiện và giao dịch nghiệp vụ |
| Không đọc được thẻ | Kết luận thiếu hàng sai | Kiểm tra thực, dùng phương thức bổ sung được phép và ghi lý do |
| Đọc thẻ từ khu bên cạnh | Nhận nhầm hàng chưa bàn giao | Phân loại không thuộc phiên sau xác minh, không xóa dấu vết quan sát |
| Một EPC ánh xạ hai kiện | Gộp nhầm danh tính | Chặn sử dụng EPC đó để tự xác nhận, giao người có quyền xử lý dữ liệu |
| Nhiều thẻ cùng thuộc một kiện | Đếm một kiện nhiều lần | Đếm theo mã kiện, kiểm tra hiệu lực và lịch sử thẻ |
| Chỉ đọc được thẻ bao/pallet | Tưởng đã có đủ kiện con | Kiểm tra quan hệ chứa hiệu lực và bằng chứng xác nhận kiện theo chính sách |
| Tháo bao hoặc chuyển kiện giữa pallet | Danh sách con bị lỗi thời | Tạo sự kiện tháo/gom, không dùng quan hệ chứa cũ làm bằng chứng hiện tại |
| Sự kiện thuộc phiên đã đóng tới muộn | Sửa kết quả bàn giao sau chốt | Gắn vào lịch sử và mở luồng rà soát; không tự viết lại kết quả đã duyệt |
| Bảng kê thay đổi trong khi nhận | Không xác định thiếu/thừa so với bản nào | Giữ bản gốc của phiên, nhận phiên bản mới bằng thao tác có kiểm soát và lưu chênh lệch |
| Đếm lại cho kết quả khác | Tranh chấp bằng chứng | Lưu từng lần đếm, người xác minh và kết luận phê duyệt |
| Quét tại kho sau khi đã ghi nhận giao | Ghi đè lùi trạng thái sai | Kiểm tra quan hệ sự kiện và nghiệp vụ hoàn/điều chỉnh, không dùng “bản đến cuối thắng” |

Đối với đơn vị gom đã niêm phong, doanh nghiệp có thể có chính sách nhận theo niêm phong và chứng từ. Chính sách đó phải nêu rõ mức bằng chứng, trách nhiệm và thời điểm kiểm chi tiết. Nó không làm cho một lần đọc thẻ pallet tự trở thành quan sát trực tiếp từng kiện bên trong.

## 9. Mất kết nối và cập nhật sai thứ tự

### 9.1. Phân biệt thời gian quan sát và thời gian nhận dữ liệu

Giả sử một kiện được quan sát ở cửa nhận lúc 09:12 nhưng thiết bị mất kết nối và gửi dữ liệu lúc 09:35. Phiên đã được người nhận chốt lúc 09:25 bằng kiểm đếm bổ sung. Sự kiện tới lúc 09:35 là **dữ liệu đến muộn**, không phải một lần nhận kiện mới.

Hệ thống cần giữ ít nhất:

- Thời điểm quan sát do nguồn cung cấp và chất lượng đồng hồ nếu biết.
- Thời điểm máy chủ nhận dữ liệu.
- Phiên và giao dịch bàn giao mà sự kiện đang muốn tham gia.
- Kết quả xử lý: đã góp vào đối chiếu, bổ sung bằng chứng hay chờ rà soát.

Nếu đồng hồ thiết bị không đáng tin, không chỉ sắp xếp theo giờ trên thiết bị để suy ra toàn bộ thứ tự nghiệp vụ. Cần dùng thêm phiên, chuỗi nguồn khi có và các mốc xác nhận đã được kiểm soát.

### 9.2. Kết thúc phiên khi còn dữ liệu chưa đồng bộ

Cần chọn chính sách rõ ràng thay vì để màn hình tự coi dữ liệu cục bộ là dữ liệu đã được máy chủ xác nhận:

- **Chờ đồng bộ:** chưa được chốt chính thức cho tới khi đồng bộ đủ dữ liệu bắt buộc.
- **Chốt bằng quy trình dự phòng:** được tiếp tục vận hành dựa trên kiểm đếm thực và phê duyệt phù hợp; trạng thái đồng bộ vẫn được theo dõi riêng.

Chọn phương án nào phụ thuộc vận hành, nhưng đều phải xác định ai chịu trách nhiệm, dữ liệu nào còn thiếu và cách xử lý xung đột sau kết nối lại. Không cho hàng nằm giữa hai trạng thái không ai chịu trách nhiệm chỉ vì thiết bị báo “ngoại tuyến”.

### 9.3. Nhận nhiều lần không tạo nhiều lần bàn giao

Luồng nghiệp vụ có thể diễn đạt như sau:

```text
Khi nhận một sự kiện:
  1. Kiểm tra nguồn gửi có được phép và sự kiện có đủ cấu trúc hay không.
  2. Nếu cùng sự kiện đã nhận, trả kết quả đã xử lý, không tạo tác động mới.
  3. Lưu dữ liệu gốc và kết quả kiểm tra để tra cứu.
  4. Xác định phiên và ánh xạ có hiệu lực; nếu thiếu thì đưa vào ngoại lệ.
  5. Nếu phiên còn mở, cập nhật tập quan sát duy nhất theo kiện.
  6. Nếu phiên đã chốt, chỉ bổ sung lịch sử hoặc tạo yêu cầu rà soát.
  7. Chỉ bước xác nhận bàn giao hợp lệ mới được tạo giao dịch trạng thái/tồn kho.
```

Đây là quy tắc phân tích nghiệp vụ, không phải thiết kế bắt buộc cho một nền tảng cụ thể. Đội triển khai cần bảo đảm cả việc ghi dữ liệu và phát sinh tác động được xử lý nhất quán khi có lỗi giữa chừng.

## 10. Màn hình và hồ sơ BA cần thể hiện điều gì?

### Màn hình đối chiếu

Đừng chỉ có một đồng hồ “đã đọc / dự kiến”. Người nhận cần thấy:

- Phiên, chuyến, vị trí, cấp kiểm đếm và phiên bản bảng kê đang dùng.
- Số quan sát gốc, số kiện RFID duy nhất, số kiện khớp dự kiến và số kiện thực đã xác minh, mỗi chỉ số có nhãn riêng.
- Danh sách thiếu đọc, ngoài danh sách, thiếu thực tế, nhận dạng chưa rõ và chênh lệch giữa RFID với kiểm thực.
- Trạng thái kết nối, thời điểm đồng bộ gần nhất, dữ liệu còn chờ và cảnh báo dữ liệu đến muộn.
- Từng kiện được xác nhận bằng phương thức nào, bởi ai; ngoại lệ còn ai xử lý.
- Nút chốt và lý do đang bị chặn; nếu chốt có chênh lệch, phải thấy phần nhận, phần thiếu, phần ngoài chuyến và trách nhiệm tương ứng.

Một con số “đã kiểm 6” không nên đồng thời mang ba nghĩa: đọc 6 thẻ, thấy 6 kiện và nhận đủ 6 kiện dự kiến.

### Hồ sơ phân tích tối thiểu

| Hồ sơ | Nội dung trọng tâm |
|---|---|
| Sơ đồ bàn giao | Bên giao, bên nhận, điểm đọc, khu chờ, thời điểm chuyển trách nhiệm |
| Từ điển dữ liệu | Phân biệt sự kiện, thẻ, kiện, vận đơn, đơn hàng, đơn vị gom và lần giao |
| Quy tắc ánh xạ | Cấp nhận dạng, hiệu lực thẻ, thay thẻ, lịch sử quan hệ chứa |
| Ma trận đối chiếu | Tập dự kiến, RFID, kiểm thực và cách phân loại mỗi chênh lệch |
| Bảng quyết định | Điều kiện tự động, điều kiện chặn, quyền phê duyệt nhận có chênh lệch |
| Quy tắc trạng thái | Trạng thái quan sát, phiên, kiện và tổng hợp lên vận đơn |
| Danh mục ngoại lệ | Người xử lý, thời hạn nghiệp vụ, bằng chứng và lối thoát khỏi khu chờ |
| Bộ nghiệm thu | Dữ liệu đầu vào, tác động được phép và tác động tuyệt đối không được phát sinh |

Không cần mô tả chi tiết thuật toán vô tuyến để hoàn thành các hồ sơ này. Giá trị của BA là làm rõ một quan sát thiết bị được phép thay đổi điều gì trong vận hành và phải kiểm soát bằng chứng ra sao.

## 11. Tiêu chí nghiệm thu cho một phiên nhận RFID

Các tiêu chí dưới đây giả định đã có nguồn thiết bị hợp lệ, bảng ánh xạ và quyền tác nghiệp theo cấu hình được duyệt. Kiểm thử chỉ dùng dữ liệu thử hoặc sự kiện được cấp phép, không cần giả mạo thẻ hay can thiệp kiểm soát thiết bị.

| Mã | Dữ kiện thử | Kết quả cần đạt |
|---|---|---|
| AC-01 | Một kiện thuộc bảng kê có 20 quan sát hợp lệ trong cùng phiên | Có 20 quan sát tra cứu được nhưng chỉ một kiện trong tập `R`; không phát sinh 20 lần nhận |
| AC-02 | Cùng `source_event_id` được gửi lại sau kết nối lại | Không thêm tác động tồn kho/bàn giao; có kết quả xử lý lặp rõ ràng |
| AC-03 | Hai tập dự kiến và RFID đều có 6 kiện nhưng lệch một mã | Hiển thị đúng một thiếu đọc và một ngoài dự kiến; không tự báo khớp đủ |
| AC-04 | Kiểm thực tìm thấy kiện dự kiến mà RFID bỏ sót | Cho bổ sung bằng phương thức được phép, ghi người kiểm/lý do; không sửa thành “đã được RFID đọc” |
| AC-05 | RFID thấy kiện nhưng kiểm thực không tìm thấy trong phiên | Không tự nhận kiện đó; giữ ngoại lệ tới khi có kết luận hợp lệ |
| AC-06 | EPC không có ánh xạ | Liệt kê ở nhóm chưa xác định, không tăng số kiện khớp, không tự tạo mã kiện |
| AC-07 | Một EPC đang ánh xạ mâu thuẫn tới hai kiện | Chặn tự xác nhận bằng EPC đó và chuyển người có quyền xử lý |
| AC-08 | Kiện có hai thẻ hợp lệ theo chính sách | Kết quả đếm một mã kiện; truy được cả hai quan sát và quan hệ thẻ |
| AC-09 | Chỉ đọc thẻ pallet, chưa có bằng chứng được phép cho kiện con | Không tự đánh dấu toàn bộ kiện con là đã được RFID quan sát hoặc đã kiểm thực |
| AC-10 | Sự kiện quan sát trước giờ chốt được gửi tới sau khi phiên đã chốt | Giữ cả hai mốc giờ, không tự mở lại phiên hoặc tạo lần nhận mới; có luồng rà soát |
| AC-11 | Bảng kê bản 3 đến trong khi phiên dùng bản 2 | Không âm thầm thay mẫu đối chiếu; thao tác đổi bản lưu người thực hiện và chênh lệch |
| AC-12 | Mất mạng khi nhân viên xác nhận, sau đó yêu cầu được gửi lại | Cuối cùng chỉ có một kết quả xác nhận nghiệp vụ; màn hình không báo hoàn tất khi chưa có căn cứ theo chính sách dự phòng |
| AC-13 | Một vận đơn ba kiện mới giao hai kiện trong một lần giao | Chỉ hai kiện có bằng chứng được ghi đã giao; vận đơn hiển thị giao một phần theo chính sách, kiện còn lại chưa hoàn tất |
| AC-14 | Kết quả RFID khớp nhưng số tiền thực thu COD khác bảng kê | Không đánh dấu đối soát tiền thành công; tạo ngoại lệ COD độc lập và giữ liên kết tới lần giao |
| AC-15 | Người không có quyền yêu cầu chốt có chênh lệch | Không cho xác nhận, không đổi trạng thái kiện/tồn kho; ghi nhận yêu cầu theo chính sách nhật ký |

Với ví dụ `RCV-028`, nghiệm thu phải kiểm danh sách mã cụ thể và các tác động không được xảy ra: không nhận `PK-106`, không cho `PK-199` thành hàng đúng chuyến, không coi `EPC-X` là một kiện, không xóa dấu vết RFID bỏ sót `PK-105`.

## 12. Đo hiệu quả mà không tạo động lực “làm đẹp số”

Chỉ số tốt phải giúp phân biệt thiếu hàng thật, thiếu đọc và lỗi quy trình. Không dùng tổng số lượt đọc làm số kiện xử lý thành công.

| Chỉ số | Cách hiểu và mẫu số cần chốt |
|---|---|
| Tỷ lệ đọc được trên tập kiểm thực | Số kiện trong `P ∩ R` chia số kiện đã xác minh thực và thuộc phạm vi phải có thẻ hợp lệ |
| Tỷ lệ kiện thực có nhưng RFID bỏ sót | Số kiện trong `P \ R` chia số kiện kiểm thực thuộc phạm vi đánh giá |
| Số quan sát không thuộc phiên | Các quan sát bị xác minh là lẫn phạm vi; theo dõi riêng với sự kiện chưa đủ bằng chứng |
| Tỷ lệ ngoại lệ nhận dạng | Số trường hợp EPC chưa rõ/mâu thuẫn trên đơn vị đo đã chọn và công bố, không trộn số EPC với số kiện |
| Thời gian giải quyết chênh lệch | Từ lúc phát hiện đến lúc người có quyền chốt, phân theo nguyên nhân và điểm bàn giao |
| Số giao dịch tác động lặp | Số lần nhận/tồn kho phát sinh sai do gửi lại; đây là lỗi kiểm soát, không phải năng suất |
| Tỷ lệ phiên phải dùng dự phòng | Số phiên dùng kiểm đếm bổ sung hoặc ngoại tuyến chia số phiên trong kỳ |

Trong ví dụ, nếu cả sáu kiện kiểm thực đều thuộc phạm vi cần có thẻ hợp lệ, `P ∩ R` có năm kiện nên tỷ lệ đọc được trên tập đó là `5/6 ≈ 83,3%`. Nếu chỉ đánh giá năm kiện đúng bảng kê đã tìm thấy thực tế, tỷ lệ tương ứng là `4/5 = 80%` vì `PK-105` bị bỏ sót. Hai tỷ lệ khác nhau do mẫu số khác nhau; báo cáo phải nêu rõ đang đo phạm vi nào.

Các tỷ lệ này không chứng minh nhận đủ chuyến: vẫn còn `PK-106` chưa nhận theo bảng kê. Đồng thời, một phiên nhỏ không đủ để suy rộng thành cam kết chất lượng thiết bị cho mọi loại hàng. Nếu kiểm thực chỉ lấy mẫu, phải ghi kết quả là kết quả trên mẫu, không trình bày như đã kiểm toàn bộ.

## 13. Kiểm soát truy cập và trách nhiệm dữ liệu

RFID trong bài dùng để xác nhận tác nghiệp trên hàng hóa được phép quản lý, không phải công cụ theo dõi bí mật. Phạm vi dữ liệu cần bám mục đích vận hành:

- Chỉ nhận và sử dụng sự kiện từ điểm đọc, phiên và đối tượng thuộc phạm vi cho phép.
- Phân quyền xem nhật ký, sửa ánh xạ, xác nhận kiểm đếm và duyệt chênh lệch theo trách nhiệm. Không để mọi người dùng chung quyền điều chỉnh.
- Chỉ liên kết thông tin người nhận hoặc nhân viên khi cần cho giao nhận, phân quyền và lưu vết; không đưa thông tin cá nhân không cần thiết vào mã thẻ.
- Quy định thời hạn lưu cho sự kiện gốc, chứng từ bàn giao và bằng chứng kiểm đếm theo nhu cầu nghiệp vụ và yêu cầu áp dụng của doanh nghiệp.
- Giữ lịch sử điều chỉnh, kể cả khi dữ liệu ban đầu sai. Người đọc báo cáo cần phân biệt quan sát thiết bị với quyết định của con người.
- Khi xuất hồ sơ cho bên giao hoặc đối tác, chỉ chia sẻ các kiện và bằng chứng họ được phép xem, không kèm lịch sử của các chuyến không liên quan.

Một dấu “đã xác minh” có giá trị khi biết ai xác minh, dựa trên bằng chứng gì và trong phạm vi nào. Nó không có giá trị nếu chỉ là đổi tên cho dữ liệu tự động chưa kiểm tra.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo “48 kiện đã nhận” vì có 48 quan sát | Nhầm lượt đọc với đơn vị vật lý; làm tăng số nhận và có thể ghi tồn lặp | Sai: đếm dòng nhật ký → Đúng: loại sự kiện truyền lại, gom quan sát theo mã kiện của phiên và chỉ ghi giao dịch sau xác nhận |
| Đóng phiên vì số dự kiến bằng số RFID | Chỉ so tổng nên một kiện ngoài chuyến che một kiện thiếu | Sai: chỉ kiểm tra hai tổng → Đúng: xuất danh sách `E \ R`, `R \ E`, rồi đối chiếu `P` trước khi chốt |
| Áp ánh xạ EPC mới nhất cho mọi sự kiện cũ | Bỏ hiệu lực thay thẻ; dữ liệu đồng bộ muộn có thể bị gán nhầm kiện | Sai: tra bản hiện hành bất kể thời điểm → Đúng: tra lịch sử tại thời điểm tác nghiệp; thiếu căn cứ thì giữ ngoại lệ |
| Cộng thẻ pallet với thẻ các kiện con hoặc suy đã nhận đủ từ pallet | Trộn cấp quản lý và bỏ qua việc tháo/gom; tổng kiện bị tăng hoặc xác nhận hàng không còn trong pallet | Sai: một pallet cộng ba kiện thành bốn kiện → Đúng: phân loại đối tượng, dùng quan hệ chứa có hiệu lực và bằng chứng theo chính sách |
| Sự kiện kho đến sau ghi đè trạng thái giao thành công | Nhầm giờ nhận dữ liệu với thứ tự nghiệp vụ; kiện bị lùi trạng thái, trách nhiệm giao nhận sai | Sai: bản đến cuối thắng → Đúng: đối chiếu phiên, giờ quan sát, bằng chứng và nghiệp vụ hoàn/điều chỉnh; sự kiện muộn không tự đảo giao dịch đã chốt |
| RFID khớp nên tự đóng bằng chứng giao hàng và COD | Nhận dạng bị dùng thay sự chấp nhận của người nhận và số tiền thực thu; bỏ lọt giao một phần hoặc thiếu tiền | Sai: “có thẻ = đã giao và thu đủ” → Đúng: gắn bằng chứng theo từng kiện/lần giao, đối chiếu bảng kê thu hộ riêng và mở ngoại lệ tiền khi lệch |

## Bài thực hành

Mỗi bài dưới đây là một tình huống minh họa độc lập. Chỉ dùng dữ liệu thử hoặc nhật ký của hệ thống được cấp phép; không thao tác với thẻ hay đầu đọc ngoài phạm vi cho phép.

### Bài 1. Đối chiếu danh tính và nhận một phần

Một phiên nhận theo kiện có:

```text
Dự kiến E = {A, B, C, D}
RFID sau ánh xạ và loại lặp R = {A, B, D, X}
Kiểm thực P = {A, B, C, X}
```

Có thêm một EPC chưa ánh xạ. Vận đơn `WB-A` gồm `A`, `B`; vận đơn `WB-B` gồm `C`, `D`. Chính sách cho phép nhận một phần sau khi giám sát duyệt, còn hàng ngoài bảng kê phải ở khu chờ. Giả sử kiểm thực đã hoàn tất và các danh tính trong `P` đã được xác minh.

Hãy trả lời:

1. Kiện nào thiếu đọc, ngoài dự kiến, thiếu thực tế và bị RFID bỏ sót?
2. Vì sao không thể kết luận nhận đủ dù cả ba tập đều có bốn phần tử?
3. Những kiện nào được phép xác nhận nhận theo bảng kê sau khi duyệt? Tổng hợp hai vận đơn như thế nào?
4. EPC chưa ánh xạ có được dùng để bù cho kiện thiếu không?
5. Nếu sự kiện của `C` tới sau khi chốt, có được tạo thêm một lần nhận không?

Yêu cầu đầu ra: một bảng sáu phép hiệu tập hợp, một bảng quyết định nhận theo kiện/vận đơn và giải thích ngắn cho năm câu trên.

### Bài 2. Phân biệt truyền lại, quan sát lặp và nhiều thẻ

Phiên `RCV-B` nhận theo kiện đang mở, dự kiến duy nhất `PK-B1`. Tất cả dòng dưới đây đến từ nguồn được phép `READER-B`; giờ quan sát nằm trong cùng khoảng hiệu lực ánh xạ: `EPC-B1` và `EPC-B2` cùng thuộc `PK-B1` theo chính sách hai thẻ được duyệt. `EPC-BX` chưa có ánh xạ. Chưa có kết quả kiểm thực hoặc xác nhận bàn giao.

| Dòng nhận | `source_event_id` | EPC | Ghi chú |
|---|---|---|---|
| 1 | `EV-B1` | `EPC-B1` | Quan sát gốc |
| 2 | `EV-B1` | `EPC-B1` | Bản gửi lại giống dòng 1 |
| 3 | `EV-B2` | `EPC-B1` | Quan sát mới của cùng thẻ |
| 4 | `EV-B3` | `EPC-B2` | Quan sát thẻ thứ hai của cùng kiện |
| 5 | `EV-B4` | `EPC-BX` | Quan sát chưa ánh xạ |

Yêu cầu đầu ra: ghi số dòng tiếp nhận, số sự kiện nguồn duy nhất, số quan sát duy nhất ánh xạ được, tập `R`, tập `U`; nêu tác động nhận hàng được phép ở thời điểm hiện tại. Viết hai quy tắc riêng để xử lý dòng 2 và các dòng 1/3/4 mà vẫn tra được bằng chứng.

### Bài 3. Mất kết nối và dữ liệu đến sau chốt

Phiên `RCV-C` theo bảng kê 1 có `PK-C1`, `PK-C2`. Lúc 09:25, theo chính sách dự phòng đã duyệt, giám sát chốt nhận một phần: chỉ `PK-C1` đã được kiểm thực và nhận; `PK-C2` còn thiếu, người điều phối đang xử lý. Các ánh xạ hợp lệ và nhật ký được phép sau đó đồng bộ:

| Sự kiện nguồn | Kiện | `observed_at` | `received_at` | Tình trạng |
|---|---|---|---|---|
| `EV-C1` | `PK-C1` | 09:12 | 09:35 | Chưa được máy chủ tiếp nhận trước đó |
| `EV-C1` | `PK-C1` | 09:12 | 09:36 | Gửi lại đúng sự kiện trên |
| `EV-C2` | `PK-C2` | 09:15 | 09:37 | Chưa có xác minh hiện diện thực bổ sung |

Yêu cầu đầu ra: lập bảng xử lý cho từng dòng, chỉ ra có hay không phát sinh giao dịch nhận mới; liệt kê bằng chứng/người duyệt cần có nếu muốn điều chỉnh phần thiếu `PK-C2`. Không được giả định giờ quan sát sớm hơn giờ chốt đồng nghĩa đã bàn giao.

### Bài 4. Thiết kế nghiệm thu giao một phần và lệch COD

Đơn `OD-D` có vận đơn `WB-D` gồm `PK-D1`, `PK-D2`, `PK-D3`. Lần giao `ATT-D1` có quan sát RFID hợp lệ của cả ba kiện, nhưng bằng chứng giao hàng lúc 12:00 chỉ xác nhận người nhận chấp nhận `PK-D1`, `PK-D2`; `PK-D3` bị từ chối và còn do người giao giữ chờ xử lý. Chính sách cho phép giao một phần. Quy tắc COD được duyệt phân bổ lần lượt 200.000, 300.000 và 100.000 đồng cho ba kiện; bảng kê thu hộ của riêng `ATT-D1` yêu cầu thu 500.000 đồng cho hai kiện được chấp nhận. Thực thu ghi nhận 400.000 đồng.

Lúc 14:00 hệ thống nhận thêm một nhật ký kho của `PK-D1` được quan sát lúc 09:00 trước khi đi giao, không phải nghiệp vụ hoàn hàng mới. Nhật ký này không được phép ghi đè quyết định giao lúc 12:00.

Yêu cầu đầu ra: bảng trạng thái ba kiện và vận đơn, phép tính chênh lệch COD theo đúng bảng kê của lần giao, người xử lý phần hàng/tiền và bốn tiêu chí Given–When–Then cho giao một phần, thiếu bằng chứng, lệch COD, sự kiện sai thứ tự. Không suy số tiền phải thu từ số lượng thẻ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Đáp án Bài 1

| Phép đối chiếu | Kết quả và ý nghĩa |
|---|---|
| `E \ R` | `{C}`: dự kiến chưa được RFID ghi nhận |
| `R \ E` | `{X}`: RFID thấy ngoài dự kiến |
| `E \ P` | `{D}`: kiện dự kiến chưa tìm thấy thực tế |
| `P \ E` | `{X}`: hàng ngoài bảng kê thực có |
| `P \ R` | `{C}`: thực có nhưng RFID bỏ sót |
| `R \ P` | `{D}`: RFID ghi nhận nhưng chưa được kiểm thực xác nhận trong phiên |

| Kiện / vận đơn | Quyết định sau khi giám sát duyệt |
|---|---|
| `A`, `B` / `WB-A` | Nhận hai kiện; vận đơn đủ kiện tại bước nhận kho |
| `C`, `D` / `WB-B` | Chỉ nhận `C`; `D` chưa nhận nên vận đơn nhận một phần tại bước này |
| `X` | Giữ khu chờ hàng ngoài bảng kê, không được dùng bù cho `D` |

- Chỉ `A`, `B`, `C` được xác nhận là kiện đúng bảng kê đã nhận theo quyền và chính sách đã nêu. Các kết quả nhận kho không được suy thành giao thành công cho khách.
- EPC chưa ánh xạ không được tự gán cho `D`. Sự kiện muộn của `C` chỉ bổ sung bằng chứng hoặc đưa vào rà soát, không tạo thêm lần nhận vì `C` đã được nhận bằng kiểm thực.
- Tổng bằng nhau không chứng minh cùng danh tính: `C` bị RFID bỏ sót trong khi `D` chỉ xuất hiện ở `R` và `X` là hàng ngoài bảng kê. Vì thế quyết định phải dựa trên danh sách và bằng chứng từng kiện, không phải ba con số bốn.

### Đáp án Bài 2

- Có **5 dòng tiếp nhận**, **4 sự kiện nguồn duy nhất** (`EV-B1` đến `EV-B4`), **3 quan sát duy nhất ánh xạ được** (`EV-B1`, `EV-B2`, `EV-B3`). Dòng gửi lại có thể lưu dấu tiếp nhận nhưng không tạo thêm một sự kiện nghiệp vụ mới.
- `R = {PK-B1}`, `U = {EPC-BX}`. Dòng 4 không tạo kiện thứ hai vì hai thẻ cùng ánh xạ tới một `parcel_id`; dòng 5 không được dùng để sinh hoặc bù kiện.
- Quy tắc truyền lại: cùng cặp nguồn `READER-B` và mã `EV-B1` trả kết quả xử lý cũ, không lặp tác động. Quy tắc quan sát lặp: giữ ba quan sát đã ánh xạ để tra cứu nhưng tập của phiên chỉ có một mã kiện.
- **Chưa phát sinh nhận hàng** vì dữ kiện mới là nhận dạng, chưa có bằng chứng bàn giao và xác nhận đáp ứng chính sách. Số `R` bằng dự kiến không tự tạo quyền chốt.

### Đáp án Bài 3

| Dòng | Xử lý | Giao dịch nhận mới |
|---|---|---|
| `EV-C1` đến 09:35 | Lưu quan sát muộn, liên kết với bằng chứng đã nhận `PK-C1` và phiên đã chốt; giữ hai mốc giờ | Không; `PK-C1` đã được nhận bằng kiểm thực |
| Bản gửi lại đến 09:36 | Trả kết quả của sự kiện nguồn đã xử lý; có thể giữ dấu truyền lại theo chính sách nhật ký | Không; đây không phải quan sát hay bàn giao mới |
| `EV-C2` đến 09:37 | Bổ sung lịch sử và tạo yêu cầu rà soát phần thiếu cho điều phối/giám sát | Không tự động; chỉ có quan sát cũ chưa đủ chứng minh nhận thực |

Muốn điều chỉnh `PK-C2`, cần xác minh đúng kiện, vị trí và bàn giao thực bằng nhãn/kiểm đếm, đối chiếu chứng từ bên giao với bảng kê 1 và nhật ký phiên. Giám sát có quyền duyệt điều chỉnh phải ghi lý do, căn cứ, người chịu trách nhiệm và liên kết với kết quả gốc. Nếu chưa chứng minh được, vẫn giữ thiếu. Không sửa đè phiên cũ hoặc dựa riêng vào giờ thiết bị để kết luận đã nhận.

### Đáp án Bài 4

| Đối tượng | Kết quả và trách nhiệm |
|---|---|
| `PK-D1`, `PK-D2` | Đã giao trong `ATT-D1` theo bằng chứng 12:00 |
| `PK-D3` | Chưa giao, bị từ chối; người giao tiếp tục chịu trách nhiệm giữ hàng và bàn giao theo luồng xử lý được duyệt |
| `WB-D` | Giao một phần, không phải giao đủ; chỉ tổng hợp sang `OD-D` theo chính sách đơn hàng |
| COD của `ATT-D1` | Phải thu 500.000 đồng, thực thu 400.000 đồng, thiếu `500.000 − 400.000 = 100.000` đồng; người giao giải trình, bộ phận đối soát xử lý và người có quyền duyệt kết quả |

Không lấy nghĩa vụ toàn bộ 600.000 đồng trừ thực thu vì bảng kê của lần giao này chỉ yêu cầu 500.000 đồng. 100.000 đồng phân bổ cho `PK-D3` không bị coi là khoản đã thu hoặc thiếu của lần giao phần đã chấp nhận.

1. **Given** bằng chứng hợp lệ của `ATT-D1` chỉ gồm `PK-D1`, `PK-D2`, **When** xác nhận kết quả giao một phần theo quyền, **Then** chỉ hai kiện đó đã giao và `WB-D` giao một phần, vì thẻ của kiện bị từ chối không chứng minh chấp nhận hàng.
2. **Given** RFID thấy `PK-D3` nhưng không có bằng chứng người nhận chấp nhận kiện đó, **When** tổng hợp kết quả, **Then** `PK-D3` chưa giao và vẫn có người giữ hàng chịu trách nhiệm, không được suy đủ ba kiện.
3. **Given** bảng kê `ATT-D1` là 500.000 đồng và thực thu 400.000 đồng, **When** đối soát, **Then** mở ngoại lệ thiếu 100.000 đồng cho bộ phận đối soát, chưa báo đối soát thành công dù hai kiện đã giao hợp lệ.
4. **Given** `PK-D1` đã giao lúc 12:00, **When** nhật ký kho quan sát lúc 09:00 tới lúc 14:00, **Then** lưu lịch sử nhưng không lùi trạng thái hay tạo lần giao/hoàn mới, vì đây là dữ liệu cũ đến muộn chứ không phải nghiệp vụ mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao EPC, mã kiện, mã vận đơn và mã lần giao không nên dùng thay thế cho nhau trong hồ sơ nhận hàng?
2. Khi hai tập có cùng số phần tử, điều gì còn phải kiểm chứng trước khi gọi là khớp tại một điểm bàn giao?
3. Một lần đọc thẻ pallet có đủ chứng minh mọi kiện con hiện diện không? Vai trò của hiệu lực quan hệ chứa là gì?
4. Phân biệt lỗi truyền lại với nhiều quan sát khác nhau của cùng kiện. Vì sao một lớp loại lặp là chưa đủ?
5. Vì sao chỉ sắp theo `received_at`, hoặc chỉ sắp theo `observed_at`, đều có thể làm sai thứ tự nghiệp vụ?
6. Có thể tự xác nhận bàn giao bằng RFID trong mọi trường hợp không, và vì sao dù nhận dạng khớp vẫn phải tách bằng chứng giao hàng/COD?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. EPC là mã nhận dạng đọc từ thẻ, mã kiện nhận dạng đơn vị vật lý, vận đơn là hồ sơ vận chuyển có thể chứa nhiều kiện, lần giao là một lần tác nghiệp. Quan hệ có thể nhiều-một hoặc thay đổi theo thời gian; dùng chung mã sẽ mất khả năng biết kiện nào đã nhận/giao trong lần nào.
2. Phải kiểm danh tính các phần tử, đúng cấp quản lý và phạm vi phiên, bản bảng kê, bằng chứng hiện diện/bàn giao và quyền chốt. Hai tổng bằng nhau vẫn có thể gồm một thiếu và một ngoài dự kiến, nên không đủ cho kết luận nhận đủ.
3. Không mặc nhiên đủ. Kiện có thể đã bị tháo hoặc đổi pallet; quan hệ chứa đúng thời điểm giúp biết danh sách nào còn hiệu lực nhưng không tự thay bằng chứng kiện con. Nhận theo niêm phong/chứng từ chỉ được dùng nếu có chính sách rõ mức bằng chứng và trách nhiệm.
4. Truyền lại là cùng sự kiện nguồn đến nhiều lần; quan sát lặp là nhiều sự kiện khác nhau cho cùng kiện. Cần khóa sự kiện để không xử lý truyền lại hai lần và gom theo kiện trong phiên để không đếm nhiều quan sát thành nhiều kiện; giao dịch bàn giao cũng phải chống tác động lặp.
5. `received_at` bị ảnh hưởng mất mạng nên sự kiện cũ có thể đến sau giao hàng; `observed_at` có thể sai do đồng hồ nguồn và không tự chứng minh nghiệp vụ đã được xác nhận. Cần phối hợp phiên, chuỗi nguồn khi có, chất lượng giờ và mốc phê duyệt, không dùng quy tắc bản đến cuối thắng.
6. Không. Tự xác nhận chỉ có thể áp dụng với điều kiện kiểm soát, bằng chứng và ngoại lệ chặn đã được phê duyệt. Hiện diện thẻ không chứng minh người nhận chấp nhận hàng hoặc tiền đã thu đúng; giao một phần và COD phải theo từng kiện/lần giao cùng bảng kê tương ứng.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt đơn vị kiểm là kiện hay đơn vị gom và không trộn số thẻ với số đơn/vận đơn/lần giao.
- [ ] Mỗi phiên có chuyến, điểm tác nghiệp được phép, phạm vi, người phụ trách và phiên bản bảng kê truy ngược được.
- [ ] Ánh xạ EPC có hiệu lực thời gian; EPC chưa rõ, mâu thuẫn và thẻ thay thế có luồng xử lý, không tự gán kiện.
- [ ] Kiểm thử riêng việc gửi lại cùng sự kiện, nhiều quan sát cùng thẻ và nhiều thẻ cùng kiện; mỗi giao dịch nhận chỉ tác động một lần.
- [ ] Màn hình xuất được danh sách chênh lệch giữa `E`, `R`, `P`, không chỉ hiển thị ba tổng số.
- [ ] Kiểm thực lưu danh tính kiện, người kiểm, mốc giờ, phương thức và lý do bổ sung/loại; không biến bằng chứng thủ công thành quan sát RFID giả.
- [ ] Chốt có chênh lệch yêu cầu đúng quyền và ghi phần đã nhận, còn thiếu, ngoài chuyến, khu chờ cùng người chịu trách nhiệm.
- [ ] Mất mạng, gửi muộn và sự kiện sai thứ tự không tự mở lại phiên hoặc đảo giao dịch đã chốt; mọi điều chỉnh giữ liên kết lịch sử.
- [ ] Tổng hợp vận đơn theo đúng danh tính kiện; giao một phần gắn bằng chứng theo lần giao và lệch COD được đối chiếu độc lập với bảng kê thu hộ.
- [ ] Nhật ký và chứng từ chỉ dành cho người có quyền, có thời hạn lưu theo chính sách và không chia sẻ dữ liệu chuyến khác hoặc dùng để theo dõi ngoài phạm vi cho phép.

## Kết luận

RFID là nguồn quan sát nhận dạng có thể giúp giảm thao tác và phát hiện chênh lệch sớm. Kiểm nhận logistics vẫn phải trả lời đúng ba câu hỏi: **kiện nào thực có, kiện đó thuộc bàn giao nào và bằng chứng nào cho phép đổi trạng thái**.

Một thiết kế tốt giữ riêng sự kiện gốc, tập kiện duy nhất và kết quả bàn giao; đối chiếu danh tính thay vì chỉ so tổng; có lối xử lý thiếu đọc, lẫn vùng, gửi lặp, mất mạng và dữ liệu sai thứ tự. Trạng thái giao hàng phải đi cùng bằng chứng giao hàng, còn COD phải đối chiếu riêng với bảng kê và số tiền thực thu. Nhờ vậy, tự động hóa hỗ trợ vận hành mà không làm mờ trách nhiệm giữa các lần bàn giao.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra thuật ngữ nhận dạng và mô hình dữ liệu sự kiện. Bộ quy tắc chốt phiên, phân quyền, khu chờ và COD trong bài là thiết kế nghiệp vụ minh họa cần doanh nghiệp phê duyệt, không phải yêu cầu mặc định do các chuẩn này quy định.

1. [GS1 Việt Nam — EPC / RFID](https://gs1.gov.vn/vi/standards/capture/rfid): tra phạm vi EPC/RFID và cách kết hợp RFID với mã vạch, dữ liệu trao đổi để đặt đúng vai trò của công nghệ nhận dạng trong logistics.
2. [GS1 — EPC Tag Data Standard](https://ref.gs1.org/standards/tds/): tra định nghĩa EPC và quan hệ với các khóa định danh GS1, phục vụ phân biệt mã trên thẻ với mã đối tượng nghiệp vụ; bài không yêu cầu thực hành ghi hay sao chép thẻ.
3. [GS1 — EPC Information Services Standard](https://ref.gs1.org/standards/epcis/): tra mô hình sự kiện quan sát, thời gian sự kiện/ghi nhận, điểm đọc và quan hệ gom/tách để lập từ điển dữ liệu và giữ ngữ cảnh bằng chứng.
4. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): tra từ vựng bước nghiệp vụ, tình trạng và bên nguồn/đích khi thống nhất ngữ nghĩa sự kiện với đối tác; không dùng mã bước nghiệp vụ thay cho phê duyệt bàn giao hoặc đối soát tiền.
