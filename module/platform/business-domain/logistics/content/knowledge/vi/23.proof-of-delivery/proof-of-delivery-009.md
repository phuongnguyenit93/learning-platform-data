# Xử lý tranh chấp khi trạng thái đã giao nhưng người nhận phủ nhận

> **Trọng tâm bài học:** Truy lại đúng kiện, lần giao, bằng chứng POD và khoản COD khi người nhận phủ nhận một trạng thái đã giao. **Nguyên tắc cốt lõi:** Kết luận phải dựa trên phạm vi bằng chứng đã xác minh; điều chỉnh trạng thái có dấu vết, không xóa lịch sử hay lấy khoản tiền khớp để thay thế bằng chứng bàn giao.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để khoanh đúng phạm vi tranh chấp.
- Dựng dòng thời gian từ nhật ký quét, bàn giao, POD và COD, tách thời điểm phát sinh khỏi thời điểm đồng bộ.
- Thiết kế quy tắc xử lý quét trùng, bằng chứng đến muộn, cập nhật sai thứ tự và giao một phần mà không làm mất lịch sử.
- Tính chênh lệch giữa khoản COD báo cáo và khoản thu có căn cứ, không đánh đồng với tiền đã nộp hoặc thất thoát.
- Viết đầu ra kết luận và tiêu chí nghiệm thu có phạm vi, người duyệt, quyền truy cập và công việc còn mở rõ ràng.

Một nhãn “đã giao” trên màn hình là kết quả của quy tắc xử lý dữ liệu, không tự nó chứng minh hàng đã đến đúng người, đúng nơi và đủ số kiện. Khi người nhận phủ nhận, nghiệp vụ cần tách ba câu hỏi: hàng thực tế ở đâu, trạng thái được tạo ra như thế nào và tiền thu hộ đã được xử lý ra sao. Trả lời một câu không thay thế được hai câu còn lại.

Bài này tập trung vào phân tích nghiệp vụ logistics: tiếp nhận phản ánh, truy lại bàn giao từ kho đến giao cuối, đánh giá bằng chứng giao nhận và thiết kế quy tắc xử lý ngoại lệ. Các tình huống đều liên quan hàng hóa thông thường. Dữ liệu minh họa là giả định phục vụ học tập, không phải một quy định áp dụng chung cho mọi doanh nghiệp.

## 1. Hiểu đúng đối tượng đang bị tranh chấp

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không đồng nghĩa

| Đối tượng | Vai trò trong vụ việc | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa bên bán và người mua, có thể gồm nhiều dòng hàng | Một kiện có POD thì kết luận toàn bộ đơn đã hoàn thành |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và bàn giao | Dùng ảnh một kiện làm bằng chứng cho tất cả kiện cùng đơn |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện theo cách tổ chức của dịch vụ | Giả định mọi hệ thống đều có quan hệ một vận đơn bằng một kiện |
| Lần giao | Một lượt thực hiện giao cụ thể, gắn với người giao, tuyến và các kiện tham gia | Ghép chữ ký của lần giao trước vào lần giao đang bị phủ nhận |
| Sự kiện quét | Ghi nhận nghiệp vụ phát sinh từ một thao tác hoặc nguồn dữ liệu | Xem thao tác quét là chính việc bàn giao vật lý |
| POD | Tập bằng chứng của một lần bàn giao, như xác nhận điện tử, ảnh hoặc chữ ký được phép thu thập | Xem một thành phần bất kỳ của POD là đủ để bác phản ánh |
| Vụ tranh chấp | Hồ sơ điều tra một phạm vi bị phủ nhận | Chỉ lưu ghi chú trên đơn, không biết tranh chấp liên quan kiện nào |

Ví dụ riêng về quan hệ đối tượng: đơn `DH-339` có hai kiện, cùng được quản lý trong vận đơn `VD-339`. Kiện `K-339-A` được giao ở lần `LG-339-1`; kiện `K-339-B` còn trên xe và được giao ở lần `LG-339-2`. Khi người nhận chỉ xác nhận đã nhận kiện A, không được đóng tranh chấp của kiện B bằng POD của `LG-339-1`.

Quan hệ giữa các đối tượng phải lấy theo mô hình thực tế của đơn vị vận chuyển. Nếu giao diện tra cứu chỉ hiển thị cấp vận đơn, hồ sơ điều tra vẫn cần truy được cấp kiện và cấp lần giao.

### 1.2. Xác định người phủ nhận và điều họ phủ nhận

Người mua, người nhận ghi trên vận đơn và người được phép nhận thay có thể là ba người khác nhau. Phản ánh “chưa nhận” có thể có nghĩa:

- Chưa nhận bất kỳ kiện nào.
- Có nhận nhưng thiếu một kiện hoặc một phần hàng.
- Có người khác nhận, nhưng người đó không được phép nhận thay.
- Kiện được để tại một vị trí mà người nhận không đồng ý.
- Người nhận đã nhận hàng nhưng phủ nhận số tiền COD được ghi nhận.

Không gộp tất cả thành một mã lỗi “khách không nhận”. Mỗi loại dẫn đến phạm vi kiểm tra và hướng khắc phục khác nhau. Hàng hư hỏng hoặc sai sản phẩm có thể mở nhánh xử lý riêng, nhưng không vì vậy bỏ qua câu hỏi hàng đã được bàn giao cho ai.

## 2. Các lớp sự thật cần giữ riêng

Một mô hình hữu ích duy trì song song bốn lớp trạng thái:

| Lớp | Ví dụ | Ý nghĩa |
|---|---|---|
| Vận hành kiện/lần giao | Đang giao, đã ghi nhận giao, đã xác minh bàn giao, đang chờ thu hồi | Diễn biến vận chuyển và kết quả được xác thực theo quy tắc |
| Tranh chấp | Mới tiếp nhận, đang xác minh, chờ bổ sung, đã kết luận | Tiến độ xử lý phản ánh |
| Chứng cứ | Chưa đủ, có mâu thuẫn, đã kiểm tra, không thể kết luận | Chất lượng căn cứ cho quyết định |
| Thu hộ và đối soát | Chưa xác minh thu, đã thu, lệch thu, chờ đối soát | Tình trạng tiền gắn với nghiệp vụ COD |

Đây là tên minh họa, không bắt buộc hệ thống đang vận hành phải dùng đúng các nhãn này. Điều bắt buộc là phân biệt được ý nghĩa của chúng.

Khi có phản ánh, không sửa mất sự kiện “đã giao” ban đầu để lịch sử trông nhất quán. Ghi thêm việc mở tranh chấp và, nếu có kết luận sửa sai, tạo bản điều chỉnh liên kết tới sự kiện gốc. Ngược lại, cũng không giữ một nhãn “đã giao” không kèm cảnh báo như thể phản ánh đã được giải quyết.

Hệ thống cần thể hiện cho người xử lý thấy: **đã có báo cáo giao, nhưng kết quả đang bị tranh chấp**. Quy tắc tổng hợp trạng thái cho khách hàng phải được chốt riêng; không để một nhãn nội bộ làm khách hiểu rằng doanh nghiệp đã xác nhận việc bàn giao khi chưa có căn cứ.

Mở tranh chấp không tự động xác định lỗi của tài xế hoặc người nhận, không tự động tạo lệnh hoàn tiền và không tự động cho phép thu hồi hàng. Những quyết định này có căn cứ, thẩm quyền và luồng xử lý riêng.

## 3. Tiếp nhận vụ việc mà không làm mất dấu hàng

### 3.1. Thông tin tối thiểu

Hồ sơ tiếp nhận nên có:

- Mã vụ việc, thời điểm tiếp nhận, kênh tiếp nhận và người phụ trách.
- Mã đơn, vận đơn, danh sách kiện và lần giao đang bị phủ nhận; đánh dấu phần chưa xác định được.
- Nội dung phủ nhận ở mức cụ thể, như “đã nhận kiện A, chưa nhận kiện B”.
- Người phản ánh và quan hệ với người nhận, theo cơ chế xác minh được doanh nghiệp cho phép.
- Nhãn trạng thái đang hiển thị và sự kiện làm phát sinh nhãn đó.
- Giá trị COD được kỳ vọng, số được báo đã thu và các khoản đang cần xác minh, nếu có.
- Mốc phản hồi, mốc xử lý tiếp theo và đầu mối chịu trách nhiệm.

Chỉ yêu cầu dữ liệu cần cho vụ việc. Không mặc định đòi ảnh giấy tờ tùy thân, sao kê đầy đủ hoặc thông tin người sống cùng. Nếu cần một tài liệu nhạy cảm, phải có mục đích rõ, căn cứ được phép thu thập và cách giới hạn nội dung hiển thị.

### 3.2. Giữ khả năng khắc phục sớm

Ưu tiên đầu tiên không phải tranh luận về ảnh chụp, mà là xác định có thể tìm lại hàng hay không:

1. Kiện còn trên xe, ở bưu cục, trong khu chờ giao hay đã được bàn giao tiếp?
2. Lần kiểm đếm vật lý gần nhất là ở đâu, ai đang giữ trách nhiệm quản lý kiện?
3. Có tuyến hoặc kiện khác được quét gần cùng thời điểm, cần kiểm tra giao nhầm không?
4. Kiện có đang đi vào hoàn hàng hoặc một lần giao khác chưa được liên kết không?

Nếu dấu vết chưa chắc chắn, ghi “vị trí cuối cùng đã được xác nhận” thay vì khẳng định đó là vị trí hiện tại. Khi tìm được kiện, lập ghi nhận kiểm đếm và bàn giao mới; không dùng kết quả kiểm đếm hôm nay để tạo ngược bằng chứng giao của hôm qua.

Các thao tác như giữ đối soát khoản đang tranh chấp, dừng hoàn tự động hoặc ưu tiên tìm hàng chỉ áp dụng theo chính sách và đúng phạm vi được duyệt. Tránh khóa cả vận đơn nhiều kiện khi chỉ một kiện liên quan, trừ khi có lý do vận hành cụ thể.

## 4. Bộ bằng chứng và giới hạn của từng nguồn

POD cần được xem cùng nhật ký quét, bàn giao và thu hộ. Nhiều dữ liệu từ cùng một thao tác không nhất thiết là nhiều nguồn độc lập: ảnh, tọa độ và trạng thái có thể đều do cùng một thiết bị gửi lên trong một yêu cầu.

| Nguồn | Có thể giúp xác định | Không đủ để tự kết luận | Kiểm tra cần thiết |
|---|---|---|---|
| Nhật ký quét mã kiện | Mã nào được xử lý, bởi tài khoản hoặc thiết bị nào, thuộc lượt nào | Kiện thực tế đã rời tay người giao | Liên kết mã kiện, lần giao, sự kiện trùng, nguồn phát sinh |
| Bảng kê xuất tuyến và bàn giao | Kiện đã chuyển trách nhiệm từ kho sang tuyến nào | Tuyến đã giao đúng cho người nhận | Số kiện thực bàn giao, thiếu/thừa, lần kiểm đếm và người xác nhận |
| Ảnh giao hàng | Vật thể và bối cảnh được chụp, nếu ảnh thực sự thuộc lần giao | Danh tính người nhận hoặc quyền nhận thay | Tệp gốc, liên kết lần giao, phạm vi ảnh, thời điểm tải lên và dấu hiệu không phù hợp |
| Chữ ký điện tử | Có một thao tác xác nhận trên thiết bị | Người ký chắc chắn là người được phép nhận | Cách thu chữ ký, quan hệ người ký, kiện được bao phủ, khả năng truy nguồn |
| Xác nhận qua mã hoặc kênh điện tử | Có thao tác xác nhận theo phương thức đã cấu hình | Người thực hiện chắc chắn giữ đúng kiện và đủ hàng | Nguồn xác nhận, giao dịch liên kết, phạm vi và điều kiện sử dụng |
| Vị trí thiết bị | Thiết bị được ghi nhận ở khu vực nào | Hàng đã được trao đúng người hoặc đúng căn hộ | Độ chính xác, nguồn tọa độ, thời điểm ghi nhận; không dùng một ngưỡng khoảng cách tùy tiện |
| Lịch sử liên hệ được phép lưu | Có việc liên hệ và nội dung được phép ghi nhận | Cuộc gọi kết nối đồng nghĩa đã nhận hàng | Đối tượng liên hệ, mục đích, phạm vi nội dung và quyền truy cập |
| Bảng kê COD, biên nhận, đối soát | Khoản tiền được ghi nhận hoặc nộp thuộc đợt nào | Đã bàn giao đầy đủ hàng của vụ việc | Khoản phải thu, khoản thực thu, phân bổ theo kiện/lần giao và khoản đã đối soát |
| Xác nhận của người nhận hoặc người giao | Lời trình bày và tình tiết cần kiểm tra | Một bên luôn đúng chỉ vì vai trò của họ | Thời điểm, nội dung cụ thể, đối chiếu nguồn khác và các mâu thuẫn |

Không kết luận “người nhận nói sai” chỉ vì có chữ ký. Cũng không kết luận “tài xế giao khống” chỉ vì thiếu một ảnh: quy trình có thể cho phép loại POD khác, hoặc tệp chưa đồng bộ. Hành vi nghi vấn cần được chuyển tới đầu mối có thẩm quyền theo quy trình, không thay thế kết luận giao nhận bằng suy đoán động cơ.

### Bảo toàn và sử dụng bằng chứng

- Lưu định danh bằng chứng, nguồn tạo, người hoặc hệ thống tiếp nhận, thời điểm và liên kết nghiệp vụ.
- Giữ bản gốc theo chính sách; khi cần che thông tin để chia sẻ thì tạo bản hiển thị phù hợp, không thay thế âm thầm bản gốc.
- Ghi nhật ký ai xem, bổ sung, phân loại hoặc sửa liên kết. Mọi lần sửa phải có lý do.
- Chỉ cấp quyền cho các vai trò cần xử lý vụ việc. Khách hàng không được nhìn thấy thông tin của người nhận khác hoặc cả tuyến giao.
- Không tìm ảnh đời tư, tài khoản cá nhân hoặc dữ liệu vị trí ngoài phạm vi được phép để bù cho một POD thiếu.
- Thời hạn lưu và xóa theo chính sách áp dụng, có xử lý riêng cho hồ sơ đang cần bảo toàn. Không mặc định lưu ảnh và định vị vô thời hạn.

Một dấu kiểm tra toàn vẹn tệp có thể giúp phát hiện tệp thay đổi sau khi lưu, nhưng không chứng minh nội dung tệp phản ánh đúng sự việc ngoài đời.

## 5. Dựng lại dòng thời gian giao nhận

Đối chiếu theo kiện, sau đó mới tổng hợp lên vận đơn và đơn hàng. Dòng thời gian cần nối được ít nhất các điểm: kho xuất kiện, trung chuyển nếu có, bưu cục nhận, xuất tuyến, lần giao, ghi nhận POD, ghi nhận tiền và tiếp nhận phản ánh.

Một bản ghi sự kiện nên có các trường nghiệp vụ sau:

| Nhóm | Trường minh họa | Lý do cần có |
|---|---|---|
| Định danh | `event_id`, mã kiện, mã vận đơn, `attempt_id` | Biết sự kiện thuộc đối tượng và lần giao nào |
| Thời gian | Thời điểm nghiệp vụ trên thiết bị, thời điểm máy chủ nhận, múi giờ | Phân biệt phát sinh trước với tải lên trước |
| Nguồn | Người thực hiện, thiết bị, ứng dụng hoặc hệ thống tích hợp | Truy nguồn và phân biệt các luồng cập nhật |
| Thứ tự | Số thứ tự nguồn nếu có, mã tham chiếu sự kiện trước | Phát hiện khoảng thiếu hoặc thứ tự bất hợp lý |
| Nội dung | Loại sự kiện, kết quả, danh sách kiện và số tiền liên quan | Tránh áp một kết quả lên sai phạm vi |
| Bằng chứng | Danh sách POD, tình trạng tệp, bản gốc và bản bổ sung | Biết bằng chứng có sẵn hay đang chờ đồng bộ |
| Điều chỉnh | Tham chiếu sự kiện bị điều chỉnh, lý do, người duyệt | Sửa kết luận mà không xóa lịch sử |

Thời gian thiết bị có thể sai; thời gian máy chủ nhận chỉ chứng minh lúc dữ liệu đến hệ thống. Vì vậy, không sắp xếp mọi thứ theo một cột thời gian duy nhất rồi coi đó là lịch sử vật lý chắc chắn.

Ví dụ, một sự kiện “đang giao” được tạo lúc 09:00 nhưng tải lên lúc 11:00 không được tự động kéo kiện từ “đã giao lúc 10:00” trở về “đang giao”. Hệ thống cần kiểm tra quan hệ giữa sự kiện, lần giao và chất lượng thời gian. Nếu không đủ để xác định trình tự, giữ ngoại lệ cho người xử lý thay vì tự chọn phiên bản có thời gian lớn nhất.

## 6. Luồng xử lý tranh chấp từ tiếp nhận đến kết luận

```mermaid
flowchart TD
    A["Tiếp nhận phản ánh"] --> B["Khoanh kiện và lần giao bị phủ nhận"]
    B --> C["Bảo toàn nhật ký, POD và bảng kê COD"]
    C --> D["Đối chiếu bàn giao và nguồn bằng chứng"]
    D --> E{"Đủ căn cứ cho phạm vi cần kết luận?"}
    E -->|Chưa| F["Ghi chưa xác định, giao người xử lý và mốc rà soát"]
    F --> D
    E -->|Có| G["Lập kết luận riêng từng kiện và khoản tiền"]
    G --> H["Người có thẩm quyền duyệt điều chỉnh hoặc khắc phục"]
    H --> I["Thông báo kết quả với dữ liệu được phép chia sẻ"]
    I --> J["Theo dõi công việc giao lại và đối soát còn mở"]
    J --> K["Đóng theo điều kiện đã chốt hoặc mở lại khi có căn cứ mới"]
```

Luồng này không cho phép bước phê duyệt thay thế việc kiểm tra chứng cứ. Nhánh chưa đủ căn cứ phải có người nhận việc và mốc tiếp theo; việc theo dõi COD tiếp tục độc lập nếu phần giao nhận đã được kết luận.

### Bước 1: Khoanh phạm vi và tạo hồ sơ

Tạo hoặc liên kết vào vụ việc đang mở của cùng phạm vi. Một phản ánh gửi qua hai kênh không nên tạo hai cuộc điều tra độc lập với hai kết luận trái nhau. Tuy nhiên, không gộp phản ánh của kiện khác chỉ vì cùng người mua.

Ghi rõ câu hỏi phải giải quyết, chẳng hạn: “Kiện B đã được giao đúng người được phép nhận trong lần LG-02 hay chưa?”. Thêm câu hỏi COD riêng nếu số tiền có bất đồng.

### Bước 2: Thu thập dữ liệu hiện có và bảo toàn dấu vết

Lấy đúng nhật ký, POD và bảng kê liên quan. Phân biệt tệp chưa tới, tệp tới nhưng không đọc được và tệp không được quy trình yêu cầu. Ba trường hợp này không được dùng chung lý do “không có POD”.

Ghi nhận điều kiện giao áp dụng tại thời điểm của lần giao, bao gồm yêu cầu nhận thay hoặc nơi để hàng nếu có. Không lấy một tùy chọn khách vừa sửa sau đó để đánh giá ngược một lần giao trước.

### Bước 3: Đối chiếu bàn giao và xác minh thực địa

Đầu mối vận hành kiểm tra tuyến, xe, bưu cục và các bàn giao liên quan theo phạm vi được phép. Đầu mối chăm sóc khách hàng làm rõ phần khách xác nhận đã nhận và phần phủ nhận. Người điều tra đối chiếu cả hai, không chỉ chuyển nguyên lời một bên sang bên kia.

Nếu cần xác nhận từ người nhận thay, chỉ dùng kênh và dữ liệu được phép. Không gửi ảnh hoặc số điện thoại của người khác cho khách để khách tự đi tìm.

### Bước 4: Xác định loại kết quả

Có thể phân thành các nhóm kết quả sau:

| Kết quả | Điều kiện căn cứ | Hướng xử lý vận hành |
|---|---|---|
| Xác minh được đã giao đúng phạm vi | Bộ chứng cứ đáp ứng quy trình và giải quyết được điểm phủ nhận | Ghi kết luận có căn cứ, thông báo phần đã kiểm tra và hướng phản hồi tiếp |
| Xác minh giao sai hoặc chưa bàn giao | Có căn cứ cho thấy người nhận hợp lệ chưa nhận đúng kiện | Xác định vị trí, trách nhiệm quản lý hiện tại; lập phương án khắc phục được duyệt |
| Giao một phần | Chỉ một số kiện hoặc phần được xác nhận | Kết luận riêng từng phần, không đóng toàn bộ như giao đủ |
| Lỗi ghi nhận trạng thái | Sự kiện bị liên kết sai, tổng hợp sai hoặc xử lý trùng | Điều chỉnh trạng thái có dấu vết; vẫn phải xác minh hàng và tiền thực tế |
| Chưa đủ căn cứ | Các nguồn thiếu hoặc mâu thuẫn chưa giải quyết được | Giữ kết luận chưa xác định, giao bước tiếp theo và mốc rà soát |

“Chưa đủ căn cứ” là kết quả hợp lệ của một giai đoạn điều tra, không phải lý do tự động bác phản ánh. Nếu chính sách cho phép đóng hành chính sau một hạn chờ, phải phân biệt việc đóng hồ sơ với việc đã chứng minh giao hàng.

### Bước 5: Phê duyệt và thực thi khắc phục

Người giao cung cấp dữ kiện nhưng không nên là người duy nhất tự duyệt kết luận trong vụ việc liên quan thao tác của chính mình. Ma trận thẩm quyền cần chỉ rõ ai được sửa kết quả giao, ai duyệt giao lại hoặc thu hồi, ai điều chỉnh COD và ai phê duyệt bồi hoàn nếu áp dụng.

Giao lại là một lần giao mới. Thu hồi là một bàn giao mới. Điều chỉnh tiền là một nghiệp vụ tiền riêng. Không sửa POD cũ để các thao tác mới trông như đã xảy ra ở lần giao đang bị tranh chấp.

### Bước 6: Đóng vòng phản hồi

Thông báo nêu phạm vi đã kiểm tra, kết quả, việc khắc phục và cách tiếp tục phản hồi. Chỉ chia sẻ thông tin cần thiết, không công khai tệp gốc có dữ liệu bên thứ ba. Hồ sơ kết luận phải lưu căn cứ, người duyệt, mốc thông báo và các công việc tài chính hoặc vận hành còn mở.

Không coi “đã gửi thông báo” là “người nhận đã đồng ý”. Hồ sơ giao nhận có thể đã kết luận trong khi khoản COD vẫn đang đối soát; hai tiến độ này cần hiển thị riêng.

## 7. Quy tắc cho các ngoại lệ dữ liệu thường gây kết luận sai

### 7.1. Quét trùng hoặc gửi lại sau mất kết nối

Một sự kiện được gửi lại với cùng định danh phải được nhận biết là cùng một tác động nghiệp vụ: không tăng số kiện đã giao, không tạo thêm lần thu và không đóng thêm vụ việc. Việc lưu dấu kỹ thuật của lần nhận lại tùy thiết kế, nhưng lịch sử nghiệp vụ không được nhân đôi.

Nếu hai bản ghi khác định danh cùng báo giao một kiện trong một lần giao, không mặc định đó là hai bàn giao. Cần quy tắc phát hiện trùng nghiệp vụ và giữ được nguồn gốc để kiểm tra. Trường hợp cùng mã sự kiện nhưng nội dung khác phải thành ngoại lệ, không âm thầm chọn bản đến sau.

### 7.2. POD đến sau trạng thái

Khi thiết bị mất mạng, trạng thái và ảnh có thể đồng bộ riêng. Quy trình cần phân biệt:

- Đã có báo cáo giao, bằng chứng bắt buộc đang chờ tải lên.
- Đã nhận đủ tệp nhưng chưa kiểm tra sự phù hợp.
- Bằng chứng đáp ứng quy tắc của loại bàn giao đó.

Tệp tải lên muộn không được coi là giả chỉ vì đến muộn; cũng không được coi là hợp lệ chỉ vì tải lên thành công. Phải kiểm tra đúng kiện, lần giao, nguồn và nội dung phù hợp. Đặt mốc chờ và hướng chuyển ngoại lệ theo chính sách, không cho hồ sơ treo vô hạn.

### 7.3. Cập nhật sai thứ tự

Một sự kiện cũ đến muộn không được làm mất kết luận điều tra hoặc chạy lại tác vụ khắc phục. Việc xây lại trạng thái hiện tại cần dựa vào quan hệ nghiệp vụ, quy tắc chuyển trạng thái và các quyết định điều chỉnh, không chỉ dựa vào thứ tự nhận thông điệp.

Bản điều chỉnh đã được duyệt không xóa sự kiện gốc. Nếu sự kiện mới làm thay đổi căn cứ, mở lại hoặc bổ sung hồ sơ theo thẩm quyền, giữ được lịch sử kết luận trước đó.

### 7.4. Giao một phần và tổng hợp trạng thái

Điều kiện “giao đủ” phải được định nghĩa theo phạm vi đã chốt: tất cả kiện bắt buộc của lượt thực hiện đều được xác minh hoàn tất, không có kiện chưa rõ hoặc đang tranh chấp theo quy tắc tổng hợp. Nếu doanh nghiệp cho giao một phần trong một kiện, cần ghi rõ mặt hàng/số lượng và cách xác nhận, không chỉ dùng số kiện.

Một POD chung cho nhiều kiện phải nêu danh sách được bao phủ. Không suy rằng mọi kiện trên vận đơn đều nằm trong ảnh hoặc chữ ký đó.

### 7.5. Lệch tiền COD

Các giá trị phải tách riêng: khoản phải thu theo phiên bản nghĩa vụ áp dụng, khoản được báo đã thu, khoản thực tế có căn cứ đã thu, khoản đã nộp và khoản đã đối soát. Khoản đã nộp có thể thuộc nhiều vận đơn nên cần bảng phân bổ.

Một số tiền thu hộ khớp không đủ chứng minh giao đủ hàng. Một chênh lệch thu hộ cũng không tự chứng minh hàng chưa giao. Điều tra vật lý và tiền cần liên kết nhưng không thay thế nhau. Nếu điều chỉnh nghĩa vụ hoặc hoàn trả tiền, phải có nghiệp vụ được duyệt và dấu vết; không xóa khoản đã thu để làm bảng kê hết lệch.

## 8. Sản phẩm mẫu: hai kiện, một trạng thái “đã giao”

### 8.1. Dữ kiện giả định

Đơn `DH-340`, vận đơn `VD-340` gồm hai kiện `K-340-A` và `K-340-B`. Quy trình giả định của dịch vụ này cho phép giao từng kiện, có xác nhận riêng từng kiện. Khoản COD được phân bổ và được phép thu theo phần: A là 300.000 đồng, B là 200.000 đồng. Tổng phải thu là 500.000 đồng. Trong vụ việc này không có phí khác hoặc thay đổi nghĩa vụ COD.

Quy trình yêu cầu bằng chứng gắn với kiện và lần giao; khách không có chỉ dẫn cho phép để hàng không người nhận. Cả hai kiện được xuất cùng tuyến ở lần `LG-01`.

| Mốc | Dữ liệu ghi nhận | Điều cần hiểu |
|---|---|---|
| 08:10 | Bảng kê xuất tuyến ghi A và B; người giao nhận đủ hai kiện | Điểm bàn giao trách nhiệm gần nhất trước khi giao |
| 10:00 | Thiết bị mất mạng; sự kiện `EV-A` báo giao A; `POD-340-A` gắn A và `LG-01` | Mới là dữ liệu trên thiết bị, cần kiểm tra và đồng bộ |
| 10:02 | Sự kiện `EV-B` báo giao B, nhưng tham chiếu cùng tệp `POD-340-A` chỉ bao phủ A | Có mâu thuẫn về phạm vi, chưa đủ chứng minh B đã được bàn giao |
| 10:05 | Thiết bị ghi nhận thu 300.000 đồng cho A | Không phải khoản thu của cả hai kiện |
| 10:40 | Máy chủ nhận `EV-A` và sự kiện báo giao B; màn hình cũ tổng hợp vận đơn “đã giao” | Cần truy quy tắc tổng hợp đã chạy, không suy ngược đã giao đủ |
| 10:42 | Máy chủ nhận lại `EV-A` với cùng nội dung | Không tạo lần giao hoặc thu tiền mới |
| 10:50 | Khách phản ánh: đã nhận A, đã trả 300.000 đồng, chưa nhận B | Phạm vi tranh chấp là B; phần A được khách xác nhận |
| 11:00 | Một sự kiện “đang giao” tạo lúc 09:00 mới tới máy chủ | Dữ liệu cũ đến muộn, không đại diện cho một lần lấy lại hàng |
| 11:20 | Kiểm đếm có xác nhận tại tuyến tìm thấy B còn trên xe | Căn cứ bổ sung về B, phải lưu riêng thời điểm và người xác nhận |

### 8.2. Phân tích kết quả

**Với kiện A:** dữ liệu giả định cho biết POD phù hợp và người nhận xác nhận đã nhận, đã trả 300.000 đồng. Có căn cứ kết luận phần A hoàn tất theo quy trình của ví dụ. Không vì tranh chấp B mà hủy sự kiện đúng của A.

**Với kiện B:** POD tham chiếu không bao phủ B, người nhận phủ nhận và kiểm đếm tìm thấy B trên xe. Người có thẩm quyền có thể kết luận sự kiện báo giao B không phản ánh việc bàn giao cho người nhận. Tạo điều chỉnh liên kết sự kiện đó; ghi B đang chờ giao lại theo vị trí đã kiểm đếm, không coi B là đã hoàn về kho khi chưa có bàn giao kho.

**Ở cấp vận đơn:** kết quả là hoàn tất một phần, không phải giao đủ. Việc bảng tổng hợp hiển thị sai cần được xử lý riêng với việc tìm thấy B. Sửa nhãn không làm phát sinh việc giao B.

**Với COD:** 300.000 đồng được ghi nhận thu cho A; 200.000 đồng của B chưa được thu theo dữ kiện. Chỉ từ dữ kiện này chưa thể nói 300.000 đồng đã được nộp hoặc đối soát. Nếu bảng kê kỳ đó ghi 500.000 đồng đã thu cho cả vận đơn, chênh lệch so với khoản thu có căn cứ là 200.000 đồng. Cần kiểm tra cách lập bảng kê và điều chỉnh được duyệt, không tự quy kết thiếu quỹ của người giao.

**Với các sự kiện trùng và đến muộn:** `EV-A` nhận lại không làm tăng tiền thu lên 600.000 đồng hoặc tăng số kiện giao. Sự kiện “đang giao” tạo lúc 09:00 không làm đảo ngược kết quả của A. Nếu B được khách đồng ý nhận tiếp, tạo lần `LG-02`, có bàn giao và POD mới cho B cùng khoản thu tương ứng.

### 8.3. Nếu chưa tìm thấy B thì sao?

Nếu bỏ dữ kiện kiểm đếm lúc 11:20, các thông tin còn lại chỉ đủ chỉ ra bằng chứng của B thiếu phù hợp, chưa đủ để xác định vị trí B hoặc khẳng định một nguyên nhân duy nhất. Khi đó giữ B trong nhánh xác minh, tiếp tục truy bàn giao và đặt mốc xử lý; không sao chép kết luận của tình huống đã tìm thấy kiện.

### 8.4. Bộ đầu ra kết luận có thể nghiệm thu

Để hoàn tất vòng xử lý của ví dụ, bổ sung giả định minh họa: lúc 11:40, trưởng vận hành có thẩm quyền duyệt điều chỉnh kết quả báo giao B dựa trên bộ căn cứ ở trên; lúc 11:50, chăm sóc khách hàng gửi thông báo qua kênh đã xác minh. Điều phối và đầu mối đối soát đã nhận các việc còn mở, cùng thống nhất rà soát tiến độ lúc 14:00 trong ngày. Đây là diễn biến thêm của tình huống học tập, không phải thời hạn xử lý chuẩn hay dữ kiện của nhánh 8.3.

| Thành phần đầu ra `HS-340-B` | Nội dung hoàn chỉnh cần lưu |
|---|---|
| Phạm vi và yêu cầu | Đơn `DH-340`, vận đơn `VD-340`, kiện `K-340-B`, lần `LG-01`; xác minh phản ánh chưa nhận B. A không thuộc phạm vi phủ nhận |
| Căn cứ kết luận | `POD-340-A` ở `LG-01` chỉ bao phủ A; khách xác nhận nhận A và trả 300.000 đồng; kiểm đếm 11:20 xác nhận B trên xe. Lưu liên kết nguồn và người xác nhận kiểm đếm, không chỉ chép lời kết luận |
| Kết quả từng kiện | A được xác minh hoàn tất theo dữ kiện; báo cáo giao B bị điều chỉnh vì chưa bàn giao đúng người nhận. Vị trí B được xác nhận gần nhất trên xe lúc 11:20, chưa có căn cứ ghi B đã về kho |
| Lịch sử điều chỉnh | Bản `DC-340-B-01` tham chiếu `EV-B` trong `LG-01`; lý do là POD sai phạm vi và căn cứ kiểm đếm. Lưu người duyệt, thời điểm 11:40 và phiên bản quy tắc; giữ nguyên sự kiện gốc |
| Trạng thái tổng hợp | `VD-340` hoàn tất một phần: A hoàn tất, B chờ giao lại; không hiển thị giao đủ. `HS-340-B` đã có kết luận điều tra, không có nghĩa các công việc khắc phục đã xong |
| Tiền COD | Phải thu A/B: 300.000/200.000 đồng; có căn cứ thu A 300.000 đồng; B chưa thu. Khoản đã nộp và đã đối soát chưa xác định. Nhánh bảng kê 500.000 đồng chỉ áp dụng nếu thực sự có bảng kê đó, khi ấy mở chênh 200.000 đồng để xác minh |
| Công việc vận hành còn mở | Điều phối chịu trách nhiệm xác nhận phương án với khách qua kênh được phép, báo tiến độ lúc 14:00; nếu khách đồng ý nhận B ở lần giao mới, tạo `LG-02` cho B với POD mới và khoản phải thu B 200.000 đồng. Chưa có xác nhận giao mới thì không ghi B hoàn tất |
| Công việc tài chính còn mở | Đầu mối đối soát kiểm tra nộp tiền của khoản A, báo tiến độ lúc 14:00; nếu xuất hiện bảng kê 500.000 đồng, kiểm tra nguồn tạo và đề nghị điều chỉnh theo thẩm quyền. Không thu thêm A, không tạo khoản thu B để khớp số báo cáo |
| Phản hồi và theo dõi | Ghi đã gửi thông báo 11:50, nội dung nêu A đã nhận, B chưa hoàn tất và phương án tiếp theo; không ghi khách đã đồng ý nếu chưa có phản hồi. Mốc 14:00 là rà soát tiến độ, không tự hứa B sẽ được giao xong hoặc COD sẽ đối soát xong lúc đó |

Bốn điểm thiết kế quyết định chất lượng bộ đầu ra:

1. **Gắn kết luận vào B và `LG-01`:** giữ kết quả đúng của A, đồng thời cho phép tổng hợp vận đơn thành giao một phần thay vì xóa kết quả cả đơn.
2. **Tách kết luận điều tra khỏi việc thực thi:** đã xác định lỗi báo giao không có nghĩa B đã được giao lại hoặc tiền đã đối soát. Công việc mở có người chịu trách nhiệm để tránh đóng vụ xong rồi mất dấu kiện.
3. **Điều chỉnh bằng bản ghi bổ sung:** truy được ai phê duyệt trên căn cứ nào, đồng thời ngăn sự kiện cũ đồng bộ lại ghi đè kết quả đã duyệt. Giao lại tạo lần mới, không tái sử dụng POD A cho B.
4. **Tiền có trạng thái riêng:** biết thu 300.000 đồng không đồng nghĩa biết đã nộp 300.000 đồng. Cách tách này giúp tài chính kiểm tra chênh lệch mà không mặc định người giao làm mất tiền.

## 9. Tiêu chí nghiệm thu theo hành vi nghiệp vụ

Các tiêu chí dưới đây là ví dụ để BA cụ thể hóa cùng vận hành, chăm sóc khách hàng và tài chính. Chúng cần được ánh xạ sang trạng thái, quyền hạn và mốc thời gian thực tế của dịch vụ.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| TC-01 | Người nhận phủ nhận kiện B của vận đơn có A đã xác nhận | Hồ sơ gắn B và lần giao liên quan; A không bị đổi thành chưa giao chỉ vì cùng vận đơn |
| TC-02 | Có báo cáo giao nhưng POD bắt buộc chưa đồng bộ | Hiển thị rõ tình trạng chờ bằng chứng; không đánh đồng với đã xác minh bàn giao |
| TC-03 | Gửi lại cùng `event_id` và cùng nội dung sau mất mạng | Chỉ có một tác động đến số kiện giao, khoản thu và tác vụ sau giao |
| TC-04 | Cùng `event_id` nhưng nội dung khác | Sinh ngoại lệ và giữ căn cứ đối chiếu, không âm thầm ghi đè |
| TC-05 | Sự kiện cũ của cùng lần giao đến sau một kết quả đã xác minh | Không hạ trạng thái vô căn cứ, không chạy lại giao lại/hoàn tiền; lưu được sự kiện đến muộn |
| TC-06 | POD của A bị gắn cho B | Người xử lý thấy phạm vi không phù hợp; B không được tự xác nhận chỉ vì tệp tồn tại |
| TC-07 | Quy trình có điều kiện nhận thay, nhưng hồ sơ chưa xác minh điều kiện đó | Không bác phản ánh chỉ dựa trên việc có một chữ ký; có bước xác minh và đầu mối chịu trách nhiệm |
| TC-08 | Kết luận đã ghi nhận sai trạng thái B được phê duyệt | Có bản điều chỉnh, lý do, người duyệt và liên kết gốc; trạng thái tổng hợp cập nhật đúng phạm vi |
| TC-09 | Một POD hợp lệ chỉ bao phủ một trong hai kiện | Không tổng hợp thành giao đủ khi kiện còn lại chưa hoàn tất theo quy tắc |
| TC-10 | Khoản thu có căn cứ 300.000 đồng, bảng kê báo 500.000 đồng | Hiển thị chênh 200.000 đồng và nguồn so sánh; không tự tạo khoản thu hoặc khoản hoàn để cân bằng |
| TC-11 | Khách gửi cùng phản ánh qua hai kênh | Liên kết về cùng vụ việc phù hợp; giữ lịch sử tiếp nhận, không tạo hai quyết định độc lập |
| TC-12 | Một vai trò không có quyền mở ảnh gốc yêu cầu xem | Không lộ ảnh gốc hoặc liên kết truy cập; có thể xem thông tin đã giới hạn nếu được cấp quyền |
| TC-13 | B được tìm thấy và giao lại | Tạo lần giao mới; POD mới không thay thế POD của lần bị tranh chấp; tiền không được thu lặp |
| TC-14 | Đóng hành chính vì quá hạn chờ theo chính sách | Lý do đóng khác với “đã chứng minh giao”; việc mở lại và các công việc còn tồn đọng vẫn truy được |

Ngoài luồng thành công, cần kiểm tra thao tác đồng thời: nhân viên đang kết luận trong khi POD vừa đồng bộ, hoặc tài chính đang đối soát trong khi có yêu cầu giữ khoản tranh chấp. Hệ thống phải phát hiện dữ liệu liên quan đã thay đổi, yêu cầu rà soát lại khi cần và không cho hai quyết định mâu thuẫn âm thầm cùng có hiệu lực.

## 10. Những quyết định nghiệp vụ phải làm rõ trước khi triển khai

Không có một bộ ngưỡng POD áp dụng cho mọi hình thức giao. BA cần chốt tối thiểu các điểm sau với đúng chủ sở hữu nghiệp vụ:

1. **Phạm vi xác nhận:** xác nhận một kiện, nhiều kiện hay số lượng hàng trong kiện? Khi nào được tổng hợp vận đơn là giao đủ?
2. **Điều kiện bàn giao:** ai được nhận thay; điều kiện để hàng tại điểm hẹn là gì; bằng chứng nào thể hiện sự cho phép tại thời điểm giao?
3. **Mức bằng chứng:** loại POD nào bắt buộc theo dịch vụ; bằng chứng tạm thiếu được chờ bao lâu; tình huống nào cần kiểm tra thủ công?
4. **Thứ tự và xung đột:** sự kiện nào có thể điều chỉnh kết quả nào; dữ liệu muộn, trùng hoặc khác nội dung được xử lý ra sao?
5. **Thẩm quyền:** ai xác minh thực địa, ai duyệt điều chỉnh, ai được mở lại hồ sơ và ai xử lý trường hợp nhiều đơn vị cùng tham gia vận chuyển?
6. **COD:** tiền được phân bổ và thu một phần như thế nào; khi nào giữ đối soát; cách giải phóng khoản giữ; ai được duyệt sửa nghĩa vụ hoặc hoàn trả?
7. **Thời gian xử lý:** mốc phản hồi và mốc chuyển cấp theo dịch vụ, hợp đồng và chính sách áp dụng. Đây là tham số cần xác nhận, không tự coi một số giờ là chuẩn chung.
8. **Quyền riêng tư:** ai được thấy bản gốc, bản che thông tin; cách chia sẻ cho khách; thời hạn lưu; cách bảo toàn hồ sơ đang điều tra.
9. **Kết thúc và mở lại:** điều kiện kết luận, điều kiện đóng hành chính, bằng chứng mới nào làm hồ sơ cần mở lại và công việc nào vẫn tiếp tục sau khi đóng.

Các quyết định nên được biểu diễn bằng bảng quy tắc có phiên bản và ngày hiệu lực. Khi đánh giá một vụ cũ, cần biết quy trình đã áp dụng lúc bàn giao, không mặc định áp phiên bản mới nhất để hợp thức hóa kết quả.

## 11. Theo dõi chất lượng xử lý, không tạo động cơ đóng sai

Một bảng theo dõi có ích tách được dịch vụ, bưu cục, nguồn cập nhật và loại ngoại lệ, nhưng không công khai dữ liệu cá nhân không cần thiết.

- Tỷ lệ vụ phủ nhận trên số lần hoặc số kiện được báo đã giao, ghi rõ mẫu số và kỳ đo.
- Tỷ lệ tìm lại được hàng, thời gian đến lần xác minh đầu tiên và số vụ quá mốc tiếp theo.
- Tỷ lệ POD thiếu, gắn sai phạm vi hoặc không thể sử dụng, phân biệt với tệp tải lên muộn.
- Số vụ mở lại sau khi đã kết luận và nguyên nhân mở lại.
- Chênh lệch COD gắn với vụ tranh chấp, tách khoản đã thu khỏi khoản đã nộp và đối soát.
- Số lỗi trạng thái do tổng hợp, quét trùng hoặc xử lý sai thứ tự.

Không dùng riêng tốc độ đóng vụ hoặc tỷ lệ bác phản ánh để đánh giá chất lượng. Đóng nhanh nhưng không xác định được hàng, bỏ lệch COD hoặc làm mất lịch sử là xử lý chưa hoàn tất. Tỷ lệ tranh chấp cao cũng cần xem theo cơ cấu dịch vụ và cách ghi nhận, không dùng làm bằng chứng tự động quy trách nhiệm cá nhân.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Có POD của một kiện nên bác phản ánh cho cả vận đơn | Gộp cấp kiện với cấp vận đơn; một phần chưa giao bị che bởi phần đã giao | Sai: POD A chứng minh cả A và B. Đúng: liệt kê kiện được POD bao phủ, kết luận từng kiện rồi tổng hợp theo quy tắc giao đủ |
| Thấy chữ ký thì mặc định người nhận hợp lệ đã nhận | Nhầm có thao tác ký với có quyền nhận thay; không giải quyết được phản ánh giao sai người | Kiểm tra điều kiện nhận thay có hiệu lực ở lần giao, liên kết người ký và phạm vi kiện; thiếu căn cứ thì giữ nhánh xác minh |
| Tệp ảnh vừa tải xong là tự đóng tranh chấp | Nhầm tình trạng tệp với chất lượng bằng chứng; ảnh sai kiện cũng có thể tải thành công | Chỉ đổi từ chờ tệp sang chờ kiểm tra; người có thẩm quyền kết luận sau khi kiểm tra nguồn, kiện, lần giao và nội dung |
| Mỗi lần đồng bộ lại đều cộng thêm một lần giao hoặc tiền COD | Không nhận biết sự kiện gửi lại; làm sai số kiện hoàn tất và bảng kê thu | Cùng định danh, cùng nội dung chỉ có một tác động; cùng định danh khác nội dung phải vào ngoại lệ để kiểm tra |
| Lấy bản cập nhật đến máy chủ sau cùng làm trạng thái hiện tại | Mạng chậm làm sự kiện cũ đến sau; kết quả đã duyệt bị hạ hoặc tác vụ giao lại chạy lặp | So quan hệ nghiệp vụ, lần giao và bản điều chỉnh; lưu sự kiện muộn nhưng không tự đảo kết quả chỉ vì thứ tự nhận |
| Sửa số đã thu cho bằng bảng kê rồi coi đã hết lệch | Gộp tiền phải thu, báo thu, thu có căn cứ và nộp tiền; mất dấu chênh lệch và có thể thu trùng | Lập bảng so sánh từng khoản có nguồn; sửa bằng nghiệp vụ tiền được duyệt, không tạo thu/hoàn giả để cân bằng |
| Xóa sự kiện báo giao sai để lịch sử trông sạch | Nhầm sửa kết quả với sửa quá khứ; không truy được căn cứ tranh chấp hoặc người phê duyệt | Giữ bản gốc, thêm bản điều chỉnh có liên kết và lý do; chia sẻ bản giới hạn dữ liệu thay vì phát tán ảnh gốc |

## Bài thực hành

Các bài là tình huống giả định độc lập, không cộng dồn hàng hay tiền giữa các bài. Tên trạng thái có thể thay đổi theo dịch vụ nhưng phải giữ đúng ý nghĩa nghiệp vụ.

### Bài 1. Khoanh đúng phạm vi và tổng hợp kết quả

Đơn `DH-581`, vận đơn `VD-581` có hai kiện `K-581-A` và `K-581-B`, không COD. A được giao trong `LG-581-1`, POD chỉ bao phủ A và người nhận xác nhận đã nhận A. B có báo cáo giao trong `LG-581-2` nhưng POD chưa tới; người nhận chỉ phủ nhận B. Quy tắc của dịch vụ yêu cầu từng kiện có bằng chứng phù hợp trước khi xác minh giao đủ.

**Đầu ra:** Lập bảng bốn dòng cho A, B, vận đơn và vụ tranh chấp, nêu định danh/phạm vi, kết quả có thể ghi ngay và điều chưa được khẳng định. Chỉ ra vì sao không cần hủy kết quả A.

### Bài 2. Đồng bộ lại và sự kiện đến sai thứ tự

Kiện `K-612`, lần `LG-612`, COD phải thu 180.000 đồng. Dữ kiện đã được đối chiếu: `E-612-GIAO` tạo lúc 10:00, kèm POD phù hợp và liên kết khoản thu có căn cứ `THU-612` là 180.000 đồng; máy chủ nhận lúc 10:30. Lúc 10:32 nhận lại đúng `E-612-GIAO` và cùng nội dung, gồm cùng liên kết `THU-612`. Lúc 10:35 nhận `E-612-DANG-GIAO` tạo lúc 09:00 của cùng lần giao. Đến 10:40, một bản ghi khác dùng lại mã `E-612-GIAO` nhưng đổi tiền thành 280.000 đồng. Chưa có thông tin tiền đã nộp.

**Đầu ra:** Viết bảng bốn lần nhận dữ liệu, mỗi dòng nêu tác động được phép lên kết quả giao, khoản thu và việc cần làm. Nêu số lần giao hoàn tất và số tiền thu có căn cứ sau bốn lần nhận; không dùng số nhận sau cùng để thay thế số đã xác minh.

### Bài 3. Bằng chứng không mở được và lệch bảng kê

Xét nhánh độc lập của `DH-340`/`VD-340`: hai kiện A và B có nghĩa vụ COD phân bổ lần lượt 300.000 và 200.000 đồng, được phép giao và thu theo phần. Người nhận xác nhận nhận A, trả 300.000 đồng và phủ nhận B; chưa có kiểm đếm tìm thấy B. POD của B không thể mở; thiết bị tạo báo cáo giao B trước khi tải lên 40 phút. Bảng kê báo đã thu 500.000 đồng. Không có chứng từ bổ sung nào khác; không dùng dữ kiện kiểm đếm hoặc phê duyệt ở mục 8 cho nhánh này.

**Đầu ra:** Trả lời đủ năm ý sau:

1. Có đủ căn cứ kết luận B đã giao hoặc chưa giao không? Dữ kiện nào còn thiếu?
2. Những trạng thái hoặc chỉ báo nào cần cập nhật ngay để không trình bày sai mức độ chắc chắn?
3. Cần yêu cầu kiểm tra gì từ vận hành và từ tài chính? Nêu riêng hai luồng.
4. Có được lấy khoản 500.000 đồng trên bảng kê để bác phản ánh không?
5. Nêu hai tiêu chí nghiệm thu ngăn hệ thống tự đóng vụ khi một tệp POD tải lại thành công.

### Bài 4. Thiết kế bộ quy tắc xử lý và nghiệm thu

`DH-901`/`VD-901` có A và B, cùng lần `LG-901-1`; dịch vụ cho phép giao/thu riêng từng kiện. COD A là 450.000 đồng, B là 150.000 đồng. Hệ thống báo giao cả hai nhưng POD chỉ bao phủ A; khách xác nhận nhận A và trả 450.000 đồng, phủ nhận B. Sau phản ánh, kiểm đếm tại bưu cục và hồ sơ bàn giao được đối chiếu xác nhận B chưa rời khu xuất tuyến; người phụ trách có thẩm quyền đã xác nhận căn cứ này. Bảng kê báo thu 600.000 đồng, chưa có chứng từ nộp tiền. Một bản sao cùng nội dung của sự kiện giao A và một sự kiện xuất tuyến cũ cũng đang chờ xử lý. Trưởng vận hành được duyệt sửa kết quả giao; tài chính được duyệt điều chỉnh ghi nhận tiền; người giao không tự duyệt kết luận liên quan mình. Khách chỉ được xem thông tin của phạm vi mình, không xem dữ liệu các khách khác trên tuyến.

**Đầu ra:** Viết ít nhất bốn quy tắc về kết luận từng kiện, sự kiện gửi lại/đến muộn, COD và thẩm quyền; tính chênh lệch cần xác minh; viết ba tiêu chí Given–When–Then, trong đó có một tiêu chí quyền xem bằng chứng. Nêu công việc còn mở nếu đã duyệt sửa trạng thái nhưng B chưa được giao lại và khoản A chưa được đối soát.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

| Đối tượng | Phạm vi | Kết quả có thể ghi | Chưa được khẳng định |
|---|---|---|---|
| A | `K-581-A`, `LG-581-1` | Đã xác minh giao theo dữ kiện | Không suy POD này bao phủ B |
| B | `K-581-B`, `LG-581-2` | Có báo cáo giao, đang tranh chấp, chờ POD phù hợp | Chưa xác minh B đã giao hoặc hiện ở đâu |
| Vận đơn | `VD-581`, cả hai kiện | Một phần đã xác minh; chưa đủ điều kiện ghi giao đủ | Không coi cả vận đơn chưa từng giao, cũng không ghi cả hai đã xác minh |
| Vụ tranh chấp | Chỉ B và `LG-581-2`, liên kết đơn/vận đơn để tra cứu | Mở hồ sơ, giao người kiểm tra POD và bàn giao B | Không đưa A vào diện phủ nhận khi khách xác nhận đã nhận |

Không hủy A vì phản ánh và phần bằng chứng còn thiếu đều thuộc B. Kết luận cấp vận đơn phải giữ được sự khác nhau giữa hai kiện thay vì ép về một kết quả đồng nhất.

### Đáp án Bài 2

| Máy chủ nhận | Xử lý kết quả giao | Xử lý tiền | Việc cần làm |
|---|---|---|---|
| 10:30 | Ghi một kết quả giao phù hợp cho `K-612`/`LG-612` | Ghi nhận một khoản `THU-612` có căn cứ 180.000 đồng | Lưu liên kết POD, nguồn và hai mốc thời gian |
| 10:32 | Không thêm kết quả hay lần giao | Không cộng thêm 180.000 đồng | Nhận biết gửi lại cùng sự kiện và cùng khoản thu |
| 10:35 | Lưu dữ kiện xuất hiện muộn; không kéo từ đã giao về đang giao | Không đổi tiền | Đối chiếu sự kiện tạo 09:00 thuộc trước kết quả 10:00 của cùng lần |
| 10:40 | Không tạo lần mới hoặc ghi đè kết quả đã xác minh | Không thay bằng 280.000 đồng | Mở ngoại lệ cùng mã khác nội dung, giữ hai bản để kiểm tra theo thẩm quyền |

Kết quả là **một lần giao hoàn tất, thu có căn cứ 180.000 đồng**, còn tiền đã nộp chưa xác định. Lý do là số thông điệp nhận được không phải số bàn giao hoặc số khoản thu thực tế; bản xung đột chưa được duyệt không làm phát sinh khoản thu mới.

### Đáp án Bài 3

1. Chưa đủ căn cứ cho kết luận dứt điểm về B. Cần xác định nguồn và tình trạng POD, phạm vi của POD, diễn biến bàn giao, vị trí cuối được xác nhận và thông tin bổ sung phù hợp. Tệp không mở được khác với bằng chứng giao sai; tải muộn khác với thời điểm giao muộn.
2. Ghi rõ B đang bị tranh chấp và chất lượng chứng cứ chưa đủ; giữ A là phần khách xác nhận đã nhận. Không để nhãn tổng hợp khẳng định giao đủ mà che tình trạng B, vì mức chắc chắn của hai kiện khác nhau.
3. Vận hành kiểm tra tuyến, xe, bưu cục, bàn giao và nguồn POD. Tài chính đối chiếu nghĩa vụ phân bổ 300.000/200.000 đồng, bản ghi thu, chứng từ nộp và bảng kê; giữ riêng khoản chưa xác minh theo chính sách. Hai luồng bổ trợ nhưng không thay thế nhau.
4. Không. Bảng kê là nguồn cần kiểm tra, không tự chứng minh bàn giao B hoặc thực thu 500.000 đồng. Chênh giữa số báo và khoản khách xác nhận là **200.000 đồng**; chưa thể gọi là thất thoát vì chưa có căn cứ đầy đủ về thu và nộp.
5. Tiêu chí thứ nhất: khi tệp tải lại thành công, chỉ chuyển tình trạng tệp sang chờ kiểm tra; không tự đóng vụ trước khi kiểm tra đúng kiện, lần giao và điều kiện POD. Tiêu chí thứ hai: nếu tệp mới đến khi đang phê duyệt, báo thay đổi căn cứ và yêu cầu rà soát trước quyết định, không tự ghi đè hoặc đóng vụ. Cả hai ngăn trạng thái kỹ thuật của tệp trở thành kết luận giao nhận.

### Đáp án Bài 4

| Quy tắc | Kết quả thiết kế |
|---|---|
| Kết luận theo kiện | Giữ A hoàn tất; đề nghị điều chỉnh báo giao B dựa trên hồ sơ đã xác minh. Chỉ cập nhật kết quả điều chỉnh khi trưởng vận hành duyệt; vận đơn thể hiện giao một phần |
| Gửi lại và đến muộn | Bản sao sự kiện A không tăng số giao hoặc tiền; sự kiện xuất tuyến cũ được lưu nhưng không ghi đè kết quả đã duyệt. Nếu dữ liệu mới thật sự mâu thuẫn căn cứ, chuyển rà soát chứ không âm thầm chọn bản cuối |
| COD | Phải thu 600.000 đồng, thu có căn cứ A 450.000 đồng, B chưa thu; bảng kê báo 600.000 đồng nên chênh cần xác minh là **150.000 đồng**. Tiền đã nộp chưa biết; không tạo thu B hoặc hoàn 150.000 đồng để tự cân bằng |
| Thẩm quyền và bảo toàn | Người giao cung cấp dữ kiện, trưởng vận hành duyệt bản điều chỉnh giao gắn sự kiện gốc; tài chính duyệt sửa ghi nhận tiền khi đủ căn cứ. Mọi sửa đổi lưu lý do, người duyệt và lịch sử |
| Quyền xem | Khách chỉ xem thông tin cần cho phạm vi của mình; nếu ảnh có dữ liệu người khác, cung cấp bản đã giới hạn theo quyền, không gửi bản gốc hoặc liên kết cho phép xem cả tuyến |

Ba tiêu chí nghiệm thu mẫu:

1. **Given** B được xác minh còn ở khu xuất tuyến và trưởng vận hành đã duyệt sửa báo giao, **When** áp dụng bản điều chỉnh, **Then** B không còn được tính là đã giao, A giữ hoàn tất, vận đơn là giao một phần và sự kiện gốc vẫn tra được. Điều này sửa đúng phạm vi mà không sửa quá khứ.
2. **Given** A đã có một kết quả giao và khoản thu 450.000 đồng, **When** nhận lại cùng sự kiện/cùng nội dung rồi nhận sự kiện xuất tuyến cũ, **Then** chỉ có một tác động giao/thu của A, không hạ kết quả và không khởi tạo tác vụ thu trùng. Đồng bộ lại không phải phát sinh nghiệp vụ mới.
3. **Given** khách chỉ có quyền xem vụ mình và tệp gốc chứa dữ liệu người khác, **When** khách yêu cầu mở bằng chứng, **Then** không trả tệp gốc hay liên kết vượt quyền; chỉ trả bản giới hạn được phép và ghi nhật ký truy cập. Quyền xem theo vụ không đồng nghĩa được xem cả tuyến.

Công việc còn mở: điều phối quản lý B theo vị trí đã kiểm đếm, chốt phương án với khách và tạo lần giao mới nếu được chấp thuận; tài chính xác minh chênh 150.000 đồng và việc nộp/đối soát khoản A. Mỗi việc cần người nhận và mốc theo chính sách được ghi vào hồ sơ. Đã sửa nhãn không chứng minh đã giao lại B, và đã thu A không chứng minh đã nộp tiền.

</details>

## Câu hỏi tự kiểm tra

1. Trạng thái “đã giao” và kết luận “đã xác minh bàn giao” khác nhau ở điểm nào?
2. Vì sao một chữ ký không tự giải quyết được phản ánh người nhận thay không được phép nhận?
3. Ảnh, tọa độ và trạng thái cùng phát sinh từ một thiết bị có nhất thiết là ba nguồn chứng cứ độc lập không?
4. Hai cột thời điểm phát sinh và thời điểm máy chủ nhận giúp tránh suy luận sai gì? Đồng hồ thiết bị sai thì cần làm gì?
5. Dấu kiểm tra toàn vẹn tệp chứng minh được và không chứng minh được điều gì về việc giao hàng?
6. Đóng hành chính một hồ sơ có đồng nghĩa đã chứng minh giao hàng và đã đối soát COD không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. “Đã giao” có thể mới là báo cáo thao tác hoặc nhãn tổng hợp; “đã xác minh bàn giao” đòi hỏi đáp ứng quy tắc bằng chứng cho đúng kiện, lần giao và người nhận hợp lệ. Hai mức không được đánh đồng khi người nhận phủ nhận.
2. Chữ ký cho biết có thao tác xác nhận nhưng chưa chứng minh người ký được phép nhận hoặc chữ ký bao phủ đúng kiện. Phải đối chiếu điều kiện nhận thay có hiệu lực và phạm vi xác nhận mới giải quyết được điểm bị phủ nhận.
3. Không. Chúng có thể cùng phụ thuộc một thao tác hoặc nguồn thiết bị; đếm ba trường không làm tăng tính độc lập. Cần đối chiếu thêm nguồn phù hợp như bàn giao vật lý và xác nhận của người nhận.
4. Hai cột giúp phân biệt việc xảy ra trước với dữ liệu được gửi tới trước, tránh lấy mạng chậm làm trình tự giao nhận. Nếu đồng hồ sai, đối chiếu thứ tự nguồn, quan hệ nghiệp vụ và bàn giao đã xác nhận; nếu chưa đủ căn cứ thì giữ ngoại lệ thay vì tin tuyệt đối một cột giờ.
5. Dấu kiểm tra toàn vẹn hỗ trợ phát hiện tệp đã thay đổi so với bản được ghi nhận. Nó không chứng minh cảnh trong ảnh là bàn giao thực tế, đúng người hoặc đúng kiện, nên vẫn phải kiểm tra nguồn và liên kết nghiệp vụ.
6. Không. Đóng hành chính là thao tác quản lý theo chính sách, không tạo ra chứng cứ giao hoặc chứng từ tiền. Hồ sơ phải giữ lý do đóng, điều kiện mở lại và các công việc vận hành/tài chính còn mở để không tạo cảm giác đã giải quyết mọi mặt.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ chỉ rõ đơn, vận đơn, danh sách kiện bị phủ nhận và từng lần giao; phần chưa xác định được ghi rõ thay vì đoán.
- [ ] Mỗi POD được đối chiếu đúng kiện, lần giao, nguồn và điều kiện nhận thay/nơi để hàng có hiệu lực lúc giao.
- [ ] Phân biệt tệp chưa tới, tệp không mở được và bằng chứng không đáp ứng quy tắc; không tự đóng vụ chỉ vì tải tệp thành công.
- [ ] Kiểm thử gửi lại cùng mã/cùng nội dung cho kết quả một tác động; cùng mã/khác nội dung sinh ngoại lệ, không ghi đè âm thầm.
- [ ] Kiểm thử sự kiện cũ đến muộn không tự hạ kết quả đã xác minh hoặc chạy lại giao lại/thu tiền/hoàn tiền.
- [ ] Giao một phần giữ riêng kết quả từng kiện; nhãn tổng hợp không ghi giao đủ khi còn kiện tranh chấp hoặc chưa hoàn tất theo quy tắc.
- [ ] Bảng COD tách phải thu, báo thu, thu có căn cứ, đã nộp và đã đối soát; mọi chênh lệch có nguồn so sánh và người xử lý.
- [ ] Bản điều chỉnh giữ sự kiện gốc, lý do, người duyệt và phiên bản căn cứ; giao lại/thu hồi tạo lần bàn giao mới.
- [ ] Quyền truy cập và bản chia sẻ đã được kiểm thử để khách không xem dữ liệu khách khác; thao tác xem/sửa bằng chứng có nhật ký.
- [ ] Kết luận nêu mức chắc chắn, phạm vi đã kiểm tra, công việc mở, người nhận việc và mốc tiếp theo; đã gửi thông báo không bị ghi thành khách đã đồng ý.

## Kết luận

Xử lý tranh chấp “đã giao nhưng chưa nhận” là bài toán khôi phục đúng diễn biến bàn giao và mức độ chắc chắn của dữ liệu. Luôn đi từ kiện và lần giao lên vận đơn, đối chiếu POD với nhật ký quét, bàn giao và COD, rồi mới kết luận trong đúng thẩm quyền. Giữ nguyên lịch sử, điều chỉnh có dấu vết và tách việc giao hàng khỏi việc thu tiền là nền tảng để khắc phục đúng mà không tạo thêm sai lệch.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra mô hình dữ liệu sự kiện chuỗi cung ứng để mô tả đối tượng, thời gian, địa điểm và ngữ cảnh bàn giao; hỗ trợ dựng dòng thời gian khi tranh chấp POD.
- [GS1 — Core Business Vocabulary (CBV)](https://www.gs1.org/): Tại mục Standards, tra từ vựng bước nghiệp vụ và tình trạng đối tượng của CBV dùng cùng EPCIS; hỗ trợ phân biệt ghi nhận sự kiện với trạng thái được tổng hợp, không tự coi từ vựng chuẩn là bằng chứng giao đúng người.
- [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Tra bộ tài liệu và mô hình dữ liệu vận tải, gồm đặc tả chứng từ vận tải điện tử eCMR, để đối chiếu cách mô tả các bên và thông tin nhận/bàn giao trên chứng từ. Dùng như nguồn tham chiếu thiết kế, không mặc định mọi giao nhận chặng cuối đều áp dụng eCMR.

Các nguồn chuẩn hỗ trợ định danh, mô tả sự kiện và chứng từ; không quy định thay doanh nghiệp một ngưỡng POD đủ để bác phản ánh. Điều kiện nhận thay, thời hạn, thẩm quyền sửa trạng thái và xử lý COD vẫn phải được xác nhận theo dịch vụ và chính sách áp dụng.
