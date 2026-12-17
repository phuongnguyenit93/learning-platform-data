# Ghi nhận người nhận, quan hệ nhận thay và thời điểm xác nhận

> **Trọng tâm bài học:** Ghi nhận người nhận thực tế, quan hệ nhận thay, phạm vi kiện và từng mốc xác nhận để một hồ sơ POD có thể đối chiếu đến đúng lần bàn giao. **Nguyên tắc cốt lõi:** Quan hệ khai báo không tự cấp quyền nhận hàng; xác nhận hợp lệ chỉ bao phủ những kiện thực sự được nhận, không thay thế kiểm tra COD hoặc thời điểm máy chủ tiếp nhận.

## Mục tiêu học tập

- Phân biệt người nhận dự kiến, người nhận thực tế và người thanh toán trong một lần giao.
- Thiết kế dữ liệu truy vết từ kiện hàng đến lần giao, căn cứ nhận thay và bằng chứng phù hợp.
- Đối chiếu thời điểm bàn giao, xác nhận tại nguồn và tiếp nhận tại máy chủ khi mất kết nối hoặc cập nhật sai thứ tự.
- Xác định kết quả xử lý khi giao một phần, quét trùng, thay đổi người nhận hoặc thiếu COD.
- Viết tiêu chí nghiệm thu kiểm chứng được mà không thu thập thông tin cá nhân vượt mục đích.

Một dòng “đã giao cho người nhà lúc 14:00” chưa đủ để giải thích việc giao nhận. Nó không cho biết ai thực sự nhận, người đó liên hệ thế nào với người được chỉ định, kiện nào được bàn giao, xác nhận xảy ra khi nào và vì sao hệ thống chỉ nhận dữ liệu muộn hơn. Nếu phát sinh khiếu nại hoặc thiếu tiền thu hộ, những khoảng trống này khiến kho, nhân viên giao nhận và bộ phận đối soát khó xác định trách nhiệm.

Bài học tập trung vào cách phân tích dữ liệu và quy tắc nghiệp vụ ghi nhận người nhận trong bằng chứng giao hàng (Proof of Delivery, POD). Phạm vi là hàng hóa thông thường, với bằng chứng được thu thập hợp lệ, tối thiểu và có kiểm soát truy cập. Các chính sách cho phép nhận thay, loại bằng chứng bắt buộc và cách xác minh phải được doanh nghiệp xác nhận theo dịch vụ áp dụng; những quy tắc mẫu dưới đây không mặc nhiên thay thế chính sách đó.

## 1. Xác định đúng người, đúng đối tượng giao và đúng lần giao

### 1.1. Người nhận dự kiến khác người nhận thực tế

**Người nhận dự kiến** là người hoặc đầu mối nhận hàng được chỉ định trong thông tin giao đang có hiệu lực. **Người nhận thực tế** là người đã tiếp nhận hàng trong một lần bàn giao cụ thể. Hai vai trò có thể trùng hoặc khác nhau.

- Người được chỉ định trực tiếp nhận: ghi nhận nhận trực tiếp.
- Một người khác tiếp nhận: ghi nhận nhận thay, quan hệ với người nhận dự kiến và căn cứ cho phép nhận thay theo chính sách.
- Chỉ gặp được một người ở địa chỉ giao: chưa thể suy ra người đó được nhận hàng.
- Người thanh toán COD khác người cầm hàng: phải phân biệt vai trò thanh toán với vai trò nhận hàng.

Tên có trên đơn hoặc số điện thoại gọi được không tự nó chứng minh người đang đứng trước nhân viên giao nhận là người nhận hợp lệ. Ngược lại, nhãn “nhận thay” cũng không tự động có nghĩa là giao sai. Kết luận phụ thuộc vào chính sách, xác nhận cần thiết và bằng chứng của lần bàn giao.

### 1.2. Không dùng một trường người nhận cho mọi cấp dữ liệu

| Đối tượng | Ý nghĩa trong việc ghi nhận nhận hàng | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu mua hoặc yêu cầu thực hiện nghiệp vụ của khách hàng | Một người ký nhận một kiện làm toàn bộ đơn thành đã giao |
| Kiện hàng | Đơn vị vật lý được theo dõi và bàn giao bằng mã kiện | Chỉ lưu người nhận ở đơn, không xác định kiện họ đã nhận |
| Vận đơn | Hồ sơ vận chuyển liên kết dịch vụ, địa chỉ, các kiện và điều kiện liên quan | Coi một mã vận đơn luôn tương ứng một kiện duy nhất |
| Lần giao | Một lần thực hiện giao của nhân viên, có kết quả riêng | Ghi đè người nhận và giờ của lần trước bằng lần giao lại |
| Bản ghi bàn giao/POD | Bằng chứng của việc bàn giao một tập kiện cụ thể trong lần giao | Gắn cùng bằng chứng cho cả kiện chưa bàn giao |

Quan hệ giữa các đối tượng phải theo mô hình của doanh nghiệp. Trong ví dụ của bài, một vận đơn có thể gồm nhiều kiện; mỗi lần giao có thể tạo các bản ghi kết quả riêng cho từng nhóm kiện cùng người nhận và cùng thời điểm bàn giao.

**Nguyên tắc truy vết:** từ một kiện đã giao phải đi được đến vận đơn, lần giao, người nhận thực tế, căn cứ nhận thay nếu có, bằng chứng và mốc thời gian. Từ một người ký nhận không được suy rộng sang những kiện không nằm trong phạm vi xác nhận của họ.

## 2. Mô tả quan hệ nhận thay để vận hành được

### 2.1. Quan hệ là dữ kiện khai báo, không phải quyền nhận hàng

“Người nhà”, “đồng nghiệp”, “lễ tân” mô tả mối liên hệ hoặc vai trò. Chúng không tự động cấp quyền nhận mọi loại hàng. BA cần tách ba câu hỏi:

1. Người đó nói họ là ai, có quan hệ gì với người nhận dự kiến?
2. Dịch vụ và chỉ dẫn giao đang có hiệu lực có cho phép trường hợp đó không?
3. Đã hoàn tất cách xác nhận cần thiết trước khi bàn giao chưa?

Ví dụ, “bảo vệ tòa nhà” là một vai trò tại địa điểm. Người này có thể là đầu mối nhận hàng được cho phép trong một dịch vụ, nhưng không được mặc định là đại diện hợp lệ cho mọi cư dân. Nhân viên giao nhận không được tự chọn một quan hệ khác chỉ để ứng dụng cho hoàn thành chuyến giao.

### 2.2. Danh mục quan hệ cần ổn định và có đường xử lý ngoại lệ

Một danh mục mẫu có thể gồm:

| Mã quan hệ | Nhãn hiển thị | Điều cần làm rõ |
|---|---|---|
| SELF | Người nhận được chỉ định | Cách kiểm tra sự phù hợp theo dịch vụ |
| HOUSEHOLD | Người cùng hộ/người nhà | Có cho nhận thay không, cần xác nhận từ ai |
| COLLEAGUE | Đồng nghiệp | Người này có được nhận tại địa điểm làm việc không |
| RECEPTION | Lễ tân/đầu mối tiếp nhận | Chỉ dẫn giao có chỉ định quầy hoặc đầu mối đó không |
| BUILDING_STAFF | Bảo vệ/nhân viên tòa nhà | Không suy quyền nhận chỉ từ vị trí làm việc |
| OTHER | Quan hệ khác | Mô tả ngắn và quy trình xác nhận phù hợp |
| UNKNOWN | Chưa xác định | Không dùng làm cách bỏ qua điều kiện bắt buộc |

Không ép người giao chọn một quan hệ sai khi không có lựa chọn phù hợp. Tuy nhiên, ô “khác” không nên trở thành nơi nhập tự do mọi thông tin cá nhân. Chỉ ghi điều cần để giải thích việc nhận thay; không ghi lịch sinh hoạt, thông tin gia đình không liên quan hoặc bản sao giấy tờ ngoài yêu cầu đã được phê duyệt.

Nên tách **mã quan hệ** khỏi **nhãn hiển thị**. Khi đổi cách gọi từ “người nhà” sang “người cùng hộ”, lịch sử vẫn có nghĩa. Nếu chỉnh sửa danh mục làm thay đổi nghĩa nghiệp vụ, phải giữ được phiên bản áp dụng tại thời điểm giao.

### 2.3. Tách ba trạng thái dễ bị trộn lẫn

- **Trạng thái thông tin người nhận:** chưa thu thập, đã thu thập, cần làm rõ.
- **Trạng thái kiểm tra điều kiện nhận:** chưa kiểm tra, đạt, không đạt, chờ xác nhận.
- **Kết quả giao:** đã bàn giao những kiện nào, từ chối nhận, giao không thành hoặc cần xử lý ngoại lệ.

Đã nhập tên không có nghĩa là điều kiện nhận đã đạt. Điều kiện nhận đạt nhưng người đó từ chối một kiện cũng không làm kiện ấy thành đã giao. Bản ghi cần phản ánh đúng diễn biến thay vì dùng một nút “xác nhận” để gom mọi ý nghĩa.

## 3. Thiết kế dữ liệu tối thiểu nhưng đủ đối chiếu

Các trường dưới đây là mô hình nghiệp vụ tham khảo, không phải yêu cầu thu thập toàn bộ thông tin trong mọi dịch vụ.

| Nhóm | Dữ liệu cần xem xét | Ý nghĩa kiểm soát |
|---|---|---|
| Định danh nghiệp vụ | Mã vận đơn, mã lần giao, mã bản ghi bàn giao, danh sách mã kiện | Xác định phạm vi của xác nhận |
| Người nhận dự kiến | Tham chiếu và phiên bản thông tin giao có hiệu lực | Không so lịch sử với địa chỉ hoặc người nhận vừa bị đổi sau đó |
| Người nhận thực tế | Tên/nhãn nhận diện phù hợp chính sách, vai trò trực tiếp hay nhận thay | Cho biết người thực sự tiếp nhận hàng |
| Quan hệ | Mã quan hệ, mô tả tối thiểu nếu cần | Phân loại và giải thích trường hợp nhận thay |
| Điều kiện nhận thay | Kết quả kiểm tra, phương thức, tham chiếu xác nhận hợp lệ | Chứng minh đã tuân thủ điều kiện, không chỉ khai báo quan hệ |
| Phạm vi xác nhận | Các kiện được nhận, các kiện không nhận và lý do riêng | Không suy rộng POD cho toàn vận đơn |
| Bằng chứng | Tham chiếu bằng chứng, loại, phạm vi kiện, thời điểm thu thập | Tìm được bằng chứng đúng với lần bàn giao |
| Thời gian | Thời điểm bàn giao, xác nhận, thiết bị ghi, máy chủ tiếp nhận | Phân biệt diễn biến thực tế với độ trễ cập nhật |
| Nguồn và trách nhiệm | Nhân viên, thiết bị/nguồn ghi nhận, mã sự kiện | Điều tra sai khác và phát hiện gửi lại |
| Liên kết COD | Tham chiếu giao dịch thu, số tiền và phân bổ liên quan | Không nhầm xác nhận nhận hàng với xác nhận đã nộp tiền |
| Lịch sử thay đổi | Bản ghi gốc, bản điều chỉnh, lý do và người phê duyệt nếu cần | Không thay bằng chứng cũ mà mất dấu vết |

### 3.1. Những dữ liệu không nên gom vào một ô

Một ô “Người nhận: chị Mai, em gái, 15 giờ, đã thu đủ” trộn danh tính, quan hệ, thời gian và tiền. Cấu trúc này khó kiểm tra, không tổng hợp được và dễ sai khi sửa. Các nội dung có nghĩa khác nhau phải được tách thành trường hoặc bản ghi liên kết.

Cũng không nên dùng số điện thoại làm khóa duy nhất của người nhận: điện thoại có thể dùng chung, thay đổi hoặc là số của đầu mối khác. Nếu cần thông tin liên lạc để phục vụ đối chiếu, chỉ lưu và hiển thị mức tối thiểu phù hợp với mục đích; không phát tán bản đầy đủ trong báo cáo vận hành rộng rãi.

### 3.2. Bằng chứng không được vượt quá mục đích

- Chỉ thu chữ ký, ảnh hoặc thông tin xác nhận khi cần và được phép theo quy trình áp dụng.
- Ưu tiên ghi nhận phạm vi kiện và kết quả xác nhận rõ ràng; ảnh khuôn mặt hay giấy tờ không mặc nhiên làm POD đáng tin cậy hơn.
- Không mặc định chụp giấy tờ định danh, không lưu bí mật xác thực trong ghi chú, không lấy ảnh người không liên quan làm bằng chứng.
- Nhân viên giao nhận cần đủ dữ liệu để hoàn tất giao; bộ phận đối soát cần đủ để kiểm tra; báo cáo tổng hợp thường không cần toàn bộ dữ liệu nhận diện.
- Xác định thời hạn lưu, quyền xem, tải xuống và cách xử lý yêu cầu sửa hoặc xóa theo chính sách áp dụng. Không tự đặt một thời hạn pháp lý chung cho mọi dịch vụ.

Tên người nhận trong ví dụ học tập nên là tên giả. Không đưa ảnh POD hay số điện thoại thực vào tài liệu nghiệm thu nếu chưa được phép và chưa xử lý phù hợp.

## 4. Thời điểm xác nhận: cần biết sự kiện nào, do đồng hồ nào ghi

### 4.1. Các mốc không được thay thế cho nhau

| Mốc | Câu hỏi nó trả lời | Không nên suy ra |
|---|---|---|
| Thời điểm bàn giao | Khi nào các kiện thực sự được chuyển cho người nhận? | Chắc chắn trùng lúc bấm nút trên ứng dụng |
| Thời điểm người nhận xác nhận | Khi nào người nhận thể hiện xác nhận bằng phương thức được chấp nhận? | Máy chủ đã nhận dữ liệu ngay lúc đó |
| Thời điểm thiết bị ghi sự kiện | Ứng dụng ghi thao tác vào thiết bị lúc nào? | Đồng hồ thiết bị luôn chính xác |
| Thời điểm máy chủ tiếp nhận | Dữ liệu đến hệ thống trung tâm lúc nào? | Hàng vừa mới được giao lúc đó |
| Thời điểm hoàn tất kiểm tra nghiệp vụ | Khi nào hệ thống có đủ dữ liệu để công nhận kết quả? | Có thể sửa ngược giờ bàn giao mà không ghi lịch sử |
| Thời điểm điều chỉnh | Khi nào sai sót được sửa theo quy trình? | Sai sót đã được sửa ngay tại lúc giao |

Trong quy trình tại chỗ, bàn giao và xác nhận thường gần nhau. Nếu doanh nghiệp dùng chung một mốc, phải định nghĩa chính xác thao tác nào tạo mốc đó và ghi rõ hạn chế. Không đặt tên “thời gian giao” cho một trường thực chất chỉ lấy thời gian máy chủ nhận dữ liệu.

### 4.2. Quy tắc lưu và hiển thị

- Lưu thời gian có thông tin múi giờ hoặc độ lệch UTC; hiển thị nhất quán theo địa bàn vận hành đã xác định.
- Giữ cả thời gian sự kiện tại nguồn và thời gian tiếp nhận ở máy chủ, thay vì lấy mốc mới ghi đè mốc cũ.
- Ghi nguồn của mốc thời gian và dấu hiệu cần kiểm tra nếu đồng hồ thiết bị sai hoặc thời điểm được nhập bổ sung.
- Khi chỉ biết một khoảng thời gian hoặc thời gian khai báo chưa được kiểm chứng, thể hiện đúng mức chắc chắn đó. Không tạo một giây chính xác giả để làm báo cáo đẹp hơn.
- Không xếp thứ tự diễn biến chỉ bằng thời gian thiết bị. Dùng thêm mã lần giao, mã sự kiện và quan hệ giữa các sự kiện.

Ví dụ: thiết bị ghi xác nhận lúc `2026-04-08T10:08:00+07:00`; máy chủ tiếp nhận lúc `2026-04-08T10:40:00+07:00`. Hai mốc chênh 32 phút, nhưng riêng chênh lệch đó chưa chứng minh giao muộn hoặc nhập gian. Cần biết thiết bị có mất kết nối không, đồng hồ có dấu hiệu lệch không và bằng chứng có thuộc đúng sự kiện không.

### 4.3. Mất kết nối không làm mất điều kiện nhận hàng

Ứng dụng có thể giữ bản ghi chờ đồng bộ khi mất mạng, nhưng không được vì thế bỏ qua yêu cầu xác minh bắt buộc. Nếu phương thức xác minh cần kết nối mà không thể thực hiện, nhân viên phải theo phương án ngoại lệ đã được doanh nghiệp phê duyệt hoặc chưa bàn giao. Không tự thay xác minh bằng ảnh chụp màn hình, một tên nhập tay hay xác nhận do nhân viên tự tạo thay người nhận.

Một kết quả có thể mang hai chiều độc lập:

- **Hiện trường:** đã bàn giao theo quy trình được phép.
- **Hệ thống:** chờ đồng bộ hoặc chờ kiểm tra bằng chứng.

Khi chưa đủ điều kiện công nhận, giao diện điều hành phải nói rõ đang chờ gì. “Đã đồng bộ” chỉ là việc truyền dữ liệu thành công, không đồng nghĩa với “POD hợp lệ”.

## 5. Quy trình ghi nhận từ chuẩn bị đến đối soát

### Bước 1: Tải đúng chỉ dẫn cho lần giao

Xác định vận đơn, danh sách kiện có trên tuyến, người nhận dự kiến và phiên bản chỉ dẫn đang áp dụng. Làm rõ cách xử lý khi chỉ dẫn thay đổi trong lúc thiết bị ngoại tuyến. Nếu có mâu thuẫn, không mặc định bản mới nhất trên một thiết bị là quyền cho phép giao.

### Bước 2: Xác định người tiếp nhận

Ghi nhận trực tiếp hay nhận thay. Với nhận thay, thu quan hệ và thực hiện điều kiện cho phép tương ứng. Người giao không được chọn SELF cho người khác chỉ vì cả hai dùng cùng một số liên hệ.

### Bước 3: Chốt phạm vi bàn giao

Quét hoặc chọn các kiện thực tế được nhận; đối chiếu mã kiện với vận đơn và lần giao. Nếu giao một phần, tách kiện được nhận khỏi kiện từ chối hoặc chưa thể giao. Quét mã chứng minh thao tác với mã kiện, không tự nó chứng minh đã chuyển hàng cho người nhận.

### Bước 4: Thu xác nhận hợp lệ

Hiển thị hoặc trình bày rõ phạm vi cần xác nhận theo quy trình. Ghi nhận người xác nhận, phương thức, thời điểm và tham chiếu bằng chứng. Nếu hai người nhận hai nhóm kiện, tạo các bản ghi bàn giao có phạm vi riêng, không ghép chữ ký của một người cho nhóm của người kia.

### Bước 5: Ghi tiền thu hộ riêng nhưng liên kết được

Xác định khoản COD phải thu cho các kiện được giao theo quy tắc phân bổ đã có. Ghi giao dịch thu thực tế, phương thức và người thanh toán nếu cần cho đối soát. Người nhận ký đã nhận hàng không tự động xác nhận nhân viên đã thu đủ tiền, càng không xác nhận tiền đã được nộp về doanh nghiệp.

Nếu dịch vụ không có quy tắc COD cho giao một phần, đó là thiếu điều kiện nghiệp vụ cần giải quyết trước khi cho phép hoàn tất, không phải lý do để nhân viên tự chia tiền theo số kiện.

### Bước 6: Đồng bộ và kiểm tra

Hệ thống tiếp nhận theo mã sự kiện, kiểm tra phạm vi kiện, điều kiện người nhận, tham chiếu bằng chứng và quan hệ với các sự kiện trước đó. Phân biệt kết quả: hợp lệ; chờ bổ sung; xung đột; trùng lặp đã xử lý. Không biến mọi lỗi thành yêu cầu giao lại vì có thể hàng đã thực sự bàn giao.

### Bước 7: Công bố kết quả đúng cấp

Kiện nào đủ điều kiện thì có kết quả tương ứng. Vận đơn hoặc đơn hàng được tổng hợp theo quy tắc riêng, ví dụ “giao một phần” khi còn kiện chưa giao. Thông báo cho khách hàng không nên viết “đã giao toàn bộ” khi chỉ một nhóm kiện có POD hợp lệ.

### 5.1. Sơ đồ kiểm soát trước bàn giao và sau đồng bộ

```mermaid
flowchart TD
    A["Đọc chỉ dẫn có hiệu lực cho lần giao"] --> B["Xác định người thực tế tiếp nhận"]
    B --> C{"Có nhận thay không?"}
    C -- "Có" --> D["Kiểm tra quan hệ và căn cứ cho phép nhận thay"]
    C -- "Không" --> E["Kiểm tra điều kiện nhận trực tiếp của dịch vụ"]
    D --> F{"Điều kiện người nhận đã đạt?"}
    E --> F
    F -- "Chưa đạt" --> G["Chưa bàn giao; ghi lý do và hướng xử lý"]
    F -- "Đạt" --> H{"Phạm vi kiện rõ và điều kiện COD đã đạt?"}
    H -- "Chưa đạt" --> G
    H -- "Đạt" --> I["Bàn giao đúng phạm vi và thu xác nhận hợp lệ"]
    I --> J["Lưu mốc nguồn và bằng chứng; chờ đồng bộ nếu mất mạng"]
    J --> K["Đối chiếu liên kết, sự kiện trùng và thứ tự tiếp nhận"]
    K --> L{"Đủ POD và điều kiện công nhận?"}
    L -- "Có" --> M["Công nhận kết quả đúng cấp kiện và vận đơn"]
    L -- "Chưa đủ hoặc xung đột" --> N["Giữ sự thật hiện trường; mở hồ sơ ngoại lệ"]
```

Sơ đồ thể hiện luồng thông thường, không cấp quyền bàn giao khi chưa đạt điều kiện bắt buộc. Nếu đã phát sinh bàn giao sai quy trình ngoài hiện trường, nhánh ngoại lệ phải giữ nguyên diễn biến và khoản thực thu, không sửa dữ liệu để quay về một luồng có vẻ hợp lệ.

## 6. Các quy tắc nghiệp vụ cần chốt thành quyết định rõ ràng

| Tình huống | Quy tắc mẫu cần thống nhất | Dấu vết phải giữ |
|---|---|---|
| Nhận trực tiếp | Kiểm tra theo yêu cầu dịch vụ; không yêu cầu quan hệ nhận thay | Người nhận thực tế, phạm vi kiện, phương thức xác nhận |
| Nhận thay được phép | Quan hệ phù hợp chưa đủ; phải đạt điều kiện cho phép của dịch vụ | Quan hệ, kết quả và tham chiếu kiểm tra |
| Nhận thay chưa đủ điều kiện | Không hoàn tất như giao hợp lệ; ghi chờ hoặc không thành theo thực tế | Lý do thiếu và hành động tiếp theo |
| Giao một phần | POD chỉ bao phủ các kiện đã giao; kết quả còn lại được ghi riêng | Danh sách nhận/không nhận và lý do |
| Quét cùng kiện hai lần | Không tăng số kiện, không tạo thêm lần giao hay khoản thu | Mã sự kiện và kết quả xử lý gửi lại |
| Cùng mã sự kiện nhưng nội dung khác | Xem là xung đột; không lặng lẽ lấy bản đến sau | Hai nội dung, nguồn, thời điểm nhận và hướng giải quyết |
| POD đến trước bản ghi quét do đồng bộ lệch thứ tự | Chờ kiểm tra liên kết hoặc xử lý theo quy tắc đã định, không tự kết luận giao sai | Thời gian nguồn, thời gian máy chủ và quan hệ sự kiện |
| Đổi người nhận sau khi đã ghi POD | Không sửa đè lịch sử; xác định lỗi nhập hay một lần bàn giao khác | Bản gốc, bản điều chỉnh và căn cứ |
| Có POD nhưng lệch COD | Tách sự thật bàn giao khỏi ngoại lệ tài chính; chuyển đối soát | Khoản phải thu, đã thu, phân bổ và số tiền thiếu/thừa |
| Nhận được xác nhận muộn | Phân biệt xác nhận tại hiện trường nhưng đồng bộ muộn với xác nhận thực sự được thực hiện muộn | Các mốc thời gian và phương thức xác nhận |

Quy tắc “không tạo lại khi gửi lại” thường được gọi là xử lý **idempotent**. Ý nghĩa vận hành là một sự kiện thực tế dù được gửi nhiều lần cũng chỉ tạo một kết quả nghiệp vụ và không thu tiền hai lần. Chỉ trùng tên người nhận hoặc trùng số tiền chưa đủ kết luận là cùng sự kiện.

### 6.1. Bảng quyết định ngắn cho nhận thay

| Dịch vụ cho nhận thay? | Đủ điều kiện xác nhận? | Phạm vi kiện rõ? | Kết luận được phép |
|---|---|---|---|
| Không | Bất kỳ | Bất kỳ | Không bàn giao cho người nhận thay |
| Có | Chưa/không đạt | Có | Chưa được hoàn tất bàn giao hợp lệ cho người đó |
| Có | Đạt | Chưa rõ | Làm rõ phạm vi trước khi xác nhận |
| Có | Đạt | Có | Có thể thực hiện bàn giao, còn phải đáp ứng các điều kiện khác như COD |

“Có thể” không có nghĩa là tự động thành công: người nhận còn có thể từ chối hàng, kiểm đếm không khớp hoặc điều kiện tài chính chưa đạt. Quy trình cần phản ánh các kết quả ấy mà không làm mất dữ liệu đã thu thập hợp lệ.

### 6.2. Điều chỉnh không được biến thành tạo lại bằng chứng

Nếu nhập nhầm quan hệ từ COLLEAGUE thành HOUSEHOLD, có thể cần bản điều chỉnh theo thẩm quyền. Hệ thống giữ nội dung gốc, nội dung sửa, lý do, người thực hiện và thời điểm. Không yêu cầu nhân viên vẽ lại chữ ký hoặc thay ảnh để làm cho bằng chứng cũ trông phù hợp với bản sửa.

Nếu không biết ai thực sự nhận, không điền một tên suy đoán từ danh bạ. Ghi nhận chưa xác định và mở xử lý ngoại lệ. Sự thiếu chắc chắn có thể làm hồ sơ chưa đạt, nhưng vẫn có giá trị hơn một hồ sơ đầy đủ bằng thông tin không đúng.

## 7. Sản phẩm mẫu: nhận thay một phần, đồng bộ muộn và thiếu COD

### 7.1. Dữ kiện giả lập

Đơn `DH-620` có vận đơn `VD-620`, gồm ba kiện `K1`, `K2`, `K3`. Lần giao là `LG-02`. Người nhận dự kiến có nhãn giả lập “Mai”; người tiếp nhận thực tế có nhãn giả lập “An”, khai báo là đồng nghiệp của Mai.

Chính sách giả định riêng cho ví dụ:

- Dịch vụ cho nhận thay bởi đồng nghiệp khi có xác nhận từ đầu mối được chỉ định bằng phương thức của doanh nghiệp.
- Xác nhận nhận thay đã hoàn tất hợp lệ lúc 09:58, trước khi thiết bị mất kết nối; bản tham chiếu có phạm vi `K1`, `K2`.
- Cho phép giao một phần; COD được phân bổ sẵn: `K1` là 200.000 đồng, `K2` là 150.000 đồng, `K3` là 250.000 đồng.
- Không có quyền miễn hoặc giảm COD trong lần giao này. Chỉ công nhận hoàn tất giao khi điều kiện POD và điều kiện thu tiền của phần giao đều đạt; trường hợp đã bàn giao nhưng thiếu tiền phải giữ dấu vết và chuyển ngoại lệ.

Nhật ký sau dùng giờ `+07:00` cùng ngày:

| Giờ tại nguồn | Sự kiện | Giờ máy chủ tiếp nhận |
|---|---|---|
| 10:03 | Quét `K1`, `K2` để chuẩn bị bàn giao; ghi sự kiện `SCAN-21` | 10:41 |
| 10:06 | Bàn giao thực tế `K1`, `K2` cho An; `K3` bị từ chối do bao bì hư hỏng | 10:40 |
| 10:08 | An xác nhận phạm vi `K1`, `K2`; bản ghi `POD-21` | 10:40 |
| 10:09 | Thu 300.000 đồng, giao dịch `THU-21`, phân bổ cho `K1`, `K2` | 10:42 |
| 10:03 | Thiết bị gửi lại `SCAN-21` với cùng nội dung | 10:43 |

Đây là dữ kiện học tập để phân tích ngoại lệ đã xảy ra, không phải hướng dẫn bàn giao khi chưa thu đủ tiền.

### 7.2. Phân tích kết quả

**Ai nhận?** An là người nhận thực tế của `K1`, `K2`, quan hệ COLLEAGUE. Mai vẫn là người nhận dự kiến trong phiên bản chỉ dẫn của lần giao. Không đổi Mai thành An trên toàn vận đơn để làm mất dấu nhận thay.

**Nhận những gì?** Chỉ `K1`, `K2` thuộc phạm vi POD. `K3` có kết quả từ chối và quy trình xử lý hàng còn lại riêng; không được gán POD của An cho `K3`.

**Xác nhận lúc nào?** Bàn giao là 10:06, xác nhận của An là 10:08, máy chủ nhận POD là 10:40. Độ trễ từ xác nhận đến tiếp nhận là 32 phút. Mốc 10:40 không thay thế hai mốc thực tế trước đó. Chất lượng thời gian nguồn vẫn cần kiểm tra theo quy trình thiết bị ngoại tuyến.

**POD đến trước quét có nghĩa là gì?** Máy chủ thấy POD trước `SCAN-21` một phút. Vì có lần giao và mã kiện liên kết, hệ thống có thể giữ chờ kiểm tra đến khi đủ dữ liệu theo quy tắc. Không chỉ dựa vào thứ tự đến máy chủ để kết luận An đã ký trước khi hàng được quét.

**Có bao nhiêu lần quét có hiệu lực?** Hai lần truyền `SCAN-21` cùng nội dung đại diện cho một sự kiện, không phải thêm hai kiện và không phải một lần giao mới.

**COD có khớp không?** Phần đã bàn giao phải thu `200.000 + 150.000 = 350.000 đồng`. Đã thu 300.000 đồng, thiếu 50.000 đồng. Khoản 250.000 đồng của `K3` không được tính là thiếu tiền của phần đã giao vì kiện này chưa được nhận. Cần tiếp tục quản lý nghĩa vụ gắn với `K3` theo kết quả xử lý sau đó, không xóa khoản này.

**Trạng thái nên thể hiện thế nào?** Giữ sự thật hiện trường `K1`, `K2` đã bàn giao và POD đã được tiếp nhận; hồ sơ đang có ngoại lệ thiếu COD nên chưa đạt điều kiện hoàn tất theo chính sách giả định. Vận đơn không được báo giao toàn bộ, không được đánh dấu đã thu đủ. Không “sửa” ngoại lệ bằng cách chuyển 50.000 đồng sang `K3` hoặc thay số tiền thực thu.

### 7.3. Những gì bộ phận đối soát cần nhìn thấy

Một màn hình xử lý trường hợp này cần có: phạm vi `K1`, `K2`; người nhận trực tiếp hay nhận thay; quan hệ và tham chiếu xác nhận 09:58; hai mốc bàn giao/xác nhận; thời gian đồng bộ; khoản phải thu 350.000 đồng; khoản thực thu 300.000 đồng; chênh lệch 50.000 đồng; tình trạng `K3`; người phụ trách xử lý ngoại lệ. Không cần mặc định mở toàn bộ ảnh hoặc thông tin liên lạc cho mọi người xem bảng thống kê.

### 7.4. Sản phẩm đầu ra: bộ kết quả nghiệp vụ có thể nghiệm thu

Bảng dưới là kết quả cuối của đợt đối chiếu sau khi máy chủ đã nhận đủ các sự kiện nêu trong ví dụ. Giả định kiểm tra bằng chứng và chất lượng thời gian nguồn của POD-21 đã đạt sau khi liên kết đủ dữ liệu; thiếu COD vẫn chưa được xử lý. Nhãn trạng thái là mô hình mẫu của bài, cần ánh xạ vào hệ thống thực tế, không phải mã dùng chung cho mọi doanh nghiệp.

| Thành phần hồ sơ | Giá trị/kết quả đã chốt | Điều không được suy rộng |
|---|---|---|
| Phạm vi nghiệp vụ | DH-620 → VD-620 → LG-02; POD-21 chỉ cho K1, K2 | Không áp POD-21 cho K3 hoặc một lần giao khác |
| Người nhận | Dự kiến: Mai; thực tế: An; nhận thay, COLLEAGUE | Không thay người nhận dự kiến trong lịch sử bằng An |
| Căn cứ nhận thay | Tham chiếu kiểm tra hợp lệ lúc 09:58, phạm vi K1, K2; thực hiện trước mất kết nối | Không dùng căn cứ này cho kiện ngoài phạm vi |
| K1, K2 | Đã bàn giao tại hiện trường; điều kiện người nhận và POD đạt; hoàn tất giao còn bị giữ vì ngoại lệ COD | Chưa công nhận đã hoàn tất hoặc đã thu đủ |
| K3 | Từ chối vì bao bì hư hỏng; không thuộc POD-21; chuyển xử lý kiện chưa giao | Không coi là đã giao hoặc xóa nghĩa vụ COD còn lại |
| Dòng thời gian | Bàn giao 10:06; người nhận xác nhận 10:08; máy chủ tiếp nhận POD 10:40; cùng múi giờ +07:00 | Không dùng 10:40 làm giờ xác nhận tại nguồn |
| Sự kiện quét | SCAN-21 được tiếp nhận lúc 10:41, sau kiểm tra được liên kết với POD-21; lần gửi lại lúc 10:43 cùng nội dung không tạo hiệu lực mới | Không tăng số kiện, số lần giao hay khoản thu |
| Đối chiếu COD | Phải thu phần giao 350.000 đồng; THU-21 thực thu 300.000 đồng; thiếu 50.000 đồng | Không phân bổ thiếu sang K3; không ghi đã thu 350.000 đồng |
| Tổng hợp vận đơn | Chưa giao toàn bộ; có phần đã bàn giao, một kiện bị từ chối và ngoại lệ tài chính đang mở | Không dùng một cờ “đã giao” che cả hai vấn đề |
| Bàn giao xử lý ngoại lệ | Bộ phận đối soát tiếp nhận thiếu 50.000 đồng; nhóm điều hành giao nhận tiếp nhận K3 bị từ chối; mỗi việc phải được gán người chịu trách nhiệm theo phân công thực tế | Không tự đặt thời điểm thu bổ sung, kết quả xử lý hoặc tên người phụ trách khi chưa có |

**Tiêu chí nghiệm thu đầu-cuối:**

1. **AC-01:** Cho trước LG-02 có căn cứ nhận thay hợp lệ chỉ cho K1, K2, khi tiếp nhận POD-21 từ An, thì hồ sơ ghi đúng người thực tế và quan hệ COLLEAGUE, chỉ liên kết hai kiện này; K3 giữ kết quả từ chối riêng.
2. **AC-02:** Cho trước POD đến lúc 10:40 còn quét liên quan đến lúc 10:41, khi kiểm tra lần đầu, thì giữ trạng thái chờ liên kết thay vì kết luận sai chỉ từ thứ tự đến. Khi quét phù hợp đã đến, hệ thống kiểm tra lại trên cùng hồ sơ, giữ nguyên mốc xác nhận 10:08.
3. **AC-03:** Cho trước SCAN-21 đã có hiệu lực, khi nhận lại cùng mã và cùng nội dung lúc 10:43, thì không tạo thêm lần bàn giao, kiện hay giao dịch COD; nhật ký vẫn cho biết đã nhận bản gửi lại.
4. **AC-04:** Cho trước nghĩa vụ COD phần giao là 350.000 đồng và THU-21 là 300.000 đồng, khi đối soát, thì hiển thị thiếu 50.000 đồng và chặn công nhận hoàn tất theo chính sách ví dụ; vẫn giữ bằng chứng đã bàn giao, không làm giả kết quả thu.
5. **AC-05:** Cho trước nhân viên chỉ có quyền xem bảng tổng hợp, khi mở danh sách ngoại lệ, thì thấy mã hồ sơ, phạm vi kiện và chênh lệch cần xử lý, không mặc nhiên được xem/tải bằng chứng nhận diện chi tiết.

### 7.5. Vì sao chọn thiết kế này?

- **Gắn người nhận với bản ghi bàn giao thay vì ghi đè vận đơn:** một lần giao có thể có nhiều người nhận các nhóm kiện khác nhau; thiết kế này giữ được trách nhiệm của từng phạm vi xác nhận.
- **Tách căn cứ nhận thay khỏi mã quan hệ:** COLLEAGUE mô tả vai trò của An, còn kiểm tra 09:58 mới cho biết điều kiện cho phép đã đạt. Hai dữ kiện không thay thế nhau.
- **Giữ mốc sự kiện và mốc tiếp nhận riêng:** giúp giải thích 32 phút đồng bộ chậm mà không quy kết sai là xác nhận muộn; đồng thời vẫn kiểm tra được chất lượng đồng hồ nguồn.
- **Tách thực tế bàn giao, chất lượng POD và hoàn tất tài chính:** sự thật K1, K2 đã rời tay người giao không biến mất khi COD thiếu; ngược lại, POD đạt cũng không làm khoản thiếu tự hết.
- **Xử lý gửi lại và xung đột theo mã sự kiện:** cùng mã/cùng nội dung là một hiệu lực; cùng mã nhưng đổi người nhận phải chờ giải quyết. Không chọn bản đến sau chỉ để báo cáo trông nhất quán.

## 8. Tiêu chí nghiệm thu và câu hỏi để chốt với vận hành

### 8.1. Tiêu chí theo hành vi quan sát được

| Ca kiểm tra | Kết quả mong đợi |
|---|---|
| Người nhận dự kiến nhận đủ hai kiện | Ghi nhận SELF, phạm vi đúng hai kiện, không bắt buộc nhập quan hệ nhận thay; các điều kiện khác vẫn được kiểm tra |
| Người nhận thay đã khai quan hệ nhưng chưa đạt điều kiện | Không công nhận hoàn tất; hiển thị đúng điều còn thiếu, không tự chọn một quan hệ được phép khác |
| Người nhận thay chỉ nhận một trong hai kiện | POD chỉ bao phủ kiện được nhận; kiện còn lại có lý do và hướng xử lý riêng; kết quả tổng hợp phản ánh giao một phần |
| Hai người nhận hai kiện khác nhau trong một lần giao | Mỗi xác nhận truy được đúng người và đúng phạm vi, không dùng chung phạm vi mơ hồ |
| Mất mạng sau khi đã hoàn tất kiểm tra nhận thay được phép | Lưu được mốc tại nguồn và thông tin chờ đồng bộ; khi lên máy chủ không thay giờ xác nhận bằng giờ tiếp nhận |
| Mất mạng trước một kiểm tra trực tuyến bắt buộc | Không cho bỏ qua kiểm tra bằng tên nhập tay hoặc bằng chứng không được chấp nhận; áp dụng ngoại lệ đã phê duyệt nếu có |
| Gửi lại cùng mã sự kiện và cùng nội dung | Không tăng số kiện, không tạo POD mới, không phát sinh khoản thu mới |
| Gửi lại cùng mã sự kiện nhưng đổi người nhận | Đưa vào xung đột cần xử lý; bản trước không bị ghi đè âm thầm |
| Đồng hồ thiết bị cho giờ xác nhận bất hợp lý | Giữ dữ liệu nguồn và dấu hiệu nghi vấn; không tự sửa thành một giờ có vẻ hợp lý rồi coi là đã xác thực |
| POD đến trước sự kiện quét liên quan | Xử lý chờ hoặc liên kết lại theo quy tắc; không kết luận chỉ từ thứ tự tiếp nhận |
| Đã bàn giao nhưng thiếu COD | Thể hiện ngoại lệ tài chính cùng sự thật bàn giao; không xác nhận đã thu đủ, không tự đổi phạm vi người nhận |
| Sửa quan hệ sau khi xác nhận | Tra được bản gốc, bản sửa, lý do, người sửa và thời điểm; bằng chứng gốc không bị thay thế |
| Người không có quyền mở bằng chứng chi tiết | Không xem hoặc tải được dữ liệu nhận diện ngoài phạm vi được cấp; nhật ký nghiệp vụ vẫn đủ cho nhiệm vụ được phép |

Khi viết tiêu chí, tránh “hệ thống lưu đúng người nhận” vì không xác định được “đúng” bằng gì. Cần nêu rõ đầu vào, điều kiện được phép, phạm vi kiện và kết quả quan sát được. Không yêu cầu kỹ thuật tự quyết chính sách nhận thay hoặc mức chấp nhận chênh lệch tiền.

### 8.2. Các câu hỏi cần có chủ sở hữu trả lời

1. Ai được thay đổi người nhận dự kiến và từ khi nào thay đổi có hiệu lực đối với lần giao đang chạy?
2. Dịch vụ nào cho nhận thay, nhóm quan hệ nào được phép và cần phương thức xác nhận nào?
3. Trường hợp ngoại tuyến nào được tiếp tục, trường hợp nào phải dừng bàn giao? Ai chịu trách nhiệm phê duyệt ngoại lệ?
4. Một POD được phép bao phủ bao nhiêu kiện? Nếu khác người hoặc khác thời điểm thì khi nào phải tách bản ghi?
5. Thế nào là bằng chứng thiếu, bằng chứng không phù hợp và bằng chứng cần kiểm tra lại? Ai có quyền kết luận?
6. Khi thiếu COD sau bàn giao, trạng thái nào thể hiện thực tế hiện trường, trạng thái nào thể hiện điều kiện hoàn tất? Ai xử lý thu bổ sung và đối soát?
7. Ai được sửa tên/quan hệ, bằng quy trình nào? Ai xem được bản gốc và dữ liệu nhận diện?
8. Báo cáo đúng giờ dùng mốc nào? Có tách thời gian xác nhận khỏi thời gian đồng bộ để tránh quy trách nhiệm sai không?

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chọn SELF vì người nhận thay dùng số liên hệ của người được chỉ định | Trộn đầu mối liên lạc với người thực tế, làm mất dấu trách nhiệm nhận thay | Giữ người dự kiến; ghi người thực tế, quan hệ và kết quả kiểm tra riêng. Sai: “An = SELF”; đúng trong ví dụ: “An nhận thay Mai, COLLEAGUE, đã kiểm tra điều kiện” |
| 2 | Có nhãn “lễ tân” là cho hoàn tất ngay | Quan hệ khai báo bị dùng thay quyền nhận, có thể bàn giao cho đầu mối chưa được cho phép | Đối chiếu chỉ dẫn có hiệu lực và căn cứ xác nhận bắt buộc; thiếu thì ghi chờ/không thành theo thực tế, không tự thêm căn cứ |
| 3 | Một người ký cho K1 làm cả K1, K2 thành đã giao | Bằng chứng gắn ở cấp vận đơn mà không chốt phạm vi kiện, dẫn đến thông báo và khiếu nại sai | Buộc xác nhận danh sách kiện trước khi ký; K1 có POD, K2 giữ kết quả riêng; nếu khác người nhận thì tách bản ghi bàn giao |
| 4 | Lấy giờ máy chủ làm giờ người nhận xác nhận | Bỏ qua mất mạng hoặc sai thứ tự cập nhật, báo cáo độ trễ và trách nhiệm bị sai | Hiển thị tách “xác nhận tại nguồn” và “tiếp nhận”; giữ múi giờ, nguồn và cờ cần kiểm tra khi đồng hồ đáng ngờ |
| 5 | Mỗi lần đồng bộ lại tạo thêm một POD hoặc khoản thu | Dùng số lần truyền làm số sự kiện thực tế, gây đếm thừa và rủi ro thu trùng | Cùng mã/cùng nội dung chỉ một hiệu lực; cùng mã/khác nội dung mở xung đột, không ghi đè |
| 6 | Ký nhận xong được mặc định “đã thu đủ”, hoặc chia COD đều theo số kiện | Trộn xác nhận nhận hàng với nghĩa vụ tiền; giao một phần dễ tính thiếu/thừa sai | Liên kết giao dịch thu với phần giao theo phân bổ đã duyệt; so phải thu với thực thu, giữ chênh lệch thành ngoại lệ |
| 7 | Đổi quan hệ hoặc người nhận bằng cách sửa đè, thay ảnh/chữ ký cũ | Hồ sơ trông đầy đủ nhưng không còn truy được ai đã khai và ai đã sửa | Tạo điều chỉnh có bản gốc, lý do, người và thời điểm; chỉ xác minh bổ sung theo quy trình, không tái tạo bằng chứng cho quá khứ |
| 8 | Chụp toàn bộ giấy tờ/khuôn mặt rồi gửi vào bảng thống kê chung | Nhầm thu nhiều với chứng minh tốt, làm lộ dữ liệu ngoài mục đích đối soát | Chỉ thu loại bằng chứng được phép, giới hạn trường và người xem; bảng tổng hợp dùng tham chiếu hồ sơ, chỉ mở chi tiết khi đúng nhiệm vụ |

## Bài thực hành

Các ca sau độc lập với nhau và với VD-620; toàn bộ tên/mã là dữ liệu giả lập. Chỉ áp dụng chính sách nêu trong từng bài, không cộng các khoản tiền hoặc sự kiện giữa các ca.

1. **Bài 1 – Chốt người nhận và phạm vi.** Đơn DH-810 có vận đơn VD-810 gồm P1, P2; lần giao LG-01. Người dự kiến là Hòa, người thực tế là Bình, đồng nghiệp của Hòa. Chỉ dẫn phiên bản 3 cho phép Bình nhận thay cả hai kiện, điều kiện kiểm tra đã đạt. Bình nhận P1, đã xác nhận hợp lệ đúng phạm vi P1, và từ chối P2 vì bao bì rách. Dịch vụ không COD. **Đầu ra:** lập một bảng kết quả gồm người dự kiến, người thực tế, quan hệ, căn cứ, phạm vi POD, kết quả P1/P2 và kết quả tổng hợp; nêu một điều không được ghi đè.
2. **Bài 2 – Giữ đúng thời gian khi gửi lại.** Vận đơn VD-811 có một kiện Q1 trong LG-02, người dự kiến nhận trực tiếp, điều kiện nhận đã đạt và không COD. Ngày 09/04/2026, múi giờ +07:00, hiện trường bàn giao lúc 11:02, thiết bị ghi người nhận xác nhận 11:04. Thiết bị mất mạng, máy chủ nhận POD-E11 lúc 11:31 rồi nhận lại cùng mã/cùng nội dung lúc 11:33. Giả định đồng hồ nguồn không có cảnh báo. **Đầu ra:** lập dòng thời gian bốn mốc nhận biết được, tính độ trễ từ xác nhận đến tiếp nhận đầu tiên, xác định số hiệu lực POD và viết một câu mô tả đúng cho điều hành.
3. **Bài 3 – Chặn nhận thay khi ngoại tuyến.** VD-812 gồm R1, dự kiến giao cho Lan; Cường khai là bảo vệ tòa nhà. Dịch vụ chỉ cho bảo vệ nhận thay khi đầu mối được chỉ định xác nhận trực tuyến cho đúng lần giao. Ứng dụng đang mất kết nối, chưa có xác nhận này và không có phương án ngoại lệ được phê duyệt; chưa bàn giao R1. **Đầu ra:** nêu quyết định tại hiện trường, ba dữ kiện cần ghi cho lần giao chưa hoàn tất và hai điều tuyệt đối không dùng để thay kiểm tra bắt buộc.
4. **Bài 4 – Thiết kế nghiệm thu tổng hợp.** VD-813 có S1, S2, S3 trong LG-03; dịch vụ cho giao một phần. Người thực tế là lễ tân Trúc, được chỉ dẫn có hiệu lực cho phép và đã đạt kiểm tra nhận thay cho S1, S2. S3 bị từ chối do sai số lượng. COD phân bổ sẵn: S1 120.000 đồng, S2 180.000 đồng, S3 90.000 đồng; không có miễn giảm. Dữ kiện ngoại lệ đã xảy ra: S1, S2 thực tế đã bàn giao, POD-X13 đúng phạm vi và bằng chứng đạt; khoản thu THU-X13 chỉ 270.000 đồng. Chính sách chỉ công nhận hoàn tất khi POD và COD phần giao đều đạt. Máy chủ nhận POD trước bản ghi quét một phút; sau đó nhận đủ quét phù hợp, rồi lại nhận POD-X13 cùng mã nhưng đổi người thực tế thành “Tú”. **Đầu ra:** tính chênh lệch COD; lập kết quả theo kiện và hồ sơ; viết ít nhất bốn tiêu chí Cho trước–Khi–Thì bao phủ phạm vi, thứ tự cập nhật, xung đột người nhận và khoản thu. Không tự chọn người nhận cuối cùng khi xung đột chưa giải quyết.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. **Bài 1:**

   | Trường/kết quả | Đáp án |
   |---|---|
   | Người dự kiến / thực tế | Hòa / Bình |
   | Kiểu nhận / quan hệ | Nhận thay / COLLEAGUE |
   | Căn cứ | Chỉ dẫn phiên bản 3 và kiểm tra đã đạt cho Bình, phạm vi P1, P2 |
   | POD | Chỉ P1 vì đó là kiện Bình thực sự nhận |
   | P1 / P2 | P1 đã bàn giao, POD đạt theo dữ kiện; P2 bị từ chối vì bao bì rách, cần xử lý tiếp |
   | Tổng hợp | Không giao toàn bộ; giao một phần theo quy tắc tổng hợp của doanh nghiệp |

   Không ghi đè Hòa thành Bình trên lịch sử người nhận dự kiến. Quyền được nhận cả hai kiện chỉ cho phép thực hiện, không chứng minh Bình đã nhận P2.
2. **Bài 2:** Dòng thời gian: bàn giao 11:02; xác nhận tại nguồn 11:04; máy chủ tiếp nhận lần đầu 11:31; tiếp nhận bản gửi lại 11:33, đều ngày 09/04/2026, +07:00. Độ trễ là 27 phút; chỉ một POD có hiệu lực vì mã và nội dung không đổi. Câu đúng: “Q1 được báo bàn giao lúc 11:02, người nhận xác nhận lúc 11:04; dữ liệu được tiếp nhận lúc 11:31 sau thời gian ngoại tuyến.” Không viết “xác nhận lúc 11:31” vì đó là mốc truyền dữ liệu.
3. **Bài 3:** Chưa bàn giao cho Cường, ghi chờ xác nhận/không thành theo mã kết quả được doanh nghiệp quy định. Ba dữ kiện: lần giao/kiện R1 liên quan; quan hệ BUILDING_STAFF là khai báo của Cường; điều kiện xác nhận trực tuyến chưa đạt do mất kết nối và hướng xử lý theo quy trình. Không dùng tên nhập tay hoặc ảnh người nhận/ảnh màn hình thay xác nhận bắt buộc. Việc ghi rõ thiếu điều kiện giúp tránh gán nhầm trách nhiệm, không tạo ra quyền nhận thay.
4. **Bài 4:** Phần đã giao phải thu 120.000 + 180.000 = 300.000 đồng, thực thu 270.000 đồng, thiếu 30.000 đồng. Không tính 90.000 đồng của S3 vào thiếu tiền phần giao và không xóa nghĩa vụ còn lại này. S1/S2 giữ sự thật đã bàn giao nhưng chưa đạt hoàn tất vì COD và xung đột danh tính đang chờ giải quyết; S3 bị từ chối, không có POD trong phạm vi. Hồ sơ giữ bản gốc Trúc và bản đến sau ghi Tú, chưa kết luận người thực tế cuối cùng.

   - **AC-01:** Cho trước POD-X13 chỉ bao phủ S1, S2, khi tổng hợp, thì S3 không thành đã giao; kết quả vận đơn không là giao toàn bộ.
   - **AC-02:** Cho trước POD đến trước quét, khi chưa đủ liên kết, thì giữ chờ kiểm tra; khi quét phù hợp đến, kiểm tra lại cùng hồ sơ thay vì tạo một lần giao khác.
   - **AC-03:** Cho trước POD-X13 đã ghi Trúc, khi nhận lại cùng mã nhưng ghi Tú, thì mở xung đột, giữ cả hai phiên bản và không tự nhận bản mới hơn là đúng.
   - **AC-04:** Cho trước nghĩa vụ phần giao 300.000 đồng và THU-X13 270.000 đồng, khi đối soát, thì ghi thiếu 30.000 đồng, không công nhận hoàn tất và không điều chỉnh giả số thu hoặc chuyển thiếu sang S3.

   Các tiêu chí tách điều chưa biết về người nhận khỏi khoản thu đã có; xử lý xong một ngoại lệ không tự làm ngoại lệ còn lại biến mất.

</details>

## Câu hỏi tự kiểm tra

### Đề bài ngắn

Vận đơn `VD-731` có hai kiện `A`, `B`. Trong lần giao `LG-01`, người nhận thay khai là lễ tân. Chính sách của dịch vụ chỉ cho giao tại quầy lễ tân nếu chỉ dẫn có hiệu lực đã cho phép địa điểm và đầu mối tiếp nhận. Hồ sơ hiện chỉ có nhãn “lễ tân”, chưa có tham chiếu kiểm tra điều kiện. POD liệt kê kiện `A`; kiện `B` chưa có kết quả giao. Thiết bị ghi người nhận xác nhận lúc 15:12, máy chủ nhận lúc 15:37. Một lần truyền lại có cùng mã sự kiện và nội dung.

Hãy trả lời trước khi đọc phần đối chiếu:

1. Có thể kết luận nhận thay hợp lệ chỉ nhờ nhãn “lễ tân” không?
2. Có thể đánh dấu toàn vận đơn đã giao không?
3. Báo cáo “người nhận xác nhận lúc 15:37” có chính xác không?
4. Lần truyền lại có tạo thêm một lần nhận hàng không?
5. Nếu hiện trường khẳng định đã giao kiện `A`, hồ sơ còn thiếu điều kiện thì cần phản ánh thế nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Chưa thể. Cần kiểm tra chỉ dẫn có hiệu lực và điều kiện đầu mối tiếp nhận. Không tự tạo tham chiếu để làm hồ sơ đầy đủ.
2. Không. POD chỉ có `A`; `B` chưa có kết quả. Ngay cả điều kiện hợp lệ của `A` cũng đang cần làm rõ.
3. Không nếu đang mô tả thời điểm xác nhận tại nguồn. 15:37 là thời điểm máy chủ tiếp nhận; 15:12 là thời gian nguồn đã ghi, còn cần đánh giá độ tin cậy theo quy trình. Chênh lệch là 25 phút.
4. Không. Cùng mã và nội dung được xử lý như gửi lại một sự kiện, không phải giao thêm.
5. Giữ thông tin đã báo bàn giao cùng trạng thái kiểm tra chưa đạt/chờ làm rõ theo mô hình doanh nghiệp, giao người phụ trách xác minh. Không xóa sự thật được báo, không công nhận hồ sơ hợp lệ khi thiếu điều kiện và không tạo một lần giao giả để thay thế.

</details>

## Ghi nhớ

Một hồ sơ tốt không chỉ có tên và giờ. Nó trả lời được **ai nhận thay ai, theo điều kiện nào, nhận những kiện nào, xác nhận khi nào và hệ thống biết điều đó từ lúc nào**, đồng thời giữ đúng giới hạn của bằng chứng và thông tin cá nhân.


## Checklist nghiệm thu

- [ ] Từ mỗi kiện đã báo bàn giao truy được vận đơn, lần giao và bản ghi POD bao phủ đúng kiện đó.
- [ ] Người dự kiến, người thực tế và người thanh toán được phân biệt; không dùng chung số liên hệ để kết luận là cùng người.
- [ ] Mỗi trường hợp nhận thay có mã quan hệ và căn cứ kiểm tra theo đúng chỉ dẫn có hiệu lực, không chỉ có nhãn khai báo.
- [ ] Giao một phần hoặc nhiều người nhận được tách phạm vi xác nhận; kiện chưa nhận không bị gán POD của kiện đã nhận.
- [ ] Kiểm thử ngoại tuyến trước kiểm tra bắt buộc không cho bỏ qua điều kiện; ngoại tuyến sau kiểm tra được phép giữ tham chiếu đã đạt.
- [ ] Hồ sơ giữ riêng mốc bàn giao, mốc xác nhận, mốc tiếp nhận và múi giờ; đồng hồ bất thường có dấu hiệu cần kiểm tra.
- [ ] Gửi lại cùng mã/cùng nội dung chỉ một hiệu lực; cùng mã/khác người nhận tạo xung đột và không ghi đè âm thầm.
- [ ] POD đến trước quét được chờ/liên kết lại theo quy tắc có chủ sở hữu, không phán định chỉ theo thứ tự máy chủ.
- [ ] COD phần giao được tính từ phân bổ đã duyệt; khoản phải thu, thực thu và chênh lệch tách khỏi nghĩa vụ của kiện chưa giao.
- [ ] Bàn giao đã xảy ra nhưng thiếu điều kiện hoàn tất vẫn được lưu sự thật và mở ngoại lệ, không tạo bằng chứng hoặc lần giao giả.
- [ ] Sửa thông tin giữ được bản gốc, bản điều chỉnh, lý do, người và thời điểm; người không có quyền không xem/tải bằng chứng nhận diện.
- [ ] Kết quả tổng hợp và thông báo không nói “đã giao toàn bộ/đã thu đủ” khi còn kiện chưa nhận hoặc khoản thu chưa đạt.

## Tài liệu tham khảo

1. [GS1 – EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy vết hàng hóa, phạm vi đối tượng và phân biệt thời gian sự kiện với thời gian ghi nhận; dùng để đối chiếu nhật ký bàn giao, không coi bản ghi sự kiện tự nó chứng minh quyền nhận thay.
2. [IETF – RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu cách biểu diễn thời điểm với độ lệch UTC khi mô tả mốc xác nhận và mốc tiếp nhận; chuẩn định dạng không đảm bảo đồng hồ thiết bị đúng.
3. [W3C – PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): Tra cứu quan hệ giữa thực thể, hoạt động, người/vai trò và nguồn gốc dữ liệu để thiết kế truy vết người xác nhận, bằng chứng và bản điều chỉnh. Chuẩn này hỗ trợ mô hình truy vết, không thay chính sách cho phép nhận thay hoặc điều kiện COD của dịch vụ.
