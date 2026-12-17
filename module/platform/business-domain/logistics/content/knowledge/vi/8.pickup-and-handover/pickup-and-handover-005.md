# Lập danh sách bàn giao và xác nhận của hai bên

> Danh sách dự kiến cho biết bên giao muốn chuyển những kiện nào; biên bản được xác nhận phải chỉ rõ bên nhận thực sự chấp nhận những kiện nào và có bảo lưu gì. Hai chữ ký không được biến phần chưa xuất trình, phần bị từ chối hoặc dữ liệu chưa đối chiếu thành hàng đã nhận đủ.

## Mục tiêu học tập

- Phân biệt danh sách đề nghị, quan sát kiểm nhận và kết quả được hai bên chấp nhận theo từng kiện.
- Thiết kế bộ thông tin bàn giao gắn kết quả, mức kiểm và bảo lưu với đúng bản nội dung được xác nhận.
- Tính tổng chấp nhận và phần còn mở qua nhiều vận đơn, nhận tách và lần bổ sung mà không đếm trùng.
- Xử lý hai dấu xác nhận khác phiên bản, hồ sơ gửi lại hoặc đến muộn mà vẫn giữ đúng thời điểm nhận giữ có căn cứ.
- Lập bảng kết quả và tiêu chí nghiệm thu tách chuyển giữ hàng, kết quả giao cuối và đối soát COD.

Một xe đến lấy sáu kiện nhưng chỉ mang đi bốn kiện là tình huống bình thường nếu quy trình cho phép nhận từng phần và hồ sơ giải thích được hai kiện còn lại. Vấn đề xuất hiện khi hệ thống chỉ lưu tổng “6 kiện”, một ảnh chữ ký và trạng thái “đã lấy”. Người ở kho sau không biết phải tìm sáu kiện, bốn kiện hay một bao chưa được mở kiểm. Người đối soát cũng không biết COD của phần chưa nhận đã được thu hay chưa.

Bài học tập trung vào sản phẩm phân tích nghiệp vụ của công đoạn bàn giao: bộ trường dữ liệu, kết quả từng dòng, phạm vi xác nhận của mỗi bên, quy tắc chốt và dấu vết sửa sai. Tên mã, số tiền, mốc giờ và quy tắc trong ví dụ là giả định học tập cho hàng thông thường không nguy hiểm. Chúng không phải mẫu hợp đồng hay kết luận về trách nhiệm pháp lý, bồi thường hoặc hiệu lực của mọi loại chữ ký điện tử.

## 1. Danh sách dự kiến và kết quả bàn giao là hai lớp khác nhau

Một hồ sơ bàn giao nên nối được ít nhất ba lớp thông tin:

| Lớp | Câu hỏi cần trả lời | Ví dụ | Không tự chứng minh điều gì? |
|---|---|---|---|
| Kế hoạch bàn giao | Những đối tượng nào được đề nghị giao cho ai, ở đâu? | Danh sách sáu mã kiện, chuyến lấy, kho và cửa nhận | Sáu kiện đã có mặt hoặc bên nhận đã chấp nhận |
| Quan sát và đối chiếu | Hai bên đã nhìn thấy, kiểm hoặc khai báo điều gì? | Quét năm mã khác nhau; một kiện chưa xuất trình; vỏ một kiện có vết móp | Mọi nội dung bên trong đã được kiểm, hoặc mọi kiện đã được nhận giữ |
| Quyết định và xác nhận | Phần nào được nhận, không nhận hoặc chờ xử lý; ai xác nhận phiên bản nào? | Nhận bốn kiện, một kiện chờ giao đợt sau, một kiện từ chối nhưng vẫn do người gửi giữ | Dịch vụ đã hoàn tất giao cho người nhận cuối hoặc COD đã được đối soát |

“Bên giao xác nhận đã xuất” và “bên nhận xác nhận đã nhận” là hai phát biểu có liên quan nhưng không đồng nghĩa. Một bên có thể khai đã giao năm kiện trong khi bên còn lại chỉ chấp nhận bốn. Hồ sơ phải giữ được cả hai phát biểu, kết quả đối chiếu và công việc cần làm rõ. Không lấy tổng nhỏ hơn, tổng lớn hơn hoặc chữ ký đến sau làm sự thật chung một cách tự động.

Đối với mô hình dịch vụ cho phép chuyển nhận giữ khi hai bên cùng chấp nhận, cần quy định cụ thể sự kiện nào tạo ra mốc đó. Nếu hàng đã được một người cầm giữ thực tế trong lúc chờ xác nhận, vẫn phải ghi nhận nơi giữ, người giữ và điều kiện kiểm soát tạm thời. Không được viện dẫn “biên bản chưa ký” để làm mất dấu phần hàng thực tế đã rời bên giao.

### Danh sách có thể gom nhiều vận đơn nhưng không xóa phạm vi từng kiện

Một lần lấy tại kho có thể gồm nhiều vận đơn, nhiều đơn thương mại và nhiều chủ hàng. Cần phân biệt:

- **Đơn hàng:** phần nhu cầu thương mại cần thực hiện, có thể chia thành nhiều kiện hoặc nhiều đợt xuất.
- **Kiện hàng:** đơn vị vật lý được nhận giữ và đối chiếu; đây thường là đối tượng trực tiếp của từng dòng bàn giao trong ví dụ.
- **Vận đơn:** phạm vi dịch vụ vận chuyển gắn với các kiện; một vận đơn nhiều kiện có thể được nhận theo nhiều đợt.
- **Lần giao:** công việc đưa phần hàng tới người nhận cuối; không dùng định danh lần giao để thay cho lần bàn giao lấy hàng ở kho.
- **Hồ sơ bàn giao:** bằng chứng của việc chuyển giữa hai bên tại một công đoạn và một phạm vi xác định. Mỗi lần nhận bổ sung có hồ sơ riêng, nối với phần còn mở.

Nếu một trang danh sách chỉ đủ chỗ cho mười dòng, việc có trang thứ hai là vấn đề trình bày, không phải lý do tạo hai lần bàn giao cho cùng một kiện. Ngược lại, cùng một vận đơn xuất hai đợt cần hai mốc thực nhận, dù khách muốn gộp thành một bản tổng hợp để xem.

## 2. Thiết kế bộ dữ liệu đủ để giải thích một lần bàn giao

### 2.1. Thông tin đầu hồ sơ

| Nhóm thông tin | Nội dung cần chốt trong phân tích | Vì sao cần? |
|---|---|---|
| Danh tính hồ sơ | Mã hồ sơ ổn định, loại bàn giao, phiên bản nội dung, liên kết đề nghị ban đầu | Phân biệt gửi lại với một lần giao bổ sung |
| Hai bên | Tổ chức giao/nhận, điểm nghiệp vụ, người đại diện và vai trò tại thời điểm thực hiện | Tránh nhầm tài khoản đăng nhập với người có quyền xác nhận |
| Phạm vi địa điểm | Kho, khu vực hoặc cửa nhận thực tế; điểm được phép theo chỉ dẫn | Phân biệt người đã đến bãi với kiện đã đến đúng nơi nhận |
| Công việc liên quan | Yêu cầu lấy, chuyến hoặc nhiệm vụ, tham chiếu khách hàng và đối tác | Nối chứng cứ với công việc mà không gộp các nghĩa vụ |
| Các mốc thời gian | Thời điểm kiểm nhận, thời điểm mỗi bên xác nhận, thời điểm tiếp nhận dữ liệu | Giải thích dữ liệu ngoại tuyến và báo cáo tại mốc chốt |
| Căn cứ áp dụng | Phiên bản danh sách, chính sách nhận tách, mức kiểm, yêu cầu chứng từ | Không dùng quy tắc mới để viết lại kết quả cũ |
| Kết quả tổng | Tổng dự kiến, thực xuất trình, nhận chấp nhận và phần chưa nhận theo từng loại | Đọc nhanh nhưng vẫn truy về đúng dòng |
| Bằng chứng | Biên bản, ảnh ngoại quan, danh sách đóng bao nếu có, xác nhận của hai bên | Chỉ ra phát biểu nào có căn cứ, phần nào chưa được chứng minh |

Mã xe hoặc tài xế có thể cần cho vận hành nhưng không thay thế tổ chức và người nhận giữ được xác định. Một người lái xe có thể chỉ được phép chở hàng, trong khi nhân viên khác có quyền ký nhận theo danh sách. Phải chốt quyền trong phạm vi dịch vụ của doanh nghiệp, không suy quyền từ việc người đó có mặt cạnh xe.

### 2.2. Thông tin của từng dòng

Mỗi dòng nên trả lời được các câu hỏi sau:

1. Đây là kiện hoặc đơn vị chứa nào, mã do ai cấp, có mã đối tác nào được liên kết?
2. Kiện thuộc vận đơn, phần hàng và yêu cầu nào trong lần bàn giao này?
3. Có xuất trình thực tế không; bên nào đã ghi nhận điều đó và tại mốc nào?
4. Phạm vi kiểm là đọc mã, kiểm vỏ, kiểm niêm phong hay kiểm nội dung được phép?
5. Bên giao đề nghị kết quả gì; bên nhận chấp nhận kết quả gì?
6. Có nhận giữ không; nếu có thì ai giữ từ mốc nào và tại đâu?
7. Bất thường hoặc bảo lưu nào gắn với dòng; ai giải quyết tiếp và hạn xử lý nào áp dụng?
8. Bằng chứng hoặc chứng từ nào xác nhận đúng kết luận này?

Không gộp “không xuất trình”, “từ chối nhận” và “giữ tạm chờ xác minh” thành một mã lỗi. Ba kết quả dẫn đến ba cách điều phối khác nhau. Kiện không xuất trình chưa rời bên giao. Kiện từ chối có thể vẫn ở bên giao, hoặc cần hồ sơ bàn giao trả nếu đã được tiếp nhận tạm trước đó. Kiện giữ tạm đã có người kiểm soát thực tế và không được bỏ khỏi theo dõi chỉ vì chưa được nhận vào dịch vụ chính.

### 2.3. Số lượng và mức kiểm phải đi cùng đơn vị

Trong ví dụ, mỗi dòng là một mã kiện duy nhất nên số kiện chấp nhận bằng số mã được chấp nhận khác nhau. Đây không phải công thức cho mọi luồng hàng lô hoặc hàng chưa cấp mã. Với luồng tính theo thùng, pallet, kg hoặc dòng hàng, phải định nghĩa lại đơn vị đối chiếu và cách phân bổ rõ ràng.

Nếu bên nhận chỉ tiếp nhận một bao đã niêm phong, cần ghi cấp nhận là **bao** cùng mã niêm phong và tình trạng quan sát. Không tự khẳng định đã đếm đủ từng kiện bên trong. Có thể tham chiếu danh sách thành phần mà bên giao khai, nhưng phải giữ rõ đó là thành phần được khai hay đã kiểm. Khi mở bao sau đó, kết quả kiểm nội dung là một công đoạn có mốc và người thực hiện riêng.

Một khoản COD 300.000 đồng trên dòng kiện là yêu cầu phải thu khi đạt điều kiện giao trong dịch vụ minh họa, không phải tiền đã bàn giao trong lần lấy hàng. Nếu tại điểm lấy có thu phí gửi, cần dòng giao dịch thu phí và xác nhận tiền riêng. Không cộng COD dự kiến vào tổng tiền người lấy hàng đang giữ.

## 3. Hai bên phải xác nhận cùng một nội dung đã chốt

### 3.1. Chữ ký cần gắn với phạm vi và ý nghĩa

“Đã ký biên bản” chưa đủ làm tiêu chí nghiệm thu. Phải biết:

- Người ký xác nhận với vai trò gì và trong phạm vi được giao nào.
- Người ký đã được xem phiên bản nào, bao nhiêu dòng và các ghi nhận bất thường nào.
- Xác nhận là “đã xuất trình”, “đã giao theo từng dòng”, “chấp nhận nhận giữ”, hay một phát biểu khác.
- Có bảo lưu hoặc ngoại lệ không; bảo lưu đó áp dụng cho mã kiện nào.
- Mốc xác nhận và căn cứ nhận diện người xác nhận được lưu theo quy trình nào.
- Nội dung sau đó có bị sửa hay bổ sung không; bản mới có yêu cầu xác nhận lại hay không.

Ảnh chữ ký chung gắn lên một tệp có thể thay đổi nội dung là thiết kế yếu. Người phân tích cần yêu cầu bảo toàn **bản nội dung đã được xác nhận**, liên kết được dấu xác nhận với đúng bản đó và chỉ rõ lịch sử chỉnh sửa. Công nghệ ghi nhận có thể khác nhau giữa doanh nghiệp; bài này không yêu cầu một cơ chế xác thực hoặc một thuật toán phần mềm cụ thể.

Với biên bản giấy nhiều trang, cần quy tắc nhận diện bộ trang, tổng số trang, phạm vi phụ lục và cách xử lý dòng trống hoặc sửa tay. Khi nhập lại lên hệ thống, không chuyển một lời ghi “nhận 4/6 kiện, theo chi tiết” thành “nhận đủ 6 kiện” chỉ vì phần mềm chưa có trường kết quả từng dòng.

### 3.2. Chốt nội dung trước, xác nhận theo nội dung đó

Một luồng phù hợp với dịch vụ giả định trong bài:

1. Bên giao lập danh sách dự kiến và xuất trình phần hàng.
2. Hai bên đối chiếu mã kiện, số lượng, mức kiểm và ngoại quan trong phạm vi được phép.
3. Ghi kết quả từng dòng, tách phần chấp nhận, chưa xuất trình, từ chối hoặc chờ xác minh.
4. Thống nhất bản nội dung sẽ xác nhận, gồm các bảo lưu và tổng hợp.
5. Mỗi bên xác nhận đúng phát biểu của mình trên bản đó.
6. Chốt mốc hiệu lực theo quy tắc dịch vụ, cập nhật nhận giữ đúng phần đã được chấp nhận.
7. Gửi hoặc trao bản kết quả cho hai bên theo kênh đã thống nhất; tiếp tục quản lý phần còn mở.

Nếu người nhận sửa kết quả kiện B sau khi người giao đã xác nhận, cần tạo bản nội dung mới và lấy xác nhận phù hợp với phần thay đổi. Không được giữ chữ ký cũ rồi coi người giao đã đồng ý với bảo lưu mới. Trường hợp dữ kiện khẩn cấp làm thay đổi tình trạng kiểm soát hàng phải ghi nhận sự việc thật và mở công việc xử lý ngay, không chờ thủ tục mà bỏ mặc hàng; tuy nhiên, điều đó không cho phép tự gán sự đồng ý chưa có.

```mermaid
flowchart TD
    A["Bên giao lập danh sách dự kiến"] --> B["Xuất trình đúng phần hàng"]
    B --> C["Hai bên đối chiếu mã và mức kiểm"]
    C --> D["Ghi kết quả cùng bảo lưu từng dòng"]
    D --> E{"Còn kết quả chưa thống nhất?"}
    E -->|Có| F["Khoanh phạm vi và giao người xác minh"]
    F --> G["Giữ rõ bên đang kiểm soát hàng"]
    G --> D
    E -->|Không| H["Chốt bản nội dung cần xác nhận"]
    H --> I["Bên giao xác nhận đúng bản"]
    I --> J["Bên nhận xác nhận đúng bản"]
    J --> K["Ghi mốc hiệu lực cho phần chấp nhận"]
    K --> L["Cấp kết quả cho cả hai bên"]
    L --> M["Theo dõi phần chưa nhận và bất thường"]
    M --> N["Bổ sung hoặc sửa sai bằng hồ sơ có liên kết"]
```

Sơ đồ thể hiện thứ tự minh họa của hai dấu xác nhận. Doanh nghiệp có thể cho hai bên xác nhận theo thứ tự khác, nhưng điều kiện “cùng bản nội dung, đúng quyền, đúng ý nghĩa” vẫn phải được làm rõ. Không dùng thứ tự nút bấm thay cho quy tắc bàn giao thực tế.

## 4. Xử lý nhận từng phần, bất đồng và dữ liệu ngoại tuyến

### 4.1. Bảng quyết định theo từng dòng

| Tình huống | Kết quả có thể ghi trong dịch vụ minh họa | Việc chưa được làm |
|---|---|---|
| Đúng kiện, đủ điều kiện, hai bên chấp nhận | Nhận giữ trong phạm vi đã kiểm từ mốc được quy định | Suy đã giao người nhận cuối hoặc đã thu COD |
| Kiện chưa xuất trình | Chưa bàn giao, còn ở bên giao theo thông tin đã xác nhận; tạo việc bổ sung/hủy theo quyền | Chuyển trách nhiệm sang xe lấy theo danh sách dự kiến |
| Xuất trình nhưng bên nhận từ chối, kiện chưa rời người gửi | Không nhận; ghi lý do và người đang giữ thực tế | Tạo sự kiện hoàn hàng như thể đã đi vào mạng |
| Có móp vỏ, hai bên chấp nhận theo điều kiện cho phép | Nhận có bảo lưu ngoại quan, ảnh và mô tả; xác định phần nào chưa kiểm | Coi bảo lưu là chứng minh hỏng bên trong hoặc miễn mọi nghĩa vụ |
| Bên giao khai đã giao, bên nhận không xác nhận | Giữ hai phát biểu, trạng thái xác minh và người kiểm soát được biết gần nhất | Tự chọn một bên đúng chỉ vì họ gửi dữ liệu sau |
| Hàng đã nằm ở người nhận nhưng hồ sơ chưa đủ | Ghi sự việc kiểm soát thực tế và biện pháp chờ theo quyền; làm rõ việc nhận vào dịch vụ | Xóa kiện khỏi theo dõi vì biên bản chưa chốt |
| Nhận bổ sung một kiện vào buổi sau | Tạo lần bàn giao bổ sung, tham chiếu dòng còn mở ban đầu | Sửa giờ nhận lần đầu hoặc dùng lại chữ ký cũ cho kiện mới |

Bảo lưu phải đủ cụ thể. “Hàng có vấn đề” không giúp kho đích biết cần kiểm gì. Một mô tả dùng được là “K-B, góc phải trên của vỏ ngoài bị móp; không thấy rách hở; không mở kiểm nội dung; ảnh ANH-02; hai bên đồng ý nhận trong phạm vi chính sách BG-v3”. Nếu cần kết luận khác, phải có bước kiểm và người có quyền tương ứng.

### 4.2. Mất mạng không làm phát sinh một lần bàn giao thứ hai

Hồ sơ ngoại tuyến cần giữ được mã nghiệp vụ ổn định, bản nội dung đã xác nhận, thời điểm sự việc, vai trò xác nhận và bằng chứng đi kèm. Khi gửi lại cùng hồ sơ sau khi mất phản hồi, kết quả mong muốn là tìm lại và đối chiếu hồ sơ cũ, không tạo thêm một lần nhận hàng.

Cần phân biệt ba mốc:

- **Mốc sự việc:** lúc việc kiểm nhận hoặc bàn giao thực sự xảy ra theo chứng cứ.
- **Mốc xác nhận:** lúc mỗi bên xác nhận phát biểu của mình trên đúng bản nội dung.
- **Mốc hệ thống biết dữ liệu:** lúc máy chủ tiếp nhận và sau đó chấp nhận dữ liệu đủ điều kiện sử dụng.

Nếu hệ thống nhận dữ liệu lúc 10:05 cho một lần nhận giữ có căn cứ lúc 08:44, không ghi hàng vừa đổi người giữ lúc 10:05. Báo cáo lập lúc 09:00 có thể chưa biết lần bàn giao này; báo cáo hồi cứu sau xác minh phải giải thích được vì sao kết quả khác với bản đã công bố lúc 09:00.

GS1 EPCIS phân biệt thời điểm được khai là sự kiện xảy ra với thời điểm ghi vào kho dữ liệu; đây là điểm tham chiếu hữu ích khi đặt tên các mốc. Quy tắc xác nhận hai bên, điều kiện nhận giữ và báo cáo trong bài là mô hình nghiệp vụ giả định, không phải quy tắc COD hoặc chuyển trách nhiệm do EPCIS tự quyết định. Có thể tra các trường sự kiện trong [GS1 EPCIS ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent).

### 4.3. Bản cũ đến muộn hoặc hai bản cùng số nhưng khác nội dung

Không chọn trạng thái theo “thời điểm tải lên mới nhất”. Cần xác định chuỗi phiên bản và bản đã được hai bên xác nhận. Bản dự kiến v1 đến sau bản kết quả v2 chỉ bổ sung lịch sử kế hoạch, không hạ bốn kiện đã nhận thành chưa nhận hoặc nâng hai kiện chưa nhận thành nhận đủ.

Nếu hai bản cùng mã hồ sơ và số phiên bản nhưng khác tập kiện, khác bảo lưu hoặc khác người xác nhận, đây là xung đột cần kiểm tra, không phải gửi lại vô hại. Giữ các dữ liệu nguồn và ngăn sử dụng kết quả chưa đủ căn cứ cho phần bị tranh chấp. Không âm thầm sửa một tệp để khiến hai bên trông như đã thống nhất.

## 5. Ví dụ hoàn chỉnh: sáu kiện, một lần nhận từng phần và một lần bổ sung

### 5.1. Dữ kiện và chính sách đã chốt

Kho người gửi `KHO-S` bàn giao cho nhân viên lấy `M` của đơn vị vận chuyển `VC-A` tại cửa `G2`. Người giao `N` được kho ủy quyền bàn giao đúng sáu kiện dưới đây trong buổi D. Các mã là định danh nội bộ học tập, không được trình bày như mã SSCC hợp lệ.

| Đơn / vận đơn | Kiện | Nội dung minh họa | COD kế hoạch được phân bổ |
|---|---|---|---:|
| DH-751 / VD-751 | K-A | Sách nhóm A | 200.000 đồng |
| DH-751 / VD-751 | K-B | Sách nhóm B | 300.000 đồng |
| DH-751 / VD-751 | K-C | Sách nhóm C | 250.000 đồng |
| DH-751 / VD-751 | K-D | Sách nhóm D | 150.000 đồng |
| DH-752 / VD-752 | K-E | Hộp nhựa gia dụng | 400.000 đồng |
| DH-752 / VD-752 | K-F | Hộp nhựa gia dụng, đã thanh toán hàng | 0 đồng |
| **Tổng** | **6 kiện** | Hai vận đơn | **1.300.000 đồng** |

Chính sách `BG-v3` của tình huống quy định:

- Cho phép nhận từng kiện; phần chưa nhận không bị hủy tự động.
- Chỉ kiểm mã, số kiện và ngoại quan; không mở kiểm nội dung. Nhận có bảo lưu móp vỏ chỉ thực hiện khi hai bên chấp nhận và điều kiện dịch vụ cho phép.
- Phần được hai bên chấp nhận chuyển nhận giữ tại mốc xác nhận sau cùng trên cùng bản kết quả. Trong lúc chờ, kiện chưa rời khu kiểm của kho và chưa giao cho M tự vận chuyển.
- Kiện từ chối tại khu kiểm vẫn do kho giữ; nếu đã chuyển giữ trước đó thì phải có quy trình khác để bàn giao trả, không dùng kết quả trong ví dụ này.
- Đợt bổ sung là hồ sơ mới, nối dòng còn mở; không sửa lùi thời điểm nhận đầu.
- COD chỉ thực thu ở lần giao cuối cho người nhận theo đúng phần được chấp nhận. Không thu phí tại điểm lấy trong tình huống này.

Đây là các giả định bắt buộc để giải bài. Nếu doanh nghiệp thực tế dùng mốc chuyển nhận giữ khác, phải thay cả quy tắc và tiêu chí nghiệm thu, không chỉ đổi tên một trạng thái.

### 5.2. Nhật ký và đối chiếu tại điểm lấy

| Mốc | Sự việc và bằng chứng | Kết luận được phép |
|---|---|---|
| 08:15 | N lập đề nghị `BG-751`, v1, gồm K-A đến K-F | Sáu kiện dự kiến bàn giao, chưa có kết quả nhận |
| 08:25–08:35 | Có các lần đọc K-A, K-B, K-D, K-E, K-D lần nữa và K-F | Sáu lượt đọc, năm mã khác nhau; chưa thể kết luận nhận năm hoặc sáu kiện |
| 08:35 | K-C chưa được đóng xong, không xuất trình; N xác nhận còn ở kho | K-C chưa bàn giao, có việc bổ sung của kho |
| 08:36 | K-B móp một góc vỏ; ảnh ANH-02, không mở nội dung; hai bên thống nhất nhận có bảo lưu | Có điều kiện nhận K-B theo phạm vi đã nêu, chưa kết luận sách bên trong hỏng hay nguyên vẹn |
| 08:38 | K-F có đường đóng vỏ không đáp ứng quy cách; M từ chối; N giữ lại để đóng lại | K-F không nhận trong đợt này; không tạo luồng hoàn cho kiện chưa rời kho |
| 08:40 | Chốt v2: nhận K-A, K-B, K-D, K-E; K-C chưa xuất trình; K-F không nhận | Có một bản kết quả sáu dòng để hai bên kiểm lại |
| 08:42 | N xác nhận v2 với kết quả và bảo lưu trên từng dòng | Bên giao đã xác nhận đúng v2, chưa đủ cả hai dấu theo chính sách |
| 08:44 | M xác nhận v2; thiết bị đang ngoại tuyến; các kiện chấp nhận được bàn giao theo quy trình | M nhận giữ bốn kiện từ 08:44; kho vẫn giữ K-C, K-F |
| 10:05 | Máy chủ nhận và xác minh hồ sơ v2 đầy đủ | Hệ thống biết và sử dụng mốc 08:44 có căn cứ; không tạo lần nhận lúc 10:05 |
| 10:06 | Thiết bị gửi lại nguyên hồ sơ v2 do chưa thấy phản hồi | Trả lại cùng kết quả, không tăng tổng nhận hoặc tạo hồ sơ thứ hai |
| 10:07 | Bản đề nghị v1 được tải lên muộn | Lưu kế hoạch cũ, không ghi đè kết quả v2 |
| 13:20 | K-C được xuất trình trong hồ sơ bổ sung `BG-752` tham chiếu dòng K-C của BG-751 | Kiện thuộc cùng VD-751 nhưng là một lần bàn giao khác |
| 13:25 | N và M xác nhận đúng hồ sơ bổ sung; K-C được bàn giao | K-C nhận giữ từ 13:25, không đổi thành đã nhận từ 08:44 |

K-F tiếp tục do kho giữ để xử lý bao gói, chưa phát sinh lần nhận mới trong dữ liệu bài. “Từ chối đợt đầu” không chứng minh kiện bị hủy vĩnh viễn; cũng không cho phép đưa K-F vào đợt bổ sung K-C khi chưa có dữ kiện.

### 5.3. Sản phẩm đầu ra: bản kết quả BG-751 v2

**Đầu hồ sơ:** `BG-751`, loại “lấy từ người gửi”; bên giao KHO-S/người N; bên nhận VC-A/người M; cửa G2; chính sách BG-v3; mức kiểm mã và ngoại quan; danh sách nguồn v1; bản kết quả v2.

| Kiện | Kết quả bên giao xác nhận | Kết quả bên nhận xác nhận | Mức kiểm và bảo lưu | Người giữ sau mốc 08:44 | Việc tiếp theo |
|---|---|---|---|---|---|
| K-A | Bàn giao | Chấp nhận | Mã và ngoại quan, không ghi bất thường | M / VC-A | Bàn giao vào kho mạng theo hồ sơ tiếp theo |
| K-B | Bàn giao có ghi nhận móp góc | Chấp nhận có bảo lưu đã thống nhất | Mã và ngoại quan; ANH-02; không mở nội dung | M / VC-A | Giữ bằng chứng; kho sau đối chiếu đúng bảo lưu |
| K-C | Chưa xuất trình | Chưa nhận | Không kiểm nhận kiện | N / KHO-S | Kho hoàn tất và lập lần bổ sung; không đóng thiếu thành đủ |
| K-D | Bàn giao | Chấp nhận | Một mã hợp lệ; bỏ tác dụng đếm của lượt đọc lặp | M / VC-A | Chỉ tính một kiện |
| K-E | Bàn giao | Chấp nhận | Mã và ngoại quan | M / VC-A | Tiếp tục theo VD-752 |
| K-F | Giữ lại vì quy cách chưa đạt | Từ chối nhận đợt này | Ngoại quan, lý do rõ; không chuyển giữ | N / KHO-S | Đóng lại theo quyền; chưa có đợt nhận mới |

**Tổng hợp có thể kiểm lại:** 6 kiện dự kiến = 4 chấp nhận + 1 chưa xuất trình + 1 từ chối chưa nhận. Năm mã được đọc không bằng bốn kiện chấp nhận; sáu lượt đọc cũng không phải sáu kiện.

**Nội dung xác nhận của hai bên:**

| Bên | Phát biểu gắn với BG-751 v2 | Mốc |
|---|---|---|
| KHO-S / N | Xác nhận kết quả giao/giữ lại và bảo lưu đúng từng dòng; không khai đã giao K-C hoặc K-F | 08:42 D |
| VC-A / M | Xác nhận nhận giữ K-A, K-B, K-D, K-E trong mức kiểm đã nêu; không nhận K-C/K-F; chấp nhận bảo lưu K-B | 08:44 D |

Cả hai dấu xác nhận phải truy được về cùng sáu dòng, tổng và ảnh tham chiếu của v2. Bản sao cấp cho bên giao phải thể hiện bốn kiện chấp nhận và hai kết quả còn lại, không chỉ in “6 kiện” trên đầu giấy.

Sau BG-752, kết quả cộng theo **mã kiện đã nhận khác nhau** là năm kiện, không phải cộng tổng sáu dòng của v2 với một dòng bổ sung thành bảy. Riêng VD-751 đã nhận đủ bốn kiện; VD-752 mới nhận một trong hai kiện. Đơn DH-751 hoặc DH-752 chưa được kết luận giao xong chỉ từ các hồ sơ lấy hàng này.

### 5.4. Nối với POD và COD nhưng không đánh đồng

Ngày D+1, có dữ kiện riêng của công đoạn giao cuối:

- K-A và K-B được người nhận chấp nhận trong `LG-751-01`, POD-01 nêu đúng hai kiện; thực thu 500.000 đồng.
- K-D được chấp nhận trong `LG-751-02`, POD-02; thực thu 150.000 đồng.
- K-E được chấp nhận trong `LG-752-01`, POD-03; thực thu 400.000 đồng.
- K-C có lần giao chưa thành công, chưa thu 250.000 đồng; K-F vẫn chưa được mạng nhận giữ.
- Tổng khoản thu hợp lệ là 1.050.000 đồng. Cùng bản tin POD-01 gửi lại không tạo khoản thu thứ hai.
- Bảng kê nộp `BK-TIEN-75` được quỹ xác nhận thực nhận 1.040.000 đồng cho đúng các khoản đã thu trên; mở chênh lệch 10.000 đồng cần xử lý. Chưa có dữ kiện chuyển trả chủ hàng.

Phần 250.000 đồng của K-C **chưa thu**, không phải khoản tiền nhân viên đã làm thiếu. Phần 10.000 đồng là chênh giữa khoản thu đã có căn cứ với tiền nộp cho cùng phạm vi bảng kê. Không sửa danh sách BG-751, xóa POD hoặc giảm số thực thu để ép bảng kê cân.

### 5.5. Vì sao chọn cách thiết kế này?

1. **Kết quả từng dòng bảo vệ phần nhận tách:** vận đơn chứa nhiều kiện không buộc một quyết định nhận đủ hoặc không nhận gì; tập mã cho phép kho sau đối chiếu đúng bốn kiện đợt đầu.
2. **Bản nội dung chốt bảo vệ ý nghĩa xác nhận:** N và M không ký hai danh sách giống tên nhưng khác bảo lưu. Việc thay một dòng sau ký trở thành thay đổi có thể nhận biết và cần xử lý theo quyền.
3. **Hồ sơ bổ sung bảo vệ mốc thực tế:** K-C được nối với nghĩa vụ cũ nhưng giữ đúng giờ nhận mới, tránh tạo sai lịch sử để báo cáo đẹp hơn.
4. **Các mốc dữ liệu bảo vệ báo cáo:** hồ sơ ngoại tuyến có thể đến muộn mà không tạo lần nhận thứ hai; bản công bố trước khi biết hồ sơ vẫn truy được.
5. **Hàng và tiền có chuỗi bằng chứng riêng:** danh sách lấy không xác nhận COD; POD không xác nhận quỹ đã nhận tiền; chênh tiền không đảo kết quả hàng đã giao.

### Nhánh biên độc lập: phát hiện dòng bị sửa sau khi một bên đã xác nhận

Giả sử tại 08:43, sau dấu xác nhận của N nhưng trước dấu của M, người thao tác đổi K-B từ “móp góc, nhận có bảo lưu” thành “không bất thường”. Đây là tình huống thay thế để kiểm thiết kế, không cộng thêm vào nhật ký chính.

Hệ thống phải chỉ ra bản M sắp xác nhận không còn là bản N đã xác nhận. Cần khôi phục đúng nội dung đã thống nhất hoặc lập bản mới và lấy xác nhận phù hợp; không được chốt đủ hai bên bằng dấu của hai bản khác nhau. Nếu hàng vẫn ở khu kiểm theo chính sách ví dụ, chưa ghi chuyển giữ chỉ từ dấu của M. Nếu thực tế hàng đã rời khu kiểm trái quy trình, mở sự việc kiểm soát hàng và xác minh trách nhiệm thực tế, không giả vờ hàng chưa từng rời kho.

## 6. Quy tắc nghiệm thu cho danh sách và xác nhận hai bên

| Mã | Dữ kiện kiểm thử | Kết quả đạt |
|---|---|---|
| BG-01 | Sáu dòng dự kiến nhưng chỉ bốn dòng chấp nhận | Tổng nhận là bốn; hai dòng còn lại có kết quả, bên giữ và người xử lý |
| BG-02 | K-D xuất hiện hai lượt đọc cùng hồ sơ | Một mã kiện được tính một lần; giữ dấu vết lượt lặp để tra soát |
| BG-03 | Người giao xác nhận v2, người nhận xác nhận bản khác nội dung | Không hiển thị “hai bên cùng xác nhận v2”; có xung đột cần giải quyết |
| BG-04 | Bảo lưu chỉ thuộc K-B | Hiển thị đúng K-B trên cả hai bản cấp; không gắn bảo lưu cho mọi kiện hoặc bỏ khỏi bản in |
| BG-05 | Kiện được nhận theo bao niêm phong, chưa kiểm nội dung | Kết quả thể hiện cấp bao và mức kiểm, không tuyên bố đã đếm từng kiện con |
| BG-06 | Dữ liệu nhận lúc 10:05 có bằng chứng mốc 08:44 | Giữ riêng hai mốc; báo cáo trước/sau nhận dữ liệu có căn cứ giải thích |
| BG-07 | Gửi lại nguyên hồ sơ đã chấp nhận | Trả cùng định danh/kết quả, không tạo thêm nhận giữ hoặc tăng tổng |
| BG-08 | v1 dự kiến đến sau v2 kết quả | Bổ sung lịch sử, không ghi đè kết quả đã có căn cứ |
| BG-09 | K-C bàn giao bổ sung lúc 13:25 | Hồ sơ mới tham chiếu dòng cũ; không nhân đôi kiện hoặc lùi giờ nhận |
| BG-10 | Kiện bị từ chối nhưng vẫn tại kho người gửi | Không tạo “đã hoàn”; chưa mở nhận giữ cho bên vận chuyển |
| BG-11 | POD xác nhận K-A/K-B, gửi lại hai lần | Chỉ kết luận giao hai kiện và thu 500.000 một lần theo bằng chứng |
| BG-12 | Thực thu 1.050.000, quỹ nhận 1.040.000 | Mở chênh 10.000 đúng bảng kê; giữ riêng 250.000 chưa thu của K-C |

Các tiêu chí này cần kiểm cả màn hình vận hành, bản cung cấp cho người gửi và dữ liệu mà kho tiếp theo nhận được. Một nơi hiển thị bốn, nơi khác hiển thị sáu là lỗi truyền nghĩa nghiệp vụ dù tệp lưu không rỗng và chữ ký có mặt đầy đủ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đầu danh sách ghi sáu kiện nên cho người nhận ký “nhận đủ sáu” | Bốn kiện thực nhận bị biến thành nghĩa vụ tìm sáu kiện của mạng | Tách tổng dự kiến và tổng chấp nhận; câu xác nhận dẫn đến kết quả từng dòng |
| Lưu một chữ ký nhưng không giữ bản nội dung được ký | Không biết người ký đã xem bảo lưu nào; sửa sau ký không bị nhận diện | Gắn xác nhận với đúng bản kết quả, danh sách và phụ lục; giữ lịch sử thay đổi |
| Chỉ lưu phát biểu bên nhận, xóa khai báo khác của bên giao | Mất dữ kiện giải quyết nhận thiếu hoặc tranh chấp | Giữ phát biểu hai bên, kết quả đã thống nhất và phần đang xác minh riêng |
| Đếm lượt quét hoặc lấy mã đầu vận đơn làm tổng kiện | Kiện quét lặp được cộng thêm; kiện chưa xuất trình có thể bị nhận giả | Đối chiếu tập mã kiện khác nhau theo đúng phạm vi; mã vận đơn không thay tập kiện |
| Một dấu nhận bao được diễn giải thành đã kiểm mọi nội dung | Không tìm được công đoạn phát hiện thiếu bên trong | Lưu cấp kiểm, niêm phong và danh sách thành phần được khai; kiểm nội dung có hồ sơ riêng |
| Gửi lại hoặc bản cũ đến muộn tạo thêm lần nhận | Tăng tồn giữ, phát sinh lần lấy trùng và báo cáo sai | Nhận diện cùng nghiệp vụ/bản nội dung, giữ thứ tự hiệu lực theo căn cứ chứ không theo giờ tải |
| Bổ sung kiện bằng cách sửa lại biên bản đã ký từ sáng | Lùi giờ nhận và dùng dấu xác nhận không bao trùm sự việc mới | Tạo hồ sơ bổ sung có liên kết, thời điểm và xác nhận mới |
| Dùng COD kế hoạch trên danh sách làm tiền đã nhận | Khoản chưa thu bị coi là thiếu nộp; có thể đòi tiền sai người | Nối yêu cầu COD với khoản thu, POD và bảng kê tiền riêng; không ép các trạng thái đồng nhất |

## Bài thực hành

Bốn tình huống dưới đây độc lập. Chỉ dùng dữ kiện trong từng bài, không cộng số kiện, hồ sơ hoặc tiền giữa các bài. Tự lập sản phẩm đầu ra trước khi mở đáp án.

### Bài 1 — Nhận từng phần và lượt đọc lặp

Danh sách BG-81 dự kiến K1, K2, K3, K4 cho cùng một vận đơn. Máy có lượt đọc K1, K2, K2 và K4. Hai bên xác nhận K1/K2 chấp nhận; K3 chưa xuất trình; K4 có mã đúng nhưng chưa được nhận vì đang chờ chứng từ. K4 vẫn nằm ở kho người gửi, không bàn giao tạm.

Yêu cầu: lập bảng bốn dòng có kết quả và bên giữ; nêu tổng dự kiến, tổng mã đọc khác nhau, tổng chấp nhận và phần chưa nhận. Viết một câu xác nhận cho bên nhận để không biến chữ ký thành nhận đủ bốn kiện.

### Bài 2 — Hai dấu xác nhận khác phiên bản

Bên giao P xác nhận BG-82 v3 gồm X/Y chấp nhận, Z từ chối. Sau đó người thao tác sửa Z thành chấp nhận và lưu v4. Bên nhận Q xác nhận v4. Chưa có xác nhận của P cho v4. Theo chính sách bài, hàng vẫn nằm trong khu kiểm của P cho đến khi có đủ xác nhận đúng bản; không có sự việc bàn giao thực tế khác.

Yêu cầu: nêu kết quả được phép công bố, thông tin cần giữ và cách tiếp tục để có một hồ sơ chốt. Phân biệt trường hợp đây là sửa nhầm trên màn hình với trường hợp hai bên thật sự muốn nhận thêm Z.

### Bài 3 — Bổ sung sau mất mạng và dòng tiền riêng

Đợt sáng BG-83 chấp nhận A/B lúc 09:10 theo hai xác nhận cùng bản; C chưa xuất trình. Dữ liệu lên máy chủ 11:00 rồi gửi lại 11:02. C nhận bổ sung trong BG-84 lúc 14:00, tham chiếu BG-83. Ngày sau A giao thành công, thu 300.000 đồng; B giao thành công, thu 450.000 đồng; C giao thất bại, chưa thu 200.000 đồng. Quỹ xác nhận nhận 740.000 đồng cho đúng khoản A/B. Không có phí hoặc khoản thanh toán khác.

Yêu cầu: lập bảng mốc nhận giữ cho A/B/C; nêu số kiện đã nhận sau 14:00, tác động của gửi lại và tổng COD thực thu, chưa thu, chênh nộp. Viết hai tiêu chí nghiệm thu về dữ liệu ngoại tuyến và nhận bổ sung.

### Bài 4 — Rút quyết định một dòng sau khi hàng đã rời khu kiểm

Chính sách giả định cho phép người duyệt rút quyết định nhận vào luồng thường nếu phát hiện điều kiện còn thiếu, nhưng không được xóa việc nhận giữ đã thực sự xảy ra. Hồ sơ BG-85 v5 có D/E chấp nhận, F chưa xuất trình; N và M xác nhận cùng bản lúc 08:44. Có bằng chứng M đưa đúng D/E ra khỏi khu kiểm lúc 08:46. Hồ sơ lên máy chủ 09:20 và gửi lại 09:22.

Lúc 10:00, kiểm soát phát hiện E thiếu chứng từ bắt buộc theo cấu hình đã áp dụng. Lúc 10:10, người có quyền ban hành QD-85: rút chấp thuận E đi luồng thường, dừng E tại khu giữ có kiểm soát của M để bổ sung hồ sơ; không rút chấp thuận D, không phê duyệt bàn giao trả. M xác nhận E đã được đưa vào đúng khu giữ có kiểm soát lúc 10:12. Lúc 10:15, bản đề nghị v4 tải lên muộn với ba dòng D/E/F đều ghi “dự kiến giao”. Lúc 11:00, F được hai bên chấp nhận và bàn giao bằng hồ sơ bổ sung BG-86 nối dòng F ban đầu. Chưa có kết quả kiểm bổ sung của E, POD hay khoản thu trong bộ dữ liệu.

Yêu cầu: lập bảng D/E/F tại 11:05 gồm nhận giữ có căn cứ, quyền đi luồng thường và việc còn mở; nêu nội dung cần giữ của BG-85/QD-85/BG-86. Đề xuất ba tiêu chí nghiệm thu ngăn việc rút một quyết định làm mất dấu hàng, nhận trùng hoặc lùi thời điểm F. Không suy kết quả giao hay COD từ việc đã ký bàn giao.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Bảng kết quả đúng phạm vi:**

   | Kiện | Kết quả | Bên giữ sau đối chiếu |
   |---|---|---|
   | K1 | Chấp nhận | Bên nhận theo mốc xác nhận đã chốt |
   | K2 | Chấp nhận; lượt quét thứ hai không tăng lượng | Bên nhận theo mốc xác nhận đã chốt |
   | K3 | Chưa xuất trình | Kho người gửi |
   | K4 | Chưa nhận, chờ chứng từ | Kho người gửi |

   Tổng dự kiến là 4; có 3 mã khác nhau được đọc và 4 lượt đọc; chỉ 2 kiện chấp nhận, còn 2 kiện chưa nhận với hai lý do riêng. Câu xác nhận phù hợp: “Bên nhận xác nhận chấp nhận K1 và K2 theo bản kết quả BG-81 đã đối chiếu; K3 chưa xuất trình, K4 chờ chứng từ và chưa chuyển giữ.” Cần gắn câu này với đúng phiên bản, mức kiểm và mốc xác nhận thực tế; đề không cung cấp giờ nên không tự điền một giờ giả. Mã đọc chứng minh quan sát, không tự làm K4 thành đã nhận.

2. **Bài 2 — Không có một bản được đủ hai bên xác nhận:** được công bố P xác nhận v3, Q xác nhận v4 và hồ sơ đang xung đột; chưa công bố đã chốt nhận X/Y hay nhận đủ ba kiện. Trong bộ dữ kiện này, X/Y/Z vẫn ở khu kiểm của P; không có mốc chuyển giữ đủ điều kiện. Giữ cả hai bản, từng dấu xác nhận, lịch sử đổi Z, người thao tác và lý do. Nếu chỉ sửa nhầm, thống nhất lại nội dung X/Y nhận, Z từ chối và lấy xác nhận Q trên đúng bản được hai bên đồng ý, không sửa âm thầm v4 đã có dấu Q. Nếu thật sự muốn nhận thêm Z, kiểm quyền/điều kiện của Z, chốt v4 hoặc một bản mới và lấy đủ xác nhận phù hợp; mốc hiệu lực theo xác nhận đủ trên bản cuối, không mượn dấu v3 của P. Việc chọn một phương án phải được ghi nhận, không coi bài cho phép hệ thống tự chọn thay hai bên.

3. **Bài 3 — Mốc nhận giữ và tiền:**

   | Kiện | Hồ sơ nhận | Mốc nhận giữ có căn cứ | Mốc hệ thống nhận dữ liệu đã biết |
   |---|---|---|---|
   | A | BG-83 | 09:10 | 11:00, gửi lại 11:02 không tạo lần mới |
   | B | BG-83 | 09:10 | 11:00, gửi lại 11:02 không tạo lần mới |
   | C | BG-84 | 14:00 | Chưa được đề cung cấp riêng |

   Sau 14:00, có 3 kiện khác nhau đã nhận; BG-84 nối đúng dòng C còn mở, không cộng số dòng cả hai hồ sơ thành một lượng khác. COD thực thu = 300.000 + 450.000 = **750.000 đồng**; C **chưa thu 200.000 đồng**; chênh nộp = 750.000 − 740.000 = **10.000 đồng**. Chưa có căn cứ nói chủ hàng đã nhận tiền. Hai tiêu chí: (a) khi BG-83 được gửi lại nguyên nội dung lúc 11:02, hệ thống trả cùng hồ sơ và tổng nhận vẫn là A/B, giữ mốc 09:10; (b) khi BG-84 được chấp nhận, chỉ C được bổ sung từ 14:00, không lùi C về sáng hoặc áp chữ ký BG-83 cho C. C thất bại ở lần giao cuối không hủy việc đã nhận giữ C trong công đoạn lấy.

4. **Bài 4 — Rút quyền đi tiếp không xóa sự việc nhận giữ:**

   | Kiện | Nhận giữ có căn cứ tại 11:05 | Quyền đi luồng thường | Việc còn mở |
   |---|---|---|---|
   | D | M đã nhận theo BG-85 lúc 08:44; có bằng chứng ra khu kiểm 08:46 | Chấp thuận D không bị QD-85 rút | Bàn giao công đoạn tiếp theo theo hồ sơ riêng; chưa có căn cứ đã giao cuối |
   | E | M vẫn giữ; QD-85 không phải bằng chứng hàng đã trả về N | Bị dừng theo QD-85 từ 10:10, chờ đủ điều kiện | M giữ tại khu kiểm soát; người được giao bổ sung chứng từ, người có quyền xét lại; chưa có căn cứ cho đi tiếp hoặc trả |
   | F | M nhận theo BG-86 lúc 11:00 | Chấp thuận tại hồ sơ bổ sung | Tiếp tục công đoạn sau; không dùng mốc 08:44 của D/E |

   Tại mốc này, có 3 kiện đã được M nhận giữ qua hai lần bàn giao; chỉ E bị dừng quyền đi luồng thường theo QD-85, không có nghĩa E đã biến mất khỏi lượng M phải kiểm soát. Giữ nguyên BG-85 v5 và hai dấu xác nhận; nối QD-85 với đúng dòng E, lý do, người duyệt, giờ hiệu lực và bằng chứng nơi giữ; nối BG-86 với dòng F chưa xuất trình của BG-85 và các xác nhận mới. v4 đến muộn chỉ là kế hoạch cũ. Bản báo cáo mới phải thể hiện quyền đi tiếp của E đã thay đổi và vẫn truy được bản báo cáo trước quyết định, không sửa ngược mọi bản như thể E chưa từng được nhận.

   Ba tiêu chí: (a) áp QD-85 chỉ chặn E ở đúng phạm vi và vẫn hiển thị M đang giữ E, không tự tạo bàn giao trả; (b) gửi lại BG-85 và tải muộn v4 không tăng tổng từ hai lên bốn, không xóa QD-85 hoặc làm F nhận từ sáng; (c) BG-86 bổ sung duy nhất F từ 11:00 với hai xác nhận riêng và không nhân đôi D/E. Không có POD hoặc giao dịch thu nên chưa ghi giao thành công, COD thực thu hay chênh tiền; “chưa có dữ liệu thu” không được trình bày thành đã đối soát 0 đồng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai dấu xác nhận cùng mã hồ sơ nhưng khác nội dung chưa đủ để nói hai bên đã thống nhất?
2. Một danh sách đề nghị có thể dùng làm bằng chứng người nhận đang giữ mọi kiện trong danh sách không? Cần thêm điều kiện gì?
3. Tại sao nhận một bao niêm phong phải giữ riêng mức kiểm bao với số kiện thành phần được bên giao khai?
4. Người phân tích cần phân biệt những mốc thời gian nào để giải thích một bàn giao ngoại tuyến?
5. Vì sao nhận bổ sung phải nối dòng còn mở nhưng giữ một hồ sơ và thời điểm thực nhận mới?
6. Việc rút chấp thuận một dòng hoặc thiếu nộp COD có tự đảo kết quả nhận giữ đã có chứng cứ không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Chưa đủ.** Mỗi dấu chỉ xác nhận bản mà người đó đã xem cùng phát biểu, phạm vi và bảo lưu cụ thể. Phải xác định được cùng bản nội dung đã chốt, đúng người có quyền và cùng điều kiện áp dụng; trùng tên tệp hoặc số phiên bản nhưng khác dữ liệu là xung đột cần giải quyết.
2. **Không.** Danh sách đề nghị xác định phạm vi dự kiến. Cần xuất trình, kết quả kiểm, quyết định của từng bên và bằng chứng chuyển giữ theo quy tắc đã chốt. Nếu hàng thực tế đã rời bên giao trong lúc hồ sơ chưa đủ thì ghi sự việc kiểm soát và mở xác minh, không xóa dấu hàng vì thiếu thủ tục.
3. **Vì phạm vi chứng minh khác nhau.** Nhận bao và kiểm niêm phong không tự chứng minh đã đếm hay kiểm từng kiện con. Lưu danh sách được khai để đối chiếu, nhưng chỉ khi kiểm nội dung có căn cứ mới ghi kết quả ở cấp đó.
4. **Mốc sự việc, xác nhận và hệ thống biết dữ liệu.** Cần giữ thời điểm kiểm/bàn giao, mỗi bên xác nhận đúng bản lúc nào, lúc dữ liệu được tiếp nhận và được chấp nhận sử dụng nếu hai mốc này khác. Nhờ đó báo cáo theo mốc chốt không nhầm tải muộn là một lần nhận mới.
5. **Để bảo toàn nghĩa vụ và sự việc.** Liên kết chỉ ra kiện bổ sung thuộc phần chưa giao nào, còn hồ sơ mới chứng minh các xác nhận và giờ nhận thực tế. Sửa lại biên bản buổi sáng sẽ sử dụng chữ ký sai phạm vi và làm sai thời điểm chuyển giữ.
6. **Không tự động.** Quyết định sửa phải nêu rõ kết luận nào bị thay đổi và căn cứ liên quan; người đang kiểm soát hàng vẫn phải được theo dõi đến khi có bàn giao thực tế mới. COD có chuỗi khoản thu/nộp riêng; chênh tiền không cho phép xóa POD hoặc nhận giữ để ép sổ khớp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng xác định được đúng mã kiện, vận đơn và phạm vi lần bàn giao, không lấy tổng lượt quét làm số nhận.
- [ ] Tổng đề nghị, xuất trình, chấp nhận và phần chưa nhận được đối chiếu từ tập dòng, kể cả nhận từng phần.
- [ ] Mức kiểm mã, ngoại quan, niêm phong hoặc nội dung được ghi rõ; không tuyên bố đã kiểm phần chưa có bằng chứng.
- [ ] Bảo lưu và lý do chưa nhận gắn đúng kiện, có người giữ, người xử lý và bước tiếp theo.
- [ ] Xác nhận mỗi bên nêu được vai trò, quyền, ý nghĩa và đúng bản nội dung cùng phụ lục đã xem.
- [ ] Bản cấp cho hai bên thể hiện cùng kết quả chi tiết, tổng chấp nhận và bảo lưu; không in “nhận đủ” sai phạm vi.
- [ ] Hồ sơ ngoại tuyến giữ mốc sự việc, mốc từng xác nhận và mốc hệ thống biết dữ liệu; gửi lại không tạo nhận trùng.
- [ ] Bản cũ hoặc bản cùng số nhưng khác nội dung được phân biệt; không ghi đè kết quả đã có căn cứ bằng thứ tự tải lên.
- [ ] Bổ sung hoặc sửa sai có hồ sơ liên kết, thời điểm và xác nhận phù hợp; hàng đã chuyển giữ không mất dấu khi rút quyền đi tiếp.
- [ ] Kết quả lấy, POD, khoản thu và bảng kê tiền được đối chiếu riêng; chưa thu không bị gộp thành thiếu nộp COD.

## 7. Ghi nhớ khi rà soát một mẫu bàn giao

Một mẫu tốt không chỉ có chỗ cho mã kiện và chữ ký. Nó phải giữ được **đề nghị ban đầu, kết quả từng dòng, mức kiểm, phát biểu của hai bên, bản nội dung được xác nhận và người đang giữ phần hàng còn mở**. Tổng số và trạng thái đầu hồ sơ chỉ có giá trị khi truy ngược được về các bằng chứng đó.

Khi gặp một ngoại lệ, hãy hỏi riêng bốn điều: kiện nào thực sự được chấp nhận, ai xác nhận bản nào, thời điểm nào có căn cứ và phần việc nào vẫn chưa kết thúc. Không lấy một chữ ký chung, một lượt quét mới nhất hoặc một tổng COD thuận tiện để trả lời thay cả bốn.

## Tài liệu tham khảo

1. [GS1 Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf): đối chiếu liên kết đơn vị logistics, nhãn, thông báo gửi hàng và thông báo nhận; dùng để tra phạm vi nhận dạng/đối chiếu, không thay chính sách xác nhận hai bên của ví dụ.
2. [GS1 EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/): tra cách biểu diễn các bước và bối cảnh sự kiện qua chuỗi cung ứng khi nối các lần bàn giao.
3. [GS1 EPCIS and CBV Linked Data Model — ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra định nghĩa thời điểm, đối tượng và thông tin sự kiện để phân biệt sự việc với thời điểm dữ liệu được ghi nhận.
