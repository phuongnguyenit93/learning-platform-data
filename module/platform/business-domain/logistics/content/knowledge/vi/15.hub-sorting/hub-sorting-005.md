# Phát hiện kiện vào sai trung tâm và xác định hướng chuyển lại

> **Trọng tâm bài học:** Phát hiện và xử lý kiện vào sai hub bằng cách đối chiếu hiện diện vật lý, tuyến còn hiệu lực và bằng chứng bàn giao, thay vì chỉ so sánh tên hub trên màn hình. **Nguyên tắc cốt lõi:** Chỉ chuyển kiện theo phương án được phép và chỉ đóng ca khi điểm khôi phục đã nhận, đối soát đủ bằng chứng; duyệt tuyến không tự thay đổi bên giữ, trạng thái giao hàng hay COD.

## Mục tiêu học tập

- Phân biệt kiện thực sự vào sai hub với cảnh báo do dữ liệu sai, tuyến thay thế hợp lệ hoặc sự kiện chưa đồng bộ.
- Xác định bộ bằng chứng đủ để giữ kiện, xác nhận sai hub và xác lập bên đang giữ.
- So sánh các hướng chuyển hợp lệ theo hạn nhận chuyến, khả năng tiếp nhận và thời điểm khôi phục hành trình.
- Thiết kế quy tắc chuyển trạng thái ngoại lệ, trách nhiệm bàn giao và điều kiện đóng ca ở cấp kiện.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện đến sai thứ tự, mất kết nối, giao một phần và mâu thuẫn COD.

## Bối cảnh nghiệp vụ

Một kiện xuất hiện tại hub không có trong lộ trình dự kiến chưa chắc đã đi sai. Kiện có thể đang theo phương án trung chuyển thay thế đã được duyệt, địa chỉ đích vừa được xác minh lại, hoặc dữ liệu quét đến muộn hơn dữ liệu xuất kho. Ngược lại, hệ thống hiển thị đúng tuyến không có nghĩa kiện đang ở đúng nơi nếu nhân viên quét nhầm mã hoặc kiện thực tế bị dỡ nhầm xe.

Bài toán cần giải quyết là xác định **kiện nào đang ở đâu, hub đó có hợp lệ trong hành trình đang có hiệu lực hay không, ai đang giữ kiện và cần bàn giao tiếp cho ai**. Chỉ sau đó mới quyết định đưa kiện trở lại mạng lưới vận chuyển hợp lệ. “Chuyển lại” ở đây là điều chỉnh hướng vận chuyển, không đồng nghĩa với hoàn hàng về người gửi.

Các mã hub, thời gian và quy tắc trong bài là tình huống minh họa nội bộ, không phải chính sách chung của mọi doanh nghiệp logistics. Khi áp dụng, cần dùng danh mục tuyến, quyền phê duyệt và điều kiện khai thác của doanh nghiệp.

## 1. Đơn vị cần theo dõi là kiện, không phải toàn bộ đơn hàng

| Đối tượng | Ý nghĩa trong bài toán sai hub | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc giao nhận ở cấp nghiệp vụ; có thể phát sinh nhiều kiện | Đánh dấu cả đơn sai hub chỉ vì một kiện đi lạc |
| Kiện hàng | Đơn vị vật lý có mã nhận diện, được quét và bàn giao | Chỉ nhìn mã đơn, không xác định kiện đang được giữ |
| Vận đơn | Hồ sơ vận chuyển liên kết người gửi, người nhận, dịch vụ và các kiện theo mô hình doanh nghiệp | Mặc định mọi hệ thống đều có quan hệ một vận đơn bằng một kiện |
| Chặng vận chuyển | Lần di chuyển giữa hai điểm có kế hoạch và bằng chứng xuất, nhận | Đồng nhất hub kế hoạch với vị trí thực tế |
| Lần giao | Một lần thực hiện giao hàng cho người nhận theo quy tắc nghiệp vụ | Tăng số lần giao khi kiện chỉ bị chuyển nhầm giữa hai hub |
| Túi, bao hoặc đơn vị gom | Nhóm các kiện được niêm phong hoặc đóng chung để vận chuyển | Suy ra mọi kiện trong danh sách đều có mặt khi chỉ quét mã bao |

Doanh nghiệp cần công bố rõ quan hệ giữa mã vận đơn và mã kiện. Nếu nhãn kiện chỉ chứa mã vận đơn, hệ thống vẫn phải có cách nhận diện từng kiện hoặc chỉ rõ giới hạn của việc đối soát.

Ví dụ: đơn DH-71 gồm K-71A và K-71B. K-71A đã đến hub phát H-D; K-71B bị dỡ xuống H-C. Hồ sơ ngoại lệ phải gắn với K-71B. Nếu dịch vụ cho phép giao một phần, K-71A vẫn có thể tiếp tục theo quy tắc giao một phần. Không tự chuyển trạng thái toàn đơn thành “đã giao”, “hoàn hàng” hoặc “thất lạc” chỉ từ sự cố của K-71B.

## 2. Khi nào được coi là vào sai trung tâm?

### 2.1. Ba lớp thông tin phải tách riêng

1. **Đích nghiệp vụ:** khu vực giao hoặc điểm nhận cuối cùng đã được xác minh, tương ứng với phiên bản địa chỉ và dịch vụ đang có hiệu lực.
2. **Lộ trình hợp lệ:** các hub và chặng được phép sử dụng cho kiện đó, bao gồm điều chỉnh đã phê duyệt.
3. **Hiện diện thực tế:** hub hoặc bên đang giữ kiện, được hỗ trợ bởi quét nhận, kiểm đếm và chứng từ bàn giao.

Một hub có thể không nằm trên tuyến mặc định nhưng vẫn hợp lệ trong phương án thay thế. Ngược lại, một hub từng hợp lệ có thể không còn được phép nhận loại dịch vụ đó ở thời điểm xử lý mới.

Nên tách hai câu hỏi:

- **Tại thời điểm kiện được đưa vào chặng trước, quyết định điều hướng có phù hợp với dữ liệu lúc đó không?** Câu hỏi này phục vụ tìm nguyên nhân và trách nhiệm.
- **Từ nơi đang giữ kiện, hướng đi tiếp nào hiện được phép?** Câu hỏi này phục vụ khôi phục vận chuyển.

Không dùng thay đổi tuyến mới để kết luận ngược rằng nhân viên trước đó đã làm sai. Cũng không buộc kiện đi lại tuyến cũ nếu tuyến ấy hiện không còn khai thác.

### 2.2. Điều kiện xác nhận sai hub

Có thể thiết kế quy tắc xác nhận gồm đủ các điều kiện sau:

- Đã nhận diện duy nhất kiện và xác minh kiện thực sự có mặt tại hub đang xử lý.
- Hub hiện tại không phù hợp với lộ trình áp dụng cho kiện; không có điều chuyển được duyệt giải thích việc kiện đến đây.
- Địa chỉ, dịch vụ, nhãn và phiên bản tuyến đã được đối chiếu; không còn mâu thuẫn dữ liệu ngăn kết luận.
- Người có quyền đã xác nhận ngoại lệ theo mức độ rủi ro của doanh nghiệp.

Trước khi đủ điều kiện, nên dùng “nghi sai hub” hoặc “chờ xác minh”, không dùng kết luận chắc chắn. Cảnh báo tự động có thể đủ để chặn phân loại tiếp; không nhất thiết đủ để quy trách nhiệm.

### 2.3. Các tình huống dễ nhầm

| Quan sát | Khả năng nghiệp vụ | Hành động phù hợp |
|---|---|---|
| Quét nhận tại hub ngoài tuyến mặc định | Dỡ nhầm hoặc có điều hướng thay thế | Kiểm tra điều hướng được duyệt và bằng chứng nhận |
| Kiện ở đúng hub nhưng chưa có quét nhận | Thiếu sự kiện đầu vào | Bổ sung bằng chứng theo quy trình, không tạo hồ sơ chuyển lại vô lý |
| Hệ thống báo kiện ở hub cũ, nhân viên tìm thấy ở hub mới | Đồng bộ chậm hoặc bàn giao thiếu dữ liệu | Đối chiếu chặng, xe, bảng kê và vị trí thực tế |
| Nhãn cũ chỉ về H-B, hồ sơ địa chỉ mới chỉ về H-D | Đổi địa chỉ chưa hoàn tất cập nhật | Khóa điều hướng tự động cho đến khi có đích được xác nhận |
| Một mã kiện được quét ở hai hub gần như cùng lúc | Quét nhầm, sao chép nhãn hoặc sai đồng hồ thiết bị | Giữ kết luận ở mức mâu thuẫn; yêu cầu kiểm tra vật lý |
| Hub đến đúng nhưng cửa chia chọn sai | Sai làn hoặc sai cửa trong hub | Sửa phân loại nội bộ, không nhất thiết mở một chặng liên hub |
| Bao đã đến nhưng thiếu một kiện so với bảng kê | Thiếu hàng hoặc sai danh sách | Điều tra chênh lệch bàn giao, không suy diễn kiện thiếu đã vào sai hub |

## 3. Dữ liệu và bằng chứng tối thiểu

### 3.1. Hồ sơ kiện và kế hoạch vận chuyển

Mỗi quyết định cần truy được về:

- Mã kiện, mã vận đơn và mã đơn liên quan.
- Điểm giao đã xác minh; phiên bản địa chỉ, thời điểm hiệu lực và nguồn thay đổi.
- Loại dịch vụ, yêu cầu xử lý thông thường và giới hạn hub được phép tiếp nhận.
- Lộ trình dự kiến, phiên bản quy tắc định tuyến và quyết định điều hướng thay thế nếu có.
- Hub đang giữ kiện, vị trí lưu trong hub, chặng trước và bên bàn giao gần nhất có bằng chứng.
- Cam kết thời gian còn lại và trạng thái giao hoặc hoàn đang có hiệu lực.

Không suy ra địa chỉ mới từ ghi chú không được xác nhận. Nếu có lệnh hoàn hợp lệ, mục tiêu vận chuyển đã đổi; cần xử lý theo luồng hoàn, không tiếp tục chọn hub giao người nhận như trước.

### 3.2. Nhật ký quét mã

| Trường | Tác dụng nghiệp vụ |
|---|---|
| Mã sự kiện và nguồn phát sinh | Nhận diện lần quét để xử lý gửi lại mà không ghi nhận hai lần |
| Mã kiện hoặc mã đơn vị gom | Xác định quét trực tiếp từng kiện hay suy ra từ bao chứa |
| Loại quét | Phân biệt nhận đến, đưa vào khu giữ, phân loại, xuất bàn giao và nhận ở hub tiếp theo |
| Hub, cửa hoặc khu xử lý | Xác định phạm vi quan sát thực tế |
| Thời gian xảy ra và thời gian hệ thống nhận | Phân biệt nghiệp vụ diễn ra trước với bản tin đến trước |
| Nhân viên, thiết bị, phiên làm việc | Truy vết quét nhầm và kiểm tra dữ liệu từ thiết bị ngoại tuyến |
| Chặng, bảng kê, bao và xe liên quan | Ghép sự kiện với lần bàn giao cụ thể |
| Tham chiếu sửa sai hoặc hủy hiệu lực | Giữ lịch sử thay vì xóa dấu vết sự kiện cũ |

Thời gian trên thiết bị là bằng chứng cần kiểm tra, không phải chân lý duy nhất. Nếu đồng hồ lệch, phải kết hợp chuỗi bàn giao, số thứ tự sự kiện và xác nhận vật lý. Một bản tin nhận muộn không được tự làm kiện “quay về” hub cũ trên màn hình vận hành.

### 3.3. Chứng từ bàn giao và bằng chứng liên quan

Bảng kê xuất, bảng kê nhận, kết quả kiểm đếm, mã niêm phong và xác nhận hai bên giúp xác định ai đã nhận kiện. Quét mã bao chỉ được quy đổi thành nhận từng kiện theo chính sách kiểm soát của doanh nghiệp và tình trạng niêm phong. Nếu niêm phong hỏng hoặc nội dung bao lệch danh sách, phải mở ngoại lệ kiểm đếm trước khi khẳng định từng kiện có mặt.

Bằng chứng giao hàng cho người nhận không thay thế bằng chứng nhận tại hub. Nếu hồ sơ có bằng chứng đã giao nhưng kiện lại được tìm thấy trong kho, cần điều tra mâu thuẫn giao hàng, không tự kết luận là một ca sai hub thông thường. Tương tự, bảng kê COD dùng để đối soát nghĩa vụ tiền, không dùng để suy ra kiện đang ở hub nào.

## 4. Luồng xử lý từ phát hiện đến chuyển lại

```mermaid
flowchart TD
    A[Quét nhận hoặc phát hiện kiện tại hub] --> B{Hub có hợp lệ với hồ sơ hiện hành?}
    B -->|Có và không có mâu thuẫn| C[Tiếp tục chia chọn bình thường]
    B -->|Không hoặc chưa rõ| D[Giữ kiện tại khu ngoại lệ và ghi nhận nghi vấn]
    D --> E[Đối chiếu mã kiện, địa chỉ, tuyến và bàn giao]
    E --> F{Kết quả xác minh}
    F -->|Sai dữ liệu hoặc tuyến thay thế hợp lệ| G[Sửa bằng chứng hoặc xác nhận kế hoạch rồi giải phóng giữ]
    F -->|Chưa đủ bằng chứng| H[Tiếp tục giữ và giao người xử lý]
    F -->|Sai hub thực tế| I[Chọn hướng chuyển lại hợp lệ]
    I --> J[Phê duyệt và lập kế hoạch điều chuyển]
    J --> K[Quét xuất và bàn giao theo bảng kê]
    K --> L[Hub đích quét nhận và đối soát]
    L --> M{Đủ kiện và đúng đích được duyệt?}
    M -->|Có| N[Đóng xử lý sai hub và tiếp tục vận chuyển]
    M -->|Không| O[Giữ ngoại lệ đang mở để xử lý chênh lệch]
```

### 4.1. Phát hiện và giữ kiện

Khi quét nhận tạo cảnh báo nghi sai hub, hệ thống cần hiển thị tối thiểu: mã kiện, hub hiện tại, đích đang có hiệu lực, lý do cảnh báo và việc cần làm tiếp theo. Nhân viên đưa kiện vào khu ngoại lệ có vị trí cụ thể, không để lẫn vào cửa xuất đang chạy.

Nhận một kiện sai hub vẫn là một lần nhận vật lý. Không loại kiện khỏi số lượng thực nhận chỉ để báo cáo hub “đúng kế hoạch”. Báo cáo nên tách số nhận theo kế hoạch, nhận ngoài kế hoạch và chênh lệch chưa xác minh.

Nếu kiện chưa thực sự nhận vào quyền giữ của hub mà vẫn ở trên xe, cần ghi rõ điểm dừng và bên đang giữ. Một đề nghị chuyển xe không tự động tương đương với việc hub đã nhận kiện.

### 4.2. Xác minh

Người xử lý đối chiếu nhãn với hồ sơ, quét lại trực tiếp kiện nếu cần, kiểm tra bảng kê chặng trước và tìm điều hướng thay thế đã duyệt. Ảnh nhãn có thể hỗ trợ đối chiếu nhưng không thay thế mã kiện xác định được và xác nhận hiện diện theo quy trình.

Nếu phát hiện quét nhầm, phải tạo sự kiện sửa sai có lý do và tham chiếu sự kiện gốc. Không xóa nhật ký nhận cũ hoặc sửa trực tiếp thời gian để làm hành trình trông liền mạch.

### 4.3. Chọn và duyệt hướng chuyển

Bộ phận điều hành chọn phương án trong tập tuyến hợp lệ; hệ thống có thể đề xuất nhưng phải giải thích được căn cứ. Với kiện chưa đủ thông tin hoặc chưa có tuyến tiếp nhận, trạng thái phải là “chờ phương án”, không tự chọn hub gần nhất.

Quyền duyệt nên gắn với tác động: chuyển qua tuyến đang khai thác có thể theo quy tắc đã được ủy quyền; mở chặng ngoài kế hoạch hoặc phát sinh chi phí cần người có thẩm quyền. Không mặc định mọi thay đổi đều cần cùng một cấp duyệt, cũng không cho nhân viên bất kỳ sửa đích giao để hợp thức hóa sai tuyến.

### 4.4. Xuất và bàn giao

Quyết định điều chuyển chỉ là kế hoạch, chưa làm thay đổi bên đang giữ kiện. Trước khi xuất cần kiểm tra lại kiện đang ở vị trí giữ, kế hoạch còn hiệu lực, hub tiếp theo có thể nhận và bảng kê chứa đúng mã kiện.

Quét xuất phải gắn với chặng và bảng kê cụ thể. Sau bàn giao, trách nhiệm giữ kiện chuyển theo điểm xác nhận mà doanh nghiệp đã quy định, chẳng hạn chữ ký nhận của bên vận chuyển kèm kiểm đếm. Nếu hai bên chưa thống nhất số lượng, giữ phần chênh lệch ở trạng thái ngoại lệ thay vì báo giao đủ.

### 4.5. Nhận ở hub đích và đóng ca

Ca điều chỉnh chỉ đóng khi có bằng chứng kiện đã được hub tiếp theo trong phương án duyệt tiếp nhận và không còn chênh lệch liên quan. Nếu phương án có nhiều chặng, doanh nghiệp phải nêu rõ đóng ca tại điểm tiếp nhận khôi phục mạng lưới nào; các chặng còn lại vẫn được theo dõi bình thường.

Không đóng chỉ vì đã in nhãn, lập bảng kê, tải bản tin lên hoặc xe đã được lên lịch. Nếu kiện tiếp tục đến sai hub, liên kết sự cố mới với lịch sử cũ để phát hiện vòng lặp thay vì che mất sự cố trước.

## 5. Xác định hướng chuyển lại: không mặc định trả về hub trước

Câu hỏi đúng là: **từ vị trí thực tế hiện nay, cần đi qua hub nào để khôi phục hành trình hợp lệ với ít tổn thất vận hành nhất?**

### 5.1. Kiểm tra điều kiện bắt buộc trước khi so sánh

Một phương án chỉ được đem ra so sánh khi:

- Phù hợp với đích, dịch vụ và yêu cầu xử lý của kiện.
- Có chặng được phép khai thác từ nơi giữ kiện hoặc có phê duyệt mở chặng.
- Hub nhận phục vụ được hướng đi tiếp và còn khả năng tiếp nhận theo kế hoạch.
- Có thể đưa kiện đến điểm bàn giao trước giờ nhận hàng của chuyến được chọn, tính cả thời gian xử lý nội bộ.
- Không xung đột với lệnh giữ, lệnh hoàn hoặc điều tra đang chặn xuất.
- Có bằng chứng và chứng từ đủ để bên tiếp theo nhận đúng kiện.

Tuyến ngắn nhất trên bản đồ không nhất thiết là tuyến vận hành hợp lệ. Một chuyến xe có đi qua hub cũng không có nghĩa được phép xếp kiện lên chuyến đó.

### 5.2. So sánh các phương án hợp lệ

Ưu tiên so sánh thời điểm dự kiến khôi phục giao hàng, nguy cơ lỡ chuyến, số lần bàn giao bổ sung, chi phí xử lý và khả năng theo dõi. Thứ tự ưu tiên cần theo chính sách dịch vụ, không dùng một công thức điểm số ngầm mà điều hành không giải thích được.

| Phương án | Khi có thể phù hợp | Rủi ro cần kiểm tra |
|---|---|---|
| Chuyển thẳng tới hub đúng ở chặng sau | Có tuyến trực tiếp được phép, bỏ được một vòng quay lại | Hub đích không nhận được loại dịch vụ hoặc không còn chuyến phù hợp |
| Chuyển về hub phân luồng trước đó | Hub ấy là điểm duy nhất có tuyến phục vụ đích | Tăng thời gian và nguy cơ lặp lại quyết định sai cũ |
| Chuyển qua một hub thay thế được duyệt | Tuyến chính gián đoạn hoặc hub chính không tiếp nhận | Phiên bản tuyến, năng lực nhận và khả năng đối soát tại điểm thay thế |
| Tiếp tục giữ chờ xác minh hoặc chờ chuyến | Chưa có phương án hợp lệ hoặc kiện còn bị chặn | Không có người chịu trách nhiệm, quá hạn xử lý mà không được nhắc |

Hệ thống phải lưu phương án được chọn, phương án bị loại và lý do chính. Không nhất thiết lưu mọi tổ hợp tuyến có thể tồn tại; cần đủ bằng chứng để giải thích quyết định trong trường hợp cụ thể.

### 5.3. Ví dụ lựa chọn tuyến

K-71B có lộ trình được duyệt H-A → H-B → H-D. Hub H-D phục vụ địa chỉ người nhận. Do dỡ nhầm, kiện được xác nhận nhận tại H-C lúc 09:05 ngày minh họa. Không có thay đổi địa chỉ và không có lệnh hoàn.

Điều hành thu được hai phương án sau; thời gian đã bao gồm xử lý trung gian trong giả định bài học:

| Phương án | Điều kiện khai thác | Dự kiến kiện đến H-D |
|---|---|---|
| H-C → H-B → H-D | Tuyến đang mở, nhưng nối chuyến ở H-B chỉ còn vào ngày kế tiếp | 10:00 ngày kế tiếp |
| H-C → H-D | Chặng trực tiếp được phép cho dịch vụ này; chuyến 11:00 nhận hàng đến 10:15; H-D xác nhận tiếp nhận | 15:00 cùng ngày |

Kiện đã kiểm tra xong lúc 09:30 và có thể hoàn tất đưa vào khu xuất trước 10:15. Nếu không còn điều kiện chặn, chọn H-C → H-D giúp khôi phục sớm hơn. Không cần quay về H-B chỉ vì H-B là điểm từng xuất hiện trên kế hoạch.

Nếu xác minh kéo dài quá 10:15, phương án trực tiếp của chuyến 11:00 không còn khả thi. Phải tính lại theo chuyến còn nhận hàng, không giữ nguyên giờ đến 15:00 trên màn hình. Cam kết với người nhận cũng không được tự coi là đã đáp ứng chỉ vì tuyến mới nhanh hơn tuyến vòng.

## 6. Mô hình trạng thái và các bất biến nghiệp vụ

Nên tách trạng thái vận chuyển khỏi trạng thái xử lý ngoại lệ để tránh một nhãn “sai hub” che mất việc kiện vẫn đang nằm ở đâu.

Ví dụ, cùng một thời điểm có thể có:

- Trạng thái vận chuyển: đã nhận tại H-C.
- Trạng thái ngoại lệ: đã xác nhận sai hub, chờ duyệt hướng chuyển.
- Bên đang giữ: tổ nhận hàng H-C.
- Vị trí lưu: khu ngoại lệ C-03.
- Phương án dự kiến: H-C → H-D, chưa có bàn giao xuất.

### 6.1. Chuyển trạng thái ngoại lệ

| Từ | Sang | Điều kiện và bằng chứng |
|---|---|---|
| Chưa có ngoại lệ | Nghi sai hub | Có tín hiệu không khớp tuyến hoặc hiện diện; tạo hồ sơ liên kết kiện |
| Nghi sai hub | Không phải sai hub | Có điều hướng hợp lệ hoặc sự kiện được sửa sai có truy vết |
| Nghi sai hub | Đã xác nhận sai hub | Đã kiểm tra hiện diện, đích và tuyến; người có quyền xác nhận |
| Đã xác nhận sai hub | Đã duyệt hướng chuyển | Có hub tiếp theo, chặng hợp lệ, điều kiện nhận và người duyệt |
| Đã duyệt hướng chuyển | Đang điều chuyển | Có bằng chứng xuất bàn giao theo phương án còn hiệu lực |
| Đang điều chuyển | Đã khôi phục hành trình | Hub tiếp theo được duyệt nhận đúng kiện, đối soát không còn lệch |

“Chờ xác minh”, “chờ chuyến”, “chờ bên nhận” có thể là lý do chờ gắn với trạng thái chính. Không nên tạo chuyển trạng thái chỉ vì bản tin gửi lại. Hủy hoặc đổi phương án trước khi xuất phải lưu phiên bản mới; nếu đã xuất thì phải xử lý điều hướng chặng đang thực hiện, không sửa ngầm hub đích trên bảng kê đã bàn giao.

### 6.2. Các điều kiện luôn phải giữ đúng

1. Một kiện chỉ có một hồ sơ sai hub đang mở cho cùng sự cố; các tín hiệu bổ sung được gắn vào hồ sơ ấy.
2. Một kiện không được đồng thời có hai bên giữ đã được xác nhận cho cùng thời điểm nghiệp vụ. Mâu thuẫn phải được hiển thị, không chọn bản tin đến cuối cùng để che đi.
3. Hướng chuyển được duyệt không tự tạo sự kiện xuất, nhận hay giao hàng.
4. Quét trùng không tăng tồn vật lý, số lần nhận, số lần chuyển lại hoặc số lượng trên bảng kê.
5. Chuyển hub không làm tăng số lần giao người nhận và không tự phát sinh bằng chứng giao hàng.
6. Điều chỉnh tuyến không tự thay đổi số COD phải thu hoặc ghi nhận đã thu tiền.
7. Mỗi bàn giao phải truy được kiện, bên giao, bên nhận, chặng và bằng chứng liên quan.
8. Sự kiện cũ vẫn được giữ để điều tra kể cả khi đã bị sửa sai; dữ liệu tổng hợp phải biết sự kiện nào còn hiệu lực.

## 7. Xử lý quét trùng, sai thứ tự và mất kết nối

### Quét trùng

Cần phân biệt hai trường hợp:

- Thiết bị gửi lại cùng một sự kiện do chưa nhận được phản hồi: hệ thống ghi nhận một lần và trả lại kết quả tương ứng.
- Nhân viên quét lại cùng kiện ở thời điểm khác: đây có thể là quan sát mới nhưng không tự tạo thêm lần nhận hoặc một hồ sơ sai hub mới.

Khóa nhận diện sự kiện cần đủ để không nhầm bản tin gửi lại với quan sát mới. Chỉ dùng mã kiện và ngày quét có thể làm mất quét xuất hợp lệ trong cùng ngày. Khi hai sự kiện khác mã nhưng cùng biểu thị một lần nhận, cần quy tắc đối chiếu chặng và loại quét để không cộng tồn hai lần.

### Sự kiện đến sai thứ tự

Ví dụ, quét nhận tại H-C xảy ra 09:05 nhưng đến hệ thống lúc 10:00. Quét đưa vào khu giữ xảy ra 09:10 và đồng bộ lúc 09:12. Hệ thống không nên bác bỏ bằng chứng khu giữ chỉ vì thiếu bản tin nhận tại thời điểm đó, cũng không được coi 10:00 là giờ kiện thực sự đến hub.

Có thể giữ dữ liệu ở trạng thái chờ ghép sự kiện, cảnh báo thiếu tiền đề và bổ sung liên kết khi bản tin đến. Nếu bản tin nhận cũ đến sau khi đã có bàn giao xuất hợp lệ, lịch sử được hoàn thiện nhưng vị trí hiện hành không lùi về H-C. Nếu dữ liệu thực sự mâu thuẫn, chuyển sang xác minh thay vì tự dựng một chuỗi vận chuyển đẹp nhưng không có thật.

### Mất kết nối

Khi mất mạng, cách xử lý phải bảo đảm cả hiện diện vật lý và truy vết:

- Lưu lần quét tại thiết bị hoặc phiếu dự phòng theo quy trình được duyệt, có mã tham chiếu duy nhất.
- Đưa kiện nghi sai hub vào vị trí giữ được kiểm soát; không tiếp tục chia chọn tự động bằng tuyến lưu cũ khi chưa đủ căn cứ.
- Nếu cho phép bàn giao ngoại tuyến, phải có thẩm quyền, danh sách kiện và xác nhận hai bên; nếu không đáp ứng thì chờ kết nối hoặc chờ điều hành xử lý.
- Khi có mạng, gửi lại dữ liệu với thời gian xảy ra gốc và tham chiếu dự phòng, tránh sinh một lần nhận hoặc xuất mới.
- Nếu trong lúc ngoại tuyến đã có quyết định khác, hiển thị xung đột để điều hành giải quyết; không tự ghi đè quyết định mới.

Không thể chỉ dựa vào việc tải dữ liệu thành công để kết luận bàn giao đã được bên nhận chấp nhận.

## 8. Hồ sơ ngoại lệ và trách nhiệm giữa các bên

Một hồ sơ đủ dùng cho vận hành nên có các nhóm thông tin sau:

| Nhóm | Nội dung cần ghi |
|---|---|
| Nhận diện | Mã hồ sơ, kiện, vận đơn, đơn liên quan |
| Phát hiện | Hub, vị trí giữ, thời điểm xảy ra và ghi nhận, nguồn cảnh báo |
| Đối chiếu | Đích và tuyến theo phiên bản, hiện diện thực tế, bằng chứng bàn giao trước |
| Kết luận | Nghi vấn hoặc đã xác nhận; lý do; người xác nhận; sự kiện mâu thuẫn còn tồn tại |
| Hướng chuyển | Hub tiếp theo, chặng, chuyến, hạn nhận hàng, phiên bản phương án, người duyệt |
| Thực hiện | Bảng kê, quét xuất, bên giữ tiếp theo, quét nhận và chênh lệch |
| Theo dõi | Người phụ trách, hạn xử lý, ảnh hưởng dự kiến tới giao hàng, lần nhắc hoặc chuyển cấp |
| Kết thúc | Điều kiện đóng đã đạt, thời điểm, bằng chứng và liên kết sự cố tiếp nối nếu có |

Nhân viên nhận hàng chịu trách nhiệm ghi nhận đúng kiện và vị trí giữ. Điều hành xác minh tuyến, chọn phương án và xin duyệt khi vượt quyền. Bộ phận xuất chịu trách nhiệm xếp đúng kiện theo phương án còn hiệu lực. Bên vận chuyển và hub nhận xác nhận phần bàn giao thuộc phạm vi của mình.

Cần tách **bên đang giữ**, **người đang xử lý hồ sơ** và **bên gây ra sai lệch**. Ba vai trò này có thể khác nhau. Không để tranh luận trách nhiệm nguyên nhân ngăn việc giữ an toàn và khôi phục hành trình. Kết luận nguyên nhân nên dựa trên chứng từ: dỡ nhầm, chia nhầm cửa, nhãn không còn hiệu lực, cấu hình tuyến sai, thao tác nhận sai hoặc chưa đủ bằng chứng.

Nếu chuyển hub ảnh hưởng thời gian giao, hệ thống cập nhật dự báo và tạo đầu việc chăm sóc khách hàng theo chính sách. Không tự hứa một giờ giao mới chưa được mạng lưới xác nhận.

### COD và giao một phần

Trong ví dụ DH-71, việc K-71B bị chuyển nhầm không tự cho phép dồn toàn bộ COD của đơn sang K-71A. Nếu doanh nghiệp cho giao một phần, quy tắc phân bổ và thu COD phải tồn tại riêng và được áp dụng đúng cho phần giao. Nếu không có quy tắc, cần giữ quyết định giao hoặc thu tiền để người có thẩm quyền giải quyết.

Nếu bảng kê COD đã ghi tiền thu nhưng hồ sơ vận chuyển vẫn đang điều chuyển giữa hub, đó là mâu thuẫn cần đối soát với chứng từ tiền và bằng chứng giao hàng. Không sửa số tiền về không chỉ để khớp trạng thái kiện. Phí vận chuyển phát sinh do sửa tuyến cũng không tự trở thành tiền người nhận phải trả.

## 9. Sản phẩm mẫu: hồ sơ khôi phục hành trình cho K-71B

### 9.1. Bối cảnh và dữ kiện đầu vào

Đơn DH-71 gồm hai kiện K-71A và K-71B. Doanh nghiệp dùng mã kiện riêng; cả hai liên kết với cùng hồ sơ vận đơn VD-71. Lộ trình ban đầu là H-A → H-B → H-D. Không có thay đổi địa chỉ hoặc lệnh hoàn. H-D phục vụ địa chỉ người nhận.

- K-71A đã được H-D nhận đủ bằng chứng lúc 08:30.
- K-71B được nhân viên H-C kiểm tra trực tiếp lúc 09:05 và cất ở khu C-03. Bảng kê xe đến H-C có mã K-71B, nhưng không có điều hướng thay thế đã duyệt.
- Quét nhận K-71B phát sinh ngoại tuyến lúc 09:05, mã sự kiện SC-501; hệ thống nhận bản tin lúc 09:40 và nhận lại cùng SC-501 lúc 09:41.
- Quét đưa vào khu C-03 lúc 09:10 đã đồng bộ lên hệ thống lúc 09:12.
- Lúc 09:30, điều hành xác minh xong và xác nhận K-71B vào sai hub.
- Tuyến trực tiếp H-C → H-D được phép; chuyến 11:00 chốt nhận kiện lúc 10:15 và dự kiến đến H-D lúc 15:00. Có thể chuẩn bị kiện xong trước 10:15. Tuyến vòng qua H-B dự kiến đến H-D lúc 10:00 ngày kế tiếp.
- Lúc 09:45, phương án trực tiếp được duyệt. K-71B được quét xuất và bên vận chuyển ký nhận theo bảng kê BK-204 lúc 10:05.
- Tới 15:00 chưa có quét nhận từ H-D. Lúc 15:20 H-D quét nhận đúng K-71B, đối chiếu BK-204 không còn chênh lệch.
- Chưa có lần giao người nhận hoặc bằng chứng thu COD của hai kiện trong tình huống này. Không giả định đã có chính sách giao một phần.

Năm quyết định nghiệp vụ cần thể hiện trong hồ sơ mẫu:

1. Đối tượng nào cần mở hồ sơ sai hub, và bằng chứng nào đủ để xác nhận?
2. Khi SC-501 đồng bộ hai lần, tồn tại H-C và số ca sai hub thay đổi ra sao?
3. Hướng chuyển nào phù hợp? Mốc nào là duyệt kế hoạch, mốc nào là bàn giao vật lý?
4. Có được đóng hồ sơ lúc 15:00 không? Khi nào đủ điều kiện đóng?
5. Những trạng thái nào của K-71A, đơn hàng, lần giao và COD không được tự suy ra?

### 9.2. Sản phẩm đầu ra hoàn chỉnh

1. Mở hồ sơ cho K-71B, không gắn ngoại lệ sai hub cho K-71A. Bằng chứng gồm kiểm tra trực tiếp tại H-C, vị trí C-03, bảng kê xe đến, đối chiếu lộ trình và xác nhận không có điều hướng thay thế. SC-501 đến muộn bổ sung lịch sử; thời điểm hệ thống nhận bản tin không phải thời điểm vật lý nhận kiện.
2. Hai bản tin có cùng SC-501 chỉ ghi nhận một sự kiện nhận. Không cộng thêm kiện tồn, không tăng số ca và không làm trạng thái quay lại trước bước xác minh. Quét giữ C-03 được liên kết với lần nhận đã bổ sung.
3. Chọn H-C → H-D vì có tuyến hợp lệ, đủ thời gian chốt nhận và đến sớm hơn phương án vòng. 09:45 là duyệt kế hoạch; 10:05 mới là bàn giao cho bên vận chuyển theo dữ kiện.
4. 15:00 mới là thời gian dự kiến, chưa đủ bằng chứng đóng. 15:20 có quét nhận đúng kiện và đối soát đủ tại hub được duyệt nên có thể đóng ca khôi phục hành trình, không phải đóng toàn bộ nghĩa vụ giao hàng.
5. K-71A vẫn là đã đến hub H-D, không phải đã giao. Không tự cho phép giao một phần, không kết luận đơn đã giao đủ, không tăng số lần giao và không ghi nhận COD đã thu. Tình trạng của K-71B không xóa bằng chứng nhận hợp lệ của K-71A.

Hồ sơ minh họa dưới đây dùng mã XL-71B và phương án PA-71B-v1 do bài học đặt thêm, không phải mã chứng từ nguồn. Các mốc đều thuộc cùng ngày minh họa.

| Mốc | Bằng chứng / quyết định được lưu | Trạng thái ngoại lệ và bên giữ có hiệu lực |
|---|---|---|
| 09:05 | Kiểm tra trực tiếp K-71B tại H-C, bảng kê xe đến, SC-501 ngoại tuyến; ghi vị trí C-03 khi cất giữ | Mở XL-71B ở mức nghi sai hub; H-C giữ theo bằng chứng thực nhận, không chờ bản tin tải lên mới ghi nhận vật lý |
| 09:10–09:12 | Quét đưa vào C-03; hệ thống nhận trước SC-501 | Lưu quan sát khu giữ, cảnh báo thiếu bản tin nhận để ghép sau; không nhân đôi kiện |
| 09:30 | Điều hành xác nhận sai hub: đích H-D, tuyến H-A → H-B → H-D, không có điều hướng thay thế | Đã xác nhận sai hub; H-C vẫn giữ; người phụ trách hồ sơ là điều hành |
| 09:40–09:41 | SC-501 được nhận và gửi lại cùng mã; ghép vào chuỗi sự kiện của XL-71B | Một sự kiện nhận có hiệu lực; không lùi kết luận về nghi sai hub |
| 09:45 | Duyệt PA-71B-v1: H-C → H-D, chuyến 11:00, chốt nhận 10:15, dự kiến đến 15:00; H-D tiếp nhận được | Đã duyệt hướng chuyển; vị trí giữ và trách nhiệm của H-C chưa đổi |
| 10:05 | Quét xuất K-71B, ký nhận của bên vận chuyển trên BK-204, tham chiếu PA-71B-v1 | Đang điều chuyển; bên vận chuyển giữ theo điểm bàn giao đã quy định |
| 15:00 | Chỉ có thời gian dự kiến, chưa có nhận của H-D | Chưa đóng XL-71B; theo dõi thiếu xác nhận nhận, không tạo quét thay bên nhận |
| 15:20 | H-D quét đúng K-71B, đối chiếu BK-204 hết chênh lệch | Đã khôi phục hành trình; H-D giữ; đóng XL-71B bằng tham chiếu nhận và kết quả đối soát |

Hồ sơ lưu thêm lý do loại phương án H-C → H-B → H-D: đến 10:00 ngày kế tiếp, chậm hơn phương án trực tiếp còn kịp chuyến. Khi đóng XL-71B, kết quả tổng hợp là hai kiện đã đến H-D, **chưa có bằng chứng giao người nhận, chưa có lần giao phát sinh từ việc chuyển hub, chưa ghi nhận tiền COD đã thu**. Không suy ra được phép giao một phần từ việc K-71A đến trước.

### 9.3. Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Tách hồ sơ XL-71B khỏi toàn đơn:** chỉ K-71B cần sửa hành trình, còn K-71A có bằng chứng đến đúng hub. Cách tách này giữ được vận hành của phần không lỗi nhưng không tự cho phép giao một phần.
2. **Tách thời điểm xảy ra và thời điểm nhận dữ liệu:** dùng 09:05 để dựng lịch sử vật lý, dùng 09:40 để giải thích độ trễ đồng bộ. Vì vậy SC-501 không làm kiện xuất hiện thêm hoặc quay lại trạng thái cũ.
3. **Tách duyệt tuyến khỏi bàn giao:** mốc 09:45 chỉ xác lập kế hoạch, mốc 10:05 mới có ký nhận chuyển bên giữ. Nhờ đó điều hành không mất dấu kiện trong khoảng chờ xuất.
4. **Đóng theo nhận thực tế, không theo dự kiến:** 15:20 có quét và đối soát mới đủ đóng, còn 15:00 chỉ là mốc theo dõi. Ca khôi phục hành trình kết thúc nhưng nghĩa vụ giao và thu tiền vẫn theo luồng riêng.

**Nhánh biên độc lập:** nếu xác minh kéo dài và kiện chỉ sẵn sàng lúc 10:20, bỏ giả định sẵn sàng trước 10:15 của nhánh chính. Chuyến trực tiếp 11:00 không còn được dùng; XL-71B ở trạng thái đã xác nhận sai hub, lý do chờ phương án, H-C tiếp tục giữ tại vị trí kiểm soát. Điều hành tìm chuyến trực tiếp khác hoặc duyệt tuyến qua H-B theo thông tin còn hiệu lực, cập nhật dự báo rồi mới cho xuất. Không chuyển sang bên vận chuyển trên màn hình khi chưa có bàn giao thực tế và không tiếp tục hứa giờ đến 15:00 của chuyến đã lỡ.

## 10. Tiêu chí nghiệm thu cho chức năng xử lý sai hub

Các tiêu chí dưới đây dùng giả định chỉ được xuất theo phương án hợp lệ và đóng ca khi hub tiếp theo được duyệt đã nhận, đối soát đủ kiện. Nếu doanh nghiệp chọn điểm đóng khác, cần nêu rõ và kiểm thử theo cùng một định nghĩa.

| Ca | Dữ kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| Nhận tại hub ngoài tuyến | Kiện được quét nhận trực tiếp tại H-C, không tìm thấy điều hướng hợp lệ | Có cảnh báo, hồ sơ nghi sai hub và vị trí giữ; vẫn ghi nhận thực nhận tại H-C |
| Hub thay thế hợp lệ | H-C không nằm trên tuyến mặc định nhưng có điều chuyển còn hiệu lực cho kiện | Không kết luận sai hub chỉ vì lệch tuyến mặc định; lưu căn cứ cho phép tiếp tục |
| Chưa rõ đích | Nhãn và địa chỉ xác minh chưa khớp | Giữ chờ xác minh, không tự xuất về hub ghi trên nhãn cũ |
| Gửi lại cùng sự kiện | SC-501 được truyền hai lần | Một lần nhận có hiệu lực, một hồ sơ cho sự cố, không tăng tồn hoặc số lượng bảng kê |
| Quét lại khác sự kiện | Hai lần quét cùng kiện xác nhận cùng lần nhận ở H-C | Lưu quan sát theo quy tắc nhưng không tạo thêm một kiện tồn |
| Bản tin đến muộn | Quét nhận đến sau khi đã có quét giữ hoặc bàn giao xuất hợp lệ | Hoàn thiện lịch sử, không lùi bên giữ hiện hành về một trạng thái cũ |
| Mất mạng khi giữ kiện | Thiết bị lưu quét ngoại tuyến rồi đồng bộ lại | Giữ thời gian xảy ra gốc, ghép cùng hồ sơ, không sinh lại bước nhận |
| Hai quyết định đồng thời | Hai điều hành cùng duyệt hai hướng khác nhau | Chỉ một phiên bản còn hiệu lực để xuất; người duyệt sau thấy xung đột và phải xử lý |
| Bỏ lỡ giờ nhận chuyến | Đã duyệt trực tiếp nhưng đến khu xuất sau giờ chốt | Chặn dùng chuyến không còn nhận, tính lại phương án và thời gian dự kiến |
| Đổi phương án sau bàn giao | Kiện đã nằm trên BK-204 có xác nhận nhận của bên vận chuyển | Không sửa ngầm đích của bản đã bàn giao; phát sinh xử lý điều hướng có truy vết |
| Nhận không đủ bằng chứng | Có kế hoạch đến 15:00 nhưng chưa có nhận thực tế | Ngoại lệ chưa đóng; theo dõi quá hạn theo quy tắc, không giả lập quét nhận |
| Đơn nhiều kiện | K-71A đến đúng hub, K-71B sai hub | Ngoại lệ ở cấp K-71B; tổng hợp đơn phản ánh chưa đủ kiện, không tự thay đổi giao hoặc COD |
| Mâu thuẫn hai vị trí | Hai hub cùng khẳng định đang giữ một mã kiện | Hiện cảnh báo và yêu cầu kiểm tra; không tùy tiện chọn vị trí theo bản tin đến cuối |
| Chênh lệch COD | Có bản ghi thu tiền nhưng chưa có bằng chứng giao tương ứng | Giữ dấu vết và mở đối soát theo quy trình tiền; không tự điều chỉnh số phải thu |

Với mỗi ca, kiểm tra cả màn hình vận hành, lịch sử sự kiện, tồn kiện có hiệu lực và bảng kê liên quan. Một thông báo “thành công” nhưng tồn hoặc trách nhiệm giữ bị sai vẫn là chưa đạt.

## 11. Theo dõi hiệu quả và điều cần chốt với vận hành

Một bộ chỉ số hữu ích gồm:

- Tỷ lệ kiện xác nhận sai hub trên tổng kiện thực nhận trong cùng phạm vi báo cáo. Nêu rõ tính theo lần nhận hay theo kiện duy nhất, tránh đếm hai lần vì quét lại.
- Thời gian từ phát hiện đến xác minh; từ xác minh đến duyệt; từ duyệt đến xuất; từ xuất đến nhận khôi phục.
- Số kiện chờ phương án, chờ chuyến hoặc quá hạn xác minh, gắn với người phụ trách.
- Số ca phải đổi hướng lần nữa, số lần bàn giao bổ sung và ảnh hưởng dự kiến hoặc thực tế đến cam kết giao.
- Tỷ lệ cảnh báo không phải sai hub sau xác minh, phục vụ điều chỉnh chất lượng dữ liệu và quy tắc cảnh báo.

Không dùng tổng số cảnh báo thay cho tổng số kiện đi sai, không đánh giá hub chỉ bằng nơi phát hiện và không coi đóng ca nhanh là tốt nếu chưa có nhận đủ bằng chứng.

Trước khi đưa yêu cầu vào triển khai, cần chốt với vận hành: bằng chứng nhận nào có giá trị; quyền duyệt từng loại chuyển tuyến; danh mục tuyến thay thế; quy tắc nhận theo bao; điểm chuyển trách nhiệm; cách làm khi ngoại tuyến; hạn xử lý và chuyển cấp; điều kiện đóng ca; quan hệ với giao một phần, hoàn hàng và đối soát COD.

**Điểm cốt lõi:** xử lý kiện vào sai trung tâm không phải sửa một trường “hub đích”. Đó là khôi phục một hành trình có căn cứ, giữ đúng vị trí và trách nhiệm của từng kiện, rồi chứng minh bằng lần bàn giao tiếp theo rằng kiện đã quay lại mạng lưới hợp lệ.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Thấy H-C khác tuyến mặc định là kết luận ngay sai hub | Bỏ sót phương án thay thế còn hiệu lực, giữ nhầm kiện và lỡ chuyến | Sai: so tên hub với tuyến gốc → Đúng: đối chiếu phiên bản tuyến, quyết định thay thế và hiện diện vật lý trước khi xác nhận; có thể giữ ở mức nghi vấn trong lúc kiểm tra |
| 2 | K-71B sai hub nên gắn trạng thái sai hub cho cả DH-71 | Dùng đơn thay cho đơn vị vật lý, làm mất tiến độ hợp lệ của K-71A và sai tổng hợp giao một phần | Gắn ngoại lệ vào K-71B; tổng hợp đơn theo từng kiện và chỉ áp dụng giao một phần khi có chính sách cho phép |
| 3 | Duyệt H-C → H-D xong là hiển thị H-D đang giữ | Nhầm kế hoạch với thực hiện, làm sai tồn và trách nhiệm khi kiện vẫn ở C-03 | Lưu riêng phương án, trạng thái ngoại lệ, vị trí và bên giữ; chỉ chuyển bên giữ khi có bằng chứng bàn giao đạt quy tắc |
| 4 | SC-501 gửi hai lần làm tăng hai kiện tồn | Đếm bản tin thay vì sự kiện và nhận vật lý, khiến báo cáo tồn và số ca sai hub tăng giả | Nhận diện bản gửi lại theo mã sự kiện và nguồn; trả kết quả cũ, không tạo lần nhận hoặc hồ sơ mới; với quét khác mã phải đối chiếu cùng chặng |
| 5 | Bản tin nhận 09:05 đến sau quét xuất khiến kiện quay lại H-C | Dùng thứ tự hệ thống nhận dữ liệu làm thứ tự hành trình, gây chỉ đạo tìm hoặc xuất kiện không còn ở kho | Ghép thời gian xảy ra với chặng, bảng kê và bằng chứng; bổ sung lịch sử, giữ bên giữ hiện hành nếu bàn giao xuất đã hợp lệ; mâu thuẫn thì chuyển xác minh |
| 6 | Luôn chuyển về hub trước hoặc chọn chuyến đã quá giờ chốt | Dùng tuyến cũ như luật bất biến, bỏ qua khả năng tiếp nhận và hạn chuẩn bị, tạo vòng vận chuyển hoặc lỡ chuyến | Lọc tuyến hợp lệ trước rồi so sánh; kiểm tra lại hạn nhận khi xuất, hết hạn thì chặn chuyến cũ và duyệt phương án còn khả thi |
| 7 | Xe dự kiến đến 15:00 nên tự đóng ca, hoặc COD có tiền nên coi đã giao | Đánh đồng dự báo, giao hàng và chứng từ tiền, che chênh lệch vật lý hoặc lệch tiền | Đóng theo quét nhận và đối soát của hub được duyệt; mâu thuẫn COD mở đối soát riêng, giữ bằng chứng và không sửa số tiền để ép khớp |

## Bài thực hành

Các bài sau là **bốn tình huống độc lập**; mã, mốc và quyết định chỉ có hiệu lực trong từng bài. Chỉ xét hàng thông thường, không có hạn chế đặc biệt ngoài dữ kiện đã nêu.

1. **Phân loại cảnh báo và hiện diện.** Kiện K-81 có tuyến gốc H-A → H-B → H-D. H-C đã nhận trực tiếp, kiểm đếm đủ và ký bảng kê nhận lúc 08:10; quyết định thay thế PA-81 còn hiệu lực cho phép H-A → H-C → H-D, đích và dịch vụ không đổi. Cùng thời điểm, bảng kê một bao niêm phong hỏng ghi K-82 nhưng chưa tìm thấy hoặc quét trực tiếp K-82; quy trình yêu cầu kiểm đếm từng kiện khi niêm phong hỏng. Đầu ra: lập bảng cho hai mã gồm kết luận về hiện diện, có đủ cơ sở xác nhận sai hub không và hành động tiếp theo; không gán bên giữ có xác nhận cho kiện thiếu bằng chứng.
2. **Chọn hướng chuyển có hạn nhận.** K-91 được xác nhận sai hub tại H-X, sẵn sàng ở khu xuất lúc 10:05, cần 15 phút đưa tới điểm bàn giao. Phương án A đi thẳng H-X → H-D được phép, chốt nhận 10:15, đến 14:00 cùng ngày. Phương án B qua H-Y được phép, chốt nhận 10:45, đến H-D lúc 18:00 cùng ngày. Phương án C về hub trước H-B được phép, chốt nhận 11:00, đến H-D lúc 09:00 ngày kế tiếp. Các bên nhận đều còn năng lực và không có lệnh chặn; chính sách ưu tiên đến H-D sớm nhất trong các phương án khả thi. Đầu ra: tính thời gian đến điểm bàn giao, chọn phương án, nêu lý do loại hai phương án còn lại và kiểm tra cuối trước khi xuất.
3. **Dựng lại lịch sử khi đồng bộ muộn.** K-101 thực nhận tại H-X lúc 08:00, SC-801 được ghi ngoại tuyến; lúc 08:05 quét đưa vào X-02 đã đồng bộ. Lúc 08:20 điều hành xác nhận sai hub, 08:30 duyệt H-X → H-D, 08:45 bên vận chuyển ký nhận BK-801 và có quét xuất hợp lệ. SC-801 đến máy chủ lúc 09:00 rồi gửi lại cùng mã lúc 09:01; H-D chưa gửi nhận. Mọi thời gian xảy ra đã được đối chiếu bằng bảng kê, không có tranh chấp đồng hồ. Đầu ra: xếp chuỗi nghiệp vụ đúng, xác định bên giữ, trạng thái ngoại lệ tại 09:01, số lần nhận có hiệu lực tại H-X và viết hai tiêu chí Given–When–Then cho trùng, đến muộn.
4. **Thiết kế đóng ca và kiểm soát COD.** Đơn DH-111 có K-111A và K-111B, cùng VD-111. K-111A đã đến đúng H-D, chưa giao. K-111B sai hub, đã xuất H-C theo phương án được duyệt và BK-111. Lúc 14:00 chỉ có dự kiến đến H-D; 14:30 H-D xác nhận trực tiếp đúng K-111B nhưng vẫn còn dòng chênh lệch nhận liên quan đến K-111B trên BK-111 chưa được đối soát. Bảng kê COD lại ghi đã thu 300.000 đồng, trong khi chưa có bằng chứng giao hàng hoặc phiếu thu đối chiếu; dữ kiện chỉ là bản ghi cần xác minh, không phải xác nhận thực thu. Doanh nghiệp chưa chốt chính sách giao một phần hoặc phân bổ COD. Đầu ra: lập bảng trạng thái kiện, hồ sơ sai hub, đơn và COD tại 14:30; xác định người xử lý từng việc; viết bốn tiêu chí Given–When–Then về dự kiến đến, nhận còn lệch, đóng ca đủ chứng cứ và xử lý mâu thuẫn COD mà không sửa tiền hay cho phép giao một phần tùy tiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:**

   | Mã | Hiện diện và kết luận sai hub | Hành động |
   |---|---|---|
   | K-81 | H-C đã giữ có bằng chứng; không phải sai hub vì PA-81 còn hiệu lực cho đúng kiện và dịch vụ | Dẫn chiếu PA-81 để giải thích cảnh báo tuyến gốc, tiếp tục chia chọn theo phương án hợp lệ; nếu đã mở nghi vấn thì đóng với lý do không phải sai hub |
   | K-82 | Chưa xác nhận có mặt từng kiện; chưa đủ cơ sở kết luận K-82 vào sai hub | Mở chênh lệch nhận theo bao, kiểm đếm và đối chiếu bên giao; lưu H-C là nơi tiếp nhận bao, không tự ghi H-C đã nhận K-82 |

   Quyết định dựa trên hai loại bằng chứng riêng: PA-81 giải thích tính hợp lệ của tuyến, còn việc bao có tên K-82 không chứng minh kiện thiếu đang ở trong bao.

2. **Bài 2:** Kiện tới điểm bàn giao lúc **10:20 = 10:05 + 15 phút**. A không khả thi vì quá 10:15 dù dự kiến đến đích sớm nhất. B và C đều kịp chốt nhưng B đến H-D 18:00 cùng ngày, sớm hơn C 09:00 ngày kế tiếp, nên chọn **B: H-X → H-Y → H-D**. Trước xuất kiểm tra phương án B đã được duyệt đúng quyền, tuyến và khả năng nhận còn hiệu lực, kiện đúng mã đã sẵn sàng, không có lệnh chặn, bảng kê đúng và vẫn bàn giao kịp 10:45. Không so sánh A như một lựa chọn khả dụng vì ưu tiên tốc độ chỉ áp dụng sau khi lọc khả thi.

3. **Bài 3:** Chuỗi đúng là nhận 08:00 → giữ X-02 08:05 → xác nhận sai hub 08:20 → duyệt 08:30 → bàn giao xuất 08:45. Tại 09:01, bên vận chuyển đang giữ, ngoại lệ **đang điều chuyển**, H-X có **một lần nhận có hiệu lực** trong lịch sử chặng này và không còn kiện tồn thuộc quyền giữ H-X sau bàn giao. Không có nhận của H-D nên chưa đóng ca. Hai tiêu chí:
   - **Given** SC-801 đã được ghi nhận từ nguồn thiết bị, **When** cùng SC-801 được gửi lại lúc 09:01, **Then** trả kết quả của lần nhận cũ, không cộng tồn, không tăng số ca hay tạo thêm lần nhận. Cùng sự kiện không thể là hai lần nhận vật lý.
   - **Given** BK-801 có ký nhận và quét xuất 08:45 hợp lệ, **When** SC-801 xảy ra 08:00 đến lúc 09:00, **Then** bổ sung lịch sử trước quét giữ và xuất, giữ bên vận chuyển là bên giữ hiện hành. Thời gian nhận bản tin chỉ phản ánh đồng bộ muộn, không đảo bàn giao đã có bằng chứng.

4. **Bài 4:**

   | Thành phần lúc 14:30 | Kết quả được phép kết luận | Người / bộ phận xử lý |
   |---|---|---|
   | K-111A | Đã đến H-D, chưa có bằng chứng giao người nhận | Hub H-D quản lý kiện, bộ phận giao chỉ thực hiện theo chính sách được duyệt |
   | K-111B | H-D đã xác nhận nhận trực tiếp nên ghi nhận hiện diện và bên giữ tại H-D; không xóa nhận thật vì bảng kê còn lệch | Tổ nhận H-D giữ kiện, phối hợp bên vận chuyển đối chiếu BK-111 |
   | Hồ sơ sai hub | Chưa đóng; lưu đã có nhận ở hub đúng, lý do chờ đối soát chênh lệch và người phụ trách | Điều hành hồ sơ theo dõi tới khi BK-111 hết lệch hoặc có xử lý chênh lệch được duyệt theo quy trình |
   | DH-111 / lần giao | Hai kiện đã có bằng chứng đến H-D; chưa giao đủ hay giao một phần; chuyển hub không tạo lần giao | Điều hành dịch vụ chốt quy tắc giao một phần, không để nhân viên tự chọn |
   | COD | Có bản ghi 300.000 đồng chưa được xác minh; chưa đủ căn cứ kết luận thực thu, còn phải thu hay ghi giảm | Bộ phận đối soát COD phối hợp nguồn lập bảng kê, bên giao và chứng từ tiền |

   Bốn tiêu chí nghiệm thu:
   - **Given** mới có dự kiến đến 14:00, **When** tới mốc đó chưa có nhận thực tế, **Then** hồ sơ vẫn mở và tạo đầu việc kiểm tra thiếu nhận. Dự báo không chứng minh đã bàn giao.
   - **Given** H-D đã nhận trực tiếp K-111B lúc 14:30 nhưng BK-111 còn dòng lệch, **When** điều hành yêu cầu đóng, **Then** giữ hồ sơ mở với lý do chờ đối soát, đồng thời giữ bằng chứng H-D đang giữ. Không đánh đồng chưa đóng ca với chưa nhận vật lý.
   - **Given** đúng kiện đã được H-D nhận theo phương án được duyệt, chênh lệch liên quan đã được xử lý và đối soát theo quy trình, **When** người có quyền xác nhận hoàn tất, **Then** đóng ca kèm tham chiếu nhận và đối soát, không tự ghi đã giao người nhận. Hai nghĩa vụ có điều kiện hoàn tất khác nhau.
   - **Given** bản ghi COD 300.000 đồng không có bằng chứng giao hoặc phiếu thu đối chiếu, **When** phát hiện mâu thuẫn, **Then** mở đầu việc đối soát tiền, lưu nguyên bản ghi nguồn và không tự đổi số tiền, không chia COD sang K-111A, không tự cho phép giao một phần. Đóng ca sai hub sau khi đủ bằng chứng vận chuyển không tự giải quyết chênh lệch COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiện ngoài tuyến mặc định chưa chắc là kiện vào sai hub?
2. “Bên đang giữ”, “người xử lý hồ sơ” và “bên gây sai lệch” khác nhau ở điểm nào?
3. Vì sao không dùng mã kiện cộng ngày làm khóa duy nhất cho mọi sự kiện quét?
4. Điều gì xảy ra nếu lệnh hoàn hợp lệ xuất hiện sau khi chọn hướng chuyển nhưng trước khi xuất?
5. Bằng chứng giao hàng và bảng kê COD có thể thay thế quét nhận, đối soát tại hub không? Vì sao?
6. Tại sao số ca đóng nhanh chưa đủ để đánh giá việc xử lý sai hub tốt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Tuyến mặc định có thể đã được thay bằng phương án còn hiệu lực cho đúng kiện, dịch vụ và đích. Phải đối chiếu quyết định thay thế trước khi xác nhận sai hub, nếu không sẽ giữ nhầm kiện đi hợp lệ.
2. **Câu 2:** Bên giữ chịu trách nhiệm vật lý theo bàn giao; người xử lý hồ sơ theo dõi quyết định và đóng việc; bên gây sai lệch chỉ được kết luận theo điều tra nguyên nhân. Chẳng hạn hub phát hiện đang giữ kiện không vì thế là nơi đã chia nhầm; tách vai trò giúp tiếp tục khôi phục mà không chờ tranh luận quy lỗi.
3. **Câu 3:** Một kiện có nhiều lần quét hợp lệ trong ngày như nhận, đưa vào khu giữ và xuất. Khóa quá rộng sẽ bỏ mất sự kiện thật; cần mã sự kiện gắn nguồn để nhận bản gửi lại, rồi đối chiếu loại quét và chặng để tránh cộng nhận vật lý hai lần với các quan sát khác mã.
4. **Câu 4:** Chặn xuất theo phương án giao cũ, xác minh hiệu lực lệnh hoàn và chọn luồng, tuyến mới theo quyền duyệt. Bên giữ chưa đổi nếu chưa bàn giao, nhưng mục tiêu vận chuyển có thể đã đổi; không sửa ngầm phương án cũ để che lịch sử.
5. **Câu 5:** Không. Bằng chứng giao hàng hỗ trợ xác nhận giao người nhận, bảng kê COD hỗ trợ nghĩa vụ và dòng tiền; chúng không chứng minh kiện được hub cụ thể nhận tại một chặng. Nếu hai loại hồ sơ mâu thuẫn thì mở đối soát liên quan, không tự thay nhận hub bằng chứng từ tiền.
6. **Câu 6:** Đóng nhanh bằng dự kiến đến hoặc chỉ bằng quét xuất có thể che kiện chưa được bên tiếp theo nhận. Cần kiểm tra điều kiện đóng đủ bằng chứng, thời gian từng bước, kiện quá hạn, số lần đổi hướng lại và ảnh hưởng cam kết giao; thống nhất mẫu số theo kiện hoặc lần nhận để quét trùng không làm đẹp số liệu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ca liên kết đúng mã kiện, vận đơn và đơn; kiện cùng đơn không tự nhận ngoại lệ của nhau.
- [ ] Cảnh báo đối chiếu đích, phiên bản tuyến và điều hướng thay thế còn hiệu lực, không chỉ tuyến mặc định.
- [ ] Hiện diện từng kiện và bên giữ có bằng chứng phù hợp; bao hỏng niêm phong không được tự quy nhận đủ từng kiện.
- [ ] Kiện nghi sai hub có vị trí giữ, người phụ trách và hạn xử lý; chưa đủ bằng chứng thì không kết luận hoặc tự xuất.
- [ ] Từng phương án được lọc theo quyền khai thác, dịch vụ, khả năng hub nhận, lệnh chặn và thời gian chuẩn bị trước khi so sánh giờ đến.
- [ ] Phương án duyệt có phiên bản, người duyệt và lý do chọn; giờ chốt được kiểm tra lại khi xuất, lỡ chuyến thì không dùng dự báo cũ.
- [ ] Duyệt hướng chuyển không đổi bên giữ; chuyển trách nhiệm có mã kiện, chặng, bảng kê và xác nhận bàn giao đúng quy tắc.
- [ ] Gửi lại cùng sự kiện không tăng tồn hoặc số ca; quét khác mã cùng lần nhận được kiểm tra để không đếm hai lần.
- [ ] Sự kiện muộn hoàn thiện lịch sử, không lùi bên giữ hiện hành; mâu thuẫn thời gian hoặc hai vị trí được đưa về xác minh.
- [ ] Quy trình ngoại tuyến giữ mã tham chiếu và thời gian xảy ra gốc; thiếu thẩm quyền hoặc chứng từ thì chặn bàn giao thay vì tự hợp thức hóa.
- [ ] Đóng ca dựa trên nhận đúng điểm khôi phục được duyệt và đối soát hết chênh lệch liên quan; kế hoạch, quét xuất hay giờ dự kiến không đủ để đóng.
- [ ] Giao một phần, số lần giao, bằng chứng giao hàng và COD được xử lý theo quy tắc riêng; mâu thuẫn tiền giữ nguyên dấu vết và có đầu việc đối soát, không sửa tiền để ép khớp tuyến.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy xuất để phân biệt thời điểm xảy ra, thời điểm ghi nhận, đối tượng, địa điểm và bước nghiệp vụ khi dựng lại chuỗi nhận – giữ – xuất. Chuẩn dữ liệu không tự xác định quyền duyệt chuyển tuyến của doanh nghiệp.
2. [GS1 — Core Business Vocabulary (CBV), tra trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra từ vựng bước nghiệp vụ, tình trạng và vai trò bên nguồn, bên đích để thống nhất ý nghĩa sự kiện nhận, xuất và bàn giao giữa các bên; không gộp “đang điều chuyển” với “đã nhận”.
3. [GS1 — General Specifications, tra trong cổng tài liệu tiêu chuẩn chính thức](https://ref.gs1.org/standards/): Tra nhận diện đơn vị logistics bằng SSCC và quy tắc nhãn, phục vụ phân biệt quét một đơn vị gom với xác nhận từng kiện; không mặc định mã nội bộ của bài là mã GS1.
4. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Tra danh mục UN/EDIFACT, đặc biệt thông điệp trạng thái vận tải IFTSTA và chỉ dẫn vận tải IFTMIN, để phân biệt chỉ dẫn điều chuyển với xác nhận sự kiện thực hiện khi hai bên trao đổi chứng từ. Việc trao đổi thông điệp không thay bằng chứng bàn giao mà doanh nghiệp đã quy định.
