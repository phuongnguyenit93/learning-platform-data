# Kiểm soát lệch giờ thiết bị và giới hạn độ tin cậy của dấu thời gian

> **Trọng tâm bài học:** Phân tích dấu thời gian trong nhật ký quét mã, bàn giao và giao nhận để nhận diện lệch giờ ngoài ý muốn mà không nhầm với chậm đồng bộ. **Nguyên tắc cốt lõi:** Giữ nguyên dữ liệu gốc, tách quyết định công nhận nghiệp vụ khỏi độ tin cậy thời gian và chỉ kết luận trong phạm vi bằng chứng hỗ trợ.

## Mục tiêu học tập

- Phân biệt giờ thiết bị, giờ tiếp nhận, giờ xử lý và thời điểm hành động vật lý trong một hồ sơ giao nhận.
- Phân loại dấu hiệu lệch giờ, sai biểu diễn múi giờ và chậm đồng bộ bằng dữ liệu quan sát sẵn có.
- Tính khoảng độ lệch tại một quan sát đã liên kết, đồng thời chỉ rõ khi nào không được áp dụng khoảng đó cho sự kiện khác.
- Thiết kế quyết định riêng cho trạng thái kiện, đánh giá SLA và đối soát COD khi dữ liệu đến sai thứ tự hoặc gửi lại.
- Kiểm chứng tiêu chí nghiệm thu và lập dấu vết giải thích quyết định mà không sửa đồng hồ hay ghi đè thời gian gốc.

Một nhân viên giao nhận làm việc ngoài vùng phủ sóng có thể hoàn tất giao hàng trước khi máy chủ nhận được nhật ký quét mã. Nếu đồng hồ trên thiết bị bị lệch, nhật ký còn có thể thể hiện việc giao diễn ra trước khi kiện rời kho. Hai hiện tượng này không giống nhau: chậm đồng bộ là chậm truyền thông tin; lệch giờ là sai khác giữa đồng hồ ghi nhận và mốc thời gian tham chiếu.

Đối với BA logistics, mục tiêu không phải tìm một dấu thời gian trông hợp lý rồi thay thế tất cả các mốc khác. Mục tiêu là xác định **có thể kết luận điều gì từ từng nguồn bằng chứng**, cho phép vận hành tiếp tục khi đủ căn cứ, và giữ lại phần chưa chắc chắn để đối soát. Bài học tập trung vào việc đọc dữ liệu và kiểm tra thụ động trong hoạt động kho, trung chuyển và giao nhận thông thường; không hướng dẫn thay đổi đồng hồ hoặc can thiệp cơ chế kiểm soát.

## 1. Bốn đối tượng nghiệp vụ không được gộp thành một dòng thời gian

Trong một tình huống minh họa:

- **Đơn hàng `DH-0816`** thể hiện yêu cầu mua và thực hiện giao hàng của khách.
- **Kiện hàng `K-0816-A` và `K-0816-B`** là hai đơn vị vật lý phải được quét và bàn giao riêng.
- **Vận đơn `VD-0816`** là hồ sơ vận chuyển liên kết hai kiện trong phạm vi ví dụ này. Quan hệ giữa vận đơn và kiện phải theo mô hình của doanh nghiệp, không mặc định mọi nơi đều là một-một.
- **Lần giao `LG-01`** là một lần thực hiện giao nhận, có thể chứa kết quả khác nhau cho từng kiện.

Một dấu thời gian “đã giao” của kiện A không làm kiện B tự động trở thành đã giao. Thời điểm máy chủ nhận sự kiện của lần giao cũng không phải thời điểm phát sinh đơn hàng. Khi phân tích bất thường, trước hết phải chỉ ra được dấu thời gian thuộc đối tượng nào, hành động nào, ai ghi nhận và tại đâu.

Cần tách hai câu hỏi:

1. **Hành động có đủ bằng chứng để được công nhận không?** Ví dụ: có đúng kiện, đúng lần giao, bằng chứng giao hàng và thông tin người nhận theo quy định hay chưa.
2. **Thời điểm hành động có đủ tin cậy cho mục đích đang dùng không?** Ví dụ: đủ để hiển thị tiến độ nhưng chưa đủ để kết luận vi phạm giờ cam kết.

Một hành động có thể được công nhận trong khi thời điểm chính xác vẫn đang được xác minh. Ngược lại, đồng hồ chính xác không chứng minh rằng kiện đã được bàn giao thật.

## 2. Mỗi dấu thời gian trả lời một câu hỏi khác nhau

| Mốc thời gian | Nguồn thường gặp | Điều có thể nói | Điều không được mặc định |
|---|---|---|---|
| Thời gian sự kiện do thiết bị khai báo | Nhật ký quét mã, ứng dụng giao nhận | Thiết bị đã ghi giá trị này cho hành động này | Đây là giờ thực tế chính xác |
| Thời gian lưu vào hàng đợi cục bộ | Nhật ký ứng dụng | Ứng dụng ghi nhận một bước xử lý cục bộ | Đây là lúc kiện được giao cho người nhận |
| Thời gian máy chủ nhận sự kiện | Cổng tiếp nhận sự kiện | Máy chủ đã tiếp nhận dữ liệu vào thời điểm này theo đồng hồ của nó | Đây là lúc thao tác quét hoặc giao hàng xảy ra |
| Thời gian xử lý thành công | Hệ thống nghiệp vụ | Hệ thống đã chấp nhận và áp dụng một quyết định | Thời gian xử lý bằng thời gian hành động thực tế |
| Thời gian của nguồn tham chiếu | Hệ thống kho, cổng ra vào hoặc nguồn đã được đánh giá | Một hoạt động có liên kết nghiệp vụ được nguồn đó ghi nhận | Nguồn đó tuyệt đối chính xác hoặc độc lập với thiết bị |
| Thời gian trên ảnh, chữ ký hoặc tệp POD | Bằng chứng giao hàng | Tệp có một giá trị thời gian trong dữ liệu đi kèm | Giá trị đó độc lập nếu cũng do chính thiết bị sinh ra |

POD là bằng chứng giao hàng. Ảnh POD và nhật ký quét có thể cùng lấy giờ từ một điện thoại, vì vậy hai mốc trùng khớp không tạo thành hai nguồn xác nhận thời gian độc lập.

Máy chủ cũng có đồng hồ, múi giờ hiển thị và các bước xử lý riêng. Trước khi dùng làm tham chiếu, BA cần làm rõ nguồn nào được doanh nghiệp chấp nhận, cách giám sát độ ổn định của nguồn đó và điều kiện khiến nguồn không còn đủ tin cậy. Không lấy nhãn “server” thay cho đánh giá bằng chứng.

### Lệch đồng hồ, trôi đồng hồ và sai biểu diễn

- **Lệch đồng hồ:** tại một thời điểm quan sát, giờ thiết bị khác giờ tham chiếu.
- **Trôi đồng hồ:** mức sai khác thay đổi theo thời gian. Một quan sát đơn lẻ không xác định được tốc độ trôi.
- **Khác múi giờ hoặc sai cách biểu diễn:** hai giá trị có thể chỉ cùng một thời điểm nhưng được hiển thị khác nhau. Đây chưa phải bằng chứng đồng hồ sai.
- **Chậm đồng bộ:** dữ liệu đến hệ thống muộn sau khi đã được lưu cục bộ. Hiện tượng này có thể xảy ra ngay cả khi đồng hồ thiết bị đúng.

Ví dụ, `09:00:00+07:00` và `02:00:00Z` biểu diễn cùng một thời điểm. Một chuỗi chỉ có `09:00:00` mà thiếu ngày và múi giờ không đủ để so sánh xuyên kho, xuyên tuyến hoặc qua ngày. Chuẩn hóa cách đọc giúp so sánh đúng định dạng; nó không tự khắc phục được đồng hồ đã sai.

## 3. Thiết kế kiểm tra thụ động: phát hiện nghi vấn mà không phán quyết quá sớm

Kiểm tra thụ động sử dụng những gì hệ thống đã ghi nhận: nhật ký quét, thời gian tiếp nhận, số thứ tự trong phiên, bảng kê bàn giao, POD, bảng kê COD và dữ liệu giám sát sẵn có. Kết quả kiểm tra là dấu hiệu, mức tin cậy hoặc yêu cầu đối soát; không phải lệnh sửa thời gian gốc.

Sơ đồ dưới đây thể hiện luồng đánh giá hồ sơ, không phải quy trình chỉnh giờ. Việc chờ xác minh thời gian không tự phủ nhận một kết quả giao đã đủ bằng chứng theo chính sách.

```mermaid
flowchart TD
    A["Tiếp nhận nhật ký quét hoặc kết quả giao"] --> B["Lưu dữ liệu gốc và liên kết kiện, vận đơn, lần giao"]
    B --> C{"Trùng mã sự kiện?"}
    C -->|"Cùng nội dung"| D["Không áp dụng trạng thái hoặc COD lần hai"]
    C -->|"Nội dung mâu thuẫn"| E["Chờ đối soát xung đột và giữ dấu vết"]
    C -->|"Không trùng"| F["Đối chiếu bàn giao, POD và chứng từ thu hộ"]
    F --> G{"Đủ điều kiện nghiệp vụ?"}
    G -->|"Có"| H["Công nhận kết quả từng kiện và khoản thu có căn cứ"]
    G -->|"Chưa"| I["Chờ bổ sung bằng chứng nghiệp vụ"]
    D --> J["Đánh giá riêng nguồn giờ, múi giờ và phạm vi tin cậy"]
    E --> J
    H --> J
    I --> J
    J --> K{"Đủ căn cứ thời gian cho chỉ tiêu?"}
    K -->|"Có"| L["Đánh giá SLA theo quy tắc và khoảng đã được hỗ trợ"]
    K -->|"Không"| M["Giữ kết quả thời gian chưa đủ căn cứ"]
    L --> N["Lưu quyết định, lý do và yêu cầu rà soát còn mở"]
    M --> N
```

### 3.1. Những dấu hiệu đáng đưa vào hàng chờ kiểm tra

| Dấu hiệu quan sát | Các khả năng cần phân biệt | Cách xử lý về nghiệp vụ |
|---|---|---|
| Giờ thiết bị nằm sau giờ máy chủ nhận | Lệch đồng hồ, khác cách đọc múi giờ, tham chiếu máy chủ có vấn đề | Đánh dấu thời gian khai báo cần xác minh; kiểm tra nguồn và định dạng trước |
| Giờ “đã giao” đứng trước giờ “rời kho” | Thiết bị chậm giờ, ghi nhận muộn tại kho, ghép sai kiện hoặc sai lần giao | Kiểm tra định danh và liên kết bàn giao; không tự xóa một trong hai sự kiện |
| Nhiều sự kiện đến cùng lúc sau một khoảng gián đoạn | Đồng bộ lại sau mất mạng hoặc xử lý theo lô | Giữ thứ tự tiếp nhận riêng; không diễn giải tất cả hành động xảy ra cùng lúc |
| Cùng thiết bị có sai khác lớn đổi hướng giữa hai lần quan sát | Chất lượng nguồn giờ không ổn định, thay đổi phiên hoặc lỗi dữ liệu | Không tiếp tục dùng ước lượng cũ cho cả ca làm |
| Hai hệ thống lệch một số giờ cố định | Khác múi giờ, thiếu thông tin bù giờ hoặc đồng hồ lệch | Kiểm tra quy tắc hiển thị trước khi kết luận lỗi thiết bị |
| Một sự kiện được nhận nhiều lần | Gửi lại khi mạng chập chờn | Đối chiếu mã sự kiện và nội dung; không tạo thêm lần giao hoặc thêm tiền COD |

Chênh lệch giữa giờ thiết bị và giờ máy chủ **không đủ** để tách riêng thời gian chờ mạng và độ lệch đồng hồ. Với sự kiện offline, lấy `giờ nhận - giờ thiết bị` rồi gọi kết quả là “thời gian mất mạng” sẽ trộn ít nhất hai yếu tố chưa biết.

### 3.2. Phạm vi áp dụng của quan sát

Một thiết bị có thể được dùng qua nhiều ca, phiên ứng dụng hoặc lần khởi động. Một người giao nhận có thể đổi thiết bị trong cùng tuyến. Vì vậy, nhận định “máy của tài xế chậm khoảng 12 phút” phải đi kèm:

- Định danh thiết bị và phiên ghi nhận, không chỉ mã nhân viên.
- Khoảng thời gian có quan sát hỗ trợ.
- Nguồn tham chiếu, chất lượng và tính độc lập của nguồn.
- Các giả định khi liên hệ quan sát với sự kiện cần đánh giá.
- Điều kiện hết hiệu lực: thay thiết bị, đổi phiên hoặc xuất hiện dữ liệu mâu thuẫn.

Không lan truyền một ước lượng từ kiện A sang toàn bộ tuyến hoặc từ đầu ca sang cuối ca mà không có căn cứ. Có thể có dấu hiệu lệch giờ nhưng chưa đủ cơ sở lượng hóa mức lệch.

## 4. Dùng khoảng thời gian thay vì tạo ra một độ chính xác giả

Khi có một hoạt động được hai nguồn liên kết chắc chắn, có thể diễn giải độ lệch theo một khoảng. Gọi:

- `d` là giờ thiết bị ghi cho hoạt động đã liên kết.
- `[a, b]` là khoảng thời gian tham chiếu đủ tin cậy cho **chính hoạt động đó**.
- `o = giờ thiết bị - giờ tham chiếu`.

Khi đó, tại hoạt động được quan sát:

```text
Khoảng độ lệch quan sát được: o thuộc [d - b, d - a]

Nếu, và chỉ nếu, có căn cứ áp dụng khoảng [o_min, o_max]
cho một sự kiện khác có giờ thiết bị d_event:

Khoảng thời gian suy luận = [d_event - o_max, d_event - o_min]
```

Đây là phép diễn giải dữ liệu, không phải thao tác thay đổi đồng hồ hay sửa bản ghi sự kiện. Nếu hai bản ghi không chắc thuộc cùng hoạt động, hoặc khoảng tham chiếu không có giới hạn đủ rõ, không được trình bày kết quả như một khoảng đã được chứng minh.

### Ví dụ có giới hạn rõ ràng

Trong một lần bàn giao tại trạm, dữ liệu có sẵn xác định cùng một thao tác diễn ra trong khoảng `09:10:00–09:10:10`. Thiết bị ghi `08:58:05`, cùng ngày và cùng múi giờ `+07:00`.

```text
o_min = 08:58:05 - 09:10:10 = -12 phút 05 giây
o_max = 08:58:05 - 09:10:00 = -11 phút 55 giây
```

Quan sát này cho thấy thiết bị chậm khoảng 12 phút **tại thao tác đó**, với điều kiện liên kết và nguồn tham chiếu đúng. Nó không chứng minh thiết bị luôn chậm như vậy trong toàn bộ thời gian offline.

Giả sử bộ phận vận hành có thêm căn cứ để dùng một khoảng đánh giá rộng hơn là `-13 đến -11 phút` cho một đoạn ngắn trong cùng phiên. Với một sự kiện có giờ thiết bị `08:56:00`, khoảng suy luận sẽ là `09:07:00–09:09:00`. Phải ghi rõ đây là **khoảng suy luận có điều kiện**, không ghi “giờ thực tế là 09:08”. Nếu tính ổn định của đồng hồ trong đoạn đó chưa được hỗ trợ, chỉ giữ giả thuyết “có thể chậm giờ”, không cấp một khoảng chắc chắn.

### Không phải quan hệ nào cũng sắp được thành một hàng

Nếu khoảng thời gian của hai sự kiện chồng lấn, không thể kết luận thứ tự chỉ bằng thời gian. Nếu chúng không chồng lấn nhưng một khoảng chỉ dựa trên giả định yếu, kết luận vẫn có giới hạn tương ứng.

Số thứ tự tăng dần trong một phiên có thể hỗ trợ thứ tự **ghi nhận cục bộ** khi quy tắc sinh số đã được xác nhận. Nó không nhất thiết là thứ tự hành động vật lý: nhân viên có thể ghi nhận bổ sung sau đó. Không so sánh số thứ tự của hai thiết bị hoặc hai phiên như một dãy chung.

Trong logistics, một phần thứ tự có thể dựa trên quan hệ nghiệp vụ: bàn giao có mã biên nhận nào, kiện thuộc chuyến nào, lần giao nào trả kết quả cho kiện nào. Những quan hệ này giúp xác định tiền đề cần kiểm tra, nhưng không cho phép bịa ra sự kiện còn thiếu để làm đẹp lịch sử.

## 5. Quy tắc nghiệp vụ cho trạng thái, SLA và tiền COD

### 5.1. Đừng gói mọi quyết định trong một cờ “thời gian hợp lệ”

Nên phân biệt ít nhất ba loại kết quả:

| Kết quả đánh giá | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Xử lý sự kiện | Bản ghi có được lưu, có trùng, có liên kết đúng đối tượng không? | Lưu sự kiện một lần theo mã định danh; bản gửi lại không làm phát sinh hành động mới |
| Công nhận nghiệp vụ | Đã đủ căn cứ áp dụng chuyển trạng thái chưa? | Công nhận giao kiện A theo POD và quy tắc bàn giao đã thỏa mãn |
| Độ tin cậy thời gian | Đủ dùng cho mục đích nào? | Chưa dùng để tự động kết luận giao muộn hoặc tính phạt |

Một doanh nghiệp có thể yêu cầu xác minh trước khi công nhận một số trạng thái quan trọng. BA phải ghi rõ trạng thái nào được tiếp tục xử lý, trạng thái nào chờ và ai được phân xử. Không suy ra quy tắc chung rằng mọi sự kiện lệch giờ đều phải bị loại, hoặc mọi POD đều đủ để bỏ qua thiếu bàn giao.

Bảng quyết định minh họa sau cần được thống nhất với vận hành trước khi áp dụng:

| Tình huống | Xử lý nhật ký và trạng thái | Xử lý yếu tố thời gian |
|---|---|---|
| Đủ bằng chứng giao hàng và tiền đề bàn giao; giờ thiết bị nghi vấn | Lưu nguyên bản, công nhận kết quả kiện theo chính sách | Gắn cờ thời gian chưa chắc; không lấy giờ thiết bị làm giờ cam kết đã xác nhận |
| Thiếu liên kết bàn giao hoặc thiếu POD bắt buộc | Lưu để đối soát; chưa tự hoàn tất trạng thái tương ứng | Dù giờ có vẻ hợp lý cũng không thay thế bằng chứng còn thiếu |
| Cùng mã sự kiện, cùng nội dung, được gửi lại | Ghi nhận lần tiếp nhận bổ sung theo thiết kế; không áp dụng nghiệp vụ lần hai | Không chọn lần gửi lại làm một thời điểm giao mới |
| Cùng mã sự kiện nhưng nội dung mâu thuẫn | Giữ dấu vết, chuyển hàng chờ kiểm tra | Không chọn bản có giờ “đẹp hơn” để giải quyết mâu thuẫn |
| Sự kiện đến muộn sau trạng thái hiện tại | Lưu vào lịch sử và kiểm tra quan hệ nghiệp vụ | Không tự làm lùi trạng thái theo thứ tự nhận hoặc theo giờ thiết bị |

### 5.2. Giờ cam kết phải so với bằng chứng đủ tin cậy

Giả sử giờ giao cam kết là `09:08` và khoảng suy luận có căn cứ là `09:07–09:09`. Khoảng này nằm ở cả hai phía của mốc cam kết, nên chưa đủ kết luận đúng giờ hay muộn. Hệ thống cần thể hiện “chưa đủ căn cứ đánh giá thời gian”, không tự chọn điểm giữa để chấm SLA.

Với chính sách coi thời điểm không muộn hơn mốc cam kết là đúng giờ:

- Nếu toàn bộ khoảng đủ tin cậy kết thúc không sau mốc cam kết, bằng chứng thời gian hỗ trợ kết luận đúng giờ.
- Nếu toàn bộ khoảng đủ tin cậy bắt đầu sau mốc cam kết, bằng chứng thời gian hỗ trợ kết luận muộn.
- Nếu khoảng cắt qua mốc hoặc chất lượng bằng chứng không đạt yêu cầu, chưa tự kết luận.

Phải định nghĩa cả mức độ chính xác của mốc cam kết. “Trước 09:08”, “không muộn hơn 09:08:00” và “trong khung 09:00–09:15” là ba điều kiện khác nhau. Quy tắc có thể tính theo kiện hoặc theo toàn bộ đơn hàng; không lấy một kiện đúng giờ để chứng minh toàn bộ đơn đã hoàn tất đúng giờ.

Giờ máy chủ nhận vẫn hữu ích để đo khả năng tiếp nhận và xử lý của hệ thống. Chỉ dùng nó làm mốc đo SLA đồng bộ nếu định nghĩa chỉ tiêu đã nói như vậy. Không đổi tên chỉ tiêu “giao đúng giờ” thành “nhận dữ liệu đúng giờ” mà không thông báo.

### 5.3. Tiền thu hộ không được suy ra từ thời gian hoặc trạng thái chung

COD là tiền thu hộ. Với giao một phần, cần liên kết số tiền được phép thu, số tiền thực thu, biên nhận và bảng kê bàn giao tiền theo từng phạm vi nghiệp vụ đã thống nhất.

Một sự kiện giao đến muộn không tạo thêm khoản phải thu. Quét trùng không tăng tiền thu. Đảo thứ tự đồng bộ giữa hai kiện không chuyển tiền đã thu của kiện A sang kiện B. Đồng hồ lệch cũng không phải căn cứ sửa số tiền để làm bảng kê khớp.

Nếu phải phân ca đối soát theo giờ, cần nêu rõ mốc dùng để phân ca và cách xử lý thời gian chưa chắc chắn. Bảng kê đã khóa không bị âm thầm viết lại chỉ vì một sự kiện cũ vừa tới. Phần bổ sung phải có tham chiếu, lý do và người xử lý theo quy trình tài chính của doanh nghiệp.

## 6. Sản phẩm mẫu: hai kiện, đồng bộ ngược thứ tự

Các dữ kiện dưới đây là giả định học tập độc lập, không mô tả một lô hàng thực. Tất cả giờ đều là ngày `16/08/2025`, múi giờ `+07:00`.

Đơn `DH-0816` có hai kiện A và B trên vận đơn `VD-0816`. Tổng COD là `900.000 đồng`, được chính sách giao một phần của tình huống phân bổ `450.000 đồng/kiện`. Không có phí hoặc giảm trừ khác. Hai kiện được xác nhận rời kho và bàn giao cho người giao nhận qua hồ sơ bàn giao hợp lệ lúc khoảng `09:00`. Các sự kiện giao thuộc lần giao `LG-01`, cùng thiết bị và cùng phiên `P-07`.

| Bản ghi | Đối tượng và kết quả khai báo | Giờ thiết bị | Thứ tự cục bộ | Giờ máy chủ nhận |
|---|---|---|---|---|
| `EV-A` | Kiện A: giao thành công, thu `450.000 đồng` | `08:56:00` | `184` | `10:05:02` |
| `EV-B` | Kiện B: giao không thành công, người nhận vắng; thu `0 đồng` | `08:58:00` | `185` | `10:05:01` |
| Gửi lại `EV-A` | Cùng mã và cùng nội dung với `EV-A` | `08:56:00` | `184` | `10:05:03` |

POD của kiện A đáp ứng yêu cầu xác nhận giao hàng của tình huống, nhưng dấu thời gian trên POD lấy từ cùng thiết bị. Kiện B có đủ thông tin một lần giao không thành công theo quy trình giả định; chưa có quyết định giao lại hoặc hoàn hàng. Bảng kê COD có liên kết biên nhận của kiện A và xác nhận bàn giao `450.000 đồng`.

Nhật ký có sẵn tại trạm cho thấy một quan sát ghép đúng hành động lúc `09:10:00–09:10:10` tương ứng với giờ thiết bị `08:58:05`. Dữ kiện này hỗ trợ nhận định lệch giờ tại thời điểm quan sát, nhưng **không đủ riêng nó** để chứng minh mức lệch ổn định suốt phiên. Khoảng `-13 đến -11 phút` chỉ được dùng như giả thuyết phân tích cho đoạn trước đó, chưa là mốc thời gian được chứng nhận.

### Phân tích theo từng lớp bằng chứng

**Lớp 1: thứ tự tiếp nhận.** Máy chủ nhận `EV-B` trước `EV-A`. Điều này chỉ chứng minh thứ tự nhận, không chứng minh người giao nhận đến kiện B trước kiện A.

**Lớp 2: thứ tự ghi nhận cục bộ.** Nếu quy tắc số thứ tự của phiên `P-07` đã được xác nhận, `184` đứng trước `185` hỗ trợ việc ứng dụng ghi `EV-A` trước `EV-B`. Đây chưa phải bằng chứng độc lập về giờ vật lý hoặc khoảng cách giữa hai hành động.

**Lớp 3: tính hợp lý của thời gian.** Giờ thiết bị làm hai kết quả giao có vẻ xảy ra trước bàn giao từ kho. Quan sát tại trạm cho một khả năng giải thích là thiết bị chậm giờ. Với giả thuyết `-13 đến -11 phút`, các khoảng tương ứng sẽ là:

| Sự kiện | Khoảng suy luận có điều kiện | Giới hạn kết luận |
|---|---|---|
| `EV-A` | `09:07–09:09` | Chưa phải thời điểm giao đã xác nhận |
| `EV-B` | `09:09–09:11` | Chưa chứng minh được giờ thực tế hoặc thời lượng đi giữa hai điểm |

Hai khoảng chạm nhau tại `09:09`; bản thân chúng không đủ để chứng minh một thứ tự vật lý nghiêm ngặt. Việc giả thuyết làm lịch sử có vẻ hợp lý không nâng giả thuyết thành sự thật. Nếu không có căn cứ bổ sung cho tính ổn định của đồng hồ, phải giữ kết luận thời gian ở mức chưa xác định.

**Lớp 4: kết quả vận hành.** Theo các điều kiện bằng chứng đã cho, kiện A được công nhận đã giao. Kiện B chỉ có kết quả một lần giao không thành công; không tự chuyển sang hoàn hàng. Vận đơn và đơn hàng thể hiện giao một phần theo quy tắc tổng hợp của tình huống, không phải hoàn tất toàn bộ.

**Lớp 5: đối soát tiền.** Tiền đã thu và có biên nhận liên kết là `450.000 đồng`. Gửi lại `EV-A` không làm tổng tăng thành `900.000 đồng`. `450.000 đồng` còn lại không được coi là đã thu; nghĩa vụ xử lý tiếp phụ thuộc kết quả kiện B và chính sách sau giao không thành công. Không dùng tổng COD ban đầu để suy ra toàn bộ tiền đang nằm ở người giao nhận.

**Lớp 6: đánh giá giờ cam kết.** Nếu mốc cam kết của kiện A là `09:08`, ngay cả giả thuyết khoảng `09:07–09:09` cũng không đủ phân loại đúng giờ hoặc muộn. Trong dữ kiện thực có ở đây, khoảng đó còn chưa được chứng nhận. Kết quả phù hợp là giữ trạng thái nghiệp vụ và trạng thái đánh giá thời gian riêng biệt.

### Bộ quyết định đầu ra hoàn chỉnh

Phiếu sau tổng hợp kết quả xử lý cuối luồng theo đúng chính sách và bằng chứng của tình huống. Các mã kiện đầy đủ là `K-0816-A` và `K-0816-B`; không có thêm sự kiện giao hoặc thu tiền ngoài dữ kiện đã nêu.

| Phạm vi quyết định | Kết quả ghi nhận | Căn cứ và phần chưa được kết luận |
|---|---|---|
| Liên kết hồ sơ | `DH-0816 → VD-0816 → K-0816-A/B`; lần giao `LG-01`, phiên `P-07` | Giữ đúng phạm vi từng sự kiện, không dùng giờ nhận để đổi liên kết |
| `EV-A`, kiện A | Công nhận đã giao; công nhận thu `450.000 đồng` một lần | Đủ hồ sơ bàn giao, POD theo chính sách và biên nhận liên kết; giờ giao chính xác chưa xác minh |
| `EV-B`, kiện B | Ghi nhận một lần giao không thành công, thu `0 đồng` | Chưa có quyết định giao lại hoặc hoàn hàng; không tự suy ra một trong hai |
| Lượt nhận lại `EV-A` | Giữ dấu vết tiếp nhận, tác động nghiệp vụ bổ sung bằng `0` | Cùng mã, cùng nội dung; không tạo lần giao hoặc khoản thu mới |
| Tổng hợp đơn và vận đơn | Giao một phần, chưa hoàn tất toàn bộ | Chỉ A đã giao; tiền đã thu có căn cứ là `450.000 đồng`, còn `450.000 đồng` chưa thu |
| Đánh giá thời gian và SLA | Chưa đủ căn cứ kết luận A đúng giờ hay muộn so với `09:08` | Quan sát lệch giờ tại trạm chưa chứng minh độ ổn định trước đó; khoảng giả thuyết còn cắt qua mốc cam kết |
| Đối soát và bước tiếp | Vai trò điều phối đối soát rà soát thời gian; vận hành quyết định xử lý B theo quy trình | Giữ nguyên bảng kê đã xác nhận `450.000 đồng`; chỉ đánh giá lại khi có bằng chứng bổ sung đủ chất lượng, lưu lý do và người xử lý |

**Ba lựa chọn thiết kế và lý do:**

1. **Quyết định theo kiện và lần giao trước khi tổng hợp đơn:** tránh biến giao thành công A thành hoàn tất B, đồng thời không biến một lần giao thất bại thành quyết định hoàn hàng.
2. **Tách kết quả nghiệp vụ, khoản thu và đánh giá thời gian:** POD đủ điều kiện có thể hỗ trợ công nhận giao A nhưng không làm giờ trên điện thoại trở nên độc lập; đối soát COD vẫn dựa vào biên nhận và bảng kê.
3. **Giữ lịch sử tiếp nhận và đánh giá riêng với dữ kiện gốc:** có thể giải thích vì sao B đến trước, vì sao bản gửi lại không tăng tiền và vì sao đánh giá SLA còn chờ mà không làm mất nhật ký ban đầu.

**Nhánh ngoại lệ:** nếu xuất hiện một bản cùng mã `EV-A` nhưng khai thu `500.000 đồng`, đây là xung đột nội dung, không phải lượt gửi lại tương đương. Giữ cả hai bản để đối soát, không cộng thêm `500.000 đồng`, không âm thầm thay khoản `450.000 đồng` đã có chứng từ. Vai trò đối soát kiểm tra biên nhận và bảng kê, rồi lưu quyết định tiếp theo có truy vết nếu cần điều chỉnh; giờ của bản nào trông hợp lý hơn không quyết định bản nào đúng.

## 7. Dữ liệu cần giữ để giải thích lại quyết định

Một báo cáo đối soát không nên chỉ có “giờ cũ” và “giờ đã sửa”. Tối thiểu cần mô tả được:

| Nhóm thông tin | Nội dung cần truy vết | Lý do nghiệp vụ |
|---|---|---|
| Định danh | Mã sự kiện, kiện, vận đơn, lần giao, thiết bị và phiên | Tránh ghép sai đối tượng hoặc trùng sự kiện |
| Thời gian gốc | Giá trị gốc, thông tin múi giờ, nguồn ghi nhận | Giữ nguyên lời khai của từng nguồn |
| Tiếp nhận | Giờ nhận, kết quả tiếp nhận và các lần gửi lại liên quan | Phân biệt dữ liệu đến muộn với hành động mới |
| Bằng chứng liên quan | Mã nhật ký quét, biên bản bàn giao, POD, biên nhận và bảng kê COD | Giải thích vì sao công nhận hoặc chờ xác minh |
| Đánh giá thời gian | Nguồn tham chiếu, khoảng quan sát, giả định, phạm vi và độ tin cậy | Không biến suy luận thành dữ kiện chắc chắn |
| Quyết định | Kết quả nghiệp vụ, khả năng dùng cho SLA, lý do và phiên bản quy tắc | Tái hiện được quyết định tại thời điểm xử lý |
| Rà soát sau đó | Người xử lý theo vai trò, bằng chứng bổ sung và kết quả mới | Phân biệt đánh giá ban đầu với kết luận sau đối soát |

Giá trị suy luận phải nằm ở phần đánh giá, không ghi đè lên thời gian nguyên gốc. Khi có bằng chứng mới, có thể cập nhật kết luận bằng một bản đánh giá tiếp theo có truy vết. Không làm mất lý do hệ thống từng đưa ra kết quả trước đó.

Màn hình theo dõi có thể thể hiện: “Kiện A đã giao; giờ do thiết bị ghi 08:56; dữ liệu nhận 10:05; thời điểm giao chính xác đang xác minh”. Nếu hiển thị khoảng suy luận, cần gắn nhãn ngay cạnh khoảng và chỉ ra giới hạn, không giấu trong chú thích xa dòng dữ liệu.

Quyền xem POD và dữ liệu người nhận phải giới hạn theo vai trò. Khi trao đổi sai khác thời gian, ưu tiên mã tham chiếu và kết luận cần thiết; không đưa toàn bộ ảnh hoặc thông tin cá nhân vào báo cáo rộng chỉ để minh họa sự lệch giờ.

## 8. Tiêu chí nghiệm thu dựa trên quan sát và bằng chứng

Các tiêu chí sau dành cho luồng xử lý dữ liệu và màn hình đối soát. Chúng dùng bản ghi mẫu đã có trong môi trường kiểm thử, không yêu cầu tác động vào đồng hồ thiết bị.

| Mã | Dữ kiện đầu vào | Kết quả cần quan sát |
|---|---|---|
| `TG-01` | Hai chuỗi có cùng thời điểm: `09:00:00+07:00` và `02:00:00Z` | Hệ thống so sánh chúng như cùng một thời điểm; không báo lệch đồng hồ chỉ vì cách hiển thị |
| `TG-02` | Bản ghi thiếu ngày hoặc múi giờ cần thiết để diễn giải | Không tự gán một mốc chắc chắn mà không có quy tắc đã phê duyệt; hiển thị rõ phần thiếu hoặc giả định |
| `TG-03` | Nhật ký được nhận sau một khoảng offline, giờ thiết bị chưa được đánh giá | Giữ riêng giờ thiết bị và giờ tiếp nhận; không gọi hiệu số hai giờ là thời gian mất mạng đã xác nhận |
| `TG-04` | Thiết bị có quan sát chậm khoảng 12 phút tại một thao tác | Lưu được quan sát và phạm vi; không tự áp cho mọi sự kiện trong ngày |
| `TG-05` | `EV-B` nhận trước `EV-A`, nhưng thuộc hai kiện khác nhau | Kết quả mỗi kiện được xử lý đúng liên kết; đơn không bị hoàn tất toàn bộ chỉ vì một kiện giao thành công |
| `TG-06` | `EV-A` được gửi lại với cùng mã và cùng nội dung | Chỉ một kết quả giao và một khoản thu `450.000 đồng` được áp dụng; vẫn truy được lần nhận lại |
| `TG-07` | Cùng mã sự kiện nhưng có nội dung mâu thuẫn | Có hàng chờ kiểm tra và lý do; không âm thầm lấy bản nhận sau hoặc bản có giờ hợp lý hơn |
| `TG-08` | Đủ bằng chứng giao hàng nhưng giờ chưa chắc, theo chính sách cho phép công nhận nghiệp vụ | Trạng thái kiện và cờ đánh giá thời gian được thể hiện độc lập; không tự chấm SLA từ giờ chưa chắc |
| `TG-09` | Khoảng thời gian đủ tin cậy là `09:07–09:09`, mốc cam kết `09:08` | Kết quả thời gian là chưa đủ căn cứ; không tự chọn `09:08` làm giờ thực tế |
| `TG-10` | POD và quét mã cùng lấy giờ từ một thiết bị | Không tính chúng thành hai nguồn xác nhận thời gian độc lập |
| `TG-11` | Một phiên khác xuất hiện sau quan sát lệch giờ | Ước lượng của phiên cũ không tự được coi là còn hiệu lực cho phiên mới |
| `TG-12` | Có đánh giá lại sau khi bổ sung bằng chứng | Còn nguyên dữ liệu gốc và lịch sử quyết định; thấy được căn cứ thay đổi, không ghi đè mất dấu |

Khi nghiệm thu, cần kiểm tra cả kết quả trên màn hình và tác động xuống trạng thái, thống kê SLA, lần giao và bảng kê COD. Một giao diện ghi “cần xác minh” nhưng báo cáo phía sau vẫn tự tính phạt theo giờ thiết bị là chưa đạt yêu cầu.

Ngưỡng cảnh báo nên do vận hành và chủ sở hữu chỉ tiêu thống nhất theo mục đích sử dụng. Sai khác chấp nhận được để xem tiến độ tuyến chưa chắc phù hợp cho phân ca kho hoặc phân xử đúng giờ tại một mốc cam kết hẹp. Không lấy ngưỡng cảnh báo làm bằng chứng rằng mọi sai khác nhỏ hơn ngưỡng đều chính xác.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gọi `giờ nhận - giờ thiết bị` là thời gian mất mạng | Trộn độ trễ truyền với sai số đồng hồ; báo cáo sai chất lượng đồng bộ | Ghi là chênh lệch giữa hai nguồn; chỉ kết luận độ trễ khi có căn cứ thời gian tương ứng đủ tin cậy |
| Xem POD và quét mã cùng điện thoại là hai nguồn giờ độc lập | Hai bằng chứng cùng phụ thuộc một đồng hồ; mức chắc chắn bị thổi phồng | Ghi nguồn sinh giờ của từng bằng chứng; tách giá trị chứng minh bàn giao của POD khỏi độ tin cậy giờ trên POD |
| Áp khoảng lệch tại trạm cho toàn bộ ca hoặc thiết bị khác | Bỏ qua thay phiên, đổi máy và khả năng trôi giờ; suy ra sai thứ tự giao | Giới hạn kết luận ở quan sát đã liên kết; chỉ mở rộng phạm vi khi có căn cứ về tính ổn định và ghi rõ giả định |
| Lấy thứ tự máy chủ nhận làm thứ tự hành động rồi làm lùi trạng thái | Mạng chập chờn có thể đảo thứ tự đến; kiện đã giao bị đưa về đang vận chuyển | Xử lý theo liên kết và tiền đề nghiệp vụ; lưu sự kiện muộn vào lịch sử, không tự lùi trạng thái theo giờ nhận |
| Lấy điểm giữa khoảng `09:07–09:09` để chấm đúng giờ tại `09:08` | Tạo độ chính xác giả; có thể gán sai trách nhiệm SLA | Giữ khoảng và chất lượng bằng chứng; khoảng cắt mốc thì ghi chưa đủ căn cứ, không chọn một điểm đại diện để phán quyết |
| Quét lại kiện A làm tăng COD hoặc hoàn tất cả đơn | Gộp mã sự kiện, kiện và đơn thành một kết quả chung; sai tiền và che mất kiện B chưa giao | Nhận diện gửi lại cùng mã/cùng nội dung; áp khoản thu một lần và tổng hợp theo kết quả từng kiện |
| Ghi đè giờ gốc bằng giờ suy luận để lịch sử có vẻ liền mạch | Mất dấu vết nguồn và giả định; không giải thích được quyết định cũ | Giữ giờ gốc bất biến trong hồ sơ; đặt khoảng suy luận, phạm vi, căn cứ và phiên bản đánh giá ở phần riêng |

## Bài thực hành

Bốn bài độc lập dưới đây đều dùng dữ liệu giả định từ hồ sơ có sẵn; không yêu cầu thay đổi giờ thiết bị hoặc tạo sự cố mạng.

### Bài 1. Đọc đúng từng nguồn thời gian

**Đầu vào:** Kiện `K-B1` có hồ sơ bàn giao hợp lệ tại kho lúc `08:50:00+07:00`, ngày `17/08/2025`. Sự kiện `E-B1` và POD cùng điện thoại ghi `2025-08-17T09:00:00+07:00`; máy chủ nhận `2025-08-17T02:07:00Z`. Chưa có quan sát so sánh đồng hồ của điện thoại với nguồn tham chiếu. Giả định nguồn máy chủ đã được đánh giá cho mục đích ghi nhận lúc tiếp nhận.

**Đầu ra yêu cầu:** Đổi giờ tiếp nhận sang `+07:00`; lập ba kết luận ngắn về thời điểm tiếp nhận, tính độc lập của hai dấu giờ trên điện thoại và khả năng gọi chênh lệch bảy phút là thời gian chờ đồng bộ.

### Bài 2. Giới hạn của một quan sát lệch giờ

**Đầu vào:** Một thao tác bàn giao tại trạm ngày `18/08/2025` được liên kết chắc chắn với khoảng tham chiếu `10:20:00–10:20:20`, nguồn đủ tin cậy cho quan sát này. Cùng thao tác được thiết bị ghi `10:08:10`; tất cả cùng múi giờ `+07:00`. Nhật ký trước đó trong cùng phiên có sự kiện giao `E-B2` ghi `10:03:00`. Không có dữ kiện hỗ trợ tính ổn định của đồng hồ giữa hai hành động.

**Đầu ra yêu cầu:** Tính khoảng `o = giờ thiết bị - giờ tham chiếu` tại thao tác trạm; nêu phạm vi kết luận được phép; giải thích vì sao chưa thể cấp một khoảng giờ giao đã xác nhận cho `E-B2`.

### Bài 3. Đến sai thứ tự, gửi lại và thu hộ một phần

**Đầu vào:** Đơn `DH-B3`, vận đơn `VD-B3` có `K-B3-A` và `K-B3-B`, COD được phân bổ hợp lệ `320.000 đồng/kiện`, không có khoản khác. Hai kiện đã được bàn giao hợp lệ cho lần giao `LG-B3`. Máy chủ nhận lần lượt: `E-B3-B` báo B giao không thành công, thu `0 đồng`; `E-B3-A` báo A đã giao, thu `320.000 đồng`; rồi một bản gửi lại cùng mã và cùng nội dung `E-B3-A`. A có POD hợp lệ và biên nhận khớp bảng kê `320.000 đồng`; B có chứng cứ lần giao thất bại theo quy trình. Các giờ thiết bị đang có nghi vấn; chưa có quyết định xử lý tiếp B.

**Đầu ra yêu cầu:** Lập bảng kết quả cho A, B, toàn đơn, tiền đã thu và tác động của bản gửi lại. Thêm một kết luận về điều không thể suy ra từ thứ tự nhận và một hành động đối soát còn cần thực hiện.

### Bài 4. Thiết kế quyết định SLA và đối soát xung đột

**Đầu vào:** Kiện `K-B4` thuộc `VD-B4`, lần giao `LG-B4`, được bàn giao hợp lệ; sự kiện `E-B4` có POD đạt quy định công nhận giao. COD được phép thu `210.000 đồng`; bản đầu khai `210.000 đồng` và có biên nhận khớp bảng kê đã khóa. Một bản nhận sau cùng mã `E-B4` khai `240.000 đồng`. Nguồn độc lập đủ chất lượng chỉ xác định thời điểm giao nằm trong `14:58:00–15:02:00+07:00`, ngày `19/08/2025`. Cam kết được định nghĩa là không muộn hơn `15:00:00+07:00`. Không có quyết định phân xử bản mâu thuẫn.

**Đầu ra yêu cầu:** Viết ba tiêu chí nghiệm thu dạng Given–When–Then cho (1) phân loại thời gian, (2) bản cùng mã khác số tiền, (3) cập nhật đánh giá sau khi có bằng chứng mới. Nêu kết quả nghiệp vụ đã được hỗ trợ và trách nhiệm còn chờ; không suy đoán khoản tiền thực thu vượt chứng từ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Giờ nhận tương đương `09:07:00+07:00`; đây là thời điểm máy chủ tiếp nhận theo nguồn đã được đánh giá, không phải giờ giao. POD và quét mã lấy giờ từ cùng điện thoại nên không phải hai xác nhận thời gian độc lập. Chênh lệch biểu diễn là bảy phút nhưng chưa thể gọi là thời gian chờ đồng bộ vì chưa biết sai số đồng hồ điện thoại; hồ sơ bàn giao `08:50` cũng không xác nhận riêng độ chính xác của giờ giao.

**Bài 2.** Khoảng độ lệch tại thao tác trạm là `[10:08:10 - 10:20:20, 10:08:10 - 10:20:00] = [-12 phút 10 giây, -11 phút 50 giây]`. Kết luận được hỗ trợ chỉ là thiết bị chậm trong khoảng này tại thao tác đã liên kết, theo chất lượng nguồn tham chiếu đã cho. Cùng phiên không tự chứng minh độ lệch giữ nguyên trước đó, nên chưa được dùng khoảng này để chứng nhận thời điểm giao của `E-B2` hoặc chấm SLA của nó.

**Bài 3.** Kết quả xử lý theo hồ sơ đã cho:

| Phạm vi | Kết quả |
|---|---|
| Kiện A | Đã giao; thu `320.000 đồng` theo POD và biên nhận liên kết |
| Kiện B | Một lần giao không thành công; thu `0 đồng`; chưa tự hoàn hàng |
| Toàn đơn | Giao một phần; chưa hoàn tất toàn bộ |
| COD | Tổng đã thu có căn cứ `320.000 đồng`; còn `320.000 đồng` chưa thu |
| Bản gửi lại A | Tác động bổ sung bằng `0`; giữ dấu vết tiếp nhận |

Bản gửi lại cùng mã/cùng nội dung không phải hành động mới nên không tăng tiền hoặc số lần giao. B đến máy chủ trước không chứng minh B được giao thử trước A. Vận hành còn phải quyết định giao lại hay xử lý B theo quy trình; đồng thời giữ cờ giờ nghi vấn và đối soát nguồn thời gian trước khi phân loại SLA, không thay đổi số tiền để khớp giờ.

**Bài 4.** Một bộ tiêu chí phù hợp:

1. **Given** có khoảng giao đủ tin cậy `14:58–15:02` và mốc `15:00`, **When** đánh giá SLA, **Then** kết quả là chưa đủ căn cứ đúng giờ hay muộn và giữ nguyên khoảng cùng nguồn; vì khoảng cắt qua mốc cam kết.
2. **Given** bản `E-B4` đầu có chứng từ `210.000 đồng` và bản cùng mã khai `240.000 đồng`, **When** nhận bản sau, **Then** giữ dấu vết xung đột, chuyển vai trò đối soát kiểm tra, không cộng tiền hoặc âm thầm thay số trên bảng kê đã khóa; vì mã trùng nhưng nội dung khác không phải gửi lại tương đương. POD và bàn giao đang hỗ trợ công nhận kết quả giao; chưa có căn cứ xác nhận thực thu `240.000 đồng` hay thu thêm `30.000 đồng`.
3. **Given** hồ sơ đang chờ đánh giá thời gian hoặc phân xử số tiền, **When** có bằng chứng bổ sung được vai trò có thẩm quyền chấp nhận, **Then** lưu đánh giá kế tiếp với lý do, bằng chứng và người xử lý; giữ nguyên dữ liệu gốc và dấu vết quyết định cũ. Bảng kê đã khóa chỉ được xử lý bổ sung/điều chỉnh theo quy trình tài chính, không bị ghi đè, vì phải giải thích được trách nhiệm tiền qua mỗi bước.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng tình huống hai kiện ở phần 6, trả lời trước khi đọc gợi ý:

1. Vì sao `10:05:01` của `EV-B` không chứng minh kiện B được xử lý trước kiện A ngoài thực tế?
2. Có được lấy `10:05:02 - 08:56:00 = 69 phút 02 giây` làm thời gian kiện A chờ đồng bộ không?
3. Quan sát lúc `09:10` chứng minh được điều gì về đồng hồ thiết bị? Nó chưa chứng minh được điều gì về sự kiện `EV-A`?
4. Nếu thêm dữ kiện độc lập, đủ chất lượng, xác nhận thời điểm giao kiện A nằm trong `09:07–09:09`, đã kết luận được đạt mốc cam kết `09:08` chưa?
5. Sau ba lượt tiếp nhận trong bảng, số tiền đã thu được công nhận và trạng thái của từng kiện là gì?
6. Nếu chỉ có một bản ghi “đã giao” với giờ hoàn toàn hợp lý nhưng thiếu POD bắt buộc, kết luận nghiệp vụ có khác không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đây là giờ máy chủ nhận dữ liệu. Truyền lại, xếp hàng và xử lý có thể làm thứ tự nhận khác thứ tự ghi nhận; cần thêm bằng chứng cho thứ tự hành động vật lý.
2. Không. Phép trừ số học đúng theo các chuỗi đã cho, nhưng ý nghĩa nghiệp vụ không đúng khi giờ thiết bị chưa đáng tin. Chênh lệch chứa cả sai số đồng hồ và độ trễ tiếp nhận chưa tách được.
3. Nó hỗ trợ khoảng lệch `-12 phút 05 giây đến -11 phút 55 giây` tại thao tác được liên kết. Chưa chứng minh độ lệch giữ nguyên trước đó, nên chưa xác nhận giờ giao của `EV-A`.
4. Chưa. Ngay cả khoảng được xác nhận này vẫn cắt qua mốc `09:08`; không được dùng điểm giữa để kết luận.
5. `450.000 đồng`, chỉ tính `EV-A` một lần và đối chiếu biên nhận đã cho. A đã giao; B có một lần giao không thành công, chưa mặc định hoàn hàng. Toàn đơn là giao một phần theo chính sách tình huống.
6. Có. Thời gian hợp lý không thay thế POD bắt buộc. Phải lưu để đối soát và chưa tự công nhận kết quả giao theo quy tắc đó.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ phân biệt đơn hàng, vận đơn, từng kiện và lần giao; không tổng hợp hoàn tất đơn khi còn kiện chưa giao.
- [ ] Giờ thiết bị, giờ tiếp nhận và giờ xử lý có nguồn riêng; còn nguyên giá trị gốc, ngày và thông tin múi giờ.
- [ ] Hai cách biểu diễn cùng thời điểm được nhận diện đúng; bản thiếu múi giờ không bị tự coi là giờ giao chắc chắn.
- [ ] Quan sát lệch giờ ghi rõ thao tác liên kết, nguồn tham chiếu, khoảng quan sát và giới hạn áp dụng theo thiết bị/phiên.
- [ ] Không có kết luận thời gian chờ offline chỉ dựa trên phép trừ giờ nhận với giờ thiết bị nghi vấn.
- [ ] Trạng thái nghiệp vụ và đánh giá thời gian được lưu, hiển thị và tổng hợp báo cáo riêng theo chính sách.
- [ ] Sự kiện gửi lại cùng mã/cùng nội dung không làm tăng số lần giao hoặc COD; bản cùng mã khác nội dung đi vào đối soát.
- [ ] Sự kiện đến muộn không tự làm lùi trạng thái hoặc biến một lần giao thất bại thành hoàn hàng.
- [ ] Khoảng thời gian cắt mốc cam kết cho kết quả chưa đủ căn cứ; không dùng điểm giữa để chấm SLA tự động.
- [ ] Tiền được đối chiếu với biên nhận và bảng kê theo phạm vi đã thống nhất; bảng kê khóa không bị âm thầm viết lại.
- [ ] Đánh giá bổ sung giữ dấu vết nguồn, lý do và người xử lý; quyền xem POD và thông tin người nhận đúng vai trò.
- [ ] Nghiệm thu dùng hồ sơ quan sát hoặc bản ghi mẫu có sẵn, không yêu cầu thay đồng hồ; kết quả nhất quán trên màn hình, báo cáo SLA và bảng kê COD.

## Ghi nhớ

Điểm cốt lõi là giữ riêng **sự kiện được khai báo, bằng chứng hành động, thứ tự tiếp nhận và mức chắc chắn của thời gian**. Nhờ vậy, BA có thể thiết kế quy tắc cho kho và giao nhận vẫn vận hành khi mất mạng, mà không làm sai lịch sử bàn giao, chỉ tiêu đúng giờ hoặc trách nhiệm tiền thu hộ.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình sự kiện chuỗi cung ứng, ý nghĩa `eventTime`, `eventTimeZoneOffset` và `recordTime` để phân biệt thời gian sự kiện với thời gian ghi vào kho sự kiện. Các trường chuẩn không tự chứng nhận độ chính xác của đồng hồ tại nơi phát sinh.
- [RFC Editor — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu mục 4 về UTC và độ lệch múi giờ, mục 5.6 về định dạng dấu thời gian; dùng để đọc đúng ngày giờ có bù giờ, không để suy ra rằng giờ đã định dạng đúng thì đồng hồ cũng đúng.
- [W3C — Time Ontology in OWL](https://www.w3.org/TR/owl-time/): Tra cứu khái niệm thời điểm, khoảng thời gian và quan hệ thứ tự ở mục 3–4; bản công bố tại đường dẫn này là Candidate Recommendation Draft. Dùng làm tài liệu mô hình hóa quan hệ thời gian, không phải quy định công nhận POD, SLA hoặc COD của doanh nghiệp.

Các quy tắc công nhận giao một phần, xử lý tiền và vai trò phân xử trong bài là thiết kế minh họa của tình huống; ba tài liệu trên không thay thế chính sách vận hành đã được doanh nghiệp phê duyệt.
