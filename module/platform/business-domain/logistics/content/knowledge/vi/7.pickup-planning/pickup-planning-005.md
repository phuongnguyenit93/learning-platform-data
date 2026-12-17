# Giữ lịch lấy cố định và bổ sung yêu cầu phát sinh trong ngày

> Lịch lấy cố định bảo vệ một phần năng lực đã được chấp thuận cho khách, không phải một tuyến bất biến hay quyền nhận thêm hàng vô hạn. Khi bổ sung yêu cầu trong ngày, phải chứng minh phương án mới vẫn giữ được nghĩa vụ cũ, đúng phạm vi kiện, đúng giới hạn tải và đúng điều kiện bàn giao; một lời hứa qua điện thoại chưa phải chỉ dẫn đã có hiệu lực ngoài hiện trường.

## Mục tiêu học tập

- Phân biệt mẫu lịch định kỳ, lần ghé theo ngày, yêu cầu lấy, kiện, vận đơn và lần giao người nhận để không tạo trùng công việc.
- Tính phần năng lực còn được sử dụng theo khối lượng, thể tích, thời gian phục vụ và hạn hoàn tất bàn giao kho sau khi giữ nghĩa vụ cố định.
- Lập quyết định bổ sung, chuyển nguồn lực hoặc chờ xác nhận bằng bảng đối chiếu tuyến cũ–mới, nêu rõ giả định và thẩm quyền.
- Kiểm chứng hiệu lực của một sửa đổi bằng phiên bản, chấp thuận của các bên và phản hồi của người thực hiện, kể cả khi thiết bị mất mạng.
- Đối chiếu kết quả nhận từng phần với phạm vi còn mở, nhật ký gửi lại và POD/COD mà không đóng nhầm lịch, hàng hoặc tiền.

Một cửa hàng có lịch lấy lúc 14:00 mỗi ngày vẫn có thể phát sinh thêm một đợt hàng lúc 14:30. Điều phối không thể chỉ chọn giữa “đã có lịch nên nhận tất cả” và “đã khóa tuyến nên từ chối mọi thay đổi”. Cần biết đợt mới thuộc lần ghé đã có hay cần một lần ghé khác, hàng sẵn sàng vào lúc nào, tải thực tế còn bao nhiêu và việc thêm điểm có làm lỡ giờ bàn giao về kho hay không.

Bài học phân tích cách giữ nền lịch ổn định nhưng vẫn tiếp nhận nhu cầu phát sinh có kiểm soát. Mọi mã, giờ, tải trọng, thể tích, tiền và quy tắc trong ví dụ là dữ liệu giả định phục vụ học tập, không phải điều kiện dịch vụ của một hãng vận chuyển. Khái niệm lịch định kỳ và lấy theo yêu cầu có nhiều cách triển khai; phải xác minh cách doanh nghiệp đang áp dụng trước khi viết yêu cầu nghiệp vụ.

## 1. Tách mẫu lịch, lần ghé và phần hàng cần lấy

Mẫu lịch “thứ Hai đến thứ Sáu, tại cửa hàng A, khung 14:00–14:20” mô tả quy tắc lặp. Nó không đủ để chứng minh trong một ngày cụ thể có hàng, xe đã được phân công hay kiện đã được nhận.

| Đối tượng | Vai trò trong kế hoạch | Điều không được suy ra |
|---|---|---|
| Mẫu lịch định kỳ | Khách, điểm lấy, ngày áp dụng, khung giờ, dịch vụ và điều kiện duy trì | Mọi ngày đều có cùng số kiện hoặc đều phải ghé khi khách không có hàng |
| Lần ghé theo ngày | Một công việc lấy tại điểm/ngày cụ thể, sinh từ mẫu hoặc từ yêu cầu riêng | Đã nhận giữ hàng chỉ vì lần ghé được tạo |
| Đợt/yêu cầu lấy | Phần nhu cầu có nguồn, thời điểm sẵn sàng, lượng dự kiến và điều kiện riêng | Một yêu cầu luôn tương ứng một đơn hàng hay một vận đơn |
| Đơn hàng | Phạm vi nhu cầu thương mại/dịch vụ của khách | Đã có đủ hàng thực tế để lấy |
| Kiện hàng | Đơn vị vật lý được kiểm nhận và bàn giao | Quét một kiện là nhận đủ cả đợt |
| Vận đơn | Phạm vi hồ sơ dịch vụ vận chuyển đã xác định | Có vận đơn là đã nhận đủ kiện hoặc đã thu COD |
| Lần giao người nhận | Lượt thực hiện giao ở đầu nhận, phát sinh sau công đoạn lấy | Chính là lần ghé lấy hàng của bài này |

Một lần ghé có thể nhận nhiều yêu cầu của cùng điểm nếu chúng được xác định riêng và điều kiện dịch vụ cho phép. Một yêu cầu cũng có thể phải chia thành hai lần ghé khi khách chỉ sẵn sàng một phần; việc chia cần căn cứ, không tự tạo nghĩa vụ thu hộ trùng.

Dùng hai định danh khác nhau cho **lần ghé lấy** và **lần giao người nhận**. Nếu cả hai đều được gọi tắt là “lượt”, dữ liệu đếm số lần giao sẽ dễ bị tăng chỉ vì xe quay lại lấy nốt hàng. Kết quả lấy phải nối đến đúng tập kiện, sau đó kết quả giao mới nối đến đúng lần giao và bằng chứng giao hàng.

### Mẫu lịch không đồng nhất với cam kết mỗi ngày

Đối với mẫu cố định, cần chốt rõ cơ chế của doanh nghiệp:

- **Ghé theo lịch dù không có thông báo hàng:** lịch là nghĩa vụ chủ động đến điểm trong ngày áp dụng, với cách ghi nhận không có hàng đã thống nhất.
- **Chỉ kích hoạt khi khách xác nhận có hàng:** mẫu giữ cấu hình, nhưng lần ghé ngày phải đạt điều kiện kích hoạt trước giờ chốt.
- **Giữ năng lực tối thiểu theo thỏa thuận:** vẫn phải nói rõ đơn vị giữ là phút phục vụ, kg, m³, số kiện trong giới hạn hay một tổ hợp, không chỉ ghi “ưu tiên khách hợp đồng”.

Ba cơ chế có thể cùng tồn tại cho các khách khác nhau. Không sao chép mặc định của khách A sang khách B; điều phối cần nhìn được phiên bản thỏa thuận đang áp dụng cho từng lần ghé.

## 2. Giữ lịch cố định bằng các ràng buộc có thể kiểm chứng

“Không ảnh hưởng lịch cũ” phải được chuyển thành điều kiện cụ thể. Giữ giờ xe tới một điểm chưa đủ nếu việc chờ hàng làm xe trễ điểm kế tiếp, hoặc xe lấy đủ điểm nhưng không kịp bàn giao về kho.

| Thành phần phải bảo vệ | Dữ kiện cần có | Câu hỏi nghiệm thu |
|---|---|---|
| Khung phục vụ | Thời điểm sớm nhất, muộn nhất; múi giờ; lịch làm việc | Khung áp cho bắt đầu hay hoàn tất lấy hàng? |
| Hàng sẵn sàng | Mốc khách xác nhận, mức chắc chắn, phần hàng còn thiếu | Nhân viên được chờ tối đa bao lâu và ai duyệt chờ thêm? |
| Thời gian tại điểm | Kiểm kiện, chứng từ, xếp hàng, thu phí nếu có | Có tính thời gian đếm, ký và xử lý bất thường không? |
| Năng lực xe | Khối lượng, thể tích, kích thước, khả năng xếp phù hợp | Có kiểm riêng từng giới hạn tại mọi đoạn đường không? |
| Nhân sự | Ca làm, khu vực được phục vụ, quyền nhận hàng/tiền | Người được giao có đủ quyền cho loại công việc này không? |
| Giờ về kho | Hạn tới cổng, thời gian dỡ và hạn xác nhận nhận | Cần tới trước giờ chốt hay phải hoàn tất bàn giao trước giờ đó? |
| Điều kiện dịch vụ | Loại hàng, tuyến, chứng từ, điểm tiếp cận | Điểm mới có tương thích với chặng và phương tiện đang chạy không? |
| Phần dự phòng | Tải và thời gian chưa cam kết, quy tắc dùng/khôi phục | Phần “trống” đã bị giữ cho yêu cầu khác chưa? |

Đối với xe chỉ lấy hàng rồi về kho, tải thường tăng theo các điểm nhận. Tuy nhiên không được lấy tổng cuối tuyến làm phép kiểm duy nhất nếu trên tuyến có trả hàng, sang xe hoặc thay cấu hình xếp. Mỗi lần thay đổi tải cần chỉ rõ nhận thêm/giao bớt phần hàng nào và nơi nào đã chấp nhận bàn giao.

Khối lượng và thể tích là hai giới hạn độc lập. Một khoảng trống 0,3 m³ không cho phép nhận thêm 50 kg nếu xe chỉ còn 20 kg tải được sử dụng. Tương tự, khối lượng còn nhiều không giải quyết được kiện vượt cửa xe hoặc không có vị trí xếp phù hợp. Các giới hạn kỹ thuật của phương tiện phải lấy từ nguồn được doanh nghiệp xác nhận, không tự suy từ tên loại xe.

### Phân biệt phần giữ trước với phần dự phòng

**Phần giữ cho lịch cố định** đã gắn với nghĩa vụ cụ thể; chỉ được giải phóng theo điều kiện đã chốt. **Phần dự phòng** chưa gắn với một yêu cầu nhưng vẫn chịu quy tắc sử dụng, ví dụ phải chừa thời gian về kho hoặc chờ kết quả thực nhận tại điểm trước. Không gọi cả hai là “xe còn trống”.

Nếu khách cố định dự kiến 70 kg nhưng thường gửi 45 kg, không được mặc định dùng 25 kg chênh lệch cho khách mới khi chưa có căn cứ của ngày hôm đó. Có thể lập phương án dự kiến với giả định đó, nhưng trạng thái phải thể hiện rõ **chờ xác nhận giảm lượng**, chưa được gửi thành cam kết chắc chắn.

## 3. Tiếp nhận yêu cầu phát sinh mà không làm tăng giả nhu cầu

Một yêu cầu trong ngày tối thiểu cần trả lời:

1. Ai đề nghị, gửi từ kênh nào và đang có quyền thay đổi phần hàng nào?
2. Điểm lấy có trùng điểm đã có trên lịch không, và là cùng cổng/khu nhận hay chỉ trùng địa chỉ văn bản?
3. Đợt hàng đã thuộc lần ghé nào chưa; yêu cầu này là gửi lại, sửa lượng hay một đợt mới?
4. Có bao nhiêu kiện dự kiến, khối lượng/thể tích nào, hàng sẵn sàng lúc nào và tới hạn nào?
5. Có điều kiện riêng về kiểm nhận, chứng từ, phương tiện, thu phí hoặc an toàn vận hành không?
6. Khách chấp nhận phương án nào nếu không thể lấy trong khung mong muốn?

Thông tin chưa đủ không đồng nghĩa từ chối dịch vụ. Có thể ghi **chờ bổ sung** kèm đầu mối và hạn trả lời. Nhưng không được lấy trạng thái đã lưu yêu cầu làm căn cứ báo “xe chắc chắn sẽ đến”.

### Ba dạng phát sinh thường bị nhầm

| Dạng | Ví dụ | Cách xử lý đúng phạm vi |
|---|---|---|
| Tăng lượng trong lần ghé cũ | A có lịch 14:00; báo thêm hai kiện sẵn sàng cùng lúc | Xét thay đổi tải và thời gian phục vụ của lần ghé A; không tự tạo thêm chuyến |
| Thêm một lần ghé tại cùng điểm | A chỉ có hai kiện mới sẵn sàng sau khi xe đã rời | Tạo đề nghị quay lại riêng, kiểm cả thời gian và quyền phân công |
| Thêm điểm mới | X chưa có trong tuyến, muốn lấy trước 14:45 | Kiểm vùng, điều kiện tiếp cận, hành trình và tài nguyên; chưa gán theo khoảng cách gần nhất |

Cần giữ liên kết từ yêu cầu mới tới yêu cầu gốc nếu thực chất là sửa đổi. Khi cùng khách gửi lại một đề nghị qua ứng dụng rồi gọi điện, điều phối phải xác minh trước khi tạo lần ghé thứ hai. Khóa nhận diện nghiệp vụ nên bám vào khách/nguồn/ý định hoặc mã yêu cầu đã được chấp thuận; số điện thoại và địa chỉ giống nhau chỉ là dấu hiệu hỗ trợ, không phải bằng chứng chắc chắn trùng.

Nếu hai kênh mang cùng mã nhưng số kiện khác nhau, không tự chọn bản đến sau làm đúng. Ghi nhận xung đột, xác minh phiên bản và thẩm quyền; giữ phần đã được chấp nhận trước đó, không phát thêm công việc dựa trên bản sửa chưa rõ.

## 4. Đánh giá phương án bổ sung theo cả lịch và phạm vi bàn giao

Quy trình quyết định có thể tổ chức như sau:

```mermaid
flowchart TD
    A["Nhận yêu cầu phát sinh có nguồn"] --> B["Phân biệt gửi lại, sửa đợt cũ hay đợt mới"]
    B --> C["Xác minh phần hàng, điểm và khung sẵn sàng"]
    C --> D["Đọc nghĩa vụ cố định và phiên bản tuyến"]
    D --> E["Kiểm tải, thời gian và giờ nhận kho"]
    E --> F{"Phương án giữ được mọi ràng buộc?"}
    F -->|Có| G["Giữ năng lực và trình chấp thuận có hạn"]
    F -->|Không| H["Đề xuất xe khác, khung khác hoặc chờ"]
    G --> I["Phát hành chỉ dẫn có phiên bản"]
    I --> J["Người thực hiện xác nhận nhận chỉ dẫn"]
    J --> K["Kiểm nhận thực tế theo từng kiện"]
    K --> L["Cập nhật phần còn mở và tải thực tế"]
    L --> M["Bàn giao kho, đối chiếu kết quả và tiền riêng"]
    H --> G
```

Mũi tên từ phương án thay thế quay về bước chấp thuận không có nghĩa phải chấp nhận bằng mọi giá. Nếu không có phương án phù hợp, yêu cầu kết thúc ở kết quả không phục vụ được trong khung đó, với lý do và thông tin đã báo khách; không giữ vô hạn trong hàng chờ không chủ thể.

### Kiểm hành trình trước và sau thay đổi

Một bảng đề xuất nên đặt cạnh nhau: tuyến đang hiệu lực, tuyến đề xuất, các mốc tại từng điểm, tải theo đoạn, giờ về kho và phần dự phòng còn lại. Đối chiếu đặc biệt ba thứ:

- **Khung cũ có còn đạt không?** Không chỉ so giờ tới điểm mới.
- **Phần tăng có được tính đủ không?** Thêm điểm kéo theo đếm kiện, chứng từ, đợi người bàn giao, ký và xếp, không chỉ quãng chạy xe.
- **Giả định nào chưa được xác nhận?** Nếu thiếu giờ sẵn sàng hoặc khối lượng, phải trình phương án điều kiện, không làm số nhỏ đi để vừa xe.

Có thể chọn ghép vào tuyến hiện tại, dùng một nguồn lực khác hoặc chuyển sang khung tiếp theo. Lý do nên thể hiện bằng ràng buộc đã chạm, chẳng hạn “không đủ 15 phút hoàn tất bàn giao kho” thay vì “tuyến bận”. Chi phí chỉ được so sau khi các phương án cùng đáp ứng điều kiện bắt buộc; phương án rẻ hơn nhưng làm mất cam kết cũ không tương đương.

### Đánh giá đúng thời điểm

Phương án được tính lúc 11:00 có thể không còn đúng lúc 14:30 vì lượng thực nhận tăng, khách báo chưa sẵn sàng hoặc tuyến đã phát sinh chờ. Giữ mã lần đánh giá và mốc dữ liệu dùng để tính. Khi phát hành, kiểm lại các dữ kiện quan trọng và năng lực đã giữ; không dùng kết quả cũ để chấp thuận hai yêu cầu tranh cùng một phần dự phòng.

Trong tình huống có hai điều phối viên cùng thao tác, cần bảo đảm chỉ một quyết định được giữ cùng phần năng lực. Yêu cầu còn lại phải được đánh giá lại từ phương án mới đã có hiệu lực. Đây là vấn đề quyền sở hữu và tính nhất quán vận hành, không chỉ là việc màn hình đã tải lại hay chưa.

## 5. Chốt thay đổi và giữ được lịch cũ

Mỗi quyết định nên ghi rõ:

| Thành phần | Nội dung cần lưu |
|---|---|
| Căn cứ cũ | Lần ghé/ngày và phiên bản tuyến đang được thay |
| Phạm vi thay | Thêm điểm, thêm lượng, đổi khung hay thay người; những phần không đổi |
| Giới hạn đã kiểm | Tải, thời gian tại điểm, điều kiện tiếp cận, giờ kho và ca làm |
| Chấp thuận | Ai được quyết định, khách nào cần đồng ý, mốc và bằng chứng |
| Hiệu lực | Thời điểm phát hành, hạn chấp nhận và điều kiện hết hiệu lực |
| Người thực hiện | Người nhận chỉ dẫn mới, phần việc cũ phải thu hồi nếu có |
| Dấu vết phản hồi | Đã gửi, đã tiếp nhận, bị từ chối hoặc chưa biết kết quả |
| Kế hoạch dự phòng | Người quyết định khi hàng chưa sẵn sàng, thực nhận tăng hoặc xe không thể tiếp tục |

Đối với một điểm mới chưa phát hành, có thể giữ năng lực trong thời gian ngắn để khách xác nhận. Hết hạn không có chấp thuận thì giải phóng theo quy tắc và lưu lý do. Đối với chỉ dẫn đã được người thực hiện chấp nhận, việc rút lại cần có phản hồi tương ứng; không đánh dấu đã hủy ngay khi gửi thông báo.

Không sửa mẫu lịch định kỳ để giải quyết một ngoại lệ của ngày hôm nay. Nếu khách A xin lấy muộn riêng ngày D, chỉ sửa lần ghé ngày D bằng hồ sơ ngoại lệ. Nếu đổi giờ lâu dài, đó là thay phiên bản mẫu có ngày hiệu lực và phạm vi ngày áp dụng, tránh làm lịch ngày mai đổi theo một quyết định tạm thời.

Khi thay xe/người, tách **thu hồi công việc chưa thực hiện** với **bàn giao hàng đã nhận**. Xe cũ đã giữ kiện thì hủy phân công không chuyển được trách nhiệm giữ sang xe mới. Phải có công việc bàn giao và xác nhận đúng tập kiện; phần chưa có bằng chứng vẫn mở với bên đang giữ được xác nhận gần nhất.

## 6. Ví dụ hoàn chỉnh: giữ ba điểm cố định và nhận thêm một điểm

### 6.1. Dữ kiện của ngày D

Doanh nghiệp học tập có tuyến `T-D-01`, xe `V1`, nhân viên `N1`. Xe xuất phát rỗng từ kho `H` và chỉ lấy hàng trước khi quay về H. Giới hạn dùng trong kế hoạch đã được duyệt: **240 kg** và **1,80 m³**. Các kiện thông thường tương thích cách xếp; không có yêu cầu thu tiền tại điểm lấy. COD nêu sau là khoản dự kiến thu ở đầu giao người nhận.

Ba lần ghé cố định được kích hoạt cho ngày D:

| Điểm/lần ghé | Khung hoàn tất phục vụ | Thời gian phục vụ | Lượng dự kiến | Căn cứ |
|---|---|---:|---:|---|
| A / `GH-A-D` | 14:00–14:20 | 20 phút | 80 kg; 0,50 m³ | Khách xác nhận toàn bộ phần hàng sẵn sàng lúc 14:00 |
| B / `GH-B-D` | 14:50–15:10 | 20 phút | 70 kg; 0,60 m³ | Khung cố định và danh sách dự kiến ngày D |
| C / `GH-C-D` | 15:40–16:00 | 20 phút | 50 kg; 0,40 m³ | Khung cố định và danh sách dự kiến ngày D |

Trong bài, mỗi khung bao gồm cả bắt đầu và hoàn tất; không được bắt đầu ở cuối khung rồi lấy thêm 20 phút. Hạn hoàn tất bàn giao về H là **16:40**, thời gian dỡ/đối chiếu dự kiến 10 phút. Do đó, kế hoạch phải đến H chậm nhất 16:30. Thời gian chạy xe dưới đây là giả định đã được điều phối xác nhận cho tình huống, chưa tính thêm tình huống chờ ngoài dự kiến.

| Chặng | Phút chạy |
|---|---:|
| H → A | 25 |
| A → B | 25 |
| B → C | 25 |
| C → H | 20 |
| A → X | 10 |
| X → B | 10 |

Tuyến nền phiên bản `v1`: rời H 13:35; phục vụ A 14:00–14:20; đến B 14:45, chờ đến 14:50 và phục vụ đến 15:10; đến C 15:35, chờ đến 15:40 và phục vụ đến 16:00; về H 16:20, hoàn tất bàn giao 16:30.

Tổng dự kiến tuyến nền: **200 kg** và **1,50 m³**. Phần chưa cam kết theo tải là 40 kg và 0,30 m³. Dự phòng trước hạn hoàn tất kho là 10 phút. Những con số này mô tả trạng thái tại lần đánh giá, không phải quyền nhận thêm hàng ở bất kỳ điểm nào.

### 6.2. Phát sinh X và quyết định trước khi xe chạy

Lúc 11:00, X gửi yêu cầu `YC-X-01`: ba kiện `X1`, `X2`, `X3`, tổng 25 kg và 0,20 m³; sẵn sàng từ 14:25 và phải hoàn tất trước 14:45. Cổng phù hợp V1; 10 phút phục vụ đã bao gồm kiểm nhận/ký/xếp. Điểm X nằm trên phương án A → X → B với thời gian đã cho.

Điều phối kiểm tra tuyến đề xuất:

| Mốc | Tuyến nền v1 | Tuyến đề xuất v2 | Kết luận |
|---|---|---|---|
| A | 14:00–14:20 | 14:00–14:20 | Giữ nguyên |
| X | Không có | Đến 14:30; phục vụ 14:30–14:40 | Nằm trong khung X |
| B | 14:50–15:10 | Đến 14:50; phục vụ 14:50–15:10 | Giữ nguyên |
| C | 15:40–16:00 | 15:40–16:00 | Giữ nguyên |
| H | Bàn giao xong 16:30 | Bàn giao xong 16:30 | Còn 10 phút trước hạn 16:40 |

Phương án v2 tận dụng cả khác biệt chặng chạy và khoảng chờ; không giả định điểm mới không mất thời gian. Tải dự kiến tăng thành **225 kg** và **1,70 m³**, còn 15 kg và 0,10 m³ theo hai giới hạn.

Quản lý điều phối chấp thuận phần năng lực cho X; khách xác nhận khung 14:30–14:40 và điều kiện kiểm nhận. N1 nhận chỉ dẫn v2 trước xuất phát. Hệ thống giữ v1 làm căn cứ lịch sử và giữ nguyên mẫu lịch của A/B/C; không phát hành lần ghé X thứ hai khi cùng yêu cầu được gửi lại lúc 11:03.

### 6.3. Thực nhận không giống kế hoạch

Tại X, người gửi chỉ bàn giao được `X1` và `X2`, tổng 20 kg và 0,15 m³; `X3` chưa sẵn sàng. Quy tắc dịch vụ giả định cho phép nhận từng kiện trong đợt nếu người gửi xác nhận phạm vi. N1 kiểm nhận đúng hai kiện, có bảng kê `BG-X-01`, ghi X3 chưa nhận và không tạo kết quả đã lấy cho toàn đợt.

Nhân viên không tự chờ quá 14:40 vì sẽ ảnh hưởng B. Phần X3 trở thành công việc còn mở có chủ thể: X cần xác nhận giờ sẵn sàng mới; điều phối đánh giá phương án quay lại hoặc khung sau. Lần ghé X đã kết thúc với kết quả lấy một phần, nhưng yêu cầu YC-X-01 chưa hoàn tất toàn bộ.

Tại B, số cân/đo trong cùng phạm vi được xác nhận là **85 kg và 0,65 m³**, tăng 15 kg và 0,05 m³ so với lượng dự kiến. Các kiện vẫn phù hợp dịch vụ; nguồn lực và thời gian phục vụ không thay đổi trong tình huống. Không tự dùng quyền “lịch cố định” để bỏ qua tải: N1 gửi số thực tế, điều phối tính lại trước khi chấp nhận phần tăng.

| Đoạn sau điểm | Tải theo số thực nhận đang được chấp nhận | Thể tích | Đối chiếu giới hạn |
|---|---:|---:|---|
| A | 80 kg | 0,50 m³ | Trong giới hạn |
| X | 100 kg | 0,65 m³ | Chỉ cộng X1/X2 |
| B | 185 kg | 1,30 m³ | 80 + 20 + 85 |
| C | 235 kg | 1,70 m³ | 80 + 20 + 85 + 50 |

Sau khi bảo vệ phần C đã cam kết, V1 chỉ còn **5 kg** và **0,10 m³**. Hai giới hạn vẫn phải được xét độc lập. B được nhận tăng theo quyết định có lưu căn cứ; không sửa lượng khai ban đầu thành 85 kg để che mất chênh lệch.

Lúc 15:08, trước khi V1 rời B, Y đề nghị lấy 10 kg và 0,03 m³ trong khung 15:20–15:40. Phương án đi B → Y → C cần lần lượt 15 phút chạy, 10 phút phục vụ và 20 phút chạy. Nếu V1 rời B lúc 15:10, đến Y 15:25, xong 15:35, đến C 15:55 và xong C 16:15: **vi phạm khung C**. Đồng thời tổng tải nếu nhận thêm Y là **245 kg**, vượt giới hạn 240 kg dù thể tích chỉ 1,73 m³.

Vì có hai ràng buộc không đạt, Y không được ghép vào V1. Điều phối có thể xét V2 hoặc khung khác, nhưng phải có đánh giá/chấp thuận riêng mới báo lấy được. Trong kết quả của ví dụ này, **Y chưa được xác nhận có xe thay thế**; không tự cộng hàng Y vào tải hoặc báo Y đã được nhận dịch vụ chỉ để khép bảng.

### 6.4. Nhật ký, trạng thái và phần việc còn mở

| Mốc/sự việc | Bằng chứng | Kết quả được phép | Điều bị chặn |
|---|---|---|---|
| N1 nhận v2 | Xác nhận phiên bản tuyến trước xuất phát | X là công việc có hiệu lực cùng A/B/C | Coi gửi thông báo là N1 đã đọc |
| 14:30–14:40 tại X | BG-X-01 nhận X1/X2; X3 chưa sẵn sàng | Nhận giữ hai kiện; lần ghé lấy một phần | Đánh dấu cả YC-X-01 đã lấy đủ |
| Mất mạng sau X | EV-X-01 lưu trên thiết bị, tải lên sau | Giữ dấu vết thời điểm phát sinh và thời điểm tiếp nhận | Tự tạo chuyến mới vì máy chủ chưa thấy |
| EV-X-01 gửi hai lần | Cùng mã sự kiện và nội dung | Một kết quả nhận giữ X1/X2 | Cộng thêm 20 kg hoặc hai kiện lần nữa |
| B tăng lượng | Kết quả kiểm và quyết định dùng năng lực | Nhận 85 kg/0,65 m³, giữ nguyên lượng dự kiến cũ | Tự bỏ phần C để vừa tải |
| Y đề nghị thêm | Hồ sơ không đạt tải và thời gian | Đề xuất phương án khác/chờ xác nhận | Phát lệnh V1 đến Y khi chưa có phương án |
| H nhận cuối tuyến | Danh sách theo kiện và xác nhận nhận | Chuyển nhận giữ cho H trong phạm vi H thực nhận | Coi xe vào cổng là kho đã nhận đủ |

Nếu bản tin v1 cũ được thiết bị gửi lên sau khi N1 đã chấp nhận v2 và hoàn tất X, nó chỉ bổ sung lịch sử tương ứng, không xóa X khỏi hành trình thật. Nếu có mâu thuẫn về xác nhận phiên bản hoặc mã kiện, mở hồ sơ xác minh có chủ thể; không mặc định bản tin đến sau đúng hơn.

H phải đối chiếu cả danh sách đã nhận trên tuyến và danh sách kiểm nhận tại kho. Nếu kho chỉ xác nhận một trong hai kiện X, giữ sai lệch bàn giao của kiện còn lại, không dùng tổng khối lượng đủ để suy đã nhận đủ mã kiện. Việc kết thúc ca của N1 và việc giải quyết sai lệch cần được theo dõi rõ theo quy tắc, không đổi lịch cố định để che công việc tồn.

### 6.5. Từ kết quả lấy đến POD và bảng kê COD

Để thấy vì sao lịch lấy không thay thế kết quả giao, giả sử sau đó hai kiện X thuộc đơn `DH-X`, vận đơn `VD-X`, có chính sách giao riêng từng kiện. COD được phê duyệt: X1 là 300.000 đồng, X2 là 200.000 đồng. X3 chưa được nhận gửi, không thuộc VD-X đang vận chuyển và không bị cộng vào số phải thu của hai kiện này.

- Lần giao `LG-X-01`: khách nhận X1, có POD đúng phạm vi và trả 300.000 đồng; X2 chưa giao vì người nhận vắng.
- Lần giao `LG-X-02`: giao X2, có POD riêng và thu 200.000 đồng.
- POD của X1 được đồng bộ lại sau mất mạng, cùng kết quả cũ: không tạo một lần giao hay khoản thu mới.
- Bảng kê thực nộp `BK-X-01` ghi 490.000 đồng; tổng thực thu được xác nhận là 500.000 đồng, nên còn **10.000 đồng chênh nộp** cần xử lý.

Hai kiện giao xong không làm khoản chênh tự hết. Ngược lại, thiếu nộp 10.000 không biến POD hợp lệ thành giao thất bại. Lịch lấy X đã hoàn tất một phần từ ngày D, yêu cầu lấy nốt X3 vẫn có chủ thể riêng, trong khi giao X1/X2 và đối soát tiền có các điều kiện kết thúc riêng. Không cộng sự kiện quay lại lấy X3 vào số lần giao người nhận của VD-X.

### 6.6. Vì sao chọn cách mô hình hóa này?

1. **Giữ nghĩa vụ cũ bằng phép kiểm quan sát được:** v2 không làm xê dịch khung A/B/C hoặc bỏ điều kiện về kho. Lý do chấp thuận X có cả bảng thời gian và tải, không chỉ “cùng tuyến”.
2. **Bảo toàn lượng và danh tính:** kế hoạch 25 kg của X không bị ghi như thực nhận; hai kiện nhận tạo 20 kg thực tế và phần X3 còn mở. B tăng lượng được lưu thành sai lệch có quyết định, không sửa quá khứ.
3. **Không bán cùng phần dự phòng hai lần:** phần C được giữ khi đánh giá yêu cầu Y; thấy xe lúc đó chưa đầy không có nghĩa năng lực của C được lấy cho Y.
4. **Tách quyết định với truyền tin:** chỉ dẫn có phiên bản, có người xác nhận và có cơ chế xử lý bản tin muộn. Mất mạng không làm nhu cầu hoặc kiện tăng lên.
5. **Không đóng nhầm hàng và tiền:** lấy, giao, nhận giữ tại kho và COD đều được nối bằng tham chiếu nhưng không dùng chung điều kiện hoàn tất.

## 7. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

| Mã | Điều kiện kiểm thử | Kết quả mong muốn |
|---|---|---|
| R1 | Mẫu A lặp hằng ngày, chỉ ngày D xin đổi giờ | Chỉ lần ghé D đổi theo ngoại lệ; ngày kế tiếp giữ mẫu cũ |
| R2 | Cùng YC-X-01 được gửi lại không đổi nội dung | Trả liên kết kết quả đã có; không thêm lần ghé hoặc giữ thêm 25 kg |
| R3 | Đề nghị mới đủ thể tích nhưng vượt kg | Không chấp thuận trên tài nguyên đó; nêu đúng ràng buộc tải |
| R4 | Điểm mới đạt riêng khung của nó nhưng làm C hoàn tất 16:15 | Không phát hành phương án như vẫn đạt mọi lịch cố định |
| R5 | Yêu cầu dùng năng lực đang giữ cho C | Chặn dùng trùng; chỉ giải phóng bằng căn cứ/điều kiện được duyệt |
| R6 | X bàn giao X1/X2, X3 chưa sẵn sàng | Lần ghé lấy một phần; X3 chưa nhận giữ, có chủ thể và phương án tiếp |
| R7 | B có số thực đo tăng trong giới hạn còn lại | Lưu lượng khai và lượng thực tế riêng; quyết định phần tăng có căn cứ |
| R8 | Gửi chỉ dẫn mới nhưng chưa có phản hồi của N1 | Hiển thị chưa xác nhận, không coi v2 đã được áp dụng ngoài hiện trường |
| R9 | EV-X-01 gửi lại đúng mã/nội dung | Một lần nhận giữ, không cộng tải/kiện lần hai |
| R10 | Bản tin cũ đến sau kết quả X đã xác minh | Giữ lịch sử, không tự loại X hoặc đảo kết quả hiện tại |
| R11 | Kho nhận thiếu một mã kiện so với bàn giao tuyến | Tạo sai lệch đúng kiện; không xác nhận đủ theo tổng kg hoặc số lượt quét |
| R12 | Đã giao X1/X2 nhưng thực nộp 490.000 trên thực thu 500.000 | Giữ giao thành công và hồ sơ chênh 10.000 riêng, không sửa COD kế hoạch để cân |

Trước nghiệm thu, đội vận hành cần thống nhất cách xử lý nếu thời gian chạy thực tế vượt giả định. Có thể chuyển quyền quyết định tới điều phối ca, điều xe khác, thông báo đề nghị khung mới hoặc chấp nhận kết quả không đạt có căn cứ. Không sửa hạn cũ sau sự việc để mọi điểm đều có màu xanh; nếu có sửa đổi đã được chấp thuận thì lưu phiên bản cũ và mới để đánh giá đúng nghĩa vụ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy lịch mẫu làm danh sách xe bắt buộc ghé mọi ngày | Xe đến điểm không có hàng hoặc bỏ điểm phải ghé vì chưa tạo đơn | Chốt cơ chế kích hoạt, tạo lần ghé ngày và giữ căn cứ không có hàng/hủy |
| Mọi phát sinh đều thành một chuyến mới | Cùng đợt bị nhận hai lần, giữ năng lực và tính phí trùng | Phân biệt tăng lượng, quay lại và điểm mới; nối sửa đổi vào yêu cầu gốc |
| Chỉ nhìn kg còn trống | Nhận đủ kg nhưng hết thể tích hoặc không xếp được kiện | Kiểm riêng kg, m³, kích thước/cách xếp và điều kiện từng chặng |
| Chỉ tính thêm quãng chạy, bỏ thời gian phục vụ | Đến điểm mới đúng nhưng trễ điểm cố định và giờ kho | Tính từ đến điểm tới hoàn tất kiểm/ký/xếp, gồm chờ và bàn giao kho |
| Dùng hết lượng chưa nhận của khách cố định cho khách phát sinh | Tới điểm cũ không còn năng lực thực hiện cam kết | Giữ phần đã chấp thuận; chỉ giải phóng bằng thông tin có hiệu lực |
| Gửi thông báo rồi đánh dấu người thực hiện đã nhận việc | Thiết bị ngoại tuyến vẫn làm tuyến cũ, khách bị hứa hai phương án | Theo dõi đã gửi/đã nhận/chưa rõ; cần cơ chế xác nhận và xử lý không phản hồi |
| Đổi mẫu lịch để xử lý riêng ngày D | Các ngày sau bị dời ngoài ý muốn | Sửa lần ghé ngày; chỉ đổi mẫu khi có quyết định lâu dài và ngày hiệu lực |
| Lần ghé có kết quả thì đóng cả yêu cầu, giao và COD | Bỏ sót kiện chưa lấy, giao lại hoặc tiền thiếu nộp | Tổng hợp theo phạm vi và bằng chứng; giữ các nghĩa vụ hàng/tiền còn mở riêng |

## Bài thực hành

### Bài 1 — Thêm lượng vào cùng lần ghé

Xe có giới hạn 180 kg và 1,20 m³. Hai điểm cố định đang giữ tổng 145 kg và 0,95 m³. A đề nghị thêm 20 kg và 0,10 m³, sẵn sàng cùng lúc, làm tăng 5 phút phục vụ. Tuyến nền hoàn tất bàn giao kho lúc 16:20; hạn là 16:30. Nếu nhận thêm thì tất cả khung điểm vẫn đạt, chỉ giờ kho tăng 5 phút. Chưa có yêu cầu nào giữ phần dự phòng.

Yêu cầu: tính tải/thể tích sau bổ sung và thời gian còn lại; xác định đây là sửa lần ghé hay mặc định thêm chuyến; nêu ít nhất ba căn cứ cần chốt trước phát hành. Không suy ra số kiện từ 20 kg khi đề chưa cho số kiện.

### Bài 2 — Phát sinh đến lúc thiết bị ngoại tuyến

Khách B có lần ghé 15:00–15:20 trong tuyến v3. Lúc 14:30, khách đề nghị đổi sang 15:40–16:00, nói hàng chưa sẵn sàng. Điều phối lập phương án v4 và gửi lúc 14:35, nhưng nhân viên đang mất mạng; chưa có xác nhận đã nhận v4. Lúc 15:02, nhân viên ghi nhận tại B “hàng chưa sẵn sàng, không nhận kiện”; bản tin tải lên 15:25. V4 vẫn chưa được chấp nhận ngoài hiện trường. Chính sách tình huống chỉ cho phép điều phối xác nhận đổi khung sau khi người thực hiện phản hồi khả thi và khách đồng ý.

Yêu cầu: lập bảng tách đề nghị, phiên bản đang hiệu lực, sự việc thực tế và phần còn mở tại 15:10/15:30; nêu ai phải xử lý tiếp. Cho biết vì sao không được đánh dấu đã lấy thất bại theo lịch v4 hoặc tự xóa lần ghé theo v3. Không tự kết luận trách nhiệm lỗi hay bồi thường khi chưa có thêm quy định.

### Bài 3 — Nhận một phần, giữ lịch cũ và đối chiếu COD

Tuyến có A và C cố định. Phương án đã được duyệt cho phép ghé thêm X trong 10 phút và không chờ thêm. YC-X có `K1`, `K2`, `K3`, mỗi kiện dự kiến 5 kg; lúc ghé, chỉ K1/K2 sẵn sàng. Người gửi đồng ý bàn giao hai kiện, có bảng kê đúng phạm vi. C vẫn phải được phục vụ đúng khung; chưa có phương án lấy K3. Hai bản tin cùng mã `EV-X-02` cùng mô tả nhận K1/K2 được gửi lên sau khi xe có mạng. Sau đó người nhận nhận K1 trong LG-1 và K2 trong LG-2; COD được phê duyệt tương ứng 150.000 và 250.000 đồng. Hai khoản đều đã thực thu, quỹ nhận nộp tổng 390.000 đồng, chưa có chứng từ khoản bổ sung.

Yêu cầu: lập bảng kết quả lấy theo kiện, số lần nhận giữ được chấp nhận từ hai bản tin, phần nhu cầu còn mở và việc cần giao cho điều phối; tính tổng thực thu/chênh nộp; phân biệt lần ghé lấy với LG-1/LG-2. Không cộng K3 vào COD hoặc tải thực nhận khi chưa được nhận gửi.

### Bài 4 — Hết hạn giữ năng lực trước khi khách trả lời

Tình huống độc lập với ví dụ chính và ba bài trên. Xe V1 có giới hạn 200 kg và 1,50 m³; kế hoạch đang hiệu lực đã giữ 160 kg và 1,10 m³ cho các điểm cố định. Lúc 11:55, điều phối giữ thêm 25 kg và 0,15 m³ cho yêu cầu X gồm X1 (15 kg; 0,10 m³) và X2 (10 kg; 0,05 m³). Phương án này chỉ có giá trị nếu khách chấp thuận **trước 12:00**; đúng 12:00 chưa có trả lời thì phần giữ hết hiệu lực. Chưa phát hành công việc X cho nhân viên.

Lúc 12:01, Y được chấp thuận 20 kg và 0,15 m³ trên V1, đã kiểm đạt thời gian và không ảnh hưởng lịch cố định. X đồng ý lúc 12:03. Không có quyết định hủy Y hay giảm nghĩa vụ cố định. Lúc 12:15, sau đánh giá mới, X chấp thuận đi bằng V2; V2 còn 30 kg và 0,30 m³ sau khi bảo vệ các điểm đã cam kết. Người thực hiện V2 xác nhận chỉ dẫn lúc 12:16. Khung X cho phép phục vụ 14:20–14:35, cần 10 phút; điểm cố định kế tiếp của V2 phải phục vụ trọn trong 14:45–15:00, cần 15 phút, cách X 13 phút chạy.

V2 thực hiện X lúc 14:22–14:32. Chỉ X1 sẵn sàng; người gửi đồng ý nhận tách, có bảng kê cho X1. X2 cần thêm ít nhất 5 phút mới sẵn sàng và chưa có phương án lấy sau. Thiết bị mất mạng, gửi hai lần cùng sự kiện EV-X4 với nội dung nhận X1 khi nối lại lúc 14:50. Không có dữ kiện về giao người nhận hoặc thu COD.

Yêu cầu: lập bảng diễn biến phần năng lực của V1 tại 11:55, 12:00, 12:01 và 12:03; tính kết quả nếu cố nhận X sau Y. Lập bảng kết quả X1/X2 tại 14:50 và phân công bước tiếp theo. Giải thích vì sao không được khôi phục giữ chỗ đã hết hạn, kéo dài phục vụ X hoặc cho hai nhân viên cùng lấy toàn bộ X; nêu ba tiêu chí nghiệm thu cho quá trình này. Không sửa lịch mẫu các ngày sau.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Bổ sung trong cùng lần ghé:** tải mới là 145 + 20 = **165 kg**, thể tích 0,95 + 0,10 = **1,05 m³**. Còn 15 kg và 0,15 m³; hoàn tất kho 16:25, còn **5 phút** trước hạn 16:30. Đây là đề nghị sửa phạm vi/thời gian phục vụ của lần ghé A, không tự tạo thêm một chuyến vì hàng sẵn sàng cùng lúc. Trước phát hành cần chốt ít nhất: phần hàng và mã/số kiện khi có, mốc sẵn sàng, các giới hạn đã giữ, người duyệt, sự đồng ý với điều kiện mới và phản hồi của người thực hiện. Khả thi theo dữ kiện đề bài chưa phải bằng chứng quyết định đã được phát hành hoặc hàng đã được nhận.

2. **Bài 2 — Không biến thông báo thành chỉ dẫn hiệu lực:** v4 mới là phương án đã gửi, chưa thỏa điều kiện xác nhận của tình huống. Bảng đối chiếu phải nêu cả sự việc xảy ra và điều hệ thống đã biết:

| Mốc chốt | Đề nghị và căn cứ đang hiệu lực | Sự việc thực địa đã xảy ra | Điều hệ thống được kết luận | Việc còn mở |
|---|---|---|---|---|
| 15:10 | Khách xin đổi; v4 chưa được xác nhận, v3 chưa được thay theo quy tắc | Nhân viên đã ghi không nhận kiện lúc 15:02 | Chưa nhận bản tin 15:02 nên chưa biết chắc kết quả ngoài hiện trường | Điều phối xác minh với nhân viên, kiểm tính khả thi và chốt phương án với khách |
| 15:30 | V4 vẫn chưa được chấp nhận ngoài hiện trường | Đã biết qua bản tin tải lên 15:25 rằng không nhận kiện tại lần ghé theo v3 | Lưu kết quả không nhận tại v3; không có bằng chứng nhận giữ hàng hay thực hiện v4 | Giao chủ việc xử lý phần chưa lấy; chưa hứa khung mới khi thiếu phản hồi khả thi |

Không đánh giá một lần lấy theo v4 chưa có hiệu lực và không xóa v3 để làm mất dấu việc nhân viên đã làm. Đề bài chưa cho căn cứ kết luận lỗi của bên nào hay mức bồi thường. Nếu về sau v4 được chấp thuận thì lưu một quyết định mới với hiệu lực rõ, không sửa hồi tố rằng nhân viên đã nhận v4 từ 14:35.

3. **Bài 3 — Một kết quả nhận tách và hai lần giao sau đó:** hai bản tin EV-X-02 mô tả cùng sự kiện nên chỉ có **một kết quả nghiệp vụ nhận giữ K1/K2**, gồm hai mã kiện và tổng 10 kg, không phải hai lần nhận thêm cùng hàng.

| Kiện | Kết quả lấy | Kết quả giao đã cho | Tiền thực thu |
|---|---|---|---:|
| K1 | Đã nhận theo bảng kê | Đã giao trong LG-1 | 150.000 đồng |
| K2 | Đã nhận theo bảng kê | Đã giao trong LG-2 | 250.000 đồng |
| K3 | Chưa sẵn sàng, chưa nhận giữ | Chưa có dữ kiện giao | Không suy ra COD hoặc tiền thất thoát |

Tổng thực thu là **400.000 đồng**, thực nộp **390.000 đồng**, chênh chưa xử lý **10.000 đồng**. Không đảo kết quả giao hợp lệ để làm khớp tiền. Điều phối giữ công việc xác nhận giờ sẵn sàng K3 và đánh giá nguồn lực/lần ghé tiếp theo; không chờ thêm làm lỡ C. Một lần ghé lấy đã kết thúc một phần khác với LG-1/LG-2 là hai lần giao người nhận; phần yêu cầu lấy K3 vẫn mở.

4. **Bài 4 — Chấp thuận muộn phải qua lần đánh giá mới:** giữ năng lực cho X không tự kéo dài chỉ vì khách trả lời sau hạn. Dùng bảng của V1 để chứng minh phần dự phòng đã thay đổi:

| Mốc | Phần đang giữ/được chấp thuận trên V1 | Tổng kg và m³ | Phần còn được xét dùng |
|---|---|---|---|
| 11:55 | Cố định + giữ tạm X có hạn | 185 kg; 1,25 m³ | 15 kg; 0,25 m³, vẫn theo quy tắc dự phòng |
| 12:00 | X hết hạn; chỉ nghĩa vụ cố định còn hiệu lực | 160 kg; 1,10 m³ | 40 kg; 0,40 m³ |
| 12:01 | Cố định + Y đã chấp thuận | 180 kg; 1,25 m³ | 20 kg; 0,25 m³ |
| 12:03 | X trả lời muộn; chưa có quyền lấy lại phần Y | Nếu cộng cả X: **205 kg; 1,40 m³** | Vượt **5 kg**; đủ thể tích không làm phương án đạt |

V2 là một quyết định mới lúc 12:15, với căn cứ năng lực riêng và xác nhận người thực hiện 12:16; không phải khôi phục phương án V1. Tại 14:50:

| Phạm vi | Kết quả có căn cứ | Chủ thể/bước tiếp |
|---|---|---|
| X1 | Nhận đúng một kiện, 15 kg và 0,10 m³ theo bảng kê; hai lần gửi EV-X4 chỉ một kết quả | V2 giữ hàng cho đến bàn giao có xác nhận; không giao lại nhiệm vụ lấy X1 cho xe khác |
| X2 | Chưa nhận, còn 10 kg và 0,05 m³ trong nhu cầu; lần ghé X đã lấy một phần | X xác nhận sẵn sàng; điều phối đánh giá công việc lấy nốt và nhận phản hồi người được giao |
| Kế hoạch điểm cố định kế tiếp | Theo thời gian đề cho: rời X 14:32 thì đến 14:45, dự kiến phục vụ đến 15:00; chưa có dữ kiện xác nhận kết quả thực hiện tại điểm này | Giữ chỉ dẫn đã chấp thuận; không lấy thời gian của điểm này để chờ X2 hoặc báo đã hoàn tất trước khi có bằng chứng |

Nếu chờ thêm ít nhất 5 phút thì rời X sớm nhất 14:37, đến điểm sau 14:50 và hoàn tất 15:05, vi phạm khung. Không cần kết luận X2 có thể lên xe lúc nào khác vì đề chưa có phương án mới. Ba tiêu chí nghiệm thu: (a) chấp thuận X lúc 12:03 tạo đánh giá lại, không chiếm lại 25 kg đã hết hạn hoặc tự hủy Y; (b) gửi lại EV-X4 không tăng số kiện/tải đã nhận; (c) phân công tiếp chỉ bao gồm X2 sau khi kiểm nguồn lực, tránh hai người cùng nhận toàn bộ yêu cầu. Không có POD/COD trong dữ kiện bài 4 nên không tự ghi đã giao hay đã thu tiền.

</details>

## Câu hỏi tự kiểm tra

1. Một mẫu lịch đã được duyệt khác một lần ghé của ngày D ở những dữ kiện và bằng chứng nào?
2. Vì sao phần 25 kg khách thường không gửi không đương nhiên là dự phòng còn được bán cho khách phát sinh hôm nay?
3. Cùng điểm lấy nhưng hàng chỉ sẵn sàng sau khi xe rời thì cần xét sửa lần ghé hay một lần ghé mới, và còn thiếu căn cứ gì?
4. Chứng minh điểm mới không làm trễ giờ xe đến các điểm cũ đã đủ để chấp thuận chưa? Nêu hai giới hạn khác phải đối chiếu.
5. Trong ví dụ chính, vì sao Y bị chặn dù V1 còn 0,10 m³ và Y chỉ cần 0,03 m³?
6. Thu hồi phân công trên màn hình có chuyển trách nhiệm giữ các kiện đã nhận sang nhân viên mới không? Cần bằng chứng nào để chốt?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Mẫu lịch** mô tả quy tắc lặp, phạm vi ngày và cơ chế kích hoạt; **lần ghé ngày D** có nhu cầu/khung cụ thể, tài nguyên, phiên bản chỉ dẫn và kết quả ngày đó. Có mẫu chưa chứng minh hôm nay có hàng, xe được giao việc hay đã nhận kiện.
2. Chênh lệch so với thói quen chưa phải xác nhận giảm lượng của ngày hiện tại. Phần năng lực đã giữ cho nghĩa vụ cố định chỉ được giải phóng theo điều kiện có hiệu lực; dùng trước có thể khiến hai khách cùng được hứa một phần tải.
3. Nếu công việc cũ đã kết thúc, cần xét **đề nghị quay lại/lần ghé mới** cho đúng phần chưa lấy, không sửa lịch sử rằng xe đã nhận thêm. Cần giờ sẵn sàng, tập kiện, tải/thời gian, quyền phân công và chấp thuận phương án; trùng địa điểm không tự tạo tính khả thi.
4. Chưa đủ: phải tính thời gian phục vụ/hoàn tất tại điểm, tải từng đoạn, khả năng tiếp cận và hạn hoàn tất dỡ/đối chiếu kho. Chẳng hạn đến C đúng giờ nhưng xong sau 16:00 hoặc về kho không đủ thời gian bàn giao vẫn không đạt.
5. Hai ràng buộc độc lập đều không đạt: sau giữ C, V1 chỉ còn **5 kg** nhưng Y cần 10 kg, dẫn tới 245 kg trên giới hạn 240 kg; hành trình ghé Y còn làm C hoàn tất **16:15**, trễ khung kết thúc 16:00. Dư thể tích không bù được thiếu tải hoặc thời gian.
6. Không. Thu hồi công việc chưa thực hiện khác bàn giao vật lý; người giữ được xác nhận gần nhất vẫn phải theo dõi phần hàng chưa bàn giao. Cần đối chiếu đúng mã kiện/phạm vi, bên giao–nhận, mốc sự việc và bằng chứng chấp nhận của bên nhận, giữ riêng phần thiếu hoặc đang xác minh.

</details>

## Checklist nghiệm thu

- [ ] Mẫu định kỳ, lần ghé ngày, yêu cầu lấy và lần giao người nhận có định danh/phạm vi phân biệt; sửa ngày D không đổi các ngày khác ngoài ý muốn.
- [ ] Từng lần ghé cố định có căn cứ kích hoạt và phần năng lực được giữ rõ đơn vị, hạn và điều kiện giải phóng.
- [ ] Phát sinh được phân loại gửi lại, sửa lượng, quay lại hay điểm mới trước khi tạo công việc hoặc giữ thêm nguồn lực.
- [ ] Bảng cũ–mới kiểm riêng kg, m³, xếp/tiếp cận và tải từng đoạn, không dùng phần đã giữ cho khách khác hai lần.
- [ ] Tính đầy đủ thời gian chạy, chờ, kiểm/ký/xếp và dỡ/đối chiếu kho; xác định khung áp cho bắt đầu hay hoàn tất.
- [ ] Quyết định có người duyệt, chấp thuận khách khi cần, phiên bản và phản hồi người thực hiện; hết hạn giữ chỗ phải đánh giá lại.
- [ ] Kết quả lấy một phần chỉ nhận đúng tập kiện có bằng chứng; phần còn mở có chủ việc và phương án tiếp, không đóng cả yêu cầu.
- [ ] Bản tin trùng hoặc tới muộn giữ dấu vết nguồn và không làm tăng tải/kiện hay đảo kết quả đã xác minh; xung đột có người xử lý.
- [ ] Chuyển xe/người tách thu hồi nhiệm vụ chưa làm khỏi bàn giao kiện đã nhận; kho xác nhận đúng mã kiện, không suy đủ theo tổng kg.
- [ ] Hồ sơ lịch lấy, POD của từng lần giao và bảng kê COD liên kết được nhưng nghiệm thu riêng; chênh tiền không xóa kết quả hàng hợp lệ.

## 8. Ghi nhớ khi rà soát kế hoạch trong ngày

Một kế hoạch linh hoạt tốt không phải kế hoạch thay đổi nhiều, mà là kế hoạch giải thích được **điều gì đã được giữ, phần gì được bổ sung, ai chấp thuận, ai đã nhận chỉ dẫn và hàng thực tế đang ở đâu**. Lịch định kỳ tạo nền ổn định; lần ghé theo ngày, phạm vi kiện và phiên bản quyết định mới cho phép thực hiện nền đó đúng với nhu cầu hôm nay.

Khi nhận phát sinh, bảo vệ nghĩa vụ cũ trước khi dùng phần dự phòng. Khi thực tế lệch kế hoạch, giữ số liệu khai/kiểm nhận và lịch sử riêng để điều phối lại có căn cứ. Kết thúc lấy hàng, giao hàng và đối soát COD cần nối được với nhau nhưng không được thay thế điều kiện hoàn tất của nhau.

## Tài liệu tham khảo

1. [UPS — Pickup and Drop-Offs](https://www.ups.com/us/en/business-solutions/pickup-dropoff-options): đối chiếu cách một nhà vận chuyển phân biệt lịch lấy lặp và lựa chọn kích hoạt theo nhu cầu; điều kiện trên trang thuộc thị trường được nêu, không phải chính sách giả định của bài.
2. [UPS — Smart Pickup](https://www.ups.com/us/en/business-solutions/pickup-dropoff-options/ups-smart-pickup): tra cứu vai trò xác nhận nhu cầu hằng ngày trong một mô hình lịch lấy; không suy rằng tạo nhãn luôn chứng minh hàng đã sẵn sàng hoặc đã nhận giữ.
3. [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tham khảo thông tin sự kiện để phân biệt đối tượng, thời điểm xảy ra và thời điểm được ghi nhận khi đối chiếu bản tin gửi lại hoặc đến muộn; quy tắc điều phối và COD trong bài là mô hình học tập riêng.
