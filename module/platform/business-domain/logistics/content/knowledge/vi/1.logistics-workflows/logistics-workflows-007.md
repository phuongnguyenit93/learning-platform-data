# Luồng đi thẳng, qua trung tâm chia chọn và qua nhiều đối tác

> Tuyến đi của kiện và chuỗi đơn vị chịu trách nhiệm là hai cách nhìn khác nhau: một tuyến đi thẳng vẫn có thể do nhà thầu thực hiện, còn tuyến qua nhiều trung tâm có thể nằm hoàn toàn trong một mạng vận chuyển. Mỗi phương án phải chỉ ra kiện đi qua đâu, ai xác nhận nhận giữ ở từng chặng và bằng chứng nào đủ để chuyển sang bước kế tiếp.

## Mục tiêu học tập

- Phân loại một phương án theo hai trục độc lập: điểm đi qua và đơn vị thực hiện.
- Lập phạm vi kiện, chặng và bằng chứng cần có để xác nhận một bàn giao hoàn tất.
- Thiết kế điều kiện đổi luồng cho một kiện mà không xóa lịch sử tuyến hoặc tạo giao việc trùng.
- Đối chiếu mã, ngữ nghĩa và thời điểm của sự kiện từ nhiều đối tác khi nhận trùng, sai thứ tự hoặc mất kết nối.
- Tính và tách phần hàng còn mở, tiền chưa thu và tiền đã thu nhưng chưa nộp đủ trong một vận đơn giao tách.

Bài học phân tích ba kiểu luồng từ góc độ vận hành logistics. Các mã, mốc giờ, số tiền và chính sách trong ví dụ là dữ liệu giả định của một doanh nghiệp học tập, không phải quy trình bắt buộc hay cam kết của một hãng vận chuyển cụ thể.

## 1. Hai trục cần tách trước khi vẽ luồng

**Trục mạng vận chuyển** mô tả các điểm mà kiện thực tế đi qua: đi thẳng từ điểm xuất đến điểm đích, hoặc đi qua một hay nhiều trung tâm để chia chọn và ghép tuyến. **Trục thực hiện dịch vụ** mô tả các tổ chức tham gia: một đơn vị tự thực hiện, một đơn vị giao chặng cho nhà thầu, hoặc nhiều đối tác nối tiếp nhau.

Hai trục có thể kết hợp, không phải ba lựa chọn loại trừ nhau:

| Cấu hình | Đường đi vật lý | Chủ thể thực hiện | Điều phải làm rõ |
|---|---|---|---|
| Đi thẳng, một đơn vị | Kho xuất → điểm phát đích | Một mạng vận chuyển | Điều kiện nhận vào chuyến thẳng và kiểm đếm ở đích |
| Đi thẳng, có nhà thầu | Kho xuất → điểm phát đích | A thuê B chạy chặng đường dài | B nhận giữ những kiện nào, ở đâu và theo bảng kê nào |
| Qua trung tâm, một đơn vị | Điểm nhận → trung tâm chia chọn → điểm phát | Các bộ phận của A | Trạng thái kiện qua từng khu vực và trách nhiệm xử lý thiếu kiện |
| Qua trung tâm, nhiều đối tác | A → trung tâm B → đơn vị giao C | Nhiều tổ chức theo phạm vi đã thỏa thuận | Liên kết mã, xác nhận bàn giao, sự kiện giao cuối và đối soát tiền |

Một xe ghé trạm dừng kỹ thuật không làm phát sinh hoạt động chia chọn nếu kiện không được mở để phân tuyến. Ngược lại, kiện có thể đi vào cùng một khuôn viên nhưng qua nhiều công đoạn nhận, tháo ghép bao và chia chọn. Không nên suy số công đoạn chỉ từ số địa chỉ hoặc số lần định vị xe.

Đối tượng cũng phải được tách rõ:

- **Đơn hàng** là yêu cầu thương mại hoặc yêu cầu phục vụ; có thể gồm nhiều phần hàng.
- **Kiện hàng** là đơn vị vật lý đang được theo dõi và bàn giao. Các kiện của cùng đơn có thể đi khác tuyến.
- **Vận đơn** liên kết yêu cầu vận chuyển với phạm vi hàng theo quy tắc của doanh nghiệp. Một mã do đối tác cấp không tự động biến thành một đơn hàng thương mại mới.
- **Lần giao** là một lần thực hiện giao cho bên nhận trong phạm vi xác định. Quét tại trung tâm hay quét nhận vào xe không phải một lần giao người nhận.

Ví dụ, đơn `DH-71` có ba kiện `K-71A`, `K-71B`, `K-71C` thuộc vận đơn nội bộ `VD-71`. Nếu đối tác giao cuối cấp hai mã cho hai nhóm kiện, hệ thống phải biết từng mã bao phủ kiện nào; không được tạo thêm số lượng hàng hoặc cộng thêm COD chỉ vì có thêm mã vận chuyển.

## 2. Luồng đi thẳng: bỏ công đoạn trung gian, không bỏ điểm kiểm soát

Trong bài, “đi thẳng” được xét **giữa hai điểm đã nêu rõ**, chẳng hạn kho xuất và điểm phát đích. Kiện được đưa lên chuyến phục vụ trực tiếp cặp điểm này, không ghé trung tâm khác để chia lại hướng đi. Sau điểm đích vẫn có thể còn chặng giao người nhận.

Luồng tối thiểu gồm:

1. Xác nhận kiện đủ điều kiện đi chuyến thẳng: địa bàn phục vụ, kích thước, khả năng xử lý và mốc tiếp nhận của chuyến.
2. Lập danh sách kiện dự kiến, gắn phiên bản tuyến và chuyến cụ thể.
3. Kiểm đếm và xác nhận kiện thực tế lên xe; tách kiện bị từ chối hoặc thiếu khỏi phạm vi đã nhận.
4. Theo dõi chặng chạy; xử lý sự cố hoặc thay đổi tuyến theo quyền đã phân định.
5. Điểm đích đối chiếu kiện thực nhận với danh sách đã xuất, xác nhận chênh lệch.
6. Mở công việc giao tiếp theo hoặc kết thúc đúng phạm vi dịch vụ liên kho.

Đi thẳng có thể giảm lần bốc dỡ và thời gian chờ tại trung tâm. Tuy nhiên, nếu chưa đủ tải để khởi hành, điểm đích không có khả năng tiếp nhận hoặc chuyến đã lỡ mốc xuất, phương án này có thể chậm hơn luồng qua trung tâm đang có chuyến phù hợp. Vì vậy, **không đặt quy tắc “luôn chọn ít điểm nhất”**.

| Điều kiện cần xác nhận | Câu hỏi nghiệp vụ | Khi không thỏa |
|---|---|---|
| Cặp điểm có tuyến trực tiếp đang phục vụ | Chuyến này nhận đúng địa bàn và loại hàng không? | Chọn tuyến hợp lệ khác; không tự ghép điểm đích gần giống |
| Kiện đã sẵn sàng trước mốc nhận | Hàng đã đóng gói, dán mã và được phép xuất chưa? | Đưa vào chuyến sau hoặc luồng khác theo quyết định có căn cứ |
| Năng lực chuyến và điểm đích phù hợp | Tải trọng, chỗ trống, thiết bị dỡ và ca nhận có đáp ứng không? | Giữ kiện tại khu vực xác định; không chỉ đổi trạng thái “đang đi” |
| Dữ liệu đủ để đích nhận hàng | Danh sách xuất có mã kiện, số lượng và đầu mối xử lý lệch không? | Hoàn thiện thông tin trước bàn giao hoặc mở ngoại lệ được phê duyệt |

“Chạy thẳng” không có nghĩa bỏ quét xuất, quét nhận, bảng kê và trách nhiệm chặng. Nếu dữ liệu chỉ có “đã rời kho xuất” rồi “đã giao khách”, đoạn giữa sẽ không đủ căn cứ để xác định ai cần tìm kiện khi có thiếu hụt.

## 3. Luồng qua trung tâm chia chọn: mỗi lần ghép phải truy ngược được

Trung tâm chia chọn nhận hàng từ nhiều điểm, phân về hướng đi phù hợp và ghép các kiện vào đơn vị chứa hoặc chuyến ra. Trong phạm vi bài, trung tâm không có nhiệm vụ mặc định mở kiện để chia sản phẩm bán lẻ. **Chia hướng các kiện** khác với **tách một kiện thành nhiều kiện mới**.

```mermaid
flowchart LR
    A["Điểm nhận và kho xuất"] --> B["Xác nhận kiện đã xuất"]
    B --> C["Trung tâm nhận và đối chiếu"]
    C --> D["Phân hướng đi của từng kiện"]
    D --> E["Ghép vào bao hoặc chuyến ra"]
    E --> F["Điểm phát đích xác nhận nhận"]
    F --> G["Tạo lần giao người nhận"]
    G --> H["Ghi kết quả và bằng chứng giao"]
    C --> X["Thiếu mã hoặc lệch bàn giao"]
    D --> Y["Sai hướng hoặc lỡ chuyến"]
    X --> Z["Khu xử lý ngoại lệ có người phụ trách"]
    Y --> Z
    Z --> D
```

Các bước cần mô tả riêng khi phân tích:

- **Nhận vào trung tâm:** xe đã đến cổng, hàng đã dỡ và kiện đã được kiểm nhận là các mốc khác nhau. Không suy ra mọi kiện đã nhập chỉ vì xe đến.
- **Tháo ghép đơn vị chứa:** nếu kiện đi trong bao, cần biết danh sách thành viên có hiệu lực khi bao được đóng. Khi mở bao, kiểm tra niêm phong và đối chiếu thành viên theo quy trình đã thống nhất.
- **Chia chọn:** hướng đi được chọn theo điểm đích phục vụ, loại dịch vụ và tình trạng mạng; không chỉ theo một trường địa chỉ tự do.
- **Ghép chuyến ra:** danh sách dự kiến không đồng nghĩa tất cả kiện đã được chất lên chuyến. Kiện bị giữ lại phải có kết quả và nơi lưu giữ rõ ràng.
- **Bàn giao đi:** chốt phạm vi thực xuất, tình trạng hàng và bên tiếp nhận; điểm đích dùng phạm vi này để đối chiếu.

Nếu doanh nghiệp cho phép ghi nhận hàng theo bao đã niêm phong, cần quy định rõ điều kiện để suy diễn vị trí của các kiện thành viên. Việc suy diễn đó chỉ hợp lệ với danh sách thành viên và thời điểm có căn cứ; không biến thành bằng chứng độc lập rằng từng kiện đã được quét hay giao người nhận.

Luồng qua trung tâm giúp gom các tuyến có lượng hàng nhỏ và tận dụng mạng kết nối. Đổi lại, nó có thêm rủi ro chờ chuyến, chia sai hướng và lệch khi tháo ghép. Yêu cầu nghiệp vụ phải nêu cách phát hiện kiện bị giữ lại, không chỉ mô tả tuyến lý tưởng.

## 4. Luồng qua nhiều đối tác: nối trách nhiệm trước khi nối trạng thái

Giả sử A tiếp nhận yêu cầu của chủ hàng, B chạy chặng đường dài, C giao người nhận và thu hộ. Trong mô hình giả định này, A là đầu mối dịch vụ đối với chủ hàng; B và C chịu các công việc được A giao. Đây là cách phân công vận hành của ví dụ, không phải kết luận pháp lý chung về mọi hợp đồng.

Cần phân biệt ba thông tin tại mỗi thời điểm:

| Thông tin | Ví dụ | Sai lầm cần tránh |
|---|---|---|
| Đầu mối xử lý yêu cầu dịch vụ | A tiếp nhận tra soát từ chủ hàng | Cho rằng A không còn việc gì sau khi giao cho B |
| Bên nhận giữ kiện tại chặng hiện tại | B nhận `K-71A`, `K-71B` lên chuyến | Gán cả ba kiện cho B dù B từ chối `K-71C` |
| Bên giữ tiền thực thu | C đã thu tiền sau giao thành công | Gán khoản tiền đã thu cho B vì B từng vận chuyển kiện |

Trước khi bàn giao cho đối tác, cần thống nhất ít nhất:

1. Phạm vi kiện, tuyến, dịch vụ và thời điểm hiệu lực của giao việc.
2. Định danh mà hai bên sử dụng và cách nối về từng kiện gốc.
3. Điều kiện nhận, từ chối, nhận một phần và xác nhận tình trạng hàng.
4. Ý nghĩa các sự kiện đối tác gửi; bằng chứng bắt buộc cho từng kết quả.
5. Quyền xử lý giao lại, đổi tuyến, chuyển nhà thầu tiếp hoặc yêu cầu hoàn.
6. Quy tắc thu COD, nộp tiền, đối soát chênh lệch và đầu mối xác minh.
7. Cách vận hành tạm thời khi mất kết nối và cách xác minh khi dữ liệu được gửi bù.

Không dùng một phép gán chung “đối tác báo hoàn tất → toàn vận đơn hoàn tất”. Cùng nhãn “completed”, B có thể chỉ muốn nói **hoàn thành chuyến liên kho**, trong khi C dùng để nói **giao người nhận thành công**. Phải đọc ngữ nghĩa theo loại dịch vụ và phạm vi đối tượng.

## 5. Sản phẩm phân tích cần có cho mỗi phương án tuyến

Một sơ đồ đủ để trao đổi tổng quan nhưng chưa đủ để tổ chức vận hành. Với mỗi phiên bản phương án, nên thể hiện bộ thông tin sau:

| Thành phần | Nội dung cần xác định | Ví dụ |
|---|---|---|
| Phạm vi tuyến | Điểm xuất, điểm đích, điểm bắt buộc hoặc điểm được bỏ qua | `O → H → D`, áp dụng cho kiện thường |
| Chặng | Thứ tự chặng dự kiến và cặp điểm của từng chặng | `CH-1: O → H`, `CH-2: H → D` |
| Người thực hiện | Đơn vị, bộ phận và quyền nhận việc | B chạy `CH-1`; C xử lý từ D đến người nhận |
| Phạm vi hàng | Mã kiện hoặc danh sách thành viên của đơn vị chứa | `K-71A`, `K-71B`; không chỉ ghi “VD-71” |
| Bằng chứng bàn giao | Bảng kê, xác nhận nhận, tình trạng và ngoại lệ | `BG-71-1`, nhận hai trong ba kiện |
| Mốc dự kiến | Mốc nhận chuyến, mốc xuất, mốc nhận đích theo ca | Mốc xuất 10:00 trong tình huống học tập |
| Quyền đổi luồng | Ai được đổi, điều kiện và cách lưu lịch sử | Điều phối duyệt đổi tuyến cho kiện chưa xuất |
| Điều kiện đóng | Phần việc nào được coi xong, phần nào còn mở | Chặng kết thúc; COD vẫn chờ nộp và đối soát |

Cần giữ **phương án dự kiến**, **điều chỉnh đã được chấp thuận** và **lịch sử thực đi** tách biệt. Khi một kiện đổi tuyến, không sửa lịch sử để trông như nó luôn đi tuyến mới. Điều này quan trọng khi xác định nguyên nhân trễ hoặc đối chiếu kiện mất tại điểm chuyển giao.

## 6. Quy tắc bàn giao và tổng hợp trạng thái

Mỗi bàn giao phải giải quyết được câu hỏi “bên nào nhận những gì, từ lúc nào, với ngoại lệ nào?”. Bảng kê dự kiến do bên giao lập mới là một yêu cầu bàn giao; kết quả nhận thực tế phải gắn với xác nhận của bên nhận theo cách hai bên đã thống nhất.

| Tình huống | Kết quả ở cấp kiện | Kết quả ở cấp bảng kê hoặc chuyến |
|---|---|---|
| Bên nhận xác nhận đủ các kiện | Mỗi kiện hợp lệ chuyển sang phạm vi nhận giữ của bên nhận | Nhận đủ nếu các điều kiện khác cũng đạt |
| Một kiện bị từ chối vì tình trạng bao bì | Kiện đó giữ phạm vi xử lý cũ hoặc chuyển vào luồng ngoại lệ có xác nhận riêng | Nhận một phần; không gán “đã nhận đủ” |
| Bên giao báo đã xuất nhưng bên nhận chưa có xác nhận | Ghi nhận sự kiện xuất và trạng thái đối chiếu còn mở | Chờ xác minh; không tự coi thiếu kiện là mất hàng |
| Kiện có mã không nằm trong bảng kê | Tách kiện phát sinh, xác minh nguồn và quyền tiếp nhận | Bảng kê có chênh lệch; không âm thầm thêm vào danh sách cũ |
| Một chuyến có nhiều vận đơn | Từng kiện thuộc vận đơn của nó được đối chiếu riêng | Xe đến đích không tự đóng mọi vận đơn |

Ví dụ một bảng kê có 100 kiện, bên nhận xác nhận 98 và từ chối hai kiện. Kết quả phải chứa danh sách 98 kiện đã nhận cùng hai kết quả từ chối; con số “98/100” hữu ích để tổng hợp nhưng không thay thế danh tính hai kiện còn lại.

Việc chuyển nhận giữ cũng không tự kết luận bên nào phải bồi thường khi có tranh chấp. Phân tích nghiệp vụ cần giữ đủ bằng chứng và người xử lý; quyết định trách nhiệm tài chính phải theo thẩm quyền, điều kiện dịch vụ và thỏa thuận áp dụng.

## 7. Liên kết mã và đọc nhật ký qua nhiều nguồn

Trong luồng nhiều đối tác, một sự kiện có thể dùng mã nội bộ của A, mã kiện B hoặc mã vận đơn C. Một bảng liên kết tối thiểu nên cho biết **đơn vị phát hành mã, loại đối tượng, mã gốc được tham chiếu, phạm vi kiện và hiệu lực của liên kết**.

Ví dụ:

| Mã tại bên gửi dữ liệu | Loại mã | Nối về | Phạm vi áp dụng |
|---|---|---|---|
| A / `VD-71` | Vận đơn điều phối | `DH-71` | Ba kiện A, B, C |
| B / `BC-710` | Nhóm kiện trên chặng | `VD-71` | Chỉ `K-71A`, `K-71B` đã được B nhận |
| C / `CD-711` | Vận đơn giao cuối | `VD-71` | Chỉ `K-71A` |
| C / `CD-712` | Vận đơn giao cuối | `VD-71` | Chỉ `K-71B` |

Cần ghi rõ tên không gian mã, chẳng hạn `C/CD-711`, thay vì cho rằng chuỗi `CD-711` là duy nhất trong mọi tổ chức. Nếu hai mã đối tác cùng trỏ vào một kiện, không được đếm thành hai kiện. Nếu một mã nhóm trỏ đến nhiều kiện, một sự kiện chỉ áp dụng cho một phần phải nêu chính xác phần đó.

Khi đọc nhật ký, các trường quan trọng gồm:

- Sự kiện gốc và bên phát hành để nhận biết bản gửi lại.
- Loại sự kiện cùng ngữ nghĩa đã thống nhất, không chỉ chuỗi trạng thái hiển thị.
- Đối tượng và phạm vi kiện được tác động.
- Thời điểm xảy ra, múi giờ nếu có, và thời điểm hệ thống nhận dữ liệu.
- Điểm vận hành, chặng, chuyến hoặc lần giao liên quan.
- Bên xác nhận và tài liệu chứng minh kết quả.
- Kết quả đối chiếu: chấp nhận, trùng, chờ bổ sung hoặc xung đột cần xử lý.

GS1 CBV cung cấp các thuật ngữ nghiệp vụ để phân biệt những bước như gửi đi, nhận vào và vận chuyển; khi thiết kế quy tắc nội bộ, cần tra đúng ý nghĩa của bước được dùng thay vì dùng một từ “đang vận chuyển” cho mọi hoạt động. Đây là gợi ý tham chiếu thuật ngữ, không phải yêu cầu bài học phải triển khai một hệ thống EPCIS. [Nguồn: GS1 CBV](https://ref.gs1.org/cbv/BizStep).

## 8. Trùng sự kiện, dữ liệu đến muộn và mất kết nối

Ba kiểu bất thường này có thể xuất hiện ở cả tuyến thẳng lẫn tuyến qua trung tâm; có nhiều đối tác chỉ làm tăng số ranh giới cần đối chiếu.

### 8.1. Quét trùng và gửi lại

Nếu C gửi lại cùng sự kiện giao `C/EV-711`, đây không phải một lần giao mới. Trong mô hình giả định, khóa nhận biết bản gửi lại là **bên phát hành + mã sự kiện gốc**. Khi khóa và nội dung nghiệp vụ khớp, bản đến sau không tạo thêm POD, lần giao hoặc khoản thu.

Hai lần quét có mã khác nhau nhưng cùng kiện và gần thời điểm chưa đủ để tự kết luận trùng: đó có thể là hai công đoạn nhận và kiểm tra. Nếu cùng khóa nhưng khác số tiền hoặc kết quả, phải mở xung đột và yêu cầu xác minh; không chọn ngẫu nhiên bản đến sau.

### 8.2. Sự kiện đến sai thứ tự

Một sự kiện “nhận tại điểm phát” có thể đến hệ thống A sau POD vì kết nối được khôi phục muộn. Cần đặt nó vào lịch sử theo thời điểm và quan hệ nghiệp vụ đã xác minh; không để sự kiện đến sau làm lùi trạng thái kiện từ đã giao về tại kho.

Tuy vậy, không được loại bỏ mọi sự kiện đến muộn: sự kiện đó vẫn có thể bổ sung bằng chứng cho bàn giao còn hở. Nếu có dữ kiện cho thấy sự kiện gắn sai kiện hoặc mâu thuẫn với POD, giữ trường hợp xung đột để xác minh thay vì cưỡng ép vào một thứ tự đẹp.

### 8.3. Mất kết nối khi bàn giao

Hai bên có thể ghi nhận bàn giao tạm theo quy trình ngoại tuyến được cho phép, giữ mã bảng kê, danh sách kiện, thời điểm, bên xác nhận và tình trạng hàng. Khi nối lại, dữ liệu được gửi bù với mã gốc, được đối chiếu với kết quả đã có; không lập một bàn giao hoàn toàn mới chỉ vì lần gửi trước chưa được xác nhận trên hệ thống.

Phải tách **sự kiện thực tế đã có bằng chứng nhưng chưa đồng bộ** khỏi **chưa biết có bàn giao thật hay không**. Cả hai đều là thiếu dữ liệu trực tuyến, nhưng hành động vận hành khác nhau. Một bên có thể tiếp tục theo quy trình ngoại tuyến; bên kia cần xác minh trước khi phát sinh bước có rủi ro.

## 9. Ví dụ hoàn chỉnh: hai kiện qua đối tác, một kiện đổi sang tuyến thẳng

### 9.1. Dữ kiện và quy tắc của tình huống

A nhận đơn `DH-71`, vận đơn `VD-71`, gồm ba kiện:

| Kiện | COD phân bổ | Kết quả mong muốn |
|---|---:|---|
| `K-71A` | 300.000 đồng | Giao người nhận tại D |
| `K-71B` | 200.000 đồng | Giao người nhận tại D |
| `K-71C` | 100.000 đồng | Giao người nhận tại D |
| **Tổng** | **600.000 đồng** | Theo dõi kết quả từng kiện |

Dịch vụ giả định cho phép giao tách từng kiện; chỉ thu COD phần được giao. Phí vận chuyển thanh toán riêng, không tính trong các số tiền trên. A là đầu mối xử lý yêu cầu; B chạy từ O đến trung tâm H và từ H đến D; C nhận tại D, giao người nhận và thu tiền. Khi đổi luồng, điều phối A phải phê duyệt trước khi kiện được xuất theo phương án mới.

Phương án ban đầu `PA-71-v1`: cả ba kiện đi `O → H → D`. Chuyến của B rời O lúc 10:00, qua H để chia chọn rồi đến D. A cũng có chuyến thẳng `O → D` lúc 14:00, nhận kiện thường theo năng lực còn lại và danh sách đã chốt. Đây chỉ là hai lựa chọn trong bài, không phải lịch vận hành thực tế.

### 9.2. Nhật ký vận hành và quyết định

| Mốc | Dữ kiện hoặc bằng chứng | Kết quả được phép ghi |
|---|---|---|
| 09:00 | A lập `BG-71-1`, dự kiến ba kiện giao B | Chưa chuyển nhận giữ chỉ từ bảng kê dự kiến |
| 09:20 | B ký nhận `K-71A`, `K-71B`; từ chối `K-71C` do bao bì cần xử lý | B nhận hai kiện; `K-71C` còn trong khu ngoại lệ của A |
| 09:30 | A lập phiếu xử lý bao bì cho `K-71C`, giữ nguyên định danh kiện và hàng bên trong | Kiện được xử lý có dấu vết; chưa phát sinh kiện mới |
| 10:00 | B xác nhận hai kiện thực xuất theo bảng kê đã chốt | Hai kiện đi chặng `O → H`; `K-71C` không thuộc chuyến này |
| 11:00 | H nhận đủ hai kiện; xác nhận danh sách; phân vào chuyến H → D | Đóng đối chiếu chặng đầu cho hai kiện, mở chặng tiếp |
| 12:00 | A nghiệm thu bao bì `K-71C`; điều phối duyệt `PA-71-v2` chỉ cho kiện này đi thẳng | Lịch sử v1 còn giữ; luồng thực của `K-71C` theo phương án điều chỉnh |
| 14:00 | A xuất `K-71C` trên chuyến thẳng; có bảng kê `BG-71-2` | Chỉ kiện này chuyển vào chặng O → D của A |
| 15:00 | D xác nhận nhận hai kiện từ B | Chặng B hoàn tất với A, B; chưa coi người nhận đã nhận hàng |
| 16:00 | C nhận `K-71A`, `K-71B` để giao; hệ thống A tạm chưa nhận được xác nhận do mất kết nối | C giữ bằng chứng gốc và danh sách hai kiện theo quy trình ngoại tuyến |
| 17:00 | C giao `K-71A`, POD `POD-711`, thu 300.000 đồng | `K-71A` đã giao; phát sinh khoản thu `THU-711` |
| 17:10 | `K-71B` giao không thành công vì người nhận vắng; chưa thu tiền | Lần giao `LG-712` thất bại; kiện chờ quyết định giao lại |
| 17:30 | D nhận `K-71C` từ chuyến thẳng A | Chặng thẳng kết thúc, C chưa nhận giữ và chưa giao kiện này |
| 18:00 | A nhận `C/EV-711` cho POD; sau đó nhận bản gửi lại cùng khóa và nội dung | Một kết quả giao và một khoản thu 300.000 đồng |
| 18:05 | A nhận bù sự kiện C đã nhận hai kiện lúc 16:00 | Bổ sung lịch sử bàn giao; không hạ `K-71A` về chờ giao |

Ký tự A, B, C ở cuối mã kiện chỉ là phần của mã; trong bảng trên, đối tác C là tổ chức giao cuối. Khi trao đổi vận hành, nên nói đầy đủ `K-71C` thay vì gọi ngắn “C” để tránh nhầm đơn vị với kiện.

### 9.3. Sản phẩm đầu ra cần nghiệm thu

**Bảng trạng thái ở thời điểm cuối nhật ký:**

| Phạm vi | Tuyến thực đã xác minh | Nhận giữ hoặc xử lý tiếp | Giao người nhận | COD |
|---|---|---|---|---|
| `K-71A` | O → H → D; sau đó C giao | Kết quả giao có POD; C xử lý khoản tiền đã thu | Thành công | Thực thu 300.000 đồng |
| `K-71B` | O → H → D; sau đó C tổ chức giao | C giữ kiện, chờ quyết định giao lại theo quy tắc | Một lần thất bại | Thực thu 0 đồng |
| `K-71C` | O → D theo v2 | Điểm D của A giữ, chờ bàn giao giao cuối | Chưa có lần giao người nhận | Thực thu 0 đồng |
| `VD-71` | Kết quả tuyến hỗn hợp | Có hai phần hàng còn mở | 1/3 kiện đã giao | Tổng thực thu 300.000 đồng |

**Bảng quy tắc nghiệm thu cho phương án:**

| Mã | Dữ kiện đầu vào | Điều kiện cần kiểm | Kết quả và phần còn mở |
|---|---|---|---|
| QT-01 | Bảng kê ba kiện; B xác nhận nhận hai | Phạm vi nhận đủ định danh, có lý do từ chối kiện còn lại | B chỉ nhận giữ `K-71A`, `K-71B`; mở việc xử lý `K-71C` tại A |
| QT-02 | Yêu cầu đổi `K-71C` từ v1 sang v2 | Điều phối có quyền đã duyệt; không có bằng chứng kiện đã xuất theo v1 | Chỉ thay luồng tương lai của kiện C, giữ lịch sử ban đầu |
| QT-03 | B báo hoàn thành chặng đến D | Có xác nhận D nhận đúng phạm vi | Đóng chặng B, không tự đóng giao người nhận hoặc COD |
| QT-04 | C gửi kết quả giao có POD và khoản thu | Mã C nối đúng `K-71A`; lần giao và số tiền khớp | Ghi một kết quả giao và một khoản thu theo phạm vi |
| QT-05 | Bản gửi lại `C/EV-711` | Khóa gốc và nội dung trùng | Không tạo thêm lần giao hoặc tăng thực thu |
| QT-06 | Xác nhận nhận giữ lúc 16:00 đến sau POD | Sự kiện có căn cứ, cùng hai kiện, không mâu thuẫn | Bổ sung chuỗi bàn giao; giữ kết quả đã giao của `K-71A` |

Các lựa chọn thiết kế có chủ đích:

1. **Quản lý tuyến ở cấp kiện:** quyết định đổi luồng một kiện không viết lại tuyến của cả vận đơn. Nhờ đó vẫn đối chiếu được hai kiện B đã nhận và một kiện A giữ lại.
2. **Dùng bằng chứng nhận thực tế:** bảng kê dự kiến không được coi là nhận đủ. Sai khác bao bì tạo một việc xử lý có nơi lưu giữ, không tạo khoảng trống trách nhiệm.
3. **Tách kết thúc chặng, giao cuối và tiền:** B hoàn thành chặng không có nghĩa C đã giao; C thu tiền không có nghĩa đã nộp hoặc chuyển cho chủ hàng.
4. **Nối sự kiện theo khóa và phạm vi:** gửi lại không tăng số tiền; sự kiện đến muộn vẫn có giá trị làm rõ bàn giao.

### 9.4. Ngoại lệ sau giao: tiền không khớp

Giả sử cuối ca C nộp 280.000 đồng cho khoản thu `THU-711` trong khi POD và sổ thu xác nhận 300.000 đồng. Trong tình huống chỉ có khoản thu này, chênh lệch cần xác minh là **20.000 đồng**. Không cộng 200.000 đồng của kiện B hoặc 100.000 đồng của kiện C vào chênh lệch, vì hai kiện đó chưa phát sinh khoản thu.

Kết quả hàng của `K-71A` vẫn là đã giao nếu POD hợp lệ. Kết quả tiền là thu 300.000 đồng, nộp 280.000 đồng, đang chờ xử lý lệch 20.000 đồng. Cung cấp đầu mối xác minh, hạn xử lý theo chính sách và chứng từ liên quan; không tự giảm thực thu thành 280.000 đồng hoặc coi toàn bộ đơn đã đóng.

Nếu sau này phát hiện số tiền trên biên nhận thu bị nhập sai, cần quy trình điều chỉnh có căn cứ và dấu vết. Không sửa âm thầm để bảng kê trở nên cân bằng.

## 10. Chọn phương án bằng các đánh đổi vận hành

Không có tuyến tốt nhất nếu chưa biết điều kiện dịch vụ và năng lực thực tế. Người phân tích cần làm rõ thứ tự ưu tiên đã được doanh nghiệp quyết định, chẳng hạn đáp ứng hạn giao trước, rồi mới tối ưu chi phí trong các phương án đủ điều kiện.

| Tiêu chí | Đi thẳng | Qua trung tâm | Qua nhiều đối tác |
|---|---|---|---|
| Thời gian và chờ chuyến | Có thể giảm khâu xử lý, nhưng có thể chờ đủ chuyến hoặc ca nhận | Phụ thuộc giờ kết nối và thời gian ở trung tâm | Phụ thuộc thêm các mốc bàn giao giữa bên tham gia |
| Lần thao tác hàng | Có thể ít hơn giữa hai điểm đang xét | Có thêm nhận, tháo ghép và chia chọn | Tùy đường đi vật lý, không mặc định luôn nhiều hơn |
| Khả năng gom lượng hàng nhỏ | Phụ thuộc lượng hàng cho cặp điểm | Thường thuận lợi nhờ mạng kết nối | Có thể mở rộng địa bàn nhờ năng lực đối tác |
| Khả năng nhìn thấy hàng | Phải có xác nhận xuất và nhận đích | Cần nhận biết kiện kẹt tại từng khâu | Cần thống nhất mã, ngữ nghĩa và độ trễ dữ liệu |
| Kiểm soát ngoại lệ | Cần kế hoạch khi chuyến trực tiếp bị hủy hoặc đích từ chối | Cần xử lý sai hướng, lỡ kết nối và lệch đơn vị chứa | Cần phân rõ ai tìm hàng, ai quyết định và ai phản hồi chủ hàng |

Các số đo nên gắn với câu hỏi cần trả lời:

- Thời gian từ xác nhận sẵn sàng tại điểm xuất đến xác nhận nhận tại đích: đánh giá chặng, không trộn với toàn thời gian giao khách.
- Thời gian chờ trong trung tâm: xác định kiện đã nhận nhưng chưa vào chuyến ra; không dùng mỗi thời điểm xe tới cổng.
- Tỷ lệ bàn giao có chênh lệch: nêu mẫu số là số bàn giao hay số kiện; không đổi mẫu số giữa các tuyến.
- Độ trễ dữ liệu: thời điểm hệ thống nhận trừ thời điểm xảy ra, sau khi kiểm chứng múi giờ và đồng hồ; không mặc định là thời gian vận chuyển.
- Số kiện có sự kiện chưa nối được mã hoặc bằng chứng chưa đủ: cho biết vùng mù phối hợp, không tự quy thành kiện mất.

So sánh tuyến phải giữ cùng phạm vi hàng và điều kiện dịch vụ. Một tuyến đi hàng dễ xử lý, nhận sớm không thể được coi tốt hơn tuyến xử lý hàng ngoại lệ chỉ qua tỷ lệ đúng hạn tổng hợp.

## Lỗi thường gặp và cách sửa

| Cách mô tả sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Vẽ “đi thẳng” là không có bàn giao ở giữa | Không tìm được bên cần xác minh khi thiếu kiện | Chỉ rõ cặp điểm được đi thẳng và mọi ranh giới nhận giữ có thật |
| Coi nhiều đối tác là một kiểu tuyến loại trừ qua trung tâm | Không biểu diễn được B chạy chặng, C chia chọn và giao | Tách trục điểm đi qua khỏi trục đơn vị thực hiện |
| Một bảng kê được lập thì cả danh sách đã xuất | Đích đi tìm kiện thực tế bị giữ lại tại xuất phát | Lưu danh sách dự kiến và kết quả xuất/nhận từng kiện |
| Đối tác báo “hoàn thành” thì vận đơn đã giao | Đóng sớm đơn còn đang nằm tại điểm phát | Ánh xạ ngữ nghĩa theo dịch vụ, phạm vi và bằng chứng |
| Đổi luồng một kiện bằng cách sửa cả vận đơn | Mất dấu hai kiện đã đi tuyến cũ; dễ giao việc trùng | Gắn phiên bản và thời điểm hiệu lực cho đúng phạm vi kiện |
| Xóa sự kiện trùng hoặc đến muộn không cần dấu vết | Không giải thích được số lần nhận tin và tranh chấp | Phân loại trùng/xung đột, giữ căn cứ xử lý; chỉ áp dụng tác động nghiệp vụ một lần |
| Chia COD đều theo số kiện hoặc theo mã đối tác mới | Thu sai tiền khi giá trị từng phần hàng khác nhau | Giữ phân bổ được chấp thuận theo phần hàng; mã đối tác chỉ là liên kết |
| Gộp tiền chưa thu với tiền đã thu nhưng thiếu nộp | Báo chênh lệch và truy trách nhiệm sai | Đối chiếu kế hoạch thu, thực thu, tiền nộp và tiền chuyển theo từng bước |

## Bài thực hành

### Bài 1 — Phân loại một tuyến có nhà thầu

A có tám kiện đi từ O đến D. Xe do B vận hành nhận đủ tám kiện tại O, chạy trực tiếp đến D, không ghé điểm chia chọn; A tại D xác nhận nhận đủ. Người nhận cuối cùng chưa nhận hàng.

Hãy mô tả tuyến theo hai trục, liệt kê hai bằng chứng bàn giao cần có và nêu những kết quả chưa thể suy ra từ xác nhận D nhận đủ. Đầu ra là một mô tả tuyến ngắn và bảng “đã đủ căn cứ / còn thiếu”.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

1. Đây là tuyến đi thẳng giữa O và D nhưng có nhà thầu B thực hiện chặng. Cần xác nhận B nhận đủ tại O và xác nhận A tại D nhận đủ, đều nối được tới tám mã kiện cùng chặng tương ứng. Có thể xác định chặng hoàn thành theo quy tắc tình huống; chưa có căn cứ nói đã giao người nhận, đã phát sinh lần giao khách, đã thu COD hoặc đã hoàn tất đối soát.

</details>

### Bài 2 — Nhận một phần rồi đổi luồng

Bảng kê `BG-82` dự kiến năm kiện từ A cho B. B nhận `K1` đến `K4`, từ chối `K5`; A giữ `K5`. Bốn kiện đã xuất O theo tuyến O → H → D nhưng chưa có xác nhận nhận đích trong dữ liệu được cung cấp. A xử lý xong `K5`, muốn đưa vào chuyến thẳng O → D của mình. Điều phối có quyền đã duyệt đổi riêng `K5`; chưa có bằng chứng kiện này xuất theo tuyến cũ.

Hãy lập bảng tuyến và bên nhận giữ hiện tại cho năm kiện, chỉ ra thông tin phải bổ sung trước khi xuất `K5`. Nêu một tiêu chí nghiệm thu bảo đảm quyết định mới không ghi đè lịch sử của bốn kiện đã đi.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

2. `K1` đến `K4` đã được B nhận và đi tuyến cũ; cần căn cứ hiện tại của từng chặng để xác định vị trí mới nhất, không suy chúng đang ở D khi chưa có xác nhận. `K5` vẫn tại A cho đến lúc bàn giao xuất thực tế. Cần chốt phiên bản tuyến, chuyến mới, phạm vi chỉ `K5`, điều kiện sẵn sàng và bảng kê thực xuất. Khi quyết định đổi tuyến được ghi, lịch sử nhận bốn kiện bởi B và tuyến đã thực hiện của chúng không đổi; `K5` không tự xuất hiện trên chuyến B hoặc tăng thành hai kiện.

</details>

### Bài 3 — Sự kiện muộn và COD

Một vận đơn có `K8` và `K9`, COD lần lượt 240.000 và 160.000 đồng; dịch vụ cho phép giao tách. Đối tác gửi sự kiện có POD cho `K8`, thực thu 240.000 đồng. Họ gửi lại đúng sự kiện đó một lần, rồi gửi bù xác nhận đã nhận cả hai kiện trước lúc giao. `K9` chưa có kết quả giao. Cuối ca, tiền nộp có xác nhận của riêng khoản thu `K8` là 230.000 đồng; không có phí, khoản khấu trừ hay khoản thu khác trong tình huống.

Hãy lập bảng kết quả hàng/tiền cuối cùng, xác định chênh lệch cần xác minh và nêu cách xử lý tác động của hai sự kiện gửi sau. Đầu ra phải thể hiện phần còn mở, không chỉ một trạng thái chung của vận đơn.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

3. `K8` đã giao theo POD và thực thu 240.000 đồng; `K9` chưa có căn cứ đã giao hoặc đã thu. Bản gửi lại cùng khóa/nội dung không tạo thêm kết quả hay khoản thu. Xác nhận nhận hai kiện đến muộn bổ sung chuỗi bàn giao, không làm lùi kết quả giao `K8`. Tiền nộp là 230.000 đồng, chênh lệch so với khoản thu cần đối chiếu là 10.000 đồng. Không đưa 160.000 đồng chưa thu của `K9` vào tiền thiếu nộp; giữ mở công việc giao `K9` và công việc xác minh 10.000 đồng riêng.

</details>

### Bài 4 — Chọn và nghiệm thu phương án khi lỡ kết nối

Bốn kiện thường `K21`–`K24` đã sẵn sàng tại O lúc 10:30, tổng khối lượng 80 kg. Không kiện nào có COD. Dịch vụ yêu cầu điểm D **xác nhận nhận chặng** trước 18:00 cùng ngày, chưa bao gồm giao người nhận. Doanh nghiệp chỉ chấp nhận phương án đã xác minh năng lực chuyến và ca nhận đích. Dữ liệu được điều phối xác minh như sau:

| Phương án | Mốc nhận hàng tại O | Năng lực còn lại đã xác nhận | Nhận chặng tại D dự kiến | Đơn vị thực hiện |
|---|---|---|---|---|
| T1: đi thẳng O → D | Chốt lúc 11:00, xe rời 11:30 | 60 kg, không có chuyến bổ sung | 15:30, D đã xác nhận ca nhận | Nhà thầu B |
| T2: O → H → D | Chốt lúc 11:00, xe rời 11:30 | 100 kg ở cả hai chặng | 17:00, D đã xác nhận ca nhận | A chạy O → H, đối tác C chạy H → D |
| T3: đi thẳng O → D | Chốt lúc 14:00, xe rời 14:30 | 100 kg | 18:30, D có thể nhận nhưng quá hạn dịch vụ | A |

Chính sách tình huống không cho tách nhóm bốn kiện sang nhiều phương án. H nhận đủ bốn kiện lúc 13:00. Sau đó H báo chuyến C trong T2 bị hủy trước khi nhận hàng; cả bốn kiện vẫn ở H, chưa xuất chặng thứ hai. Chưa có phương án thay thế nào được xác nhận và H tạm mất kết nối với hệ thống trung tâm, nhưng có điện thoại liên hệ điều phối.

Hãy lập bảng chọn/loại ba phương án ban đầu với lý do, rồi thiết kế đầu ra xử lý sự cố gồm: bên nhận giữ được xác nhận, trạng thái kế hoạch, người quyết định và thông tin cần xác minh trước khi đổi chặng. Viết **ba tiêu chí nghiệm thu Given–When–Then** để ngăn xuất quá tải, coi kế hoạch là lịch sử thực đi hoặc tự cam kết lại hạn giao chưa có căn cứ.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

4. Ban đầu chọn **T2**: đủ 80 kg trong năng lực 100 kg và mốc nhận D dự kiến 17:00 nằm trong hạn. Loại T1 vì 80 kg vượt 60 kg, dù xe đi thẳng và đến sớm hơn; loại T3 vì 18:30 quá hạn. Mốc dự kiến chỉ chứng minh phương án có thể đáp ứng theo dữ liệu đã xác minh, chưa chứng minh hàng đã đến D.

   Khi chuyến C bị hủy, H vẫn là nơi nhận giữ đã được xác nhận của bốn kiện; chặng O → H có lịch sử thực hiện, còn H → D là kế hoạch chưa thực xuất. H ghi sự cố theo quy trình ngoại tuyến được phép, giữ mã kiện, bằng chứng nhận, mốc phát hiện và người liên hệ; điều phối có quyền mở phương án thay thế. Trước khi xuất tiếp cần xác minh chuyến mới, năng lực, quyền nhận của đối tác, ca nhận D và hạn dịch vụ còn có thể đáp ứng hay phải xin xử lý trễ. Không có dữ kiện để kết luận “vẫn đúng hạn” hoặc tự đưa hàng vào T1/T3.

   Ba tiêu chí nghiệm thu phù hợp:

   - **Given** một nhóm 80 kg không được tách và T1 chỉ còn 60 kg, **When** điều phối chọn T1, **Then** không được chốt xuất nhóm; yêu cầu phương án đủ năng lực.
   - **Given** H đã nhận bốn kiện nhưng C chưa nhận và chuyến bị hủy, **When** ghi nhận sự cố, **Then** giữ nơi nhận giữ là H, giữ lịch sử O → H và đánh dấu chặng H → D chờ phương án; không tự ghi đã xuất H hay đã nhận D.
   - **Given** phương án thay thế chưa xác minh chuyến, năng lực và ca nhận, **When** yêu cầu cập nhật lời hứa dịch vụ, **Then** hiển thị chờ điều phối xác nhận và người xử lý; không tự cam kết nhận trước 18:00. Khi kết nối trở lại, bản ghi bù phải nối sự cố gốc, không tạo thêm lần xuất.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “qua nhiều đối tác” không phải lựa chọn loại trừ với “đi thẳng” hoặc “qua trung tâm”?
2. Một xe ghé điểm nghỉ kỹ thuật có đủ căn cứ gọi kiện là “đã qua trung tâm chia chọn” không? Cần quan sát gì?
3. Vì sao một mã vận đơn do đối tác cấp không được tự làm tăng số kiện hoặc tổng COD?
4. Cùng một khóa sự kiện nhưng hai nội dung có số tiền khác nhau cần xử lý thế nào, và tại sao không lấy bản nhận sau cùng?
5. Khi nào sự kiện nhận giữ đến muộn vẫn hữu ích dù kiện đã có POD hợp lệ?
6. Xác nhận nhận đủ tại điểm D chứng minh điều gì về chặng, và chưa chứng minh điều gì về giao cuối cùng hoặc tiền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đó là hai trục khác nhau: đường đi vật lý và tổ chức thực hiện. Nhà thầu có thể chạy thẳng O → D hoặc chạy một chặng qua H; gộp hai trục sẽ bỏ sót các cấu hình thực tế.
2. Không. Cần chứng cứ kiện được nhận, tháo ghép hoặc phân hướng tại điểm đó; xe dừng không chứng minh hàng đã qua công đoạn chia chọn.
3. Mã mới chỉ là cách đối tác tham chiếu phạm vi hàng. Phải nối nó về kiện gốc và phần tiền đã phân bổ; nếu đếm mã như hàng mới thì cùng kiện hoặc nghĩa vụ thu bị nhân đôi.
4. Ghi trường hợp xung đột, giữ các bản và yêu cầu chủ thể có thẩm quyền xác minh. Cùng khóa nhưng số tiền khác không phải bản gửi lại giống hệt; thứ tự máy chủ nhận không chứng minh bản nào đúng.
5. Khi nó nối được đúng kiện, đúng bàn giao và không mâu thuẫn với kết quả đã xác minh. Nó có thể lấp khoảng trống chuỗi nhận giữ, nhưng chỉ bổ sung lịch sử chứ không tự hạ trạng thái đã giao về tại kho.
6. Nó chứng minh bên nhận ở D đã chấp nhận phạm vi hàng theo quy tắc bàn giao và có thể đóng chặng tương ứng. Nó không chứng minh khách đã nhận, COD đã thu/nộp hay tiền đã chuyển cho chủ hàng vì đó là những phần việc cần bằng chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Tuyến nêu rõ cặp điểm đang xét và tách đường đi vật lý khỏi đơn vị thực hiện.
- [ ] Từng kiện nối được với đơn hàng, vận đơn và lần giao; mã đối tác không tạo bản đếm hàng mới.
- [ ] Chuyến được chọn có căn cứ về loại hàng, năng lực, mốc chốt và khả năng nhận ở đích.
- [ ] Mỗi bàn giao có danh sách dự kiến, kết quả nhận thực tế và bên xác nhận riêng.
- [ ] Kiện thiếu hoặc bị từ chối có nơi nhận giữ được xác nhận và người xử lý tiếp.
- [ ] Quyết định đổi luồng gắn đúng kiện, quyền duyệt, phiên bản và thời điểm hiệu lực; không sửa lịch sử thực đi.
- [ ] Thông điệp đối tác được diễn giải theo ngữ nghĩa, phạm vi chặng và bằng chứng, không theo nhãn trạng thái đơn lẻ.
- [ ] Bản gửi lại trùng không tăng lần giao, POD hoặc khoản thu; bản cùng khóa nhưng khác nội dung được tra soát.
- [ ] Dữ liệu đến muộn hoặc ngoại tuyến được bổ sung có dấu vết, không làm lùi kết quả đã được chứng minh.
- [ ] Kết quả chặng, giao khách, COD chưa thu, thực thu và thiếu nộp được tách, tính đúng và giao rõ đầu mối còn mở.

## 11. Ghi nhớ

Đường đi qua ít hay nhiều điểm không thay thế được chuỗi bằng chứng. Hãy mô tả tuyến ở cấp đủ chi tiết để biết kiện nào đi chặng nào, ai nhận giữ và khi nào phương án được thay đổi. Đi thẳng cần kiểm soát bàn giao; qua trung tâm cần truy vết chia chọn và tháo ghép; nhiều đối tác cần nối được mã, ngữ nghĩa và quyền xử lý ngoại lệ.

Khi đóng một phần việc, luôn hỏi **đã xong chặng vận chuyển, đã giao người nhận hay đã xong tiền thu hộ?** Ba kết luận này có thể xảy ra ở ba thời điểm khác nhau. Giữ chúng riêng giúp xử lý đúng giao một phần, dữ liệu trùng, sự kiện sai thứ tự và kết quả đối soát chưa khớp.

## Tài liệu tham khảo

- [GS1 — Core Business Vocabulary: Business Step](https://ref.gs1.org/cbv/BizStep): tra cứu ý nghĩa các bước như shipping, receiving và transporting khi thống nhất từ vựng sự kiện giữa các bên; không suy trách nhiệm pháp lý từ một mã bước.
- [UNECE — Integrated Track and Trace for Multi-Modal Transportation, Business Requirements Specifications](https://unece.org/trade/documents/2022/09/business-requirements-specifications-brs-integrated-track-and-trace-multi): tham khảo mô hình theo dõi xuyên nhiều đơn vị hàng, tài sản và bên tham gia; bài học sử dụng tình huống riêng, không sao chép schema chuẩn.
- [UNECE — White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/trade/documents/2023/10/white-paper-integrated-track-and-trace-multimodal-transportation): tra cứu bối cảnh chia sẻ thông tin theo dõi trong chuỗi vận chuyển có nhiều tổ chức và phương thức.
