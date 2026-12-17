# Tạo phiên bản mới mà vẫn giữ nguyên bản đã phát hành trước đó

> **Trọng tâm:** Điều chỉnh kết quả ở góc độ vận hành là tạo một bản phát hành mới có quan hệ rõ ràng với bản trước, không sửa đè những gì đã phát hành. Hệ thống phải trả lời được hai câu hỏi khác nhau: “Bản nào đang được chỉ định để hiển thị hiện nay?” và “Tại thời điểm trước đó, đơn vị đã phát hành chính xác bản nào?”.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mã chuỗi kết quả, mã phiên bản và con trỏ bản đang hiển thị; nêu được vì sao chỉ một trường “số phiên bản” là chưa đủ.
- Mô tả một lần phát hành tiếp theo mà không thay đổi tệp, nội dung hay dấu vết phát hành của bản trước.
- Xác định dữ liệu cần giữ để chứng minh quan hệ giữa hai bản và kiểm soát việc hai yêu cầu cùng điều chỉnh một bản gốc.
- Thiết kế quyền xem bản hiện tại, quyền xem lịch sử và thông báo sao cho không làm lộ dữ liệu ngoài phạm vi được phép.
- Kiểm chứng được rằng đặt trùng lịch, gộp hồ sơ hoặc hủy dịch vụ đã thu tiền không tự động làm mất lịch sử kết quả hay tự sinh quyết định tài chính.

Bài học thuộc nghiệp vụ điều chỉnh kết quả trong vận hành cơ sở y tế. Nội dung chỉ mô tả định danh, phiên bản tài liệu, quyền truy cập, phát hành, thông báo và đối chiếu viện phí. Mọi nội dung chuyên môn và quyết định điều chỉnh được coi là **đầu vào đã được người có thẩm quyền xác nhận**, không phân tích cách hình thành quyết định đó, không hướng dẫn chẩn đoán, xét nghiệm hoặc điều trị. Toàn bộ mã, thời điểm và số tiền bên dưới là dữ liệu giả lập.

## Đặt phiên bản kết quả đúng chỗ trong chuỗi nghiệp vụ

Không dùng một mã duy nhất cho mọi đối tượng. Các đối tượng dưới đây liên quan nhưng không thay thế nhau:

| Đối tượng | Ý nghĩa vận hành | Quan hệ với điều chỉnh kết quả |
|---|---|---|
| Hồ sơ người bệnh | Định danh hành chính của một người trong hệ thống | Giúp xác định chủ thể và kiểm tra quyền; không phải mã phiên bản kết quả |
| Lịch hẹn | Cam kết thời gian, địa điểm hoặc nguồn lực phục vụ | Hai lịch hẹn trùng không có nghĩa là có hai bản của cùng kết quả |
| Lượt khám | Một lần tiếp nhận và theo dõi hoạt động phục vụ | Có thể liên quan nhiều chỉ định và nhiều chuỗi kết quả khác nhau |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong bối cảnh được ghi nhận | Một chuỗi kết quả cần truy ngược đúng chỉ định, không chỉ dựa vào tên dịch vụ |
| Chuỗi kết quả | Định danh ổn định dùng để nhóm các lần phát hành của cùng đối tượng kết quả | Là điểm nối giữa các phiên bản, không phải tệp được sửa liên tục |
| Phiên bản kết quả | Một bản phát hành cụ thể với nội dung và chứng cứ phát hành riêng | Là đối tượng cần giữ nguyên sau khi phát hành |
| Hóa đơn, phân bổ chi phí, giao dịch tiền | Ghi nhận nghĩa vụ và dòng tiền | Liên kết để đối chiếu, không được tính lại chỉ vì có phiên bản kết quả mới |

Ví dụ, hai kết quả thuộc cùng một lượt khám nhưng khác chỉ định không được nối thành `v1 → v2`. Ngược lại, một kết quả đã phát hành có bản điều chỉnh vẫn giữ mã chuỗi, nhưng bắt buộc có mã phiên bản mới.

Nếu phát hiện nhầm người, nhầm chỉ định hoặc quan hệ định danh không rõ, dừng nhánh phát hành và chuyển cho người có thẩm quyền xử lý theo quy trình định danh. Không dùng thao tác tạo phiên bản để che một liên kết sai hoặc âm thầm chuyển tài liệu đã phát hành sang người khác.

## “Giữ nguyên bản cũ” là giữ những gì?

Giữ nguyên không chỉ là giữ một dòng tên `v1` trên màn hình. Bản đã phát hành cần giữ được ít nhất:

1. **Nội dung đã phát hành:** dữ liệu và tệp được người nhận có quyền tiếp cận tại lần phát hành đó.
2. **Định danh:** mã chuỗi, mã phiên bản và liên kết nghiệp vụ được chốt trong hồ sơ phát hành.
3. **Chứng cứ phát hành:** thời điểm phát hành, chủ thể thực hiện, căn cứ cho phép phát hành và dấu vết phê duyệt tương ứng.
4. **Thông tin kiểm tra toàn vẹn:** chẳng hạn dấu vân tay nội dung dùng để phát hiện thay đổi ngoài dự kiến. Dấu vân tay không tự chứng minh nội dung đúng chuyên môn hay người phát hành có thẩm quyền.
5. **Dấu vết phân phối:** những sự kiện gửi, tải hoặc xác nhận đã ghi nhận, với phạm vi dữ liệu phù hợp quyền hạn của người tra cứu.

**Không sửa đè** tệp cũ để thêm dòng “đã có bản mới”. Nếu cần cảnh báo, giao diện hiển thị một lớp thông tin riêng bên cạnh bản cũ. Tệp gốc và dấu vết phát hành cũ không đổi.

Một cơ sở có thể dùng thuật ngữ “thay thế” để nói về bản đang được ưu tiên hiển thị. Trong bài này, điều đó chỉ mô tả quan hệ hành chính giữa các lần phát hành. Nó không cho phép phần mềm tự kết luận giá trị chuyên môn của bản trước.

### Ba lớp dữ liệu cần tách

| Lớp | Ví dụ | Có thể thay đổi như thế nào? |
|---|---|---|
| Bản phát hành bất biến | `KQ-GT-004-V1` và tệp đã phát hành | Không sửa hoặc ghi đè sau phát hành |
| Sự kiện bổ sung | “V2 được phát hành và được chọn làm bản hiện tại”, “đã gửi thông báo” | Ghi thêm sự kiện mới có căn cứ; không viết lại lịch sử cũ |
| Chỉ mục hiện tại | `KQ-GT-004 → KQ-GT-004-V2` | Cập nhật có kiểm soát, truy được sự kiện làm thay đổi chỉ mục |

Nhờ tách lớp, hệ thống không cần sửa trường trạng thái trong hồ sơ phát hành V1 chỉ để thể hiện rằng V2 hiện đã tồn tại. Màn hình có thể tính nhãn “có bản phát hành tiếp theo” từ quan hệ và sự kiện riêng.

### Nháp không phải bản phát hành

Bản nháp là vùng làm việc chưa được phân phối như một kết quả đã phát hành. Tạo nháp mới không được làm bản hiện tại biến mất. Khi nháp bị từ chối, hết hạn hoặc chưa đủ điều kiện hành chính, V1 vẫn là bản được con trỏ hiện tại tham chiếu, trừ khi có một quyết định quản trị truy cập riêng đã được phê duyệt.

Không gọi một bản là “đã phát hành” chỉ vì đã cấp số dự kiến hoặc đã tạo tệp. Tại thời điểm phát hành, nội dung, tệp và căn cứ cho phép phải được chốt thành một bộ nhất quán. Sau đó không tiếp tục chỉnh sửa chính bộ này dưới nhãn “bổ sung nhỏ”.

## Mô hình hồ sơ phiên bản tối thiểu

Đây là mô hình nghiệp vụ minh họa, không phải yêu cầu áp dụng nguyên xi một tiêu chuẩn kỹ thuật hoặc cấu trúc cơ sở dữ liệu.

| Thành phần | Dữ liệu ví dụ | Mục đích |
|---|---|---|
| Mã chuỗi | `KQ-GT-004` | Gom các lần phát hành cùng đối tượng kết quả |
| Mã phiên bản | `KQ-GT-004-V2` | Tham chiếu đúng một bản cụ thể; không tái sử dụng |
| Bản tiền nhiệm | `KQ-GT-004-V1` | Giữ dòng kế thừa trực tiếp, phát hiện nhánh phát sinh từ bản cũ |
| Bản nền kỳ vọng | `KQ-GT-004-V1` | Kiểm tra bản hiện tại có đổi từ lúc mở yêu cầu hay chưa |
| Mã yêu cầu điều chỉnh | `YC-GT-004-A` | Nối lý do và phê duyệt; chống tạo bản lặp khi gửi lại cùng yêu cầu |
| Tham chiếu chủ thể và nghiệp vụ | Hồ sơ `HS-GT-004`, lượt `LK-GT-004`, chỉ định `CD-GT-004` | Tránh nhầm chuỗi, nhầm người hoặc nhầm dịch vụ |
| Gói nội dung đã chốt | `GOI-GT-004-V2` | Một đầu vào chuyên môn được coi là hộp đen; bài học không mở hoặc suy diễn nội dung |
| Tệp và dấu kiểm tra toàn vẹn | Tham chiếu riêng cho V2 | Chứng minh V2 không dùng chung vị trí tệp có thể ghi đè V1 |
| Căn cứ cho phép phát hành | Tham chiếu hồ sơ phê duyệt đã xác nhận | Chứng minh đúng quyền và phạm vi, không thay thế quyết định chuyên môn |
| Thời điểm phát hành | Thời điểm có múi giờ rõ ràng | Phân biệt với lúc tạo nháp, lập yêu cầu hoặc gửi thông báo |
| Sự kiện chỉ định bản hiện tại | `SK-GT-004-02` | Giải thích vì sao màn hình hiện tại trỏ đến V2 |

Lý do điều chỉnh nên là dữ liệu có quyền xem thích hợp. Không đưa nguyên văn nội dung nhạy cảm vào thông báo chung, đường dẫn công khai hoặc nhật ký mà người không có nhiệm vụ vẫn đọc được.

### Bất biến nghiệp vụ cần ghi rõ

- Mỗi mã phiên bản đã phát hành chỉ xác định một bộ nội dung và chứng cứ phát hành.
- Mỗi phiên bản thuộc đúng một chuỗi; không chuyển phiên bản sang chuỗi khác để sửa sai liên kết.
- Bản tiền nhiệm phải có thật, thuộc cùng chuỗi và không tạo vòng lặp.
- Trong luồng tuyến tính của bài này, chuỗi có tối đa một bản được chỉ định hiện tại; không được có hai bản cùng thắng một lần chuyển.
- Bản chưa hoàn tất phát hành không được xuất hiện như bản hiện tại với người nhận thông thường.
- Người có quyền xem V2 không mặc nhiên có quyền xem V1 hoặc toàn bộ lý do điều chỉnh.
- Việc có V2 không tự động sinh giao dịch thu, hoàn tiền hoặc thay đổi nghĩa vụ bên chi trả.

Nếu cơ sở cần nhiều nhánh kết quả theo mục đích khác nhau, phải định nghĩa rõ từng chuỗi hoặc ngữ cảnh hiển thị. Không lách quy tắc bằng cách cùng lúc gắn hai bản là “mới nhất” mà không nêu bản nào dùng cho tác vụ nào.

## Quy trình tạo bản tiếp theo

```mermaid
flowchart TD
    A[Nhận yêu cầu điều chỉnh đã có căn cứ] --> B[Kiểm tra quyền và liên kết hành chính]
    B --> C{Đúng chuỗi và đủ điều kiện?}
    C -- Không --> D[Tạm dừng và ghi nhận vấn đề]
    C -- Có --> E[Tạo nháp mới gắn bản nền kỳ vọng]
    E --> F[Nhận gói nội dung và phê duyệt đã xác nhận]
    F --> G{Bản hiện tại còn là bản nền?}
    G -- Không --> H[Giữ nháp và chuyển xử lý xung đột]
    G -- Có --> I[Chốt bản mới và sự kiện chuyển chỉ mục nhất quán]
    I --> J[Đọc kiểm chứng đúng bản mới và bản cũ còn nguyên]
    J --> K[Ghi nhận hoặc gửi lại thông báo đúng quyền]
```

### Bước 1. Nhận một yêu cầu có căn cứ

Yêu cầu cần xác định đúng chuỗi và bản nền, người yêu cầu, lý do hành chính cần lưu, đầu vào đã xác nhận và chủ thể có quyền cho phép phát hành. “Một người gửi tin nhắn nói cần sửa” chưa đủ để coi là phê duyệt.

Bộ phận vận hành chỉ kiểm tra sự hiện diện, tính hiệu lực và phạm vi của căn cứ theo quy trình. Nội dung chuyên môn được giữ ở dạng đầu vào đã xác nhận, không để nhân viên tiếp nhận, thu ngân hoặc phần mềm tự lựa chọn phương án chuyên môn.

### Bước 2. Tạo nháp mới, không mở khóa bản cũ

Nháp mang mã yêu cầu và tham chiếu bản nền V1. Nếu người thao tác cần đối chiếu V1, quyền xem được kiểm tra riêng. Tệp của nháp và tệp V1 phải là hai đối tượng tách biệt; cùng tên tệp tải xuống không có nghĩa là cùng một vùng lưu trữ được phép ghi đè.

Không sao chép một đường dẫn ghi được của V1 sang nháp rồi cập nhật nội dung tại đường dẫn đó. Thiết kế đúng phải khiến thao tác ghi nháp không thể làm thay đổi bản đã phát hành.

### Bước 3. Chốt một lần phát hành nhất quán

Khi đủ điều kiện, hệ thống ghi nhận V2 cùng sự kiện chỉ định V2 là bản hiện tại và dấu vết có liên quan trong một thay đổi nhất quán về nghiệp vụ. Người nhận không được nhìn thấy trạng thái nửa chừng như:

- Con trỏ đã sang V2 nhưng tệp V2 chưa sẵn sàng.
- V2 đã xuất hiện trên cổng nhưng chứng cứ cho phép phát hành chưa gắn đúng bản.
- Con trỏ cũ bị xóa trước khi có bản mới hợp lệ.

Tệp có thể được chuẩn bị trước ở vùng chưa phân phối. Nếu chốt phát hành thất bại, tệp chuẩn bị trước không được tự trở thành một bản đã phát hành. Cách thực hiện kỹ thuật có thể khác nhau, nhưng kết quả quan sát phải giữ được các bất biến trên.

### Bước 4. Đọc kiểm chứng, không chỉ tin thông báo “thành công”

Kiểm tra mã chuỗi, mã V2, bản tiền nhiệm, chỉ mục hiện tại, tệp V2, chứng cứ phát hành và quyền truy cập sau khi chốt. Đồng thời đối chiếu tệp và hồ sơ V1 với trạng thái trước đó để phát hiện thay đổi ngoài dự kiến.

Nếu đã chốt phát hành mà bước đọc kiểm chứng gặp lỗi mạng, không tự suy ra phát hành thất bại rồi tạo thêm một bản. Truy vấn lại bằng mã yêu cầu để xác định lần chốt trước đã thành công hay chưa.

### Bước 5. Thông báo là công việc có trạng thái riêng

Thất bại gửi thông báo không được làm phần mềm sửa đè V1 hoặc phát hành lại thành V3. Ghi nhận V2 đã phát hành, thông báo đang chờ hoặc thất bại, rồi gửi lại đúng sự kiện đó theo chính sách được duyệt.

Phân biệt rõ “đã tạo yêu cầu gửi”, “kênh gửi tiếp nhận”, “đã phát đến nơi” và “người nhận đã xác nhận” nếu hệ thống có bằng chứng tương ứng. Không suy diễn đã đọc từ một lần gửi thành công.

## Ví dụ hoàn chỉnh: phát hành V2 mà V1 không đổi

### Dữ kiện ban đầu

Cơ sở giả lập có các đối tượng độc lập:

| Đối tượng | Mã giả lập |
|---|---|
| Người bệnh / hồ sơ hành chính | `NB-GT-004` / `HS-GT-004` |
| Lịch hẹn | `LH-GT-004` |
| Lượt khám | `LK-GT-004` |
| Chỉ định dịch vụ | `CD-GT-004` |
| Chuỗi kết quả | `KQ-GT-004` |
| Bản đã phát hành | `KQ-GT-004-V1` |
| Yêu cầu điều chỉnh | `YC-GT-004-A` |

Ngày giả lập 10/06/2030, theo múi giờ `+07:00`:

- 09:00: V1 đã phát hành; chỉ mục hiện tại trỏ đến V1. Hồ sơ phát hành ghi nhận tệp V1 và dấu kiểm tra toàn vẹn của chính tệp đó.
- 09:20: Có yêu cầu `YC-GT-004-A`, gắn rõ bản nền V1 và gói nội dung mới. Gói này được coi là hộp đen, không có dữ kiện chuyên môn trong tình huống.
- 09:30: Hồ sơ cho phép phát hành V2 đã được người có thẩm quyền xác nhận đúng phạm vi. Nhân sự vận hành không đưa ra hay sửa quyết định chuyên môn.
- 09:35: Hệ thống phát hành `KQ-GT-004-V2`, tiền nhiệm V1, rồi chỉ định V2 là bản hiện tại trong cùng lần chốt nghiệp vụ.
- 09:36: Kênh gửi thông báo gặp lỗi. V2 vẫn là bản đã phát hành; thông báo được đưa vào hàng xử lý lại.

### Kết quả phải quan sát được

| Điểm đối chiếu | Trước 09:35 | Sau 09:35 |
|---|---|---|
| Số bản đã phát hành trong chuỗi | 1 | 2 |
| Tệp và hồ sơ phát hành V1 | Bộ đã chốt lúc 09:00 | Giữ nguyên bộ đã chốt lúc 09:00 |
| Bản hiện tại | V1 | V2 |
| Tiền nhiệm của V2 | Chưa có V2 | V1 |
| Quyền xem bản cũ | Theo chính sách và nhiệm vụ | Kiểm tra lại theo cùng cơ chế, không mở rộng tự động |
| Trạng thái thông báo V2 | Chưa phát sinh | Gửi lỗi, chờ xử lý lại |
| Số tiền phải thu | Theo hồ sơ tài chính riêng | Không đổi chỉ vì phát hành V2 |

Màn hình dành cho người có quyền xem lịch sử có thể hiện:

```text
Chuỗi: KQ-GT-004
Bản hiện tại: KQ-GT-004-V2

V2 | Phát hành 10/06/2030 09:35 +07:00 | Tiền nhiệm V1
V1 | Phát hành 10/06/2030 09:00 +07:00 | Có bản phát hành tiếp theo

Thông báo cho V2: chưa gửi thành công
```

Nhãn “Có bản phát hành tiếp theo” là thông tin của giao diện, không phải sửa nội dung tệp V1. Việc xem hoặc tải một bản vẫn phải đi qua kiểm tra quyền tại thời điểm truy cập.

### Tiêu chí chấp nhận riêng cho tình huống

1. Truy vấn mã V1 sau phát hành V2 vẫn nhận đúng bản V1, không bị âm thầm chuyển sang tệp V2.
2. Truy vấn bản hiện tại của chuỗi nhận mã V2 và tệp thuộc chính V2.
3. Cả hai bản truy được cùng chuỗi và đúng liên kết hành chính; V2 có tiền nhiệm V1.
4. Gửi lại cùng `YC-GT-004-A` không làm số bản đã phát hành tăng từ hai lên ba.
5. Người không có quyền xem lịch sử không thể dùng đường dẫn đoán mã V1 để vượt quyền.
6. Lỗi gửi thông báo không thay đổi mã V2, thời điểm phát hành hay phần viện phí các bên chịu.
7. Nhật ký cho biết ai thực hiện lần chốt và căn cứ được dùng, nhưng không phơi nội dung nhạy cảm cho vai trò chỉ xem vận hành.

### Vì sao chọn thiết kế này?

1. **Mã chuỗi ổn định, mã phiên bản riêng:** người vận hành tìm được bản hiện tại bằng `KQ-GT-004`, đồng thời vẫn đối chiếu chính xác bản đã giao bằng `KQ-GT-004-V1`. Nếu chỉ giữ một mã động, bằng chứng tải trước và sau điều chỉnh sẽ không còn phân biệt được.
2. **Tệp bất biến, chỉ mục tách riêng:** nhãn “có bản phát hành tiếp theo” không buộc sửa tệp V1. Đây là điều kiện để đối chiếu bản phát hành lúc 09:00 với bản tra cứu về sau mà không đánh tráo nội dung.
3. **Chốt V2 cùng sự kiện chuyển chỉ mục:** tránh màn hình trỏ đến bản chưa sẵn sàng. Bản nền kỳ vọng bảo vệ quan hệ tiền nhiệm khi hai yêu cầu cùng xử lý một chuỗi.
4. **Tách thông báo và tài chính khỏi lần phát hành:** lỗi gửi lúc 09:36 chỉ tạo công việc gửi lại; không tạo V3 và không làm phát sinh khoản thu hoặc hoàn. Nhánh ngoại lệ này vẫn có đầu ra rõ: hai bản đã phát hành, V2 hiện tại, thông báo đang chờ.

**Đối chiếu với chuẩn, không đồng nhất mô hình:** [HL7 FHIR R4 Documents](https://hl7.org/fhir/R4/documents.html) mô tả định danh riêng và tính bất biến của tài liệu FHIR đã kết tập. [DocumentReference](https://hl7.org/fhir/R4/documentreference.html) là lớp siêu dữ liệu tham chiếu tài liệu, có quan hệ giữa tài liệu. Mô hình ba lớp trong bài là lựa chọn yêu cầu nghiệp vụ, không khẳng định mọi tài nguyên FHIR hoặc mọi siêu dữ liệu đều bất biến. Giữ bản gốc, quan hệ kế thừa và chỉ mục là các yêu cầu riêng cần kiểm chứng khi triển khai.

## Các nhánh dễ làm mất hoặc hiểu sai lịch sử

### Hai yêu cầu cùng bắt đầu từ V1

Yêu cầu A và B đều mở nháp khi V1 đang hiện tại. A chốt trước thành V2. Khi B chốt, bản hiện tại đã không còn là V1.

Không tự phát hành B đè lên V2 và cũng không tự gộp hai gói nội dung. Giữ nháp B, ghi nhận xung đột và chuyển người có thẩm quyền xác nhận lại căn cứ. Nếu sau đó có yêu cầu được phê duyệt dựa trên V2, lần phát hành tiếp theo phải thể hiện đúng quan hệ V2 → V3 và căn cứ mới hoặc được tái xác nhận. Nhân sự vận hành không tự tái dùng phê duyệt cũ cho nội dung hoặc bản nền đã thay đổi.

Số thứ tự lớn hơn và thời điểm muộn hơn không đủ chứng minh bản đó được phát hành hợp lệ.

### Gửi lại sau khi mất phản hồi

Người thao tác bấm phát hành, hệ thống đã chốt V2 nhưng màn hình mất kết nối. Lần thử lại cùng yêu cầu phải tìm ra kết quả đã chốt, không tạo bản trùng. Nếu cùng mã yêu cầu nhưng gói nội dung khác, báo xung đột; không coi đây là một lần gửi lại hợp lệ.

### Gộp hồ sơ người bệnh trùng

Giả sử `HS-GT-004-PHU` được xác nhận là hồ sơ trùng với `HS-GT-004`. Chỉ tiến hành hợp nhất định danh sau phê duyệt của người có thẩm quyền, có dấu vết và phương án xử lý sai sót theo quy trình.

Trong phạm vi phiên bản kết quả, điều cần bảo đảm là:

- Không sửa nội dung hoặc hồ sơ phát hành V1 để xóa dấu vết định danh đã có tại thời điểm phát hành.
- Quan hệ định danh trước và sau hợp nhất được ghi nhận riêng, đủ cho người có quyền truy tìm nguồn gốc.
- Cổng xem áp dụng kết quả định danh đã phê duyệt và kiểm tra lại quyền; không mở toàn bộ lịch sử của hai hồ sơ cho mọi tài khoản.
- Hợp nhất hồ sơ không tự hợp nhất hai chuỗi kết quả, tạo V2 hoặc gửi lại tài liệu.

Nếu danh tính còn tranh chấp, không phát hành một bản mới chỉ để làm dữ liệu “trông thống nhất”. Đây là nhánh tạm dừng để xử lý định danh, không phải nhánh sửa nội dung chuyên môn.

### Đặt trùng lịch hẹn

Nếu có `LH-GT-004-B` trùng nguồn lực với `LH-GT-004`, bộ phận đặt lịch xử lý xung đột tại đối tượng lịch hẹn. Không tăng số phiên bản kết quả, sao chép V1 sang chuỗi khác hoặc đổi chỉ định để né cảnh báo trùng lịch. Nếu thực tế có hai lượt hoặc hai chỉ định, phải giữ định danh riêng cho đến khi quan hệ được xác nhận.

### Hủy dịch vụ đã thu tiền

Giả sử dịch vụ giả lập `DV-GT-017` có giá 600.000 đồng, phân bổ ban đầu:

| Bên chịu | Nghĩa vụ giả lập | Đã nhận tiền |
|---|---:|---:|
| Người bệnh | 200.000 | 200.000 |
| Bên bảo hiểm | 400.000 | 0 |
| Tổng | 600.000 | 200.000 |

Việc phát hành V2 **không đổi các số trên**. Trong một nhánh kiểm thử độc lập, cơ sở nhận thêm quyết định hủy dịch vụ và hủy toàn bộ nghĩa vụ thanh toán đã được phê duyệt. Đây là giả định riêng của tình huống, không phải quy tắc mọi dịch vụ có kết quả đều được hủy hoặc phải hoàn tiền.

Sau khi các bút toán điều chỉnh và hoàn tiền tương ứng đã hoàn tất theo quy trình:

- Nghĩa vụ người bệnh giảm 200.000 đồng về 0; hoàn lại 200.000 đồng đã nhận.
- Nghĩa vụ bên bảo hiểm giảm 400.000 đồng về 0; không ghi hoàn 400.000 đồng vì chưa nhận khoản đó.
- Tiền thuần đã nhận là `200.000 − 200.000 = 0` đồng; khoản còn phải thu của hai bên đều bằng 0.
- Nếu hoàn tiền mới được phê duyệt nhưng chưa thực hiện, vẫn ghi rõ đang phải hoàn 200.000 đồng; không báo đã hoàn.

Các bản V1, V2 và chứng cứ phát hành vẫn được bảo quản trong phạm vi chính sách lưu trữ áp dụng. Sự kiện hủy dịch vụ, hóa đơn điều chỉnh và giao dịch hoàn tiền là các hồ sơ riêng có liên kết. Không xóa kết quả để làm số lượng dịch vụ khớp tiền, không tạo V3 chỉ nhằm sửa số tiền hiển thị trên báo cáo viện phí.

## Hiển thị và phân phối mà không làm sai phiên bản

### Tách liên kết “bản hiện tại” với “bản cụ thể”

Một liên kết đến chuỗi có thể dẫn tới bản hiện tại sau kiểm tra quyền. Một liên kết đến V1 phải nhận diện rõ V1. Nếu giao diện muốn gợi ý mở V2, hiển thị lựa chọn riêng; không dùng cùng đường dẫn có nhãn V1 nhưng trả nội dung V2.

Bằng chứng phân phối cần ghi chính xác mã phiên bản và tệp thực tế đã gửi hoặc tải. Dòng “đã gửi kết quả” thiếu mã bản không đủ xác định người nhận từng được cung cấp nội dung nào.

Nếu thông báo chỉ dẫn đến chuỗi động, không ghi rằng người nhận đã được giao V2 chỉ vì thông báo được tạo lúc V2 đang hiện tại. Cần phân biệt sự kiện gửi thông báo với sự kiện truy cập thực tế của một phiên bản.

### Xem lịch sử không có nghĩa là công khai lịch sử

| Vai trò trong ví dụ | Phạm vi phù hợp khi được giao nhiệm vụ | Không được suy ra |
|---|---|---|
| Bộ phận tiếp nhận | Xem trạng thái xử lý và định danh tối thiểu | Có quyền sửa nội dung hoặc tải mọi bản |
| Người phụ trách hồ sơ điều chỉnh | Theo dõi yêu cầu, quan hệ phiên bản, căn cứ trong phạm vi được giao | Tự quyết định nội dung chuyên môn |
| Chủ thể có quyền cho phép phát hành | Xác nhận đúng thẩm quyền và phạm vi quy trình | Được sửa lại bản đã phát hành |
| Thu ngân, đối chiếu quyền lợi | Xem dữ liệu tài chính và tham chiếu cần thiết | Được đọc toàn bộ nội dung kết quả vì có thu tiền |
| Người bệnh hoặc đại diện | Xem các bản nằm trong quyền truy cập còn hiệu lực | Được xem toàn bộ lịch sử chỉ vì từng nhận một đường dẫn |
| Người kiểm tra được phân công | Xem dấu vết cần thiết cho nhiệm vụ | Được sử dụng dữ liệu cho mục đích ngoài nhiệm vụ |

Đây là phân tách nhiệm vụ để phân tích, không phải ma trận quyền áp dụng sẵn cho mọi cơ sở. Cần xác định theo chính sách đã được phê duyệt, đặc biệt với đại diện, quyền hết hạn và quyền xem lịch sử.

### Tránh hứa thu hồi tuyệt đối

Hệ thống có thể chặn truy cập mới theo quyết định đã phê duyệt, nhưng không mặc nhiên thu hồi được mọi bản người nhận đã tải xuống. Không báo “đã xóa hết bản cũ khỏi người nhận”. Ghi đúng phạm vi đã làm, người đã được thông báo và tình trạng xác nhận nếu có.

Giữ nguyên bản cũ cũng không có nghĩa là giữ mọi bản sao mãi mãi hoặc cho xem không hạn chế. Thời hạn lưu, việc hạn chế truy cập, lưu giữ phục vụ kiểm tra và xử lý cuối thời hạn là các chính sách riêng cần căn cứ được xác nhận. Luồng điều chỉnh thông thường không được tự xóa lịch sử dưới danh nghĩa dọn dữ liệu.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa ở góc độ yêu cầu nghiệp vụ |
|---|---|---|
| Giữ mã V1 nhưng thay tệp phía sau | Không chứng minh được bản từng phát hành | Tệp và hồ sơ phát hành cố định theo mã phiên bản |
| Lưu một bản duy nhất kèm trường `version = 2` | Mất nội dung V1 dù số thứ tự tăng | Lưu từng bản phát hành riêng và quan hệ kế thừa |
| Thêm cảnh báo trực tiếp lên PDF cũ | Tệp không còn đúng bản phát hành ban đầu | Đặt cảnh báo ở lớp hiển thị; không ghi đè tệp gốc |
| Dùng bản mới nhất theo thời điểm tạo | Nháp hoặc lần chốt lỗi có thể bị chọn | Chỉ mục hiện tại dựa trên sự kiện phát hành hợp lệ |
| Gửi lại yêu cầu tạo ra nhiều bản | Lịch sử giả tăng lên, khó biết bản thật | Chống lặp bằng mã yêu cầu và đối chiếu cùng gói nội dung |
| Ghi “đã đọc” ngay khi gửi thông báo | Tạo bằng chứng không có thật | Ghi từng trạng thái theo chứng cứ thực tế |
| Mở quyền lịch sử sau gộp hồ sơ | Lộ tài liệu ngoài phạm vi | Tách quan hệ định danh với kiểm tra quyền từng lần truy cập |
| Tự hoàn tiền khi có V2 | Sai nghĩa vụ giữa người bệnh và bảo hiểm | Tách quyết định phiên bản với quyết định tài chính |
| Dùng nhật ký để thay toàn bộ bản cũ | Chỉ còn mô tả thay đổi, không còn bản gốc | Giữ bộ phát hành cùng nhật ký, không đánh đồng hai loại chứng cứ |

## Bài thực hành

Bốn bài dưới đây dùng dữ liệu giả lập độc lập; không cộng dồn số bản hoặc số tiền giữa các bài. Chỉ mô tả quyết định hành chính và kết quả quan sát, không đánh giá hay tự hợp nhất nội dung chuyên môn.

### Bài 1. Tải lại bản cũ

**Đầu vào:** Chuỗi `KQ-BT-B` có hai bản đã phát hành V1, V2; V2 đang hiện tại. Một tài khoản còn quyền xem cả hai bản yêu cầu mã V1, nhưng hệ thống trả tệp V2 vì “luôn đưa bản mới nhất sẽ tốt hơn”. Nhật ký vẫn ghi người dùng tải V1.

**Đầu ra cần nộp:** Nêu hai sai lệch chứng cứ; viết quy tắc trả đúng bản và một mẫu thông báo giao diện gợi ý mở V2 mà không sửa tệp V1. Nêu mã phiên bản nào phải ghi trong bằng chứng tải sau khi sửa hành vi hệ thống.

### Bài 2. Hai nháp, một bản nền

**Đầu vào:** Chuỗi `KQ-BT-A` có V1 đang hiện tại. Yêu cầu A và B đều dựa trên V1. A đã phát hành V2. B vẫn chứa tham chiếu V1 và phê duyệt cũ, chưa có quyết định xác nhận lại theo V2.

**Đầu ra cần nộp:** Lập bảng hai cột “quyết định” và “căn cứ”: B có được chốt ngay thành V3 không; đối tượng nào phải giữ nguyên; cần làm rõ điều gì trước lần phát hành tiếp theo? Ghi rõ trạng thái quan sát được của nháp B và bản hiện tại ngay khi phát hiện xung đột.

### Bài 3. Mất phản hồi và gửi lại

**Đầu vào:** Yêu cầu `YC-BT-D` của chuỗi `KQ-BT-D` dùng gói đã chốt `GOI-D-02`. Sổ phát hành xác nhận V2 đã chốt thành công từ yêu cầu này, V1 còn nguyên và V2 hiện tại, nhưng màn hình thao tác mất phản hồi. Thông báo của V2 đang gửi lỗi. Sau đó xuất hiện ba thao tác độc lập: gửi lại cùng yêu cầu và cùng gói; gửi cùng mã yêu cầu nhưng đổi sang `GOI-D-03`; yêu cầu gửi lại thông báo của V2. Chưa có căn cứ cho phát hành mới.

**Đầu ra cần nộp:** Viết bảng quyết định cho cả ba thao tác, gồm hành vi cho phép, số bản đã phát hành sau xử lý, bản hiện tại và trạng thái công việc thông báo. Chỉ ra việc nào phải từ chối hoặc chuyển xử lý xung đột; không mở hoặc so sánh nội dung chuyên môn trong các gói.

### Bài 4. Đối chiếu tiền và số bản

**Đầu vào:** Chuỗi `KQ-BT-C` đã có V1, V2; V2 hiện tại. Dịch vụ giả lập có giá 600.000 đồng, nghĩa vụ người bệnh 200.000 đồng đã thu đủ, nghĩa vụ bảo hiểm 400.000 đồng chưa thu. Có quyết định riêng đã phê duyệt hủy dịch vụ và hủy toàn bộ nghĩa vụ thanh toán. Tình huống yêu cầu tính trạng thái sau khi điều chỉnh và hoàn tiền hoàn tất. Chính sách của ca này vẫn yêu cầu bảo quản cả hai bản. Một báo cáo đề nghị xóa V1, V2 vì tiền thuần bằng 0; một báo cáo khác đề nghị hoàn cả 600.000 đồng.

**Đầu ra cần nộp:** Lập bảng nghĩa vụ cuối kỳ, tiền đã nhận, tiền thực hoàn và còn phải thu theo từng bên; xác định tiền thuần và số bản cần giữ. Viết ba tiêu chí chấp nhận dạng “Cho trước – Khi – Thì” để bác bỏ hai đề nghị sai và tách quyết định tài chính khỏi lịch sử phiên bản.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Hai sai lệch là nội dung tải không khớp mã được yêu cầu và nhật ký không khớp bản thực tế được cung cấp. Quy tắc đúng: sau kiểm tra quyền, yêu cầu V1 trả chính tệp V1 và bằng chứng tải ghi mã V1 cùng tham chiếu tệp thực tế đó. Giao diện riêng có thể ghi “Bạn đang xem V1. Chuỗi có V2; mở V2 nếu bạn muốn và có quyền.” Không chèn cảnh báo vào tệp V1. Cách này giữ đồng nhất mã yêu cầu, bản giao và bằng chứng tải. Với sự kiện sai đã xảy ra, ghi nhận sai lệch và bổ sung đính chính có lưu vết theo quy trình, không viết lại nhật ký cũ để che lỗi.

**Bài 2.**

| Quyết định | Căn cứ |
|---|---|
| Không tự chốt B thành V3; ghi xung đột, giữ nháp B chờ xử lý | Bản nền kỳ vọng V1 khác bản hiện tại V2 |
| Giữ nguyên V1, V2 và dấu vết phát hành của chúng; bản hiện tại vẫn V2 | Xung đột của B không phải căn cứ sửa bản đã phát hành hoặc đổi chỉ mục |
| Chuyển người có thẩm quyền xác nhận lại gói đầu vào và căn cứ áp dụng trên V2 | Phê duyệt cũ không mặc nhiên áp dụng cho bản nền đã đổi |
| Chỉ khi có yêu cầu hợp lệ dựa trên V2 mới xét lần phát hành V3, tiền nhiệm V2 | Cần giữ đúng dòng kế thừa; người vận hành không tự gộp nội dung |

**Bài 3.**

| Thao tác | Hành vi đúng | Số bản / bản hiện tại | Công việc thông báo |
|---|---|---|---|
| Gửi lại `YC-BT-D`, cùng `GOI-D-02` | Trả lại kết quả lần chốt V2 đã ghi nhận | 2 / V2 | Vẫn gửi lỗi/chờ xử lý lại; không khẳng định đã gửi |
| Cùng mã yêu cầu, đổi sang `GOI-D-03` | Báo xung đột, không coi là gửi lại hợp lệ | 2 / V2 | Không sinh thông báo cho bản mới chưa tồn tại |
| Gửi lại thông báo V2 | Tạo lần thử gửi mới của đúng sự kiện phân phối V2 theo chính sách | 2 / V2 | Chuyển sang chờ gửi/đang gửi; chỉ ghi thành công khi có chứng cứ phù hợp |

Mã yêu cầu nối với kết quả đã chốt, nên mất phản hồi không phải bằng chứng phát hành thất bại. Gói khác phải được xử lý như xung đột hành chính, không tự chấp nhận bằng mã cũ. Gửi lại thông báo không phải phát hành V3.

**Bài 4.**

| Bên | Nghĩa vụ sau điều chỉnh | Đã nhận trước hoàn | Thực hoàn | Còn phải thu |
|---|---:|---:|---:|---:|
| Người bệnh | 0 | 200.000 | 200.000 | 0 |
| Bảo hiểm | 0 | 0 | 0 | 0 |
| Tổng | 0 | 200.000 | 200.000 | 0 |

Tiền thuần là `200.000 − 200.000 = 0` đồng; sau khi hoàn tất, khoản phải hoàn còn lại cũng bằng 0. Chỉ hoàn 200.000 đồng đã nhận, không hoàn 400.000 đồng chưa nhận từ bảo hiểm. Chuỗi vẫn có hai bản đã phát hành cần bảo quản; hồ sơ tài chính phản ánh hủy và hoàn riêng. Nếu mới phê duyệt mà chưa chi hoàn, khoản phải hoàn vẫn là 200.000 đồng, chưa được báo đã hoàn.

Ba tiêu chí chấp nhận mẫu:

1. **Cho trước** hai bản còn trong thời hạn bảo quản, **khi** báo cáo tiền thuần về 0, **thì** V1, V2 và chứng cứ phát hành không bị xóa hay ghi đè. Số tiền không đại diện cho số bản tài liệu.
2. **Cho trước** chỉ nhận 200.000 đồng từ người bệnh và chưa nhận tiền bảo hiểm, **khi** thực hiện nhánh hoàn đã duyệt, **thì** chỉ hoàn 200.000 đồng cho người bệnh; 400.000 đồng nghĩa vụ bảo hiểm được điều chỉnh về 0 mà không tạo dòng hoàn giả.
3. **Cho trước** hủy nghĩa vụ và hoàn tiền đã hoàn tất theo quyết định riêng, **khi** đối chiếu cuối kỳ, **thì** nghĩa vụ, còn phải thu và còn phải hoàn đều 0; chỉ mục kết quả vẫn V2, không tạo V3 để sửa tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã chuỗi không thể thay cho mã phiên bản trong bằng chứng giao tài liệu?
2. Bản phát hành bất biến có bắt buộc chỉ mục bản hiện tại cũng bất biến không? Vì sao?
3. Vì sao không được chọn bản hiện tại chỉ bằng thời điểm tạo muộn nhất hoặc số thứ tự lớn nhất?
4. Dấu vết nguồn gốc/phê duyệt và nhật ký truy cập có trả lời cùng một câu hỏi không?
5. Quyền của người đại diện vừa hết hạn: giữ nguyên bản cũ có đồng nghĩa phải tiếp tục cho người đó tải không? Có thể khẳng định đã thu hồi mọi bản họ từng tải không?
6. Vì sao gộp hồ sơ trùng hoặc xử lý lịch hẹn trùng không tự động cho phép hợp nhất chuỗi hay tạo phiên bản kết quả mới?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không thay được.** Mã chuỗi gom nhiều lần phát hành và bản hiện tại có thể đổi; mã phiên bản xác định bản cụ thể từng giao. Bằng chứng thiếu mã phiên bản không chứng minh chính xác tài liệu người nhận từng được cung cấp.
2. **Không.** Tệp và chứng cứ của bản đã phát hành giữ nguyên, còn chỉ mục có thể đổi qua sự kiện được kiểm soát khi bản tiếp theo được phát hành hợp lệ. Tách hai lớp giúp vừa xem đúng hiện tại vừa tra được lịch sử.
3. **Vì đó có thể là nháp, lần chốt lỗi hoặc bản dựa trên nền lỗi thời.** Chỉ mục phải dựa vào lần phát hành hợp lệ có căn cứ và kiểm tra bản nền, không dựa riêng vào thứ tự thời gian.
4. **Không.** Nguồn gốc/phê duyệt giúp trả lời bản nào được hình thành và cho phép phát hành bởi ai, theo căn cứ nào; nhật ký truy cập giúp biết ai yêu cầu/xem/tải bản nào, với kết quả ra sao. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) và [AuditEvent](https://hl7.org/fhir/R4/auditevent.html) hỗ trợ hai góc nhìn liên quan nhưng không thay thế nhau hoặc thay cho tệp gốc.
5. **Không cho tải mới chỉ vì bản cũ còn được bảo quản.** Kiểm tra quyền tại lần truy cập sẽ áp dụng việc quyền đại diện hết hạn. Cũng không được khẳng định thu hồi được mọi bản đã tải ra ngoài; phải ghi rõ phạm vi chặn truy cập và bằng chứng thông báo thực tế.
6. **Vì các đối tượng có quyết định và bằng chứng riêng.** Hợp nhất định danh có phê duyệt chỉ bổ sung quan hệ hành chính có lưu vết; xử lý trùng lịch chỉ giải quyết xung đột đặt lịch. Không việc nào tự cung cấp căn cứ phát hành hay cho phép viết lại lịch sử kết quả.

</details>

## Checklist trước khi xuất bản

Người phân tích đối chiếu các điều kiện sau với bên chịu trách nhiệm quy trình; mỗi mục cần bằng chứng từ ca kiểm chứng giả lập hoặc quyết định đã xác nhận:

- [ ] Phân biệt được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, chuỗi và phiên bản trong dữ liệu mẫu; không dùng một mã cho mọi đối tượng.
- [ ] Truy vấn V1 sau phát hành V2 vẫn trả đúng tệp và bộ chứng cứ V1; đối chiếu dấu kiểm tra toàn vẹn không phát hiện sửa đè.
- [ ] Truy vấn bản hiện tại sau chốt trả V2, tiền nhiệm V1; chuỗi không có hai bản đồng thời được chỉ định hiện tại trong mô hình tuyến tính này.
- [ ] Từng vai trò yêu cầu, xác nhận và thực hiện phát hành đã được xác định; căn cứ đủ hiệu lực gắn đúng mã phiên bản và gói đầu vào đã chốt.
- [ ] Nháp chưa chốt hoặc bị từ chối không thay chỉ mục; ca chốt lỗi không phơi bản thiếu tệp hoặc thiếu căn cứ cho người nhận.
- [ ] Ca hai yêu cầu cùng nền V1 giữ nháp xung đột để xử lý, không tự bỏ qua V2; gửi lại cùng yêu cầu/cùng gói không tạo bản trùng, còn gói khác bị báo xung đột.
- [ ] Người không có quyền lịch sử hoặc đại diện hết hạn không tải được V1; cảnh báo có bản mới nằm ở giao diện, không nằm trong tệp gốc đã sửa đè.
- [ ] Bằng chứng gửi/tải chỉ rõ bản và tệp thực tế; trạng thái gửi, tiếp nhận và xác nhận đọc không bị đánh đồng khi thiếu chứng cứ.
- [ ] Lỗi thông báo tạo công việc gửi lại V2, không sửa thời điểm phát hành, không tạo V3 và không tự đổi nghĩa vụ thanh toán.
- [ ] Các ca gộp hồ sơ có phê duyệt/lưu vết và trùng lịch được xử lý ở đúng đối tượng, không xóa, chuyển chuỗi hoặc tái ghi bản đã phát hành.
- [ ] Ca hủy dịch vụ tách nghĩa vụ từng bên, tiền đã nhận, khoản phải hoàn và tiền thực hoàn; không hoàn khoản bảo hiểm chưa thu và không dùng tiền thuần 0 làm căn cứ xóa lịch sử.
- [ ] Chính sách lưu trữ, hạn chế truy cập, tài chính và phạm vi nhật ký có căn cứ riêng; không hứa thu hồi mọi bản đã tải và không để vai trò ngoài nhiệm vụ đọc lý do nhạy cảm.

## Ghi nhớ

Một bản mới chỉ đáng tin về mặt vận hành khi bản cũ vẫn được nhận diện và đối chiếu nguyên vẹn, đường kế thừa rõ ràng, quyền xem đúng phạm vi và việc phát hành không âm thầm làm thay đổi những nghiệp vụ khác. Nội dung chuyên môn vẫn thuộc trách nhiệm của người có thẩm quyền, không phải đối tượng để phần mềm hoặc nhân sự vận hành tự suy diễn.

## Tài liệu tham khảo

Các trang dưới đây là tài liệu chính thức của bản **HL7 FHIR R4, v4.0.1**, dùng để đối chiếu khái niệm, không phải khẳng định mô hình minh họa đã tuân thủ đầy đủ FHIR hay thay thế chính sách của cơ sở:

1. [HL7 FHIR R4 — Documents](https://hl7.org/fhir/R4/documents.html): tra định danh của mỗi tài liệu FHIR đã kết tập và nguyên tắc không sửa nội dung tài liệu đó sau khi tạo.
2. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): tra vai trò siêu dữ liệu tham chiếu tài liệu, định danh theo phiên bản và quan hệ `relatesTo`; phân biệt tài liệu với bản tham chiếu của nó.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra dấu vết tác nhân, hoạt động và đối tượng liên quan đến việc hình thành một bản; đối chiếu nhu cầu tham chiếu đúng phiên bản.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra ghi nhận sự kiện truy cập và kết quả xử lý, phân biệt nhật ký sử dụng với dấu vết hình thành tài liệu; giới hạn quyền xem nhật ký.
