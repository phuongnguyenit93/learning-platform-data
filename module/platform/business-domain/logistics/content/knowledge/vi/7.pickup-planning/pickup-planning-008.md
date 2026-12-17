# Chuyển yêu cầu giữa nhân viên mà không tạo hai lượt lấy song song

> Đổi tên người phụ trách trên màn hình không chứng minh người cũ đã ngừng đi lấy hàng, cũng không chuyển được những kiện người đó đang giữ sang người mới. Mỗi lần điều chuyển phải chốt rõ phạm vi còn phải lấy, quyền thực hiện đã kết thúc ở đâu, ai nhận việc tiếp theo và bằng chứng nào xác nhận hàng hoặc tiền thực sự đổi người giữ.

## Mục tiêu học tập

- Phân biệt chuyển quyền lấy phần còn lại với bàn giao kiện, tiền và chứng từ đã phát sinh.
- Xác định phạm vi được chuyển từ danh sách mã kiện và bằng chứng thực nhận, không từ số kiện còn lại chung chung.
- Thiết kế hai cửa chấp nhận để quyền cũ kết thúc có căn cứ trước khi người mới thực hiện.
- Xử lý bản ghi đến muộn, chỉ dẫn trùng hoặc người nhận việc từ chối mà không phục hồi quyền cũ ngầm.
- Lập bảng quyền, nhận giữ và nghĩa vụ tiền ở một mốc chốt để nghiệm thu không lấy kép.

Bài học xem xét chuyển một nhiệm vụ lấy hàng từ nhân viên A sang nhân viên B khi công việc có thể đã được nhận, đang thực hiện hoặc mới hoàn thành một phần. Mục tiêu là xây dựng yêu cầu vận hành để không phát sinh hai người cùng đến lấy một phần hàng, không nhận trùng kiện và không làm mất dấu trách nhiệm trong khoảng chuyển giao. Các mã, thời điểm, khối lượng và tiền trong ví dụ là giả định của một dịch vụ học tập, không phải quy trình mặc định của mọi hãng.

## 1. Chuyển điều gì: yêu cầu, công việc hay kiện đang giữ?

Một đơn hàng có thể chứa hàng xuất từ nhiều kho. Một yêu cầu lấy có thể được thực hiện qua nhiều lần đến nếu người gửi chỉ chuẩn bị được một phần. Vì vậy, trước khi chuyển người, cần chỉ ra đối tượng của việc chuyển.

| Đối tượng | Ý nghĩa trong bài | Khi đổi nhân viên cần giữ điều gì? |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của khách | Không tạo thêm nhu cầu hàng chỉ vì có người mới |
| Yêu cầu lấy hàng | Đề nghị nhận một phạm vi hàng tại điểm và khoảng thời gian xác định | Giữ mã yêu cầu, nguồn, phần hàng và phiên bản chỉ dẫn |
| Nhiệm vụ lấy | Công việc được giao cho một chủ thể trong phạm vi, lịch và quyền cụ thể | Giữ lần giao việc, người nhận, kết quả chấp nhận và mốc hết quyền |
| Lần đến lấy | Lần thực hiện tại điểm gửi, có thể nhận đủ, nhận một phần hoặc không nhận | Giữ kết quả thực tế; không xóa lần đến cũ để báo cáo chỉ còn một lượt |
| Kiện hàng | Đơn vị hàng vật lý có mã nhận diện | Giữ bên nhận giữ đã được xác nhận, tình trạng và chứng từ |
| Vận đơn | Phạm vi dịch vụ vận chuyển gắn với hàng | Không coi đổi người lấy là cấp thêm một nghĩa vụ vận chuyển |
| Lần giao người nhận | Công việc ở chặng giao cuối | Không lấy số lần đến lấy làm số lần giao cuối hoặc gắn POD sai công đoạn |

**Nguyên tắc duy nhất không có nghĩa mọi đơn chỉ được có một nhân viên.** Hai người có thể nhận hai phạm vi độc lập đã được phê duyệt, chẳng hạn A lấy K1–K2 tại kho Bắc, B lấy K3 tại kho Nam. Điều cần ngăn là hai quyền thực hiện đang hiệu lực cho **cùng phần hàng, cùng công đoạn và cùng khoảng thực hiện** mà không có mô hình phối hợp rõ ràng.

Ngược lại, nếu A là người lấy hàng, B chỉ là người hỗ trợ bốc xếp, không được mô tả B như một nhiệm vụ lấy độc lập. Hồ sơ phải chỉ ra người chủ trì chịu trách nhiệm xác nhận và vai trò hỗ trợ của B. Đếm đầu người không thay thế được kiểm soát phạm vi.

## 2. Ba lớp phải tách trong hồ sơ điều chuyển

### 2.1. Quyền thực hiện công việc

Quyền cho biết ai được đến điểm gửi và xác nhận lấy phần hàng nào theo phiên bản chỉ dẫn nào. Quyền có thể đã được đề nghị, đã được người nhận chấp thuận, đang có hiệu lực, chờ thu hồi hoặc đã kết thúc. Một dòng phân công đang lưu không chứng minh người ngoài hiện trường đã nhận được thay đổi.

Nếu điều phối gửi thông báo “dừng lấy” nhưng chưa xác nhận A nhận và ngừng thực hiện, hồ sơ phải thể hiện **chờ xác nhận dừng**, không ghi thành đã thu hồi xong. Việc B đã sẵn sàng cũng không cung cấp căn cứ về trạng thái thực hiện của A.

### 2.2. Trách nhiệm nhận giữ hàng

Trách nhiệm nhận giữ gắn với kiện và bằng chứng bàn giao. A đã nhận K1–K2 thì những kiện đó vẫn do A giữ theo mốc đã được xác nhận, dù quyền đến lấy K3–K4 của A đã kết thúc. Muốn đổi bên giữ K1–K2 phải có một bàn giao riêng: kiểm mã, tình trạng, bên giao, bên nhận và kết quả từng kiện.

Không được chọn B làm người phụ trách rồi tự chuyển toàn bộ kiện sang “B đang giữ”. Điều đó tạo ra một bàn giao không xảy ra, gây sai đầu mối khi kiện mất dấu hoặc kho nhận thiếu.

### 2.3. Trách nhiệm đối với tiền và chứng từ

Nếu người lấy được phép thu phí từ người gửi, khoản đó phải có loại tiền, nghĩa vụ, chứng từ, người thực thu và người tiếp nhận quỹ riêng. Không gộp phí lấy hàng với COD sẽ thu từ người nhận ở chặng sau. B nhận nhiệm vụ còn lại không tự trở thành người đang giữ tiền A đã thu.

Trong bài này, ví dụ chính không thu tiền tại điểm lấy. COD chỉ được ghi thực thu khi có sự kiện thu hợp lệ ở chặng giao. Việc yêu cầu lấy chuyển người không tạo lại số COD kế hoạch và không xóa khoản thu/nộp đã phát sinh.

## 3. Điều kiện chuyển theo mức độ đã thực hiện

Không cần một cách xử lý duy nhất cho mọi trạng thái. Bảng quyết định sau là một sản phẩm phân tích cần được thống nhất với đơn vị vận hành.

| Tình trạng xác minh của nhiệm vụ A | Phạm vi có thể chuyển | Điều kiện trước khi cho B thực hiện | Việc phải giữ lại |
|---|---|---|---|
| Chưa phát hành, A chưa nhận việc | Phạm vi chưa giao ra hiện trường | Kiểm lịch/năng lực B, phát hành và được B chấp nhận | Lịch sử thay đổi kế hoạch và lý do |
| Đã phát hành, chưa rõ A đã nhận hay chưa | Chưa chốt được | Thu hồi có kết quả hoặc xác minh A chưa thể thực hiện; không suy từ thiếu dấu đọc | Thông báo, mốc liên hệ và người chịu trách nhiệm xác minh |
| A đã nhận việc nhưng chưa đến | Phần hàng chưa thực nhận | A xác nhận dừng đúng nhiệm vụ/phạm vi; kiểm không có kết quả nhận hàng đang chờ | Lần giao việc A và bằng chứng kết thúc quyền |
| A đang tại điểm gửi | Chỉ phần chưa nhận sau kiểm đếm | Chốt phạm vi thực nhận và phần còn lại với A/người gửi, rồi chấp thuận chuyển | Lần đến, kết quả từng kiện, người giữ từng phần |
| A đã nhận một phần | Phần chưa được A hoặc bên khác nhận | Tách rõ phần đã nhận, phần chờ lấy; B chỉ nhận phần còn lại | Chứng từ nhận của A và nghĩa vụ bàn giao kho |
| A đã nhận đủ | Không còn nhu cầu lấy của phạm vi đó | Không mở lượt lấy mới; nếu cần đổi người chở thì dùng bàn giao nhận giữ riêng | Kết quả nhận đủ, lịch sử và chứng từ |
| A mất liên lạc, hàng chưa rõ ở đâu | Chưa được tự coi là còn tại người gửi | Xác minh tại người gửi/đầu mối hiện trường, bảo toàn hồ sơ, quản lý cho quyết định theo căn cứ | Trạng thái chưa rõ và hành động kiểm soát tạm |
| A báo không thể làm nhưng người gửi đã giao hàng | Phải làm rõ nhận giữ trước | Xác định ai nhận, mã kiện và chứng từ; không cấp lại toàn bộ theo báo “không làm được” | Bằng chứng thực tế dù chưa đồng bộ |

Một chính sách có thể cho phép B đến **xác minh** thay vì đến **nhận hàng** khi A mất liên lạc. Khi đó nhiệm vụ xác minh phải được đặt tên và giới hạn rõ: không nhận lại những kiện chưa đối chiếu, không báo lấy thành công và không thu tiền chỉ vì đã tới điểm. Không dùng một nhiệm vụ xác minh như cách lách điều kiện cấp quyền lấy.

## 4. Quy trình điều chuyển có hai cửa chấp nhận

Hai cửa gồm: **kết thúc quyền thực hiện cũ đối với phạm vi chuyển** và **chấp nhận nhiệm vụ mới đúng phạm vi**. Bàn giao hàng hoặc tiền, nếu có, là những việc liên quan nhưng độc lập.

```mermaid
flowchart TD
    A["Đề nghị chuyển người lấy"] --> B["Chốt yêu cầu, phiên bản và phần hàng"]
    B --> C["Xác minh việc đã làm và bên đang giữ"]
    C --> D{"Phạm vi còn lại đủ rõ?"}
    D -->|Không| E["Giữ chuyển chờ và giao người xác minh"]
    E --> C
    D -->|Có| F["Yêu cầu người cũ dừng đúng phạm vi"]
    F --> G{"Có căn cứ đã dừng?"}
    G -->|Chưa| E
    G -->|Có| H["Kết thúc quyền cũ, giữ kết quả đã nhận"]
    H --> I["Kiểm lịch, năng lực và quyền người mới"]
    I --> J["Người mới chấp nhận chỉ dẫn có hiệu lực"]
    J --> K["Thực hiện nhận phần hàng còn lại"]
    K --> L["Đối chiếu nhận giữ, chứng từ và nghĩa vụ còn mở"]
```

### 4.1. Tiếp nhận đề nghị và giữ một chủ hồ sơ

Đề nghị cần lý do, người đề nghị, yêu cầu gốc, nhân viên nguồn/đích, phạm vi dự kiến, lịch và hạn cần có quyết định. Một người điều phối chịu trách nhiệm theo dõi hồ sơ chuyển đến khi có kết quả; không để hai điều phối viên cùng xử lý độc lập chỉ vì nhận hai cuộc gọi.

Khi nhận lại chính đề nghị đó, người vận hành phải nhìn thấy kết quả hiện có thay vì tạo thêm hồ sơ chuyển. Nếu nội dung đã khác, cần xác định đó là bản sửa hoặc một đề nghị mới, không tự trộn phần mới vào quyết định đã chấp thuận.

### 4.2. Chốt phần đã thực hiện

Phần đã lấy phải có mã kiện hoặc danh sách phần hàng đủ để phân biệt; kèm mốc nhận, bên giao, bên nhận và mức kiểm. Phần chưa lấy cũng cần được xác nhận còn sẵn tại điểm nào, điều kiện sẵn sàng và khả năng người gửi giữ hàng đến lúc B tới.

Đếm “A nhận hai kiện trong bốn kiện” chưa đủ nếu không biết là K1–K2 hay K3–K4. Ghi “còn hai kiện” không cho phép B tự chọn hai kiện bất kỳ trong kho. Nếu người gửi dán lại nhãn, phải giữ liên kết kiện gốc trước khi dùng danh sách chuyển.

### 4.3. Kết thúc quyền cũ có bằng chứng

Bằng chứng có thể là xác nhận trong công cụ giao việc hoặc kênh thay thế được quy trình cho phép. Với xác nhận qua điện thoại, cần lưu người xác nhận, kênh, thời điểm, mã nhiệm vụ/phiên bản, phạm vi dừng và kết quả hiện trường được đọc lại; không ghi “đã gọi” như đã nhận được đồng ý.

Cần thống nhất ai có quyền nhận xác nhận thay khi A không thể thao tác, điều kiện nào đủ và ai phê duyệt. Một quản lý nói chung “để B làm” không chứng minh A đã dừng nếu A vẫn đang đi theo chỉ dẫn cũ và không có biện pháp kiểm soát hiện trường.

### 4.4. Người mới chấp nhận, rồi mới thực hiện

B phải nhận được địa chỉ, điểm tiếp cận, giờ sẵn sàng, giới hạn phần hàng, loại chứng từ, quyền thu tiền nếu có, phiên bản có hiệu lực và kết quả nào phải trả về. Kiểm lịch/năng lực không chỉ là nhìn thấy B đang rảnh trên màn hình; phải xét tải còn lại, giờ đến, điều kiện phục vụ và công việc đã chấp thuận của B.

Trong khoảng A đã dừng nhưng B chưa chấp nhận, trách nhiệm điều phối phần còn mở thuộc chủ hồ sơ. Không ghi “đã chuyển xong” và bỏ cảnh báo chỉ vì tên B đã được lưu. Khi B từ chối hoặc không phản hồi, giữ kết quả dừng của A và tìm phương án kế tiếp; không tự phục hồi quyền A mà không thông báo và kiểm lại hiện trạng.

## 5. Hồ sơ tối thiểu để chứng minh không lấy kép

Hồ sơ cần đủ để người khác tái dựng quyết định, không nhất thiết phải là một màn hình duy nhất hoặc một mô hình phần mềm cụ thể.

| Nhóm dữ kiện | Nội dung cần có | Câu hỏi nghiệm thu |
|---|---|---|
| Liên kết yêu cầu | Mã yêu cầu gốc, khách, điểm lấy, nguồn gửi | Hai bản tin có phải cùng một nghĩa vụ? |
| Phạm vi hàng | Mã kiện/dòng hàng, số lượng và đơn vị, phần đã nhận/còn lại | B được lấy chính xác phần nào? |
| Quyền cũ | Nhân viên, mã giao việc, phiên bản, lịch và phạm vi | Chỉ dẫn nào A có thể vẫn đang dùng? |
| Kết quả xác minh | Thực nhận, đang giữ, chứng từ và mốc sự việc | Hàng thực tế ở đâu theo căn cứ gần nhất? |
| Chấm dứt quyền | Ai xác nhận, dừng phần nào, thời điểm, căn cứ | Tại sao có thể cho người mới đi lấy? |
| Quyền mới | Người nhận việc, nội dung đã chấp nhận, phiên bản và mốc hiệu lực | B đã chấp nhận hay mới chỉ được đề nghị? |
| Chứng từ thực hiện | Mã sự kiện, lần đến, kiện, người giao/nhận và tình trạng | Có chứng minh được việc nhận hàng không? |
| Liên kết tiền | Loại khoản, người thu/nộp, chứng từ liên quan nếu phát sinh | Có đang thu trùng hoặc gán nhầm người giữ tiền? |
| Ngoại lệ | Người xử lý, hạn, quyết định tạm và điều kiện đóng | Phần chưa rõ có đầu mối đến khi giải quyết? |

Khi kiểm tra xung đột, cần so **phạm vi còn được phép thực hiện** thay vì chỉ so trạng thái “đang hoạt động” của toàn nhiệm vụ. A có thể vẫn có công việc bàn giao K1–K2 vào kho, trong khi B có quyền lấy K3–K4. Hai công việc này không phải lấy kép. Nếu A và B cùng có quyền lấy K3, dù hai nhiệm vụ có mã khác nhau, đó vẫn là xung đột phải chặn.

Các cơ chế như mã phiên bản, khóa công việc hoặc thời hạn xác nhận có thể giúp thực thi điều kiện trên, nhưng người phân tích không nên coi một tên kỹ thuật là bằng chứng về kết quả vận hành. Hết thời hạn trên hệ thống không chứng minh người cũ đã dừng, kiện vẫn ở người gửi hay tiền đã được nộp.

## 6. Ví dụ hoàn chỉnh: A đã lấy hai kiện khi đề nghị chuyển đến

### 6.1. Dữ kiện và chính sách giả định

Khách S có yêu cầu `YC-680`, liên quan đơn `DH-680`, vận đơn `VD-680`, lấy tại điểm `S-01`. Bốn kiện dự kiến đều có mã riêng:

| Kiện | Khối lượng cả bì đã được xác nhận cho bài tập | COD kế hoạch được phân bổ |
|---|---:|---:|
| K1 | 10 kg | 200.000 đồng |
| K2 | 10 kg | 300.000 đồng |
| K3 | 12 kg | 400.000 đồng |
| K4 | 8 kg | 100.000 đồng |
| Tổng | 40 kg | 1.000.000 đồng |

Dịch vụ cho phép nhận từng kiện, giao từng kiện và thu COD theo phân bổ đã chốt. Không thu phí hoặc COD tại điểm lấy; COD thuộc bước giao người nhận sau này. Các số tiền không được suy ra từ khối lượng.

Nhiệm vụ `NV-680/V1` đã giao cho A, phạm vi K1–K4. K1–K2 sẵn sàng lúc 08:40, K3–K4 sẵn sàng lúc 10:00. A đến trước, nhận K1–K2 rồi phải về kho theo lịch; điều phối muốn chuyển phần còn lại cho B. Quy tắc của tình huống yêu cầu xác nhận A dừng phần chưa nhận trước khi cấp quyền lấy phần đó cho B; B được đến điểm trong khoảng đã chấp thuận 10:00–10:20. B đủ tải cho 20 kg còn lại.

### 6.2. Nhật ký và quyết định đúng phạm vi

| Mốc sự việc | Dữ kiện được xác minh | Kết quả cần ghi | Điều không được kết luận |
|---|---|---|---|
| 08:45 | A và người gửi xác nhận K1–K2, chứng từ BG-A, thiết bị A đang mất mạng | A nhận giữ hai kiện, 20 kg; K3–K4 vẫn tại S-01 | Toàn YC-680 đã lấy đủ hoặc cả bốn kiện ở A |
| 09:00 | Điều phối tạo đề nghị CH-680 để B lấy phần còn lại | Hồ sơ chuyển chờ xác minh; chưa cho B lấy | B đã là người đang giữ hàng hoặc quyền A đã tự hết |
| 09:08 | A được liên hệ qua kênh dự phòng hợp lệ, đọc lại đã nhận K1–K2, xác nhận không quay lại lấy K3–K4 theo V1; người gửi đối chiếu cùng danh sách | Kết thúc quyền lấy K3–K4 của A theo căn cứ đã lưu; nghĩa vụ bàn giao K1–K2 vào kho còn mở | A đã bàn giao K1–K2 cho B |
| 09:10 | Điều phối phê duyệt `NV-680/V2`, phạm vi chỉ K3–K4, gắn căn cứ CH-680 | Phát hành cho B theo phạm vi 20 kg | Yêu cầu mới có thêm bốn kiện hoặc thêm COD 1.000.000 |
| 09:12 | B chấp nhận V2 và giờ lấy, người gửi nhận thông tin đổi người | B có quyền thực hiện lấy K3–K4; hồ sơ chuyển phần này đạt điều kiện | K3–K4 đã được hãng thực nhận |
| 09:15 và 09:16 | Bản ghi nhận K1–K2 của A tại 08:45 được tải lên rồi gửi lại cùng mã sự kiện | Bổ sung chứng từ và đối chiếu với BG-A; không tăng số kiện đã nhận | Hai bản tải tạo hai lần lấy hoặc bốn kiện thực nhận |
| 09:40 | Kho W nhận đúng K1–K2 từ A, chứng từ BG-WA | W nhận giữ hai kiện; A hết nghĩa vụ nhận giữ phần này theo bàn giao | W đã nhận K3–K4 |
| 10:05 | B nhận đúng K3–K4 từ S, chứng từ BG-B | B nhận giữ hai kiện, 20 kg; tổng lấy đủ bốn kiện | Một bản quét vận đơn thay thế việc đối chiếu từng kiện |
| 10:40 | W nhận K3–K4 từ B, BG-WB hợp lệ | Kho nhận đủ bốn kiện, tổng 40 kg; công việc nhận giữ hai nhánh đã có kết quả | Đã giao người nhận hoặc đã thu 1.000.000 COD |

Không thể báo cáo “chỉ có một lần đến lấy” cho tình huống này: A và B thực sự đến trong hai lần khác nhau và nhận hai tập kiện rời nhau. Kết quả đúng là **không có hai lượt được phép lấy cùng phần hàng cùng lúc**, đồng thời lịch sử vẫn giữ cả hai lần đến thực tế.

### 6.3. Sản phẩm đầu ra của người phân tích

**Bảng quyền thực hiện sau 09:12:**

| Người/phạm vi | Quyền lấy tại S-01 | Công việc còn phải làm |
|---|---|---|
| A / K1–K2 | Đã thực hiện nhận, không lấy lần nữa | Bàn giao đúng hai kiện vào W, giữ chứng từ |
| A / K3–K4 theo V1 | Đã kết thúc theo xác nhận 09:08 | Không quay lại lấy theo chỉ dẫn cũ |
| B / K3–K4 theo V2 | Có hiệu lực sau chấp nhận 09:12 | Lấy trong lịch đã chấp thuận, đối chiếu mã và bàn giao kho |
| B / K1–K2 | Không có quyền lấy theo V2 | Không nhận từ người gửi hoặc tự xác nhận đang giữ |

**Bảng bảo toàn phần hàng:**

- Tại 09:12: 4 kiện dự kiến = 2 kiện A đã nhận + 2 kiện người gửi còn giữ; 40 kg = 20 kg + 20 kg.
- Tại 09:45: 4 kiện = 2 kiện kho W đã nhận + 2 kiện còn ở người gửi. Kết quả nhận vào mạng không bị xóa khi A giao kho.
- Tại 10:10: 4 kiện = 2 kiện W giữ + 2 kiện B giữ; không cộng thêm “hai kiện đã lấy” thành sáu vì một kiện đi qua nhiều bên.
- Tại 10:45: W nhận đủ 4 kiện/40 kg. Hai chứng từ BG-WA và BG-WB không được gộp mất nguồn để vẫn truy được bàn giao thiếu theo từng nhánh.

**Bộ tiêu chí nghiệm thu mẫu:**

1. Với CH-680 chưa có xác nhận dừng A, khi điều phối đề nghị giao cho B, hồ sơ giữ ở trạng thái chờ; B chưa được phép xác nhận lấy K3–K4.
2. Khi A xác nhận dừng chỉ K3–K4, hệ thống kết thúc đúng quyền đó và giữ nhận giữ K1–K2 ở A cho đến BG-WA, không chuyển sang B.
3. Khi B chấp nhận V2, danh sách thực hiện chỉ chứa K3–K4. Thao tác nhận K1 theo V2 phải được ngăn hoặc chuyển xác minh, không tự mở rộng phạm vi.
4. Khi cùng bản ghi 08:45 của A được gửi lại, chỉ giữ một kết quả nhận K1–K2 và liên kết lần gửi lại để tra soát; không tăng lượng đã lấy.
5. Khi bản cập nhật cũ V1 đến sau V2, không phục hồi quyền A lấy K3–K4 chỉ vì thời điểm máy chủ nhận muộn hơn.
6. Khi W nhận K1–K2, cập nhật đúng phạm vi bàn giao BG-WA; phần B còn phải lấy không bị đánh dấu đã nhận kho.
7. Nếu B chỉ nhận K3, kết quả phải giữ K4 còn mở với lý do/chủ xử lý, không đóng toàn yêu cầu bằng một ô “đã lấy”.
8. Sau khi bốn kiện vào kho, COD thực thu ở điểm lấy vẫn bằng 0 theo chính sách; không tạo khoản thu từ tổng COD kế hoạch.

### 6.4. Vì sao chọn cách thiết kế này?

- **Tách phần đã nhận khỏi phần còn lại** giúp tránh điều chuyển một kiện chỉ trên dữ liệu trong khi nó đang nằm trên xe A. Tập mã K1–K2 và K3–K4 làm rõ trách nhiệm hơn một bộ đếm “hai trên bốn”.
- **Hai cửa chấp nhận** tạo một khoảng chờ có chủ thể thay vì hai quyền đang cùng chạy. Khoảng chờ có thể ảnh hưởng lịch, nên điều phối phải theo dõi hạn và báo phương án cho người gửi; không che giấu bằng nhãn chuyển thành công sớm.
- **Tách thời điểm sự việc và thời điểm tiếp nhận** cho phép nhận hợp lệ chứng từ A gửi muộn mà không phục hồi V1 hoặc coi đó là lần lấy mới. Dữ kiện nguồn cần được kiểm chứng, không mặc định mọi bản tin đến muộn đều đúng.
- **Giữ bàn giao kho theo từng nhánh** giúp xác định nhánh nào thiếu/hỏng khi tiếp nhận. Đổi người thực hiện không làm biến mất chứng cứ hay trách nhiệm nhận giữ trước đó.

Nhánh biên độc lập: nếu tại 09:08 A không liên lạc được và người gửi cũng không chắc K3 có đã giao cho A hay chưa, không dùng bảng quyền trên như thể đã chốt xong. CH-680 giữ chờ, K3 bị khoanh cần xác minh, B không có quyền tự lấy K3. Có thể chuyển K4 độc lập chỉ khi đã xác minh K4 còn tại S, có chính sách cho tách, kết thúc xung đột quyền đối với K4 và đủ chấp thuận tương ứng. Không lấy việc K4 rõ để coi K3 cũng rõ.

### 6.5. Kiểm tra hệ quả ở giao nhận và COD

Sau khâu lấy, giả sử K1 và K3 được giao thành công có POD riêng, lần lượt thu 200.000 và 400.000 đồng. Vận đơn mới giao một phần và thực thu là **600.000 đồng**, không phải toàn bộ 1.000.000. K2 và K4 vẫn còn nghĩa vụ hàng/tiền theo tình trạng riêng.

Nếu cùng POD/phiếu thu K3 được thiết bị gửi lại sau mất mạng, không được cộng thêm 400.000. Nếu bảng kê nộp chỉ xác nhận 590.000 cho hai khoản thực thu 600.000, chênh lệch cần xử lý là **10.000 đồng**; không đổi COD kế hoạch, không đảo giao thành công và không gán khoản thiếu cho B chỉ vì B là người lấy cuối của yêu cầu.

Đầu mối tiền phải xác định từ giao dịch thực thu, người nộp và chứng từ quỹ, không từ trường người phụ trách lấy. Ví dụ này chỉ đối chiếu thu/nộp của hai khoản; chưa có dữ kiện để kết luận tiền đã chuyển cho chủ hàng.

## 7. Mất kết nối, trùng chỉ dẫn và hai người cùng xuất hiện

### 7.1. Người cũ mất mạng không đồng nghĩa đã mất khả năng hành động

A có thể vẫn nhìn thấy danh sách đã tải trước đó, gọi người gửi và tiếp tục nhận hàng. Vì vậy, thay đổi ở trung tâm cần đi kèm một quy trình dừng có thể xác minh được hoặc một biện pháp vận hành thay thế được phê duyệt. Không đặt quy tắc “không thấy online sau 5 phút thì chuyển việc ngay” nếu chưa có cách ngăn người cũ tiếp tục thực hiện ngoài hiện trường.

Mốc chờ, quyền khẩn cấp và kênh dự phòng phải được thỏa thuận trước, kèm hạn/chủ xử lý. Không biến việc mất liên lạc thành quyền mở rộng ngầm cho B. Nếu chưa đủ căn cứ để cấp lại, kết quả trung thực là chưa thể chuyển an toàn, cần xử lý ngoại lệ.

### 7.2. Một chỉ dẫn bị gửi nhiều lần

Cùng hồ sơ chuyển và cùng nội dung được gửi lại thì B cần nhìn cùng một nhiệm vụ đã nhận, không phát sinh lịch mới, mã vận đơn mới hoặc nhãn kiện mới. Nếu hai bản đề nghị khác nhau cùng nhằm K3–K4, điều phối cần phát hiện chúng tranh cùng một phạm vi trước khi chốt.

Bản gửi cùng mã nhưng nội dung khác, chẳng hạn bản đầu K3–K4 rồi bản sau chỉ K4, không được tự coi là gửi lại giống nhau. Cần xác minh bản nào là sửa đổi được chấp thuận, hiệu lực từ lúc nào và có nhận hàng nào đã xảy ra theo bản cũ.

### 7.3. Kết quả cũ đến muộn hoặc mâu thuẫn

Kết quả có mốc phát sinh trước khi dừng có thể chứng minh một phần việc đã thực hiện. Cần đối chiếu bằng chứng và tính lại phần còn lại trước khi B nhận. Không bác bỏ một bàn giao thực tế chỉ vì người thực hiện hiện đã hết quyền.

Ngược lại, một xác nhận ghi phát sinh sau mốc A đã dừng đối với K3 là xung đột cần xác minh. Hệ thống không nên tự chấp nhận thành lấy hợp lệ, nhưng vẫn phải lưu nguồn và xử lý hàng có thể đã bị cầm giữ. Từ chối hiệu lực bản tin không khiến kiện đang trên xe tự xuất hiện lại ở kho người gửi.

### 7.4. A và B cùng đến điểm lấy

Không để người gửi tự quyết bằng cách “ai đến trước thì lấy” nếu điều đó trái quyền và phạm vi đã chốt. Nhân viên cần dừng phần xung đột, đối chiếu chỉ dẫn cùng người điều phối; không quét lại để tranh quyền hoặc chia kiện tùy ý. Người gửi được thông tin về ai tiếp tục, danh sách được nhận và căn cứ bàn giao.

Nếu một người đã nhận một phần, ghi mã thực nhận và bảo toàn nhận giữ trước khi giải quyết phần còn lại. Với kiện không xác định được ai đang giữ, mở hồ sơ tìm/đối chiếu có đầu mối, không ghi cả hai đã nhận rồi xử lý số đếm về sau.

## 8. Chuyển nhiệm vụ khác với bàn giao hàng giữa hai nhân viên

Có hai tình huống thường bị gọi chung là “chuyển đơn”:

- **Chuyển việc chưa làm:** B đến người gửi lấy phần còn lại. Không có bàn giao hàng A → B đối với phần đó.
- **Chuyển chở hàng đã nhận:** A đang giữ kiện và giao thực tế cho B. Phải xác nhận nơi/mốc bàn giao, danh sách, tình trạng, người nhận và công việc mới của B; không mở lại việc lấy từ người gửi.

Nếu K1 móp tại bàn giao A → B, cần giữ tình trạng hai bên xác nhận và quy trình xử lý, không kết luận ngay B gây hỏng hoặc A phải bồi thường. Nhận giữ và kết luận nguyên nhân/trách nhiệm pháp lý là những vấn đề khác nhau.

Nếu A đang giữ phí đã thu, việc giao kiện cho B không mặc nhiên chuyển cả tiền. Phải biết tiền tiếp tục do A nộp hay B được phép nhận, có đối chiếu và chứng từ gì. Trường “người mới” không đủ làm bằng chứng đã giao quỹ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi đè tên A bằng B trên nhiệm vụ cũ | Không biết A đã nhận/đang giữ gì, ai có chỉ dẫn nào | Giữ lịch sử giao việc, phiên bản, phạm vi và mốc kết thúc quyền |
| Coi gửi thông báo dừng là A đã dừng | A và B có thể cùng đến, nhận trùng hoặc gây tranh chấp | Tách đã gửi/đã nhận/đã chấp nhận dừng; có kênh dự phòng và chủ xác minh |
| A nhận hai kiện thì chuyển “hai kiện còn lại” không có mã | B có thể nhận nhầm hoặc người gửi giao lại kiện đã nhận | Chốt tập mã, phạm vi dòng hàng và căn cứ thực nhận trước khi chuyển |
| Đổi người phụ trách là đổi bên giữ toàn bộ hàng | Mất dấu kiện trên xe A và đầu mối bàn giao kho | Tách quyền lấy khỏi nhận giữ; dùng chứng từ bàn giao thật để đổi người giữ |
| Hết thời hạn công việc là tự cấp lại cho B | Thiết bị A ngoại tuyến vẫn tiếp tục theo bản cũ | Dùng thời hạn để cảnh báo/xử lý, không thay bằng chứng dừng và vị trí hàng |
| B không nhận việc thì tự bật lại quyền A | Tạo hai chỉ dẫn không rõ hiệu lực và lịch của A có thể đã đổi | Giữ kết quả dừng, mở quyết định mới và yêu cầu chấp thuận lại theo hiện trạng |
| Đếm quét hoặc bản tin đồng bộ như số lần lấy | Tăng giả số lượt, kiện và chỉ số năng suất | Dựa trên lần thực hiện/kiện/bằng chứng, giữ dấu bản gửi lại riêng |
| Gán thiếu nộp COD cho người đang phụ trách lấy cuối | Truy sai người, làm lệch đối soát và che khoản còn mở | Theo dõi thực thu, nộp quỹ và người giữ tiền theo từng chứng từ |

## Bài thực hành

Mỗi bài sau là một ca độc lập, không cộng thêm hàng hoặc tiền vào ví dụ YC-680.

### Bài 1 — Đã gửi yêu cầu dừng nhưng chưa nhận xác nhận

Nhiệm vụ T1/V1 giao A lấy K11–K13. Điều phối gửi yêu cầu dừng lúc 09:00; A chưa phản hồi. B nhận được tin nhắn “đến thay A” lúc 09:02 nhưng chưa có quyết định chốt. Người gửi nói ba kiện còn trong khu chờ nhưng chưa kiểm lại mã.

Hãy lập bảng quyền thực hiện tại 09:03, nêu tối thiểu ba dữ kiện cần xác minh trước khi cho B nhận hàng và chỉ ra người chịu trách nhiệm theo dõi trong khoảng chờ. Không dùng việc A không online để suy ra đã dừng.

### Bài 2 — Đã nhận một phần, kho nhận thiếu

A xác nhận nhận K21 (6 kg) và K22 (9 kg), còn K23 (5 kg) chưa sẵn sàng. Phần K23 đã được chuyển hợp lệ cho B, B nhận đủ rồi giao kho có chứng từ. Khi A giao kho, kho chỉ xác nhận K21, chưa thấy K22. Không có bàn giao A → B.

Hãy lập bảng nhận giữ được xác nhận của ba kiện sau các mốc, đối chiếu tổng 20 kg và nêu phạm vi ngoại lệ cần mở. Việc B làm xong phần mình có cho phép đóng toàn yêu cầu không? Cần yêu cầu chứng cứ nào, tránh kết luận B giữ K22 hoặc A làm mất khi chưa đủ căn cứ?

### Bài 3 — Một bản ghi nhận hàng đến sau khi đã chuyển quyền

T2/V1 ban đầu giao A lấy K31–K32. Có xác nhận A dừng cả hai lúc 10:00; T2/V2 cho B có hiệu lực sau khi chấp nhận lúc 10:05. Lúc 10:08, máy chủ nhận sự kiện EA phát sinh 09:58, nói A đã nhận K31; bản gửi lại EA đến 10:09. Người gửi xác nhận chữ ký trong EA đúng là của mình và K31 thực sự đã giao A. B chưa nhận kiện. K32 còn ở người gửi.

Hãy mô tả kết quả cần sửa ở phạm vi nhiệm vụ B, phần lịch sử nào phải giữ, cách đối chiếu EA với xác nhận dừng và quyền thực hiện còn lại. Sau đó, giả sử ở chặng cuối K31 giao thành công thu 250.000 đồng, quỹ nhận 240.000 đồng: chỉ ra việc nào thuộc điều chuyển, việc nào thuộc đối soát tiền và vì sao không ghi 500.000 khi EA gửi lại.

### Bài 4 — Chuyển phần chưa lấy, giao kiện đã lấy và tranh chấp tiền

Ca độc lập YC-44 có K41 (8 kg), K42 (7 kg), K43 (5 kg), cho phép lấy tách từng kiện. A đã nhận K41 và kho W xác nhận nhận từ A lúc 10:50; quyền A lấy K42–K43 đã kết thúc có căn cứ. B chấp nhận nhiệm vụ V2 lấy K42–K43 lúc 11:00.

Lúc 11:15, B nhận K42, chứng từ BG42 hợp lệ, và thu phí tại lấy 40.000 đồng theo quyền đã được duyệt, phiếu FP42. K43 chưa sẵn sàng và còn tại người gửi. Không thu COD tại điểm lấy; COD kế hoạch của cả yêu cầu là 900.000 đồng, chưa phát sinh khoản COD thực thu. B không thể chờ nên đề nghị C lấy K43. Điều phối chốt B dừng riêng K43 lúc 11:20. C chưa phản hồi đến 11:25, chấp nhận V3 lúc 11:28, rồi nhận K43 lúc 11:45.

Có thêm việc vận chuyển K42 từ B sang C: hai người ký xác nhận nhận đúng K42 lúc 11:30 tại P, chỉ xác nhận hàng. Lúc 11:35 B báo đã đưa cả 40.000 đồng cho C nhưng C không xác nhận nhận tiền; không có chứng từ bàn giao tiền nào khác. C gửi kết quả nhận K43 lên máy chủ lúc 11:48 và gửi lại cùng mã lúc 11:49. Chính sách của ca yêu cầu tiền chỉ đổi người giữ sau xác nhận đối chiếu của bên nhận; lời báo đơn phương được lưu làm chứng cứ chờ xác minh.

Hãy nộp: (a) bảng quyền lấy, nhận giữ theo căn cứ và việc còn mở tại 11:25 và 11:50; (b) bảng tách phí tại lấy, COD kế hoạch và COD thực thu, nêu đầu mối đối chiếu khi tiền chưa khớp; (c) ba tiêu chí nghiệm thu ngăn lấy lại K42, thu trùng và tự phục hồi quyền A/B. Giải thích vì sao C nhận K42 từ B không phải một lượt lấy mới tại người gửi.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Chưa xác nhận dừng:** bảng tại 09:03 phải giữ việc chuyển đang chờ, không coi tin nhắn cho B là kết quả điều chuyển.

   | Phạm vi | Quyền và kết luận tại 09:03 | Việc cần làm |
   |---|---|---|
   | A / K11–K13 | Chỉ dẫn V1 chưa có căn cứ kết thúc; chưa được kết luận đã nhận hay chưa nhận hàng | Xác minh người/phiên bản, việc đã thực hiện và bằng chứng dừng |
   | B / K11–K13 | Chưa được phép nhận hàng theo một tin nhắn chưa chốt | Chờ quyết định đúng phạm vi, kiểm lịch/năng lực và chấp nhận nhiệm vụ |
   | Điều phối | Chủ hồ sơ chuyển và phần công việc đang chờ | Theo dõi hạn, liên hệ qua kênh được duyệt, thông tin kết quả cho người gửi |

   Cần kiểm ít nhất: đúng mã ba kiện còn tại người gửi, A đã dừng/chưa nhận gì theo chứng từ, và phiên bản/lịch/năng lực B. Người gửi chưa kiểm lại mã nên lời nói “còn ba kiện” chưa đủ để chốt phạm vi. Nếu thiếu căn cứ, giữ chờ hoặc giao xác minh có giới hạn, không tạo hai quyền cạnh tranh.

2. **Bài 2 — Nhận một phần, kho nhận thiếu:** theo căn cứ hiện có, K21 đổi từ A sang W; K23 đổi từ người gửi qua B sang W. K22 có lần nhận giữ được xác nhận gần nhất ở A nhưng chưa có xác nhận W nhận.

   | Mốc | K21 — 6 kg | K22 — 9 kg | K23 — 5 kg |
   |---|---|---|---|
   | Sau lần A nhận | A | A | Người gửi |
   | Sau lần B nhận | A | A | B |
   | Sau hai nhánh bàn giao kho | W xác nhận nhận | Chưa có xác nhận W; căn cứ gần nhất là A | W xác nhận nhận từ B |

   Kho mới xác nhận 11 kg, còn 9 kg cần đối chiếu; 20 kg không được ghi thành kho đã nhận đủ. Mở ngoại lệ K22, lấy danh sách/mốc bàn giao A–W, chứng từ kiểm nhận và xác minh hiện trường; không tự kết luận vị trí thực tế hiện tại hay nguyên nhân mất. B xong K23 không đóng phần thiếu của nhánh A–W, cũng không làm B nhận giữ K22 vì không có bàn giao A → B.

3. **Bài 3 — Sự kiện trước dừng đến muộn:** EA đã được người gửi xác minh là căn cứ về nhận K31 lúc 09:58; mốc máy chủ nhận 10:08 không phải một lượt nhận mới. Cần đối chiếu phạm vi xác nhận dừng 10:00 với việc K31 đã được nhận trước đó và sửa phạm vi B bằng quyết định/thông báo được chấp nhận, không xóa V1/V2 hoặc chứng từ EA.

   | Phạm vi | Kết quả sau khi EA được xác minh | Hành động điều phối |
   |---|---|---|
   | K31 | A đã nhận giữ tại 09:58, chưa có bàn giao tiếp được nêu | Ngăn B lấy lại; sửa chỉ dẫn B, làm rõ phạm vi còn lại sau xác nhận dừng và giữ lịch sử |
   | K32 | Còn tại người gửi; thuộc phần cần B thực hiện theo bản điều chỉnh được chấp nhận | Đọc lại danh sách chỉ K32 và lịch còn khả thi |
   | EA gửi lại | Cùng kết quả nguồn, không thêm kiện hay nghĩa vụ | Liên kết lần gửi lại, không cộng kết quả hai lần |

   Sau giao cuối, thực thu 250.000 đồng, thực nhận quỹ 240.000 đồng, chênh 10.000 đồng. Tiền gắn với người thu/nộp và chứng từ, không tự gán cho A hay B theo phân công lấy. Không ghi 500.000 đồng vì EA mô tả nhận hàng, không phải khoản thu; gửi lại EA càng không tạo thêm tiền.

4. **Bài 4 — Ba chuỗi quyền, hàng và tiền:** tại 11:25 đang có khoảng chuyển chờ, C chưa chấp nhận; chủ hồ sơ điều phối phải giữ việc còn mở. Tại 11:50 đã có đủ bằng chứng nhận K43 và bàn giao K42, nhưng chưa có bằng chứng nhận tiền của C.

   | Mốc/phạm vi | Quyền lấy tại người gửi | Nhận giữ theo căn cứ gần nhất | Việc còn mở |
   |---|---|---|---|
   | 11:25 / K41 | Đã thực hiện, không mở lại cho A/B/C | W, theo xác nhận 10:50 | Tiếp tục luồng kho, không lấy lại |
   | 11:25 / K42 | B đã thực hiện; không cấp lại quyền lấy | B theo BG42 | B tiếp tục giữ đến bàn giao thực tế, không chuyển tự động theo đề nghị |
   | 11:25 / K43 | B đã kết thúc quyền lúc 11:20; C chưa có quyền hiệu lực | Người gửi | Điều phối theo dõi C nhận/từ chối, bảo vệ lịch và đầu mối còn mở |
   | 11:50 / K41 | Không đổi | W | Không liên quan đến chuyển K43 |
   | 11:50 / K42 | Không có lượt lấy mới tại người gửi | C, theo bàn giao B → C lúc 11:30 | C tiếp tục vận chuyển; giữ liên kết BG42 và chứng từ tại P |
   | 11:50 / K43 | C đã thực hiện theo V3 sau chấp nhận 11:28 | C, theo lần nhận 11:45 | Bàn giao kho đúng phạm vi; hai lần tải không tăng số kiện |

   Bảo toàn tại 11:25: 20 kg = W 8 kg + B 7 kg + người gửi 5 kg. Tại 11:50: 20 kg = W 8 kg + C 12 kg. K42 chỉ được nhận vào mạng một lần tại 11:15; bàn giao 11:30 đổi người giữ, không phải lấy lại từ người gửi.

   | Dòng tiền tại 11:50 | Số tiền/ý nghĩa | Đầu mối và xử lý |
   |---|---|---|
   | Phí tại lấy FP42 | Thực thu duy nhất 40.000 đồng | Căn cứ giữ tiền gần nhất vẫn ở B; lưu lời báo B và phản hồi C, giao chủ đối chiếu tiền xác minh, không ghi C đã nhận 40.000 |
   | COD kế hoạch | 900.000 đồng cho nghĩa vụ giao sau này | Không biến thành thực thu hoặc tiền B/C đang giữ |
   | COD thực thu | 0 đồng theo các sự kiện đã cho | Chưa có lần giao/phiếu thu COD, nên không cộng phí 40.000 vào COD |

   Chưa đủ chứng cứ để kết luận tiền mất hoặc B/C có lỗi; trước khi đóng tiền, đối chiếu FP42, kết quả bàn giao tại P và xác nhận quỹ sau này. Không thu lại 40.000 từ người gửi chỉ để cân hồ sơ. Ba tiêu chí nghiệm thu: (i) chấp nhận V3 chỉ cấp quyền K43, không cho C lấy lại K42/K41; (ii) cùng kết quả nhận K43 gửi 11:48–11:49 chỉ tạo một kết quả 5 kg và không tạo khoản phí/COD; (iii) C chưa nhận hoặc từ chối V3 không phục hồi quyền A/B, mọi phương án mới phải có quyết định và chấp nhận riêng theo hiện trạng.

</details>

## 9. Những câu hỏi phải chốt với đơn vị vận hành

- Một người được coi đã nhận chỉ dẫn khi đọc, bấm nhận hay xác nhận qua kênh được duyệt? Bằng chứng thay thế nào được chấp nhận khi mất mạng?
- Có cho chuyển một phần yêu cầu không? Phần hàng chưa có mã kiện sẽ được định danh đủ chặt bằng cách nào trước bàn giao?
- Ai được thu hồi quyền, ai được xác nhận A đã dừng trong tình huống đặc biệt và ai chịu trách nhiệm khi chưa liên lạc được?
- Nếu người gửi đã giao hàng nhưng A chưa đồng bộ, quy trình xác minh nào phải xong trước khi người mới đến nhận?
- Khi B từ chối hoặc lịch bị lỡ, ai xử lý phần còn mở và thông báo lịch mới, thay vì tự phục hồi công việc A?
- Hai người cùng đến sẽ liên hệ đầu mối nào, giữ hàng theo căn cứ nào và làm sao ghi nhận phần đã nhận trước đó?
- Báo cáo phân biệt số hồ sơ chuyển, số lần đến thực tế, số kiện đã nhận duy nhất, số lần không lấy được và khoảng chờ chuyển như thế nào?
- Tiền thu từ người gửi, COD ở người nhận và tiền bàn giao quỹ có các quyền/người chịu trách nhiệm nào? Có được chuyển tiền cùng kiện hay không?

Các câu trả lời cần được biến thành điều kiện có thể nghiệm thu bằng tình huống, không dừng ở quy định “điều phối phải kiểm tra kỹ”. Đặc biệt, nếu hệ thống hỗ trợ offline, phải thử trên giấy cả trường hợp kết quả đến trước chỉ dẫn, chỉ dẫn đến trước kết quả, bản tin trùng và mâu thuẫn cùng mã.

## 10. Ghi nhớ

Chuyển người lấy an toàn là chuyển **quyền thực hiện đúng phần việc còn lại**, không phải thay tên người trên toàn bộ đơn. Giữ liên kết giữa quyền, hiện trường và bằng chứng; mỗi phần hàng và tiền đã phát sinh phải còn đầu mối dù công việc đang chờ, bị từ chối hoặc đã được chuyển sang nhân viên khác.

## Câu hỏi tự kiểm tra

1. Vì sao A không online không đủ để kết luận A đã dừng lấy?
2. A đã nhận K1–K2 và dừng lấy K3–K4. Vì sao công việc A vẫn có thể còn mở mà không xung đột với B?
3. Kết quả nhận phát sinh trước mốc dừng nhưng đến máy chủ sau khi B đã nhận việc cần tác động đến lớp nào?
4. B được đề nghị thay A nhưng từ chối. Có được tự bật lại quyền A không, và ai theo dõi phần hàng còn lại?
5. Vì sao hai lần đến của A và B trong YC-680 không đồng nghĩa hai lượt lấy kép?
6. Cùng POD/phiếu thu K3 được gửi lại; việc này khác gì so với bảng kê quỹ nhận thiếu tiền?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không online chỉ là tình trạng liên lạc.** A có thể vẫn dùng danh sách ngoại tuyến và nhận hàng; cần xác nhận dừng hoặc biện pháp kiểm soát được duyệt có căn cứ về đúng phạm vi, không suy kết quả hiện trường từ kết nối.
2. **Quyền lấy khác nghĩa vụ bàn giao hàng đã nhận.** A còn phải đưa K1–K2 vào kho theo chứng từ trong khi B chỉ lấy K3–K4; hai tập hàng/công đoạn không tranh cùng quyền.
3. **Sửa kết luận về thực nhận và phạm vi còn lại, giữ lịch sử.** Sự kiện được xác minh bổ sung nhận giữ đúng mốc phát sinh, sau đó điều chỉnh chỉ dẫn B và xử lý mâu thuẫn xác nhận dừng; không mở lượt nhận mới theo giờ tải hay phục hồi toàn V1.
4. **Không tự phục hồi A.** Kết quả A dừng vẫn có hiệu lực; điều phối là chủ hồ sơ phải chọn phương án mới, kiểm hiện trạng và lấy chấp nhận riêng, nếu không sẽ tạo chỉ dẫn ngầm mà A không biết.
5. **Hai lần đến có hai tập kiện rời nhau.** A thực nhận K1–K2, B thực nhận K3–K4; giữ cả lịch sử thực hiện nhưng không có hai quyền đồng thời cho cùng kiện. Đổi tên để báo một lần đến sẽ làm mất dấu sự việc.
6. **Gửi lại là vấn đề không đếm lặp kết quả, thiếu nộp là sai lệch giữa hai mốc tiền.** K3 chỉ thu 400.000 một lần; hai khoản K1/K3 vẫn thực thu 600.000 so với quỹ 590.000, chênh 10.000 cần đối chiếu theo người thu/nộp, không sửa POD để cân tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định chuyển ghi mã yêu cầu, phiên bản, điểm lấy và tập kiện/phần hàng đủ nhận diện.
- [ ] Có căn cứ xác nhận người cũ dừng đúng phạm vi; đã gửi thông báo hoặc mất mạng không bị ghi thành đã dừng.
- [ ] Phần đã thực nhận có chứng từ và bên giữ riêng, không bị kéo theo tên người mới trên nhiệm vụ.
- [ ] Người mới đã được kiểm lịch, tải, quyền và chấp nhận đúng chỉ dẫn trước khi nhận hàng.
- [ ] Khoảng đã dừng người cũ nhưng người mới chưa nhận có chủ hồ sơ, hạn và bước xử lý tiếp theo.
- [ ] Không có hai quyền lấy đang hiệu lực cho cùng phần hàng/công đoạn mà không có mô hình phối hợp được duyệt.
- [ ] Sự kiện trùng chỉ liên kết lần gửi lại; số kiện duy nhất, lượt thực hiện và tiền không tăng giả.
- [ ] Sự kiện cũ đến muộn được đối chiếu theo bằng chứng, sửa phạm vi còn lại mà vẫn giữ các bản chỉ dẫn và quyết định cũ.
- [ ] Bàn giao hàng giữa nhân viên và bàn giao tiền có chứng từ độc lập; phí tại lấy không nhập thành COD.
- [ ] Bảng kết quả từng mốc bảo toàn lượng hàng, chỉ rõ phần còn mở và không đóng yêu cầu khi kho nhận thiếu hoặc tiền chưa khớp.

## Tài liệu tham khảo

Nguồn dưới đây dùng để tra khái niệm và ví dụ quản lý yêu cầu/sự kiện; không có nguồn nào quy định nguyên xi quy trình điều chuyển nội bộ giả định trong bài.

- [UPS — Smart Pickup User Guide](https://www.ups.com/assets/resources/media/de_DE/smart-pickup-user-guide.pdf): tham khảo mã yêu cầu, kiểm tra trạng thái, lịch sử và thay đổi/hủy yêu cầu lấy; không suy từ phản hồi quản lý yêu cầu rằng một nhân viên ngoài hiện trường đã bàn giao hàng.
- [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/): tra phạm vi đối tượng, thời điểm sự kiện và thời điểm ghi nhận khi thiết kế bằng chứng theo dõi; không dùng chuẩn sự kiện để suy quyền phân công hoặc trách nhiệm bồi thường.
- [GS1 — EPCIS and CBV Implementation Guideline](https://www.gs1.org/docs/epc/EPCIS_Guideline.pdf): đối chiếu các chiều đối tượng, nơi chốn, thời điểm và bối cảnh của sự việc khi nối nhận hàng với lịch sử xử lý; ví dụ trong bài là mô hình nghiệp vụ riêng.
