# Đổi nhãn vận đơn mà vẫn giữ được dấu vết của kiện gốc

> **Trọng tâm bài học:** Giữ được danh tính của cùng một kiện qua các lần in lại, thay nhãn và đổi đối tác, đồng thời giải thích được lịch sử mã và bàn giao. **Nguyên tắc cốt lõi:** Chỉ kích hoạt nhãn đã được đối chiếu đúng kiện; mã mới không tạo thêm hàng, không thay bằng chứng chuyển giữ và không tạo lại nghĩa vụ COD.

## Mục tiêu học tập

- Phân biệt in lại nhãn, thay mã đối tác, sửa sai nhận diện và tách/gộp kiện để chọn đúng phạm vi xử lý.
- Lập bảng liên kết mã có bên cấp, loại mã, kiện gốc và hiệu lực, giữ được cả thông tin quét nguyên gốc.
- Thiết kế các cổng kiểm nhận sau dán, chốt hiệu lực nhãn và xác nhận bàn giao như ba việc có bằng chứng riêng.
- Xử lý bản tin mã cũ đến muộn, yêu cầu gửi lại và xung đột ánh xạ mà không làm tăng số kiện hay lùi kết quả giao hợp lệ.
- Đối chiếu COD qua các vận đơn thay thế, nhận diện khoản thu duy nhất và phần chênh lệch còn mở.

Một kiện đã được nhận vào mạng bằng mã của hãng A nhưng phải chuyển sang hãng B để giao tiếp. Nhân viên dán nhãn mới, thiết bị quét ra một mã khác và màn hình tracking bắt đầu một hành trình mới. Nếu hệ thống coi đó là một kiện mới, hàng có thể bị đếm hai lần, lịch sử bàn giao bị đứt và COD của cùng phần hàng có thể bị thu hoặc quyết toán hai lần.

Đổi nhãn an toàn không chỉ là in lại một tờ giấy. Người phân tích nghiệp vụ phải nối được **kiện vật lý, các mã từng được sử dụng, phạm vi vận đơn, bằng chứng đổi nhãn và quyền thao tác sau thời điểm đổi**. Mã cũ không còn dùng để phân tuyến vẫn phải giúp tra lại sự việc cũ; mã mới dùng để vận hành không được xóa nghĩa vụ đang tồn tại của kiện.

Các mã, thời điểm, chính sách và số tiền trong bài là dữ liệu giả định của một mạng giao nhận. Những trạng thái và bảng dưới đây là sản phẩm phân tích minh họa, không phải schema bắt buộc của một hãng hay của GS1.

## 1. Xác định đang thay cái gì

Nhãn là vật mang thông tin: một tờ in có thể chứa mã kiện, mã vận đơn, mã tuyến và thông tin người nhận. Không nên dùng một từ “đổi mã” để bao trùm mọi thay đổi.

| Tình huống | Đối tượng có thể giữ nguyên | Điều cần ghi nhận | Không được mặc định |
|---|---|---|---|
| Nhãn bị mờ, in lại cùng thông tin | Kiện, vận đơn và mã nghiệp vụ | Lần in, lý do, người thực hiện, cách kiểm soát bản in cũ | Mỗi bản in là một kiện mới |
| Nhãn còn mã cũ nhưng đổi tuyến phân loại | Kiện; có thể cả vận đơn | Phiên bản thông tin định tuyến và thời điểm hiệu lực | Đổi cửa xuất là đã đổi bên giữ hàng |
| Chuyển đối tác, đối tác cấp mã theo dõi mới | Kiện gốc; cam kết với chủ hàng có thể vẫn giữ | Ánh xạ mã, hồ sơ dịch vụ mới, phạm vi chặng cũ/mới, bàn giao thực tế | Vận đơn mới tạo thêm hàng hoặc COD |
| Dán nhầm nhãn của kiện khác | Chưa chắc xác định được kiện đúng | Ngoại lệ nhận diện; giữ kiện chờ xác minh bằng nhiều căn cứ | Cứ quét nhãn đang dán là biết hàng bên trong |
| Mở kiện rồi tách thành hai kiện mới | Dòng hàng gốc và nghĩa vụ thương mại | Quan hệ kiện cha–con, lượng chuyển và mã của đơn vị mới | Đây chỉ là đổi nhãn một–một |
| Gộp nhiều kiện vào bao/lồng để đi chung | Các kiện con thường vẫn tồn tại | Quan hệ chứa và thời điểm đóng/mở đơn vị chứa | Mã bao thay thế vĩnh viễn mã mọi kiện con |

Bài này tập trung vào **đổi mã nhãn để tiếp tục vận chuyển nhưng vẫn là cùng một kiện vật lý**. Nếu cấu trúc hàng đã thay đổi, phải xử lý quan hệ tách/gộp trước; không ép hai kiện mới cùng trỏ vào một “kiện cũ” như thể chúng là một đối tượng duy nhất.

GS1 sử dụng SSCC để định danh đơn vị logistics. Tài liệu của GS1 Việt Nam nêu mã này gắn với vòng đời của đơn vị được định danh. Điều đó giúp phân biệt mã nhận diện đơn vị với thông tin của một chặng vận tải; không có nghĩa mọi mã tracking của hãng đều là SSCC hoặc mọi nhãn mới phải có SSCC mới. Xem [GS1 Việt Nam — SSCC](https://gs1.gov.vn/vi/standards/identify/sscc).

## 2. Giữ một trục nhận diện kiện xuyên suốt

Một thiết kế phù hợp cho mạng minh họa là dùng mã kiện nội bộ ổn định làm điểm nối, còn mã của từng đối tác là các mã tham chiếu theo phạm vi và lịch sử hiệu lực. “Ổn định” ở đây không có nghĩa bất biến trước mọi trường hợp: nếu phát hiện cấp mã nhầm hoặc thực sự tách kiện, phải có quy trình sửa sai hay quan hệ mới được kiểm soát.

### 2.1. Bốn đối tượng vẫn phải tách biệt

| Đối tượng | Vai trò trong đổi nhãn | Ví dụ |
|---|---|---|
| Đơn hàng | Cam kết hàng hóa/thương mại; có thể được thực hiện bằng nhiều kiện | `DH-681` có hai phần hàng |
| Kiện hàng | Đơn vị vật lý đang lưu giữ và bàn giao | `K-681-B` vẫn là cùng một thùng trước/sau đổi nhãn |
| Vận đơn hoặc hồ sơ dịch vụ của đối tác | Phạm vi dịch vụ mà một đơn vị tiếp nhận xử lý | `VA-01` của A, `VB-09` của B |
| Lần giao | Một lượt thực hiện giao với phạm vi và kết quả cụ thể | `LG-B-01` thất bại, `LG-B-02` thành công |

Một vận đơn nhiều kiện có thể có mã nhãn riêng cho từng kiện. Vì vậy, bảng ánh xạ phải nói rõ mã đang trỏ đến **kiện** hay **vận đơn**. Nếu `VA-01` bao gồm A và B, quét `VA-01` không đủ để kết luận đang cầm kiện B; cần mã kiện con hoặc bằng chứng phân biệt được hai kiện.

### 2.2. Không chỉ nối mã cũ với mã mới

Bảng chỉ gồm hai cột `oldCode → newCode` có ba hạn chế:

- Sau nhiều lần đổi, việc tra phải lần từng mắt xích, dễ dừng ở mã trung gian đã hết hiệu lực.
- Hai đối tác có thể cùng cấp chuỗi ký tự giống nhau nhưng cho hai kiện khác nhau.
- Không biết lần đổi là in lại, chuyển hãng, sửa sai hay thay đổi đơn vị vật lý.

Nên có hai góc nhìn bổ trợ:

1. **Danh sách mã của cùng một kiện:** mỗi mã tham chiếu trực tiếp `K-681-B`, kèm bên cấp, loại mã, phạm vi và hiệu lực.
2. **Nhật ký thay đổi:** `DN-07` giải thích vì sao từ cấu hình nhãn trước chuyển sang cấu hình sau, ai duyệt và bằng chứng nào xác nhận.

Quan hệ thứ nhất phục vụ tra cứu. Quan hệ thứ hai giải thích diễn biến. Một quan hệ không thay thế được quan hệ còn lại.

## 3. Những dữ liệu phải bảo toàn

Trước khi giao phát triển, người phân tích cần chốt sản phẩm dữ liệu và ý nghĩa nghiệp vụ của từng trường. Không cần biến bài toán thành thiết kế cơ sở dữ liệu chi tiết; cần đủ để người vận hành và kiểm thử xác nhận đúng kiện, đúng lần thay đổi.

| Nhóm dữ liệu | Nội dung tối thiểu trong mô hình minh họa | Câu hỏi phải trả lời được |
|---|---|---|
| Kiện gốc | Mã nội bộ, đơn/dòng hàng liên quan, số kiện trong phạm vi, dấu hiệu nhận diện đã kiểm | Đây có phải cùng kiện đang giữ không? |
| Mã tham chiếu | Bên cấp, loại mã, giá trị nguyên gốc, đối tượng đích, trạng thái sử dụng | Mã của ai và đang chỉ kiện hay vận đơn? |
| Hiệu lực | Mốc bắt đầu/kết thúc sử dụng vận hành, lý do kết thúc | Lúc sự kiện xảy ra mã này dùng cho việc gì? |
| Hồ sơ đổi nhãn | Mã yêu cầu, loại thay đổi, lý do, người đề nghị/duyệt/thực hiện, thời điểm | Ai cho phép và có làm đúng phạm vi không? |
| Bằng chứng vật lý | Kết quả đối chiếu, số niêm phong nếu có, ảnh hoặc biên bản được phép lưu, lần quét xác nhận | Nhãn mới có thực sự nằm trên kiện đã kiểm không? |
| Dịch vụ và bàn giao | Hồ sơ trước/sau, bên đang giữ, danh sách bàn giao, kết quả bên nhận chấp nhận | Hàng và trách nhiệm chặng đã chuyển chưa? |
| Nghĩa vụ tiền | Phần COD gắn với hàng, khoản đã thu, người được thu, lần giao và bảng kê liên quan | Đổi mã có làm thu trùng hoặc mất dấu tiền không? |
| Sự kiện | Mã sự kiện, nguồn phát sinh, mã thô được quét, lúc xảy ra/lúc nhận, kết quả xử lý | Bản tin đến muộn được hiểu theo bối cảnh nào? |

**Không sửa mã thô trong lịch sử cho giống nhãn mới.** Một bản quét đã ghi `A-B002` phải tiếp tục cho biết thiết bị thực sự đọc `A-B002`. Hệ thống có thể bổ sung kết quả phân giải sang `K-681-B`, nhưng cần phân biệt thông tin gốc và kết luận bổ sung.

Với dữ liệu người nhận hoặc ảnh chứng từ, chỉ người có quyền theo vai trò mới được xem phần cần thiết. Màn hình tra mã cũ không nên vô tình mở toàn bộ hồ sơ hoặc dữ liệu khách của mọi đối tác. Quy định thời gian lưu và phạm vi chia sẻ cần được chốt riêng theo yêu cầu thực tế, không lấy ví dụ của bài làm chính sách lưu trữ.

### 3.1. Khóa tra cứu phải có phạm vi

Giá trị `00913` có thể do hai hãng cùng cấp. Trong mô hình minh họa, tra cứu dùng bộ **bên cấp + loại mã + giá trị mã**, bổ sung bối cảnh thời gian/phạm vi nếu cơ chế cấp mã thực tế cho phép tái sử dụng.

- Không bỏ số 0 đầu hoặc đổi chữ hoa/thường khi chưa có quy tắc của bên cấp.
- Có thể giữ giá trị nguyên gốc và giá trị chuẩn hóa để tra, nhưng phải biết phép chuẩn hóa nào đã áp dụng.
- Nếu một mã đang bị gắn với hai kiện khác nhau trong cùng phạm vi có thể gây nhầm lẫn, phải chặn kích hoạt và mở ngoại lệ; không chọn bản ghi được tạo gần nhất.
- Mã khách hàng nhập tự do không được tự coi là mã kiện duy nhất.

Đối với vòng đời minh họa trong bài, mã nhãn đã nghỉ không được cấp cho kiện khác. Đây là chính sách bảo toàn truy vết của mạng giả định, không phải tuyên bố rằng mọi loại mã trên thị trường có cùng thời hạn cấm tái sử dụng.

## 4. Đổi nhãn là một quy trình có cổng nghiệm thu

Tạo được PDF nhãn không chứng minh đã dán đúng kiện. Cập nhật bảng mã trên hệ thống cũng chưa chứng minh kiện đã được đối tác mới nhận. Quy trình cần nối thao tác số với kiểm soát hàng thực tế.

```mermaid
flowchart TD
    A["Đề nghị đổi nhãn cho kiện đã xác định"] --> B["Kiểm tra người giữ và phạm vi dịch vụ"]
    B --> C{"Có thay đổi cấu trúc hàng không?"}
    C -->|Có| D["Tách sang quy trình tách hoặc gộp kiện"]
    C -->|Không| E["Duyệt mã mới và giữ chỗ ánh xạ"]
    E --> F["In và dán theo quy trình kiểm soát"]
    F --> G["Đối chiếu kiện với nhãn mới"]
    G --> H{"Đối chiếu đạt?"}
    H -->|Không| I["Giữ kiện và mở ngoại lệ nhận diện"]
    I --> G
    H -->|Có| J["Chốt phiên bản nhãn có hiệu lực"]
    J --> K["Bàn giao và nhận xác nhận đối tác"]
    K --> L["Theo dõi lịch sử hàng và COD liên tục"]
```

Quy trình minh họa gồm các cổng sau:

1. **Xác định kiện:** người giữ xuất trình kiện, quét mã hiện có và đối chiếu căn cứ độc lập phù hợp, chẳng hạn mã nội bộ còn đọc được, bảng kê nguồn và thông tin niêm phong. Khi bằng chứng mâu thuẫn, dừng để xác minh; không đổi nhãn để “chữa” trạng thái không rõ.
2. **Duyệt phạm vi:** chỉ rõ in lại hay thay mã đối tác, kiện nào, chặng nào, nghĩa vụ nào còn mở. Nếu mã vận đơn cũ bao nhiều kiện, yêu cầu không được bao trùm các kiện không đổi.
3. **Giữ chỗ mã và kiểm xung đột:** mã mới chưa được phép điều phối hàng cho đến khi kiểm tra duy nhất, đúng dịch vụ và được đối tác chấp nhận theo quy trình của họ. Yêu cầu gửi lại cùng mã nghiệp vụ không tạo thêm lần đổi độc lập.
4. **In và dán có kiểm soát:** ghi nhận mẫu/phiên bản nhãn, bản in và người thực hiện; xử lý nhãn vận hành cũ để không dẫn đến phân tuyến nhầm. Không tự bóc hoặc che thông tin hàng hóa, niêm phong và dấu hiệu bắt buộc khác nằm ngoài quyền của công đoạn.
5. **Xác minh sau dán:** đối chiếu mã nhãn mới với đúng kiện và yêu cầu đã duyệt. Chỉ quét lại nhãn vừa in mà không đối chiếu kiện không đủ để phát hiện dán nhầm.
6. **Chốt hiệu lực:** kích hoạt cấu hình mới, kết thúc quyền sử dụng vận hành của mã nhãn bị thay trong phạm vi đã chốt, lưu nguyên lịch sử. Nếu không cập nhật trọn vẹn được các dữ kiện liên quan, giữ công việc ở trạng thái chưa chốt, chưa xuất kiện theo cấu hình mới.
7. **Bàn giao:** đối tác nhận xác nhận đúng kiện, bảng kê và mã mới. Khi đó mới ghi mốc chuyển giữ/chặng theo điều kiện bàn giao; không ghi ngay từ lúc đặt dịch vụ hay in nhãn.

Nhãn của một đơn vị có thể chứa nhiều nhóm thông tin, không phải mọi mã trên nhãn đều cùng chức năng. [GS1 Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/) là nguồn để đối chiếu cách nhận diện đơn vị và trình bày thông tin trên nhãn. Quy trình phê duyệt và chốt hiệu lực bảy bước ở trên là thiết kế riêng của tình huống, không phải bản chép quy định của tài liệu đó.

## 5. Mã cũ hết hiệu lực vận hành không đồng nghĩa mất khả năng tra cứu

Cần tách **phân giải danh tính**, **ghi lịch sử sự kiện** và **cho phép thao tác nghiệp vụ**. Cùng một mã cũ có thể tra được hành trình nhưng không còn đủ điều kiện tạo lệnh giao mới.

| Tình huống sau khi đổi | Phân giải về kiện gốc | Xử lý vận hành minh họa |
|---|---|---|
| Nhân viên tra mã cũ để trả lời khiếu nại | Có; hiển thị chuỗi đổi nhãn và cấu hình đang dùng | Xem lịch sử trong quyền được cấp; không tự mở lần giao |
| Bản quét xảy ra trước mốc đổi nhưng gửi lên muộn | Có; giữ mã thô và thời điểm được báo | Kiểm tra nguồn, thứ tự và bằng chứng; bổ sung lịch sử nếu hợp lệ |
| Máy chia chọn hiện tại đọc nhãn đã thay | Có thể xác định đúng kiện | Cảnh báo mã nhãn cũ, chuyển xử lý theo quy trình; không tự đẩy theo tuyến cũ |
| Đối tác gửi lại thông báo nhận hàng đã được xử lý | Có | Nhận diện cùng sự kiện, không đếm thêm nhận kiện hoặc đổi bên giữ lần nữa |
| Bản tin “đã giao” dùng mã cũ nhưng không có POD/lần giao phù hợp | Có hoặc chờ làm rõ | Không chỉ dựa vào khả năng tra mã để chấp nhận thành công; tạo ngoại lệ |
| Mã cũ và mã mới cùng xuất hiện trên hai kiện khác nhau | Mâu thuẫn vật lý | Giữ các kiện liên quan, kiểm tra hồ sơ; không gộp tự động |

Tra bằng mã cũ nên cho thấy: “Mã này từng dùng cho kiện `K-681-B`; nhãn vận hành hiện tại do B cấp; xem lịch sử đổi `DN-07`.” Với người chỉ được xem tiến độ, không nhất thiết hiển thị toàn bộ mã hợp đồng, số tiền hoặc thông tin liên hệ nội bộ.

### 5.1. Sự kiện đến muộn và cập nhật sai thứ tự

Mỗi bản tin cần biết lúc hành động được báo là đã xảy ra và lúc hệ thống tiếp nhận. [GS1 EPCIS — ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent) là điểm tra cứu mô hình sự kiện và các trường thời gian. Việc lựa chọn sự kiện nào có hiệu lực chuyển trạng thái vẫn phải dựa vào quy tắc dịch vụ và bằng chứng cụ thể của mạng.

Ví dụ: bản quét “đến kho” xảy ra 08:30 với mã cũ, gửi lên lúc 11:00 sau khi đổi nhãn 09:00 và bàn giao 09:30. Bản tin có thể bổ sung mốc 08:30, nhưng không tự kéo vị trí hiện tại của kiện từ xe đối tác về lại kho. Ngược lại, dấu giờ cũ do thiết bị tự báo cũng không phải chứng cứ tuyệt đối; nếu nguồn hoặc nội dung mâu thuẫn, cần người xử lý và căn cứ bổ sung.

Nếu sự kiện gốc đã sai, ghi nhận yêu cầu sửa sai và kết quả xử lý có liên kết; không sửa đè lịch sử để che việc từng có bản ghi sai. Khách hàng có thể thấy tiến độ được điều chỉnh, còn người có quyền kiểm tra vẫn phải truy được cơ sở điều chỉnh.

### 5.2. Quét trùng không phải đổi nhãn lần hai

Mã yêu cầu đổi nhãn và mã sự kiện phải độc lập với chuỗi mã vạch. Một thiết bị gửi lại cùng yêu cầu do mất mạng không được sinh hai nhãn vận hành mới. Một lần đọc mã mới hai lượt có thể chỉ là hai bản ghi quan sát hoặc bản gửi lại; chỉ khi đủ điều kiện nghiệp vụ mới được tính là hai lần bàn giao hoặc hai lần giao khác nhau.

Nếu cùng mã sự kiện nhưng nội dung khác nhau, đây là xung đột cần kiểm tra, không phải tình huống gửi lại bình thường. Nếu hai nguồn cấp hai mã sự kiện khác nhau cho cùng hành động vật lý, cũng chưa thể cộng thành hai kiện; cần đối chiếu nguồn, phạm vi bàn giao và bằng chứng.

## 6. Không để đổi nhãn tạo ra nghĩa vụ hàng hoặc tiền mới

Các nguyên tắc của mạng minh họa:

- Đổi nhãn một–một không tăng số kiện vật lý. Hai mã tra cứu cùng chỉ một kiện được đếm một lần trong tồn giữ và bảng kê.
- Vận đơn mới của đối tác không tự tạo lại số lượng phải giao của đơn. Cần biết nó thay chặng nào và bao phần hàng nào.
- Phần COD chưa thu đi theo nghĩa vụ hàng đã được chốt, không đi theo số lượng nhãn từng in. Mã nhãn là đường tra, không phải căn cứ duy nhất tạo khoản phải thu.
- Khoản đã thu gắn với giao dịch thu, kiện/phần hàng và lần giao tương ứng. Không chép khoản thu đó thành khoản mới khi chuyển hãng.
- Bên có quyền thu sau khi chuyển phải được xác định. Khi dữ liệu cho thấy đã thu trước đó nhưng chưa xác minh được, giữ trạng thái cần đối chiếu; không bảo người giao sau thu thêm để “cho chắc”.
- Hủy nhãn không tự hủy khoản thu hay chứng từ. Hoàn/điều chỉnh tiền cần quy tắc, căn cứ và quyền phê duyệt riêng.

Cũng không nên cố giữ nguyên mọi trường dịch vụ. Đổi đối tác có thể thay hạn giao dự kiến, điểm nhận hoặc phí theo thỏa thuận. Phải ghi rõ phần nào được phép thay đổi và ai đã chấp thuận; không làm người dùng tưởng rằng đổi nhãn luôn là thay đổi kỹ thuật không ảnh hưởng cam kết.

## 7. Ví dụ hoàn chỉnh: kiện đổi hãng, lịch sử không đứt

### 7.1. Dữ kiện và chính sách đã chốt

Đơn `DH-681` gồm hai kiện, đóng kín và không mở lại trong tình huống:

| Kiện nội bộ | Mã nhãn ban đầu của A | COD được chủ hàng chấp thuận |
|---|---|---:|
| `K-681-A` | `A-A001` | 300.000 đồng |
| `K-681-B` | `A-B002` | 500.000 đồng |
| **Tổng** | Hai kiện thuộc vận đơn `VA-01` của A | **800.000 đồng** |

Dịch vụ cho phép giao theo từng kiện. Phí vận chuyển do chủ hàng trả riêng, không nằm trong COD. Mạng giả định sử dụng mã nội bộ xuyên các đối tác; mã nhãn nêu trên không phải SSCC. A chịu điều phối chung với chủ hàng, có quyền chuyển chặng B sang đối tác B theo thỏa thuận đã duyệt. B được giao thu 500.000 đồng của kiện B nếu giao thành công; không được thu phần 300.000 đồng của kiện A.

Kiện A đã được A giao thành công, còn B đang ở `HUB-X` do A giữ. Đổi hãng chỉ áp dụng B. `VA-01` vẫn giữ lịch sử từng bao gồm cả hai kiện; phần xử lý tiếp của B được liên kết sang `VB-09` của B, không xóa B khỏi lịch sử ban đầu hoặc ghi B đã giao vì chặng của A kết thúc.

### 7.2. Nhật ký nghiệp vụ

Các thời điểm cùng ngày D, trừ nơi ghi D+1. Mốc có hiệu lực dưới đây chỉ được chấp nhận sau khi đối chiếu bằng chứng trong tình huống.

| Mã sự kiện | Lúc xảy ra | Lúc tiếp nhận | Diễn biến và kết quả |
|---|---|---|---|
| `E-01` | 07:30 | 07:30 | A xác nhận nhận hai kiện theo `BG-01`; có ánh xạ hai mã nhãn ban đầu |
| `E-02` | 08:00 | 08:02 | Kiện A giao trong `LG-A-01`, POD `POD-A` xác nhận đúng kiện; thực thu `THU-A` 300.000 đồng |
| `E-03` | 08:30 | 11:00 | Thiết bị tại `HUB-X` quét mã cũ `A-B002`; bản tin lưu chờ do mất mạng |
| `E-04` | 08:45 | 08:45 | Yêu cầu `DN-07` được duyệt để đổi nhãn B, chuyển chặng tiếp sang B |
| `E-05` | 09:00 | 09:00 | Đã đối chiếu kiện B và nhãn mới `B-00913`; chốt ánh xạ và hiệu lực vận hành mới, hồ sơ `VB-09` |
| `E-06` | 09:30 | 09:31 | B xác nhận nhận đúng kiện theo `BG-02`, mã mới và yêu cầu `DN-07`; đổi bên giữ sang B |
| Gửi lại `E-06` | 09:30 | 10:00 | Cùng nguồn/mã/nội dung sự kiện đã xử lý; không tạo lần nhận hay kiện thứ hai |
| `E-07` | 15:00 | 15:03 | `LG-B-01` không giao được do khách vắng; B tiếp tục giữ kiện; không phát sinh COD thực thu |
| `E-08` | D+1 10:00 | D+1 10:05 | `LG-B-02` giao B thành công, POD `POD-B`; khoản `THU-B` thực thu 500.000 đồng |
| `E-09` | D+1 16:00 | D+1 16:00 | A đã nộp 300.000 đồng của `THU-A`; B nộp 490.000 đồng cho khoản `THU-B`, mở chênh lệch 10.000 đồng |

Khi `E-03` đến lúc 11:00, nó được nối vào lịch sử B tại 08:30. Tại 11:00, B vẫn là bên đang giữ theo `E-06`; không đổi về `HUB-X`. Việc tra được mã cũ không tự cấp quyền cho A tạo lần giao mới cho B.

### 7.3. Sản phẩm đầu ra: ánh xạ và hồ sơ đổi nhãn

Bảng mã tại cuối D+1:

| Mã kiện gốc | Bên cấp / loại mã | Giá trị | Phạm vi sử dụng | Hiệu lực vận hành |
|---|---|---|---|---|
| `K-681-A` | A / mã nhãn kiện | `A-A001` | Phần kiện A trong `VA-01` | Không bị thay bởi `DN-07`; kết quả giao đã có |
| `K-681-B` | A / mã nhãn kiện | `A-B002` | Chặng trước đổi của B trong `VA-01` | Kết thúc quyền phân tuyến từ D 09:00; giữ tra cứu lịch sử |
| `K-681-B` | B / mã nhãn kiện | `B-00913` | Kiện B trong `VB-09` | Hiệu lực từ D 09:00; gắn đúng kiện B |

Dòng ghi hồ sơ nghiệp vụ minh họa, không phải định dạng trao đổi chuẩn:

```yaml
relabelRequest: DN-07
changeType: CHANGE_PARTNER_LABEL
parcel: K-681-B
previousReference:
  issuer: A
  type: PARCEL_LABEL
  value: A-B002
nextReference:
  issuer: B
  type: PARCEL_LABEL
  value: B-00913
previousWaybill: VA-01
nextWaybill: VB-09
reason: Chuyen chang tiep theo phuong an da duyet
approvedByRole: Dieu phoi duoc uy quyen
physicalVerification: VERIFIED
labelEffectiveAt: D 09:00
custodyHandover: BG-02
custodyAcceptedAt: D 09:30
codObligation: 500000 VND
status: COMPLETED
```

`D 09:00` trong mẫu là mốc trình bày của bài, không phải giá trị thời gian tiêu chuẩn để dùng nguyên trong hệ thống. Các trường giờ thực tế phải có ngày, múi giờ và quy tắc xác định mốc phù hợp. Không được biến `COMPLETED` của yêu cầu đổi nhãn thành “giao thành công” của kiện.

Phiếu kết quả cần có tại D+1 16:00:

| Phạm vi | Kết quả hàng | Kết quả tiền / phần còn mở |
|---|---|---|
| Kiện A | Đã giao theo `LG-A-01`, `POD-A` | Thu và nộp 300.000 đồng, đã đối chiếu mốc nộp |
| Kiện B | Cùng kiện gốc, nhãn đổi một lần; giao theo `LG-B-02`, `POD-B` | Thu 500.000, nộp 490.000; còn chênh lệch 10.000 |
| Đơn `DH-681` | Hai kiện đã giao, không phải ba kiện vì có ba mã nhãn | Tổng đã thu 800.000, tổng đã nộp 790.000; chưa đóng đối soát tiền |
| `VA-01` | Lịch sử A+B được bảo toàn; A giao, B chuyển chặng có `BG-02` | Không gán thêm khoản thu 500.000 chỉ vì B có vận đơn mới |
| `VB-09` | Chỉ phạm vi B, gồm thất bại `LG-B-01` và thành công `LG-B-02` | Theo dõi khoản thu B và chênh lệch gắn đúng bên nộp |

### 7.4. Vì sao chọn cách mô hình hóa này?

1. **Giữ mã kiện xuyên nhãn:** số kiện và vị trí được tính theo đối tượng vật lý; thêm một mã đối tác không tăng hàng tồn hoặc lượng phải giao.
2. **Tách hiệu lực nhãn khỏi bàn giao:** ở 09:00 A vẫn giữ B; đến 09:30 mới có căn cứ chuyển giữ. Nếu chỉ dùng thời điểm đổi mã, khoảng trách nhiệm giữ bị ghi sai.
3. **Bảo toàn mã thô và hai loại thời điểm:** có thể giải thích vì sao `E-03` hợp lệ về lịch sử nhưng không làm lùi vị trí hiện tại.
4. **Tách nghĩa vụ COD khỏi mã vận đơn:** phần thu 500.000 của B chỉ được tạo/hoàn thành một lần theo nghiệp vụ; đổi mã không che chênh lệch thiếu nộp 10.000 đồng.

Nếu sau 09:00 nhân viên phát hiện `B-00913` dán nhầm lên kiện khác, phải giữ hàng liên quan, ngừng bàn giao theo cấu hình đó và kiểm tra bằng chứng. Không sửa `K-681-B` trong bảng ánh xạ cho trùng kiện đang mang nhãn để làm lỗi biến mất. Nếu đã bàn giao trước khi phát hiện, mở hồ sơ phối hợp với bên đang giữ; không tự đảo lịch sử rằng “chưa từng bàn giao”.

## 8. Quy tắc và tiêu chí nghiệm thu có thể kiểm thử

Các tiêu chí dưới đây áp dụng chính sách giả định đã nêu, không thay thế thỏa thuận thực tế của doanh nghiệp.

| Mã | Given — dữ kiện trước | When — thao tác/sự kiện | Then — kết quả cần có |
|---|---|---|---|
| AC-01 | B tồn tại, chưa giao và do `HUB-X` giữ | Duyệt đổi nhãn đúng B | Chỉ B có công việc đổi; A và số kiện của đơn không đổi |
| AC-02 | Nhãn mới đã in nhưng chưa đối chiếu kiện | Có yêu cầu xuất theo `VB-09` | Chặn xuất theo cấu hình chưa chốt; không coi việc in là đã dán đúng |
| AC-03 | `B-00913` đang thuộc kiện khác trong cùng phạm vi nhận diện | Chốt `DN-07` | Không kích hoạt ánh xạ mâu thuẫn; giữ kiện và báo ngoại lệ |
| AC-04 | `DN-07` đã được tiếp nhận | Cùng yêu cầu được gửi lại do timeout | Trả về kết quả công việc hiện hữu; không phát sinh nhãn thay thế thứ hai |
| AC-05 | Nhãn mới có hiệu lực D 09:00, A còn giữ B | Tra trạng thái D 09:10 | Hiện A là bên giữ, có kế hoạch bàn giao B; không tự hiện B đã nhận |
| AC-06 | B đã nhận lúc 09:30 | `E-03` xảy ra 08:30 đến muộn lúc 11:00 | Bổ sung lịch sử sau kiểm tra, không làm lùi vị trí hoặc tái mở chặng A |
| AC-07 | Đã xử lý `E-06` | Nhận lại cùng nguồn/mã/nội dung | Không tăng số kiện nhận và không tạo lần bàn giao mới |
| AC-08 | Mã nhãn cũ hết quyền phân tuyến | Quét mã cũ tại công đoạn xuất hiện tại | Phân giải được kiện nhưng không tự cho xuất theo tuyến cũ; hướng dẫn xử lý |
| AC-09 | Kiện B có `LG-B-01` thất bại và `LG-B-02` có POD hợp lệ | Tổng hợp kết quả giao | Giữ cả hai lần, thành công thuộc lần hai; không xóa lần thất bại |
| AC-10 | Đã thu 500.000 và B nộp 490.000 | Đổi nhãn hoặc làm mới màn hình tracking | Chênh lệch 10.000 còn mở; không tạo thu mới hoặc tự xóa chênh lệch |

Một ca kiểm thử tốt còn kiểm tra kết quả **tra theo cả mã cũ và mã mới**, kết quả tổng hợp số kiện, bên đang giữ, quyền thao tác và dấu vết kiểm toán. Chỉ thấy hai màn hình cùng hiện tên người nhận là chưa chứng minh ánh xạ đúng.

## 9. Ngoại lệ cần chốt với vận hành trước khi triển khai

### 9.1. Hủy trước khi dán và hủy sau khi bàn giao

Nếu công việc bị hủy khi mới in, ghi rõ nhãn/bản in đã vô hiệu và cách kiểm soát để không dùng nhầm; kiện tiếp tục theo cấu hình cũ nếu điều kiện của cấu hình đó vẫn còn hiệu lực. Không xóa yêu cầu và bản in khỏi lịch sử.

Nếu đã chốt nhãn hoặc đối tác đã nhận, “hủy đổi nhãn” không thể đơn giản là thay lại chuỗi mã. Phải biết hàng đang ở đâu, hợp đồng/chặng nào đã phát sinh, đối tác có chấp nhận điều chỉnh không và cần bàn giao lại thế nào. Việc khôi phục quyền sử dụng mã cũ, nếu được phép, cần một quyết định có hiệu lực mới; không viết lại quá khứ rằng mã đó chưa từng nghỉ.

### 9.2. Mất kết nối giữa in và chốt

Trong thiết kế minh họa, điểm đổi nhãn chỉ chốt khi xác minh được mã mới, không xung đột và lưu đủ hồ sơ. Nếu mất mạng sau khi dán mà chưa chốt, kiện ở vùng giữ chờ, công việc chưa được ghi hoàn tất và không xuất theo cấu hình mới. Khi kết nối lại, đối chiếu mã yêu cầu, bản in và kiện thực tế trước khi tiếp tục; không cứ nhận phản hồi lỗi là in mã mới.

Doanh nghiệp cho phép đổi nhãn offline phải có thiết kế riêng về quyền cấp mã, phạm vi độc quyền, hạn mức, bằng chứng và hòa giải xung đột. Không thể biến thao tác offline thành an toàn chỉ bằng cách thêm nút “đồng bộ lại”.

### 9.3. Không đọc được mã gốc

Không dựa duy nhất vào địa chỉ người nhận hoặc khối lượng gần giống để nối hai hồ sơ. Cần tổ hợp căn cứ mà vận hành đã chấp thuận: bảng kê đã nhận, chứng từ nguồn, vị trí lưu, niêm phong, ảnh được phép sử dụng và xác nhận của bên liên quan. Nếu không đủ căn cứ phân biệt, trạng thái đúng là **chưa xác định**, không phải tạo ánh xạ đoán.

### 9.4. Đối tác báo đã giao bằng mã cũ

Có thể đó là sự kiện cũ đến muộn, mã tham chiếu được giữ theo thỏa thuận, hoặc xung đột thật. Cần đối chiếu kiện, quyền thực hiện, lần giao, lúc xảy ra và POD. Đừng đặt quy tắc “mã nghỉ thì mọi sự kiện đều sai”, cũng đừng đặt quy tắc ngược lại “tra được mã thì mọi kết quả đều được chấp nhận”.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi đè mã cũ bằng mã mới trên toàn bộ lịch sử | Không chứng minh thiết bị hay đối tác đã gửi gì lúc đó | Giữ dữ liệu gốc, thêm ánh xạ và sự kiện đổi có hiệu lực |
| Cứ mã mới là tạo kiện mới | Tồn giữ tăng giả, giao một phần bị tính sai | Tra về mã kiện gốc; chỉ tạo đơn vị mới khi thực sự có nghiệp vụ tạo/tách/gộp |
| Chỉ lưu chuỗi ký tự, không lưu bên cấp/loại mã | Hai hãng cùng mã bị nối nhầm | Phân giải theo phạm vi cấp mã và đối tượng đích |
| In thành công thì đổi bên giữ | Trách nhiệm chặng bị đóng trước bàn giao | Tách in, đối chiếu sau dán, chốt hiệu lực và xác nhận nhận hàng |
| Xóa mã cũ khỏi khả năng tra | Khiếu nại có mã cũ không tìm được; bản tin muộn bị rơi | Cho tra lịch sử có quyền, hiển thị rõ hạn chế thao tác hiện tại |
| Chấp nhận mọi sự kiện nhận sau cùng | Bản quét kho cũ kéo kiện đã giao quay về kho | Kiểm tra lúc xảy ra, nguồn, quan hệ sự kiện và bằng chứng |
| Chép nguyên COD từ đơn vào mỗi vận đơn thay thế | Phần hàng đổi hãng bị thu nhiều lần | Phân bổ nghĩa vụ theo phần hàng, giữ giao dịch thu và chỉ dẫn thu hiện hành |
| Hoàn tác bằng xóa công việc đổi nhãn | Không truy được vì sao kiện mang nhãn lạ hoặc ai đã nhận | Lưu hủy/điều chỉnh có lý do; xử lý hàng thực tế và dịch vụ liên quan |

## Bài thực hành

1. **In lại hay thay danh tính?**

Kho có một kiện nội bộ `K-901`, mã nhãn hãng A `000072`, vận đơn `VA-901`. Nhãn bị rách nhưng vẫn đối chiếu được kiện bằng bằng chứng kho. Không mở kiện, không đổi dịch vụ, hãng cho in lại đúng mã `000072`.

Hãy lập bảng trước/sau với: mã kiện, bên cấp mã, mã nhãn, số kiện vật lý, vận đơn và bản in. Nêu thông tin nào phải phát sinh mới, thông tin nào không được tạo thêm và bằng chứng cần có trước khi xuất tiếp.

2. **Mã cũ đến sau khi mã mới đã giao.**

Kiện `K-902` đổi từ mã của A `X-12` sang mã của B `Y-34`, nhãn mới có hiệu lực 09:00; B nhận lúc 09:30. B giao thành công 14:00 trong `LG-02`, POD được chấp nhận. Lúc 15:00 hệ thống nhận bản tin của A: “nhận tại kho”, xảy ra 08:20, mã `X-12`. Sau đó 15:05 nhận lại cùng nguồn/mã/nội dung sự kiện này.

Hãy lập kết quả xử lý từng bản tin, vị trí/kết quả giao hiện tại, thông tin lịch sử bổ sung và hai điều kiện cần kiểm trước khi chấp nhận mốc 08:20. Giải thích vì sao chỉ đổi mã trong bản tin cũ thành `Y-34` là cách xử lý không đúng.

3. **Đổi hãng không nhân COD.**

Đơn `DH-903` có kiện P COD 200.000 đồng và kiện Q COD 450.000 đồng. Dịch vụ cho giao riêng từng kiện, phí tách ngoài COD. P đã giao, thu/nộp đủ 200.000 đồng. Q đổi hãng từ A sang B nhưng vẫn là cùng kiện, giao lần đầu không thành công, lần sau thành công và thu 450.000 đồng. B xác nhận nộp 440.000 đồng. Một bản tin gửi lại báo cùng khoản thu của Q lần thứ hai.

Hãy lập bảng tổng hợp số kiện, kết quả từng kiện, tổng phải thu theo phương án, tổng thực thu duy nhất, tổng đã nộp và chênh lệch cần xử lý. Nêu các liên kết dữ liệu cần dùng để không ghi nhận bản gửi lại thành khoản thu mới. Không giả định 10.000 đồng là phí nếu đề không có chính sách cho phép.

4. **Mất mạng sau dán và mã mới bị xung đột.**

Kho A đang giữ hai kiện riêng biệt `K-904` và `K-905`. `K-904` có mã cũ A/`PARCEL_LABEL`/`00018`, chưa giao; yêu cầu `DN-904` đã được duyệt chuyển chặng sang B. Lúc 10:00, nhân viên dán nhãn B/`PARCEL_LABEL`/`B-77` lên `K-904`, sau đó mất mạng trước khi nhận kết quả chốt. Đến 10:10, khi kết nối lại, dữ liệu máy chủ xác nhận `DN-904` **chưa chốt**, `B-77` đang có hiệu lực cho `K-905` trong cùng phạm vi cấp mã và chưa có bàn giao cho B. Không có bằng chứng rằng `K-905` là kiện cấp mã nhầm. Chính sách kho yêu cầu trực tuyến để chốt; kiện có nhãn mâu thuẫn phải giữ chờ, không tự xuất theo mã cũ.

Hãy lập bảng quyết định cho ba yêu cầu: chốt `B-77` vào `K-904`, gửi lại `DN-904`, và xuất `K-904` cho B. Nêu kết quả, bên vẫn giữ kiện và bằng chứng phải thu thập. Sau đó đề xuất các điều kiện để tiếp tục nếu B cấp mã khác `B-78` đã được kiểm không xung đột; không được xóa ánh xạ hợp lệ của `K-905` hoặc lịch sử bản in sai.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **In lại hay thay danh tính?** Bảng kết quả cần tách đối tượng nghiệp vụ khỏi vật mang thông tin:

   | Trường | Trước in lại | Sau khi in lại và kiểm đạt |
   |---|---|---|
   | Kiện nội bộ | `K-901` | `K-901`, không tạo kiện mới |
   | Bên cấp / mã nhãn | A / `000072` | A / `000072`, giữ số 0 đầu |
   | Số kiện vật lý | 1 | 1 |
   | Vận đơn | `VA-901` | `VA-901` |
   | Bản in | Bản rách hiện hữu | Thêm lần in thay thế; bản rách được kiểm soát không dùng nhầm |

   Lần in mới phải có lý do, người thực hiện và căn cứ xác minh được `K-901`. Trước khi xuất, kiểm đúng kiện, nội dung và khả năng đọc nhãn; xử lý bản hỏng theo quy trình. Không tạo thêm lần giao, khoản COD hay mốc nhận của hãng vì chỉ thay vật mang cùng thông tin, chưa phát sinh nghiệp vụ bàn giao.

2. **Mã cũ đến sau khi mã mới đã giao.** Giữ `X-12` trong dữ liệu gốc, phân giải qua bên cấp A và loại mã về `K-902`, không thay mã thô thành `Y-34`:

   | Bản tin | Xử lý cần có | Kết quả hiện tại |
   |---|---|---|
   | Nhận lúc 15:00, xảy ra 08:20 | Kiểm nguồn/quyền báo và bằng chứng kho ở 08:20; nếu hợp lệ thì bổ sung mốc lịch sử | Giữ kết quả giao 14:00 của `LG-02` có POD được chấp nhận; không đưa kiện về kho A |
   | Bản gửi lại lúc 15:05 | Nhận diện cùng nguồn, mã và nội dung sự kiện; trả kết quả đã xử lý | Không thêm lần nhận kho, kiện hay lần giao |

   Hai điều kiện tối thiểu trước khi nhận mốc 08:20 là **nguồn có quyền xác nhận sự việc đó** và **căn cứ tại kho phù hợp kiện/thời điểm, không mâu thuẫn chuỗi bàn giao**. Nếu không đủ thì mở ngoại lệ, chưa khẳng định mốc ấy đúng. Chỉ biết mã cũ từng thuộc kiện chưa đáp ứng hai điều kiện này. Giữ cả lúc xảy ra 08:20 và lúc nhận 15:00 để giải thích diễn biến; sửa mã thô sẽ làm mất bằng chứng thiết bị đã dùng mã nào và có thể gắn sai hiệu lực nhãn.

3. **Đổi hãng không nhân COD.** Số kiện vẫn bằng hai, cả P và Q đều đã giao; lần thất bại của Q được giữ nhưng không sinh tiền thu:

   | Phạm vi | COD theo phương án | Thực thu duy nhất | Đã nộp | Còn chênh lệch nộp |
   |---|---:|---:|---:|---:|
   | P | 200.000 | 200.000 | 200.000 | 0 |
   | Q | 450.000 | 450.000 | 440.000 | 10.000 |
   | **Tổng, đồng** | **650.000** | **650.000** | **640.000** | **10.000** |

   Tra cả mã hãng A lẫn B về cùng kiện Q, liên kết khoản thu duy nhất với lần giao thành công và POD, rồi nối khoản đó với bảng kê nộp của B. Nguồn/mã/nội dung sự kiện cho biết bản sau là gửi lại, không phải khoản khách trả thêm. Vì vậy không tăng thu thành 1.100.000 đồng và không lập lại nghĩa vụ 450.000 đồng khi mở vận đơn thay thế. Chênh lệch 10.000 đồng phải tra soát với B; chưa có chính sách cho phép thì không được tự gọi là phí hay khấu trừ hợp lệ.

4. **Mất mạng sau dán và mã mới bị xung đột.** Tách việc đã dán khỏi việc được kích hoạt:

   | Yêu cầu | Quyết định tại 10:10 | Căn cứ / việc cần lưu |
   |---|---|---|
   | Chốt `B-77` cho `K-904` | Chặn; giữ `K-904` chờ xử lý nhận diện | B/`PARCEL_LABEL`/`B-77` đang thuộc `K-905`; lưu kết quả kiểm xung đột, yêu cầu và bằng chứng dán |
   | Gửi lại `DN-904` | Tra công việc hiện hữu và phản ánh chưa chốt/có xung đột; không tạo lần đổi mới | Mã yêu cầu cũ, lịch sử phản hồi và kết quả đối chiếu; timeout không đồng nghĩa được tự cấp thêm mã |
   | Xuất `K-904` cho B | Chặn theo chính sách giữ chờ | Chưa có nhãn hợp lệ được chốt; chưa có bằng chứng B nhận kiện |

   A vẫn là bên giữ `K-904`; việc in hoặc dán không chuyển nhận giữ. Bằng chứng cần thu gồm căn cứ nhận diện riêng hai kiện, lịch sử `DN-904`, bản in/dán và ánh xạ đang có trên máy chủ, kể cả mốc giờ/nguồn kiểm tra. Không chuyển `B-77` khỏi `K-905` chỉ để làm yêu cầu mới hợp lệ, vì đề không cho căn cứ rằng ánh xạ cũ sai.

   Với mã `B-78`, cần có chấp thuận của đúng bên cấp và liên kết điều chỉnh trong hồ sơ `DN-904`; kiểm duy nhất đúng phạm vi, vô hiệu bản in `B-77` sai trên `K-904` theo quy trình, dán và đối chiếu `B-78` với kiện đã xác minh, rồi chốt hiệu lực trực tuyến. Giữ dấu vết lần in sai và phương án điều chỉnh. Sau đó mới tổ chức bàn giao và chỉ chuyển bên giữ khi B xác nhận đúng kiện; nếu các cổng này chưa đạt thì tiếp tục giữ chờ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mã cũ tra được” chưa đủ để cho phép xuất kiện theo tuyến cũ?
2. Khi thay nhãn một–một, đại lượng nào dùng để đếm hàng: số chuỗi mã đã cấp hay số kiện vật lý được xác định? Vì sao?
3. Cùng chuỗi `00913` xuất hiện ở hai hãng thì tối thiểu cần thêm bối cảnh nào để phân giải?
4. Nhãn mới có hiệu lực lúc 09:00, bên nhận xác nhận bàn giao lúc 09:30. Ở 09:10 có thể kết luận bên nhận đã giữ kiện không?
5. Nếu hai bản tin dùng cùng mã sự kiện nhưng khác số tiền thu, có được bỏ bản sau như một bản trùng bình thường không?
6. Vì sao hủy công việc đổi nhãn sau bàn giao không thể chỉ là xóa mã mới rồi khôi phục mã cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không đủ vì tra cứu và quyền vận hành là hai quyết định khác nhau.** Mã cũ cần giữ để giải thích sự kiện trước đổi; quyền phân tuyến/xuất có thể đã kết thúc. Chỉ cho thao tác khi cấu hình hiện hành, quyền công đoạn và bằng chứng đáp ứng quy tắc, không vì một truy vấn tìm thấy kiện.
2. **Đếm kiện vật lý được xác định trong phạm vi cần theo dõi.** Một kiện có thể mang nhiều mã lịch sử nhưng không trở thành nhiều kiện; đếm chuỗi mã sẽ tăng giả tồn giữ, phạm vi phải giao và có thể cả COD. Tách/gộp thật phải có quan hệ và lượng riêng, không áp phép đổi một–một cho trường hợp đó.
3. **Cần bên cấp, loại mã và đối tượng/phạm vi mã trỏ tới.** Nếu cơ chế cấp cho phép tái sử dụng, cần thêm thời gian hoặc phạm vi phân biệt được phiên cấp. Không chọn dòng tạo gần nhất, vì hai hãng có thể cấp cùng chuỗi cho hai kiện khác nhau.
4. **Chưa thể kết luận.** Mốc 09:00 xác nhận hiệu lực nhận diện/điều phối, còn 09:30 mới là bằng chứng chấp nhận bàn giao trong tình huống. Ở 09:10 bên giao vẫn giữ kiện; nhầm hai mốc sẽ đóng trách nhiệm trước khi hàng được tiếp nhận.
5. **Không.** Đây là xung đột nội dung cần đối chiếu nguồn, khoản thu và POD/bảng kê, không phải hai bản giống nhau của cùng dữ kiện. Giữ cả dấu vết và giao người xử lý; không tự cộng hai số tiền, ghi đè hoặc im lặng bỏ phần mâu thuẫn.
6. **Vì thay đổi đã có hiệu lực số và hậu quả vật lý/dịch vụ.** Phải xác định ai đang giữ hàng, đối tác có chấp nhận điều chỉnh và cần bàn giao lại hay không; khoản thu/chứng từ đã phát sinh vẫn cần bảo toàn. Một quyết định điều chỉnh mới có căn cứ giải thích được lịch sử, còn xóa mã sẽ che nhãn đã dùng và bàn giao đã xảy ra.

</details>

## Checklist nghiệm thu

- [ ] Phân loại đúng in lại, thay mã đối tác, sửa sai hay tách/gộp trước khi chọn luồng xử lý.
- [ ] Mã cũ và mới tra về đúng kiện gốc; đếm số kiện không tăng khi chỉ đổi nhãn một–một.
- [ ] Ánh xạ có bên cấp, loại mã, đối tượng đích và phạm vi hiệu lực; giữ số 0 đầu theo quy tắc mã.
- [ ] Nhãn mới được đối chiếu với kiện thực tế và yêu cầu đã duyệt; xung đột với kiện khác chặn kích hoạt.
- [ ] Mốc in, chốt hiệu lực nhãn và bên nhận chấp nhận bàn giao được kiểm riêng, không suy lẫn nhau.
- [ ] Quét mã cũ trong công đoạn hiện tại dẫn tới xử lý theo quyền hiện hành, không tự tái mở tuyến cũ.
- [ ] Bản tin muộn giữ mã thô và hai mốc thời gian; không làm lùi kết quả có bằng chứng chỉ vì được nhận sau.
- [ ] Gửi lại cùng yêu cầu/sự kiện không sinh thêm đổi nhãn, bàn giao hay khoản thu; nội dung mâu thuẫn có ngoại lệ.
- [ ] COD được nối theo phần hàng, lần giao và giao dịch thu duy nhất; đổi vận đơn không làm mất khoản thiếu nộp.
- [ ] Hủy hoặc sửa sai sau dán/bàn giao có hồ sơ, người có quyền xử lý và dấu vết bản in; không xóa lịch sử để làm khớp.

## Ghi nhớ khi bàn giao yêu cầu

Một thiết kế đổi nhãn dùng được phải chứng minh được ba điều: **vẫn xác định đúng kiện**, **giải thích được chuỗi mã và bàn giao qua thời gian**, **không làm tăng hoặc mất nghĩa vụ hàng/tiền**. Hãy thử tra bằng mã cũ, quét một mã nghỉ tại công đoạn hiện tại và gửi lên một sự kiện cũ sau khi kiện đã giao; nếu kết quả không giải thích được bằng bằng chứng, bảng “mã cũ–mã mới” vẫn chưa đủ.

Đổi nhãn xong chỉ là hoàn thành công việc nhận diện/phục vụ một chặng. Nó không tự có nghĩa đối tác đã nhận hàng, người nhận đã nhận kiện, COD đã thu hay tiền đã được đối soát.

## Tài liệu tham khảo

- [GS1 Việt Nam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc): tra cứu định danh đơn vị logistics và mối liên hệ giữa mã với vòng đời đơn vị; phân biệt với mã tracking do từng hãng cấp.
- [GS1 — Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/): đối chiếu vai trò định danh đơn vị và các nhóm thông tin trên nhãn; không coi quy trình phê duyệt đổi hãng của ví dụ là quy tắc chuẩn GS1.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tham khảo dữ liệu sự kiện, đối tượng và các trường thời gian khi thiết kế lưu bằng chứng; không phải schema COD hay quy tắc chấp nhận đổi nhãn của tình huống.
