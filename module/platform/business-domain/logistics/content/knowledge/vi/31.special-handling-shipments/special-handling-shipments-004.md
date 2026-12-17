# Xử lý kiện cồng kềnh cần nhiều người bốc xếp hoặc thiết bị hỗ trợ

> **Trọng tâm bài học:** Đặc tả các cổng xác nhận nguồn lực và chuỗi trách nhiệm theo từng kiện cồng kềnh, từ kho đến kết quả nhận hàng và đối soát COD. **Nguyên tắc cốt lõi:** Kế hoạch nguồn lực, xác nhận thực hiện, bằng chứng giao và tiền thu là những sự thật khác nhau; chỉ chuyển trạng thái khi có bằng chứng đúng ngữ cảnh và đúng thẩm quyền, không để quét mã thay thế quyết định chuyên môn.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và công việc xử lý đặc biệt để không sao chép sai trạng thái giữa các đối tượng.
- Đặc tả điều kiện nhận dịch vụ và các cổng xác nhận người, thiết bị, địa điểm theo phương án do đơn vị có thẩm quyền duyệt.
- Mô hình hóa bên chịu trách nhiệm và bằng chứng bắt buộc ở từng lần bàn giao qua kho, trung chuyển và điểm nhận.
- Kiểm chứng quy tắc chuyển trạng thái khi giao một phần, quét trùng, dữ liệu sai thứ tự, mất kết nối hoặc thiếu bằng chứng giao hàng.
- Tính riêng COD khách còn phải trả và tiền đội giao còn phải nộp, rồi viết tiêu chí nghiệm thu không làm sai sự thật nhận kiện.

## 1. Bài toán nghiệp vụ và phạm vi

Một kiện nội thất có thể đến đúng kho, được quét đúng mã và có xe giao, nhưng vẫn chưa đủ điều kiện để thực hiện chặng tiếp theo. Điểm nhận có thể không tiếp cận được theo phương án dịch vụ đã duyệt; đội được phân công chưa có đủ người phù hợp; thiết bị được đặt trước chưa được xác nhận sẵn sàng; hoặc người nhận chỉ đồng ý nhận một phần lô hàng. Nếu hệ thống chỉ có hai nút “đang giao” và “đã giao”, những khác biệt này dễ bị che khuất.

Trong module **BUSINESS_DOMAIN_LOGISTICS**, bài này phân tích cách tiếp nhận yêu cầu, bố trí nguồn lực, quản lý kiện tại kho, bàn giao qua trung chuyển, thực hiện lần giao, đối chiếu bằng chứng và thu hộ đối với hàng cồng kềnh thông thường. Ví dụ dùng đồ nội thất không nguy hiểm. Không áp dụng quy tắc trong bài cho hàng nguy hiểm hay hàng thuộc chế độ chuyên ngành khác.

**Giới hạn quan trọng:** đây không phải hướng dẫn nâng, hạ, chằng buộc, lựa chọn tải làm việc hay thiết kế phương án bốc xếp. Không suy ra số người tối thiểu hoặc khả năng dùng thiết bị chỉ từ một ngưỡng cân nặng hay kích thước tự đặt. Nguồn lực và phương án thao tác phải do người có trách nhiệm, đủ năng lực của đơn vị vận hành xác nhận theo quy trình đã được phê duyệt; chỉ nhân sự được đào tạo và được phép mới thực hiện. BA mô hình hóa quyết định và bằng chứng đó, không thay người chuyên môn ra quyết định kỹ thuật.

## 2. Phân biệt các đối tượng trước khi thiết kế trạng thái

| Đối tượng | Ý nghĩa trong nghiệp vụ | Ví dụ với một bộ nội thất |
|---|---|---|
| Đơn hàng | Cam kết thương mại về các mặt hàng, giá trị và điều kiện mua bán | Đơn DH-740 có sofa và bàn |
| Kiện hàng | Đơn vị vật lý được nhận diện và theo dõi trong mạng lưới | Kiện K-01 là sofa; K-02 là bàn đóng kiện |
| Vận đơn | Hồ sơ thực hiện dịch vụ vận chuyển cho tập kiện và phạm vi dịch vụ xác định | VĐ-740 liên kết K-01 và K-02 |
| Lần giao | Một lần tổ chức đưa một tập kiện tới người nhận theo lịch và địa điểm | LG-01 mang cả hai kiện; LG-02 chỉ giao lại K-02 |
| Công việc xử lý đặc biệt | Công việc tại kho, điểm trung chuyển hoặc điểm nhận, có nguồn lực và điều kiện riêng | CV-01 tiếp nhận tại kho; CV-02 thực hiện tại địa chỉ nhận |
| Sự kiện bàn giao | Sự chuyển trách nhiệm quản lý kiện từ bên giao sang bên nhận | Kho A bàn giao K-01 cho đội giao |
| Khoản thu hộ | Nghĩa vụ tài chính theo phương án thu được chấp thuận | Thu khi giao đủ hoặc thu theo từng phần đã được cho phép |

Một đơn hàng có thể được chia thành nhiều kiện. Một mặt hàng cũng có thể gồm nhiều kiện thành phần. Vì vậy, “đã nhận sofa” không tự động đồng nghĩa “đã nhận đủ các kiện của sofa”. Quan hệ mặt hàng–kiện cần rõ để xử lý trường hợp chỉ đến được một phần bộ sản phẩm.

Trạng thái của lần giao không được sao chép nguyên xi sang mọi kiện, vận đơn hoặc đơn hàng. Nếu chỉ K-01 được nhận, LG-01 có thể kết thúc với kết quả giao một phần; K-02 vẫn cần một quyết định tiếp theo; vận đơn chưa giao đủ. Trạng thái hoàn tất đơn hàng còn tùy quy tắc của hệ thống bán hàng, không do ứng dụng giao nhận tự suy diễn.

## 3. Chốt phạm vi dịch vụ trước khi cam kết giao

“Giao đến địa chỉ” không nói rõ giao tại cổng, điểm tiếp nhận, tầng cụ thể hay vị trí đã thỏa thuận trong cơ sở. Hàng cồng kềnh làm sự mơ hồ này trở thành nguyên nhân điều xe lại, phát sinh phí hoặc tranh chấp trách nhiệm.

### 3.1. Những điều phải được xác nhận

- **Điểm kết thúc dịch vụ:** địa điểm và vị trí bàn giao đã thỏa thuận; dịch vụ lắp đặt, mở bao bì hay mang vào vị trí có nằm trong phạm vi hay không.
- **Thông tin kiện:** mã kiện, mô tả, số lượng, kích thước và khối lượng theo nguồn được ghi nhận; nguồn đo hoặc khai báo và thời điểm xác nhận.
- **Điều kiện tiếp cận:** khung giờ được phép tiếp nhận, yêu cầu đăng ký ra vào, vị trí tiếp nhận và các hạn chế do địa điểm cung cấp.
- **Phương án nguồn lực:** tham chiếu phiên bản phương án, người duyệt, nhóm nhân sự và thiết bị được chấp thuận nếu cần.
- **Người nhận và quyền nhận:** người liên hệ, người có quyền xác nhận, cách xử lý khi người có mặt không phải người được chỉ định.
- **Điều kiện giao một phần và COD:** có được chia lần giao hay không; phần nào được thu ở từng lần; ai được quyền xác nhận thay đổi.
- **Phí và phát sinh:** khoản nào đã nằm trong dịch vụ; thay đổi nào cần xin chấp thuận trước. Báo phí không đồng nghĩa khách đã đồng ý trả phí.

Thông tin tiếp cận do khách cung cấp là đầu vào, không phải chứng nhận rằng phương án có thể thực hiện. Cần tách ba nhãn: **đã khai báo**, **đã được người có trách nhiệm xem xét**, **đã được xác nhận tại thời điểm thực hiện**.

### 3.2. Khi điều kiện thực tế khác điều kiện đã duyệt

Nếu điểm nhận thay đổi hoặc điều kiện tiếp cận không đúng hồ sơ, đội vận hành ghi nhận lý do, giữ công việc ở trạng thái chưa được phép tiếp tục và chuyển cho người phụ trách. Hệ thống phải hỗ trợ hẹn lại, thay đổi dịch vụ có phê duyệt hoặc trả kiện về điểm quản lý phù hợp. Không tạo một luồng “bỏ qua cảnh báo” cho phép người không có thẩm quyền tự chọn cách bốc xếp khác để hoàn tất chỉ tiêu.

## 4. Dữ liệu cần có để điều phối được và truy vết được

Không phải mọi trường đều do người giao nhập lại. BA cần xác định nguồn dữ liệu gốc, ai được sửa và trường hợp nào phải xác nhận lại.

| Nhóm dữ liệu | Nội dung cốt lõi | Quy tắc nghiệp vụ |
|---|---|---|
| Nhận diện | Mã đơn, mã vận đơn, mã kiện, quan hệ kiện thành phần | Không dùng số điện thoại hay tên người nhận làm định danh kiện |
| Thuộc tính kiện | Thông tin khai báo/đo xác nhận, bao bì, tình trạng quan sát | Lưu nguồn, phiên bản; thay đổi có thể buộc đánh giá lại phương án |
| Phạm vi dịch vụ | Điểm nhận, điểm giao, vị trí bàn giao, việc có/không bao gồm | Thay đổi phạm vi cần người có quyền duyệt và bằng chứng chấp thuận liên quan |
| Phương án đã duyệt | Mã phương án, phiên bản, thời hạn/điều kiện áp dụng, người duyệt | Không coi một phương án cũ là mặc nhiên áp dụng cho địa điểm mới |
| Nhân sự | Đội được giao, từng người tham gia, vai trò, xác nhận quyền thực hiện còn hiệu lực | Đủ số tên trong danh sách chưa chứng minh đội đã có mặt hoặc phù hợp |
| Thiết bị | Mã thiết bị/nguồn cung, đặt lịch, xác nhận sẵn sàng, hồ sơ hợp lệ theo quy trình đơn vị | “Đã đặt” khác “đã sẵn sàng”; BA không tự đặt thông số kỹ thuật chấp nhận |
| Lịch và địa điểm | Khung tiếp nhận, đầu mối, điều kiện tiếp cận, thời điểm xác nhận | Cần kiểm tra lại khi đổi lịch, đổi điểm hoặc có thông tin mới |
| Chuỗi trách nhiệm | Bên giao, bên nhận, mã kiện, địa điểm, thời điểm, kết quả kiểm đếm | Phải đối chiếu theo từng kiện, không chỉ tổng số kiện của xe |
| Bằng chứng | Quét mã, tình trạng kiện, xác nhận nhận, bằng chứng giao hàng, bằng chứng từ chối | Mỗi bằng chứng gắn đúng kiện và lần giao; kiểm soát người được xem |
| Tài chính | Phương án COD, số phải thu, số thực thu, giao dịch thu/nộp, bảng kê | Tách tiền hàng thu hộ, phí vận chuyển và phí dịch vụ phát sinh |

Thiếu thông tin ảnh hưởng việc nhận dịch vụ phải tạo yêu cầu bổ sung hoặc trạng thái chờ xác minh. Không tự điền giá trị mặc định “không cần thiết bị” chỉ vì trường thiết bị đang trống. Tương tự, trường “cần nhiều người” không được thay thế hồ sơ nguồn lực đã được xác nhận.

## 5. Luồng nghiệp vụ xuyên suốt và các cổng kiểm soát

Sơ đồ mô tả quyết định nghiệp vụ và hồ sơ, không mô tả cách bốc xếp. Mỗi công việc tại kho, trung chuyển hoặc điểm nhận phải áp dụng cổng xác nhận phù hợp tại chính địa điểm đó.

```mermaid
flowchart TD
    A["Tiếp nhận hồ sơ kiện và phạm vi dịch vụ"] --> B["Người có thẩm quyền duyệt phương án"]
    B --> C{"Nguồn lực và lịch đã được xác nhận?"}
    C -->|Chưa| X["Giữ công việc và giao người xử lý điều kiện thiếu"]
    X --> B
    C -->|Đã xác nhận| D["Kho nhận kiện và xác nhận trách nhiệm"]
    D --> E["Đối chiếu bàn giao qua các điểm trung chuyển nếu có"]
    E --> F["Phát hành lần giao với tập kiện xác định"]
    F --> G{"Điều kiện tại điểm nhận còn phù hợp phương án?"}
    G -->|Không| Y["Tạm dừng phần bị ảnh hưởng và xin quyết định"]
    Y --> B
    G -->|Có| H["Người được phép thực hiện và ghi kết quả từng kiện"]
    H --> I["Đối chiếu bằng chứng và sự kiện đồng bộ"]
    I --> J["Kết thúc lần giao theo kết quả đã xác minh"]
    J --> K["Theo dõi kiện chưa giao và xác nhận bàn giao tiếp"]
    J --> L["Đối chiếu khoản thu với bảng kê và tiền nộp"]
```

Nhánh quay lại duyệt không có nghĩa phải làm lại mọi công việc đã hoàn thành: giữ nguyên bằng chứng cũ, xác định phần bị tác động và phiên bản mới được phép áp dụng. Hai nhánh cuối chạy độc lập; tiền chưa đối soát không làm biến mất kiện chưa giao và ngược lại.

### 5.1. Tiếp nhận và nhận hàng tại kho

1. Tiếp nhận yêu cầu, nhận diện kiện thuộc luồng cồng kềnh và ghi nhận phạm vi dịch vụ.
2. Kiểm tra đủ thông tin để đơn vị có trách nhiệm đánh giá và phê duyệt phương án.
3. Xác nhận lịch, nguồn lực và điểm tiếp nhận theo phương án đã duyệt.
4. Khi nhận thực tế, đối chiếu mã kiện, tình trạng và thông tin khác biệt với hồ sơ.
5. Ghi nhận bên nhận trách nhiệm tại kho và vị trí lưu phù hợp theo quy định của kho.

Việc quét “đến cổng kho” chỉ chứng minh một sự kiện tại cổng nếu đó là ý nghĩa của thiết bị quét. Nó không chứng minh kho đã kiểm đếm, nhận trách nhiệm hoặc hoàn tất công việc xử lý đặc biệt.

### 5.2. Chia kiện, gom chuyến và trung chuyển

Nếu đơn có nhiều kiện, danh sách của mỗi chuyến phải chỉ rõ mã nào được xếp lịch, mã nào thực sự được bàn giao và mã nào còn ở kho. Kiện không đi cùng chuyến không được thừa hưởng trạng thái của kiện khác chỉ vì chung đơn hàng.

Nếu thay đổi cách đóng kiện làm đổi đơn vị theo dõi, phải có sự kiện nghiệp vụ được phép: mã cũ, mã mới, quan hệ nguồn gốc, nội dung và lý do, người xác nhận. Không sửa đè mã kiện cũ để làm mất lịch sử. Nếu chỉ thay bao bì mà không đổi đơn vị theo dõi, ghi nhận thay đổi theo quy trình tương ứng; không tự tạo kiện mới.

Ở mỗi điểm trung chuyển, cần nhận diện công việc mới và điều kiện cần xác nhận lại. Nguồn lực phù hợp ở kho xuất không mặc nhiên đủ cho kho nhận. Bàn giao chỉ hoàn thành khi bên nhận xác nhận tập kiện và các sai lệch được ghi nhận, không chỉ khi bên giao nhấn “đã xuất”.

### 5.3. Chuẩn bị và thực hiện lần giao

Lần giao chỉ được phát hành khi tập kiện, lịch hẹn, phạm vi dịch vụ và nguồn lực đã được xác nhận theo chính sách áp dụng. Trước công việc tại điểm nhận, người có trách nhiệm xác nhận điều kiện thực tế còn phù hợp. Nếu không phù hợp, ghi nhận ngoại lệ và dừng phần công việc bị ảnh hưởng để chờ quyết định, thay vì đổi cách làm ngay trong ứng dụng.

Sau khi có kết quả, ghi nhận riêng cho từng kiện: đã nhận, từ chối, chưa thể bàn giao hoặc cần xác minh. Kết quả nhận phải có bằng chứng theo chính sách. Các kiện chưa giao phải có nơi đang quản lý, bên giữ trách nhiệm và hướng xử lý tiếp theo.

### 5.4. Đóng lần giao và đối soát

Đóng lần giao là kết thúc một lần thực hiện, không phải xóa mọi việc còn tồn. Hệ thống cần cho phép kết thúc LG-01 là “giao một phần” trong khi K-02 chờ hẹn lại và khoản tiền thu đang chờ nộp. Điều kiện đóng vận đơn hay đóng đối soát tài chính phải được đặc tả riêng.

## 6. Tách trạng thái kiện, công việc và lần giao

Một mô hình khả dụng có ba trục độc lập, liên kết bằng bằng chứng:

| Trục | Trạng thái minh họa | Câu hỏi được trả lời |
|---|---|---|
| Kiện hàng | Đã nhận kho; đang lưu kho; đã bàn giao cho chuyến; đang được đội giao quản lý; đã giao; chờ xử lý tiếp | Kiện ở đâu và ai đang chịu trách nhiệm? |
| Công việc đặc biệt | Chờ thông tin; chờ duyệt; chờ nguồn lực; sẵn sàng; đang thực hiện; hoàn tất; tạm dừng; hủy | Công việc có đủ điều kiện và đã có kết quả chưa? |
| Lần giao | Đã lên lịch; đã xuất phát; đến điểm; chờ xác minh; kết thúc giao đủ; kết thúc giao một phần; kết thúc chưa giao được | Lần tổ chức giao này đã đi đến kết quả nào? |

Tên trạng thái trên là đề xuất cho tình huống học tập, không phải bộ mã bắt buộc của mọi doanh nghiệp. BA phải thống nhất ý nghĩa và nguồn sự kiện sinh trạng thái, thay vì chỉ thống nhất tên hiển thị.

### 6.1. Bảng chuyển trạng thái cho công việc

| Từ → đến | Điều kiện nghiệp vụ | Bằng chứng hoặc kiểm soát bắt buộc |
|---|---|---|
| Chờ thông tin → chờ duyệt | Dữ liệu bắt buộc đã được bổ sung | Nguồn thông tin, thời điểm và phiên bản hồ sơ |
| Chờ duyệt → chờ nguồn lực | Phương án/phạm vi đã được người có quyền duyệt | Mã phương án, người duyệt, điều kiện áp dụng |
| Chờ nguồn lực → sẵn sàng | Nguồn lực, lịch và điểm làm việc đã được xác nhận theo quy trình | Xác nhận phù hợp và sẵn sàng, không chỉ phiếu đặt trước |
| Sẵn sàng → đang thực hiện | Người được phép xác nhận điều kiện tại chỗ còn phù hợp | Xác nhận bắt đầu, người chịu trách nhiệm, tập kiện và địa điểm |
| Đang thực hiện → hoàn tất | Có kết quả cho tập kiện và bằng chứng theo yêu cầu | Kết quả từng kiện, bên nhận trách nhiệm, sai lệch nếu có |
| Chưa hoàn tất → tạm dừng | Xuất hiện điều kiện chưa được giải quyết | Mã lý do, kiện bị ảnh hưởng, người quản lý, yêu cầu quyết định tiếp theo |
| Tạm dừng → trạng thái phù hợp để tiếp tục | Nguyên nhân được giải quyết; điều kiện cần được duyệt lại đã được duyệt | Quyết định, phiên bản mới và xác nhận lại những phần bị tác động |

Không cho phép “tạm dừng → hoàn tất” chỉ bằng một quyền bỏ qua tổng quát. Nếu thực tế công việc đã xong nhưng thiếu dữ liệu, đó là luồng bổ sung/xác minh bằng chứng có thẩm quyền, không phải cách bỏ các điều kiện của công việc.

### 6.2. Các bất biến cần giữ

- Một kiện có một bên đang chịu trách nhiệm chính tại một thời điểm nghiệp vụ; tranh chấp bàn giao phải được thể hiện là ngoại lệ, không tạo hai bản ghi đều khẳng định đã nhận chắc chắn.
- Xác nhận nguồn lực không tự tạo bằng chứng giao hàng.
- Hoàn tất công việc tại điểm nhận không tự chứng minh người nhận đã chấp nhận kiện.
- Kiện chỉ chuyển “đã giao” khi bằng chứng đúng kiện, đúng lần giao và đúng điều kiện nhận được chấp nhận.
- Tiền thu đủ không thể thay cho bằng chứng giao; giao đủ không thể thay cho bằng chứng thu và nộp tiền.
- Thay đổi người, thiết bị, địa điểm hoặc tập kiện có thể làm mất hiệu lực xác nhận cũ theo quy trình. Phải đánh giá tác động, không giữ “sẵn sàng” chỉ để khỏi trễ lịch.

## 7. Phân công nhiều người hoặc thiết bị: điều phối khác xác nhận thực hiện

Đối với nhiều người cùng tham gia, “đã phân công đội A” mới là kế hoạch. Hồ sơ thực hiện cần cho biết ai thực sự tham gia và vai trò của họ. Nếu có thay người, phải lưu người thay, người xác nhận thay đổi và điều kiện được phép tiếp tục. Không dùng một tài khoản chung để mọi người cùng ký thay nhau.

Đối với thiết bị hỗ trợ, cần phân biệt:

1. Nhu cầu đã được người có trách nhiệm xác định.
2. Nguồn lực được đặt hoặc giữ chỗ.
3. Nguồn lực được xác nhận sẵn sàng theo hồ sơ và quy trình vận hành áp dụng.
4. Nguồn lực thực tế gắn với công việc đã được ghi nhận.
5. Công việc kết thúc và nguồn lực được giải phóng khỏi lịch điều phối.

Hệ thống có thể cảnh báo lịch chồng chéo, thiếu xác nhận hoặc hồ sơ hết hiệu lực theo dữ liệu quản lý. Nó không được tự kết luận một thiết bị phù hợp chỉ vì còn trống lịch, hoặc cho phép thực hiện vì mọi người đã bấm có mặt. Quyết định chuyên môn vẫn thuộc người được giao trách nhiệm.

Nếu sử dụng đơn vị hỗ trợ được thuê ngoài, phải rõ bên nào xác nhận nhân sự, bên nào kiểm tra hồ sơ, bên nào được quyền nhận bàn giao kiện và bên nào quản lý sự cố. Có đơn đặt dịch vụ không đồng nghĩa nhà cung cấp đã đến hoặc đã nhận trách nhiệm về hàng.

## 8. Nhật ký quét mã: bằng chứng sự kiện, không phải nút sửa sự thật

### 8.1. Nội dung một sự kiện cần có

Một bản ghi nghiệp vụ nên có: mã sự kiện duy nhất; loại sự kiện; mã kiện; công việc/lần giao liên quan; điểm nghiệp vụ; người hoặc thiết bị tạo; thời điểm phát sinh; thời điểm máy chủ nhận; mã lần thao tác trên thiết bị; nguồn online/offline; tham chiếu bàn giao hoặc bằng chứng; và kết quả tiếp nhận của hệ thống.

Cần tách hai thời điểm vì dữ liệu phát sinh trước có thể đến máy chủ sau. Khi đồng hồ thiết bị không đáng tin, phải lưu dấu hiệu chất lượng thời gian và đưa trường hợp mâu thuẫn đi xác minh. Không dùng quy tắc đơn giản “thời gian muộn nhất thắng”.

### 8.2. Quét trùng

- Thiết bị gửi lại cùng mã sự kiện sau mất kết nối: máy chủ trả lại kết quả đã ghi nhận, không sinh lần bàn giao, trạng thái, phí hoặc khoản thu thứ hai.
- Hai mã sự kiện khác nhau nhưng cùng kiện, cùng loại sự kiện và cùng ngữ cảnh: đánh dấu khả năng trùng nghiệp vụ để đối chiếu. Không tự xóa chỉ vì gần thời gian nhau, vì có thể là hai lần tiếp cận thật.
- Quét nhận một kiện đang được ghi là do bên khác quản lý: kiểm tra chứng từ bàn giao; nếu thiếu, mở ngoại lệ. Không tự đổi bên chịu trách nhiệm theo người quét mới nhất.

Dữ liệu gốc và kết quả xác minh cần được giữ lại trong phạm vi lưu trữ được cho phép. Một bản ghi bị loại khỏi tính trạng thái vẫn phải có lý do và quan hệ với bản ghi được chấp nhận.

### 8.3. Mất kết nối và cập nhật sai thứ tự

Khi offline, thiết bị phải cho thấy rõ thao tác đang chờ đồng bộ. Tình trạng “đã lưu trên máy” không được trình bày với điều phối như “máy chủ đã xác nhận”. Nếu chính sách cho phép tiếp tục offline, điều kiện cho phép và các thao tác được làm phải được đặc tả trước; thiếu kết nối không mặc nhiên cho phép bỏ kiểm soát nguồn lực hoặc quyền thực hiện.

Ví dụ, xác nhận người nhận đã nhận K-01 có thể về máy chủ trước sự kiện đội giao nhận K-01 từ kho. Hệ thống không nên lập tức phủ nhận sự kiện đến sau, cũng không nên tự coi mọi sự kiện đến trước là hợp lệ. Phải kiểm tra mã kiện, quan hệ bàn giao, thời điểm nghiệp vụ, bằng chứng và quyền của người xác nhận. Nếu đủ chuỗi bằng chứng, dựng lại trạng thái theo quy tắc; nếu thiếu, giữ sự kiện ở chờ xác minh và hiển thị trạng thái đang tranh chấp/chưa xác thực phù hợp.

Nếu sau đó xác nhận giao hàng bị ghi sai, tạo quyết định điều chỉnh có lý do và thẩm quyền, liên kết tới sự kiện gốc. Không xóa âm thầm bằng chứng giao hoặc dùng một sự kiện “về kho” để làm như việc giao chưa từng được ghi nhận.

## 9. Bằng chứng giao hàng và chuỗi bàn giao

Bằng chứng giao hàng phải trả lời được: **kiện nào, ở lần giao nào, ai nhận theo quyền nào, kết quả gì, khi nào và có điều kiện/ngoại lệ nào**. Ảnh một món đồ trước nhà hoặc dữ liệu vị trí chỉ là chứng cứ hỗ trợ; tự nó không chứng minh người nhận đã chấp nhận hàng.

| Mốc | Cần chứng minh | Không được suy ra chỉ từ |
|---|---|---|
| Kho tiếp nhận | Kiện được kiểm đếm/tiếp nhận và bên quản lý đã xác nhận | Xe đến cổng hoặc người gửi báo đã giao |
| Bàn giao cho đội vận chuyển | Tập kiện thực tế, bên giao, bên nhận và sai lệch | Danh sách dự kiến của chuyến |
| Hoàn tất công việc đặc biệt | Công việc có kết quả, nguồn lực và xác nhận theo quy trình | Đội có mặt hoặc thiết bị được đặt |
| Người nhận chấp nhận | Kết quả của từng kiện và xác nhận hợp lệ | Ảnh có mặt tại địa chỉ hoặc thu tiền |
| Kiện chưa giao quay về | Nơi quản lý mới và xác nhận tiếp nhận thực tế | Đội giao bấm “trả kho” khi còn trên đường |

Nếu người nhận không thể dùng hình thức xác nhận mặc định, phải có phương án thay thế được doanh nghiệp chấp thuận trước, xác định người có quyền duyệt và bằng chứng cần thiết. Không cho nhân viên tự ký tên người nhận.

Ảnh, chữ ký, địa chỉ và thông tin liên hệ có thể chứa dữ liệu cá nhân. Chỉ thu thập những gì cần chứng minh dịch vụ, hạn chế ảnh không liên quan trong nhà người nhận, phân quyền xem/tải và áp dụng thời hạn lưu theo chính sách. Quyền điều phối không tự động bao gồm quyền tải toàn bộ ảnh nhận hàng của mọi tuyến.

## 10. Giao một phần và COD: phải tách hai sổ nghiệp vụ

Giao một phần có hai câu hỏi độc lập:

1. Những kiện nào thực sự được người nhận chấp nhận?
2. Theo thỏa thuận có hiệu lực, số COD phải thu ở kết quả đó là bao nhiêu?

Không chia COD theo số kiện hoặc tỷ trọng khối lượng một cách tự động. Giá trị mặt hàng có thể không trùng giá trị từng kiện; một mặt hàng có thể nằm trong nhiều kiện; điều kiện thanh toán có thể yêu cầu thu một lần. Chỉ được thu theo phần khi có chính sách và phương án phân bổ được bên có quyền chấp thuận.

### 10.1. Các số phải theo dõi riêng

- Tổng COD của vận đơn theo phiên bản nghĩa vụ hiện hành.
- COD được phép thu trong lần giao và kết quả nhận cụ thể.
- Số tiền thực thu, phương thức, người thu và tham chiếu giao dịch.
- Số tiền đã nộp và được xác nhận nhận tiền; khoản điều chỉnh/hoàn tiền đã được duyệt.
- Số còn phải thu từ khách và số đội giao còn phải nộp về, tính theo các giao dịch hợp lệ.

Không trừ phần COD “dự kiến sẽ thu” khỏi số phải thu còn lại. Không tính một giao dịch lặp do đồng bộ lại là lần thu mới. Phí phát sinh chưa được chấp thuận không được tự cộng vào COD tiền hàng.

### 10.2. Khi tiền không khớp

Nếu kết quả nhận kiện có bằng chứng hợp lệ nhưng số tiền không đúng nghĩa vụ được phép thu, tạo ngoại lệ đối soát có người xử lý, hạn xử lý và tài liệu liên quan. Không đảo kiện từ “đã giao” thành “chưa giao” để làm tiền có vẻ khớp. Ngược lại, nếu thu tiền nhưng chưa có bằng chứng giao hợp lệ, ghi nhận khoản tiền theo thực tế và giữ kết quả giao ở chờ xác minh; tiền không làm hợp thức hóa trạng thái kiện.

Bảng kê COD cần cho phép đi từ khoản thu tới vận đơn, lần giao, tập kiện/kết quả liên quan và chứng từ nộp tiền. Điều chỉnh phải giữ nguyên lịch sử, có quyền phê duyệt và không cho tự bù chênh lệch giữa hai khách không liên quan.

## 11. Ma trận ngoại lệ để BA đặc tả luồng thay thế

| Tình huống | Phản ứng nghiệp vụ cần có | Bằng chứng và việc tiếp theo |
|---|---|---|
| Thông tin kiện thực nhận khác hồ sơ | Chưa cho sử dụng xác nhận phương án cũ khi khác biệt ảnh hưởng điều kiện áp dụng | Ghi khác biệt, người xác minh và quyết định đánh giá lại |
| Thiếu người phù hợp hoặc thiếu xác nhận sẵn sàng | Công việc chờ nguồn lực/tạm dừng; không tự cho đủ điều kiện vì sắp trễ lịch | Nguồn lực thiếu, điều phối phụ trách, quyết định đổi lịch hoặc bổ sung được phép |
| Thiết bị đặt trước không có mặt | Không coi công việc sẵn sàng; chuyển điều phối xác minh | Phiếu đặt, tình trạng xác nhận thực tế và hướng xử lý được phê duyệt |
| Điều kiện tiếp cận khác hồ sơ | Tạm dừng phần việc bị ảnh hưởng; xin quyết định trong phạm vi thẩm quyền | Khác biệt thực tế, kiện đang do ai quản lý, lịch hẹn mới nếu có |
| Người nhận chỉ nhận một phần | Kiểm tra quyền giao tách và điều kiện COD; ghi từng kiện | Bằng chứng nhận/từ chối, phương án tiền được phép, hướng đi phần còn lại |
| Phát hiện hư hỏng hoặc nghi thiếu bộ phận | Ghi ngoại lệ tình trạng và phạm vi ảnh hưởng; không buộc người nhận ký “nguyên vẹn” | Mã kiện, tình trạng, bên đang giữ trách nhiệm và hồ sơ xử lý |
| Quét lại cùng sự kiện | Không sinh thêm tác động nghiệp vụ | Liên kết bản gửi lại và trả lại kết quả cũ |
| Sự kiện giao về trước sự kiện xuất | Kiểm tra chuỗi bằng chứng; không dùng thứ tự đến máy chủ làm thứ tự thực tế | Thời gian nghiệp vụ, bàn giao và quyết định chấp nhận/chờ xác minh |
| COD thực thu hoặc tiền nộp lệch | Mở ngoại lệ tài chính, tách khỏi sự thật nhận kiện | Giao dịch thu, bảng kê, khoản nộp, người xử lý chênh lệch |
| Lần giao kết thúc nhưng kiện chưa giao chưa về kho | Giữ trách nhiệm ở bên đang thực quản lý; theo dõi việc bàn giao tiếp | Không tự chuyển vị trí về kho theo thao tác đóng lần giao |

Mỗi ngoại lệ cần có người chịu trách nhiệm xử lý và điều kiện thoát. Một nhãn “có vấn đề” nhưng không có hàng đợi công việc tiếp theo sẽ khiến kiện và khoản tiền bị treo ngoài tầm theo dõi.

## 12. Sản phẩm mẫu: hai kiện nội thất, một lần giao chưa đủ

### 12.1. Dữ kiện học tập

Đây là tình huống giả định, độc lập với các hệ thống thực tế.

- Đơn DH-740 gồm một sofa trong K-01 và một bàn trong K-02. Mỗi mặt hàng tương ứng đúng một kiện trong ví dụ này.
- Vận đơn VĐ-740 theo dõi cả hai kiện. Tổng COD là **7.200.000 đồng**, không gồm phí dịch vụ khác.
- Trước khi giao, bên có quyền đã chấp thuận nhận và thu theo phần: K-01 là **4.800.000 đồng**, K-02 là **2.400.000 đồng**. Không có quyền thay đổi phân bổ tại hiện trường.
- LG-01 được lập cho cả hai kiện. Công việc tại điểm nhận sử dụng đội và thiết bị theo phương án PA-17 phiên bản 2 do đơn vị có trách nhiệm duyệt. Bài không quy định thông số thiết bị hay cách thao tác.
- Hồ sơ ban đầu chỉ ghi thiết bị đã được giữ lịch. Xác nhận thiết bị sẵn sàng và điều kiện tại điểm nhận được bổ sung trước khi công việc bắt đầu; chỉ sau đó công việc mới được phép sang trạng thái đang thực hiện.
- Cả hai kiện được đội giao nhận từ kho theo biên bản BG-51 lúc 08:30. Sau đó thiết bị của đội mất kết nối; các thao tác được lưu chờ đồng bộ theo quy trình offline đã cho phép cho chuyến này.
- Lúc 10:10, người nhận chấp nhận K-01; bằng chứng ghi đúng mã kiện, LG-01 và quyền nhận. Người nhận chưa nhận K-02 do muốn đổi lịch, không phải do hư hỏng. Chính sách giao tách của ví dụ cho phép kết quả này.
- Khoản thực thu có chứng từ ở LG-01 là **4.800.000 đồng**. Sự kiện giao K-01 được máy chủ nhận lúc 11:05; BG-51 đến máy chủ lúc 11:08. Một bản gửi lại của sự kiện giao K-01 có cùng mã sự kiện đến lúc 11:09.
- K-02 được kho tiếp nhận lại theo BG-52 lúc 13:20. Trước thời điểm này, không có bằng chứng kho đã nhận lại kiện.
- Bảng kê tiền của đội cho LG-01 phải nộp **4.800.000 đồng**; chứng từ tiền đã nộp và được xác nhận chỉ là **4.500.000 đồng**. Không có khoản điều chỉnh hoặc hoàn tiền đã được duyệt.

### 12.2. Điểm kiểm chứng trong ca

1. Vì sao thời điểm “đã giữ lịch thiết bị” chưa đủ để bắt đầu công việc?
2. Khi bản ghi giao K-01 đến trước BG-51, hệ thống nên ghi gì, kiểm tra gì và chưa được khẳng định điều gì?
3. Sau khi xác minh BG-51 và bằng chứng giao, kết quả của K-01, K-02, LG-01 và VĐ-740 khác nhau thế nào?
4. Bản gửi lại lúc 11:09 tác động bao nhiêu lần tới trạng thái và COD?
5. Lúc 12:00, K-02 đang do ai quản lý? Sự kiện nào cho phép đổi bên quản lý?
6. Khách còn phải trả bao nhiêu theo dữ kiện? Đội giao còn thiếu tiền nộp bao nhiêu? Hai khoản này có được gộp không?

### 12.3. Gợi ý đối chiếu

<details>
<summary>Xem đối chiếu sáu điểm kiểm chứng của sản phẩm mẫu</summary>

1. **Cổng nguồn lực:** giữ lịch chỉ chứng minh có kế hoạch. Xác nhận sẵn sàng theo quy trình và xác nhận điều kiện thực tế mới đáp ứng cổng được mô tả trong tình huống. Không suy ra tính phù hợp kỹ thuật từ dữ liệu đặt lịch.
2. **Thứ tự sự kiện:** lúc 11:05, lưu bản ghi giao và bằng chứng đúng ngữ cảnh, nhưng đánh dấu chuỗi bàn giao đang thiếu để xác minh theo thiết kế. Sau khi BG-51 tới, đối chiếu thời điểm phát sinh, tập kiện, hai bên và tính hợp lệ của bằng chứng. Trong tình huống các bằng chứng đều hợp lệ, máy chủ dựng lại chuỗi nhận từ kho lúc 08:30 rồi nhận tại điểm giao lúc 10:10. Không dùng 11:08 làm thời điểm đội mới nhận kiện thực tế.
3. **Kết quả:** K-01 đã giao; K-02 chưa giao, chờ thực hiện tiếp theo. LG-01 kết thúc giao một phần. VĐ-740 chưa giao đủ và còn phần việc đối với K-02; DH-740 được hệ thống bán hàng phản ánh theo quy tắc hoàn tất đơn của nó, không tự động hoàn tất toàn bộ.
4. **Gửi lại:** bản gửi lại cùng mã sự kiện tạo **không tác động mới**: kết quả giao và khoản thu hợp lệ vẫn chỉ được ghi nhận một lần. Giao dịch thu có định danh riêng cũng phải được chống ghi nhận lặp, không chỉ chống lặp trạng thái kiện.
5. **Trách nhiệm:** lúc 12:00, K-02 vẫn do đội giao quản lý theo chuỗi bằng chứng của ví dụ. BG-52 lúc 13:20 xác nhận kho nhận lại; thao tác kết thúc LG-01 không đủ thay thế BG-52. LG-02 nếu được lập sau này chỉ mang K-02, không tạo nghĩa vụ giao lại K-01.
6. **Tiền:** khách còn phải trả cho K-02 là 7.200.000 − 4.800.000 = **2.400.000 đồng**. Khoản đội giao chưa nộp đủ ở LG-01 là 4.800.000 − 4.500.000 = **300.000 đồng**. Đây là hai quan hệ đối soát khác nhau. Không đòi khách trả thêm 300.000 đồng để bù thiếu nộp của đội; cũng không đánh dấu K-01 chưa giao để che chênh lệch. Mở hồ sơ đối soát 300.000 đồng và giữ đầy đủ chứng từ thu, nộp, bảng kê.

</details>

### 12.4. Bộ quyết định đầu ra hoàn chỉnh cho LG-01

| Điều kiện hoặc mốc | Quyết định áp dụng | Đầu ra và người/việc tiếp theo |
|---|---|---|
| Chỉ có giữ lịch thiết bị | Chưa cho bắt đầu công việc | Điều phối bổ sung xác nhận; giữ tham chiếu PA-17 phiên bản 2 |
| Đã bổ sung các xác nhận bắt buộc, điều kiện không thay đổi | Cho người được phép bắt đầu trong phạm vi đã duyệt | Lưu người xác nhận, tập kiện, địa điểm và thời điểm bắt đầu |
| 11:05, bằng chứng giao đến nhưng BG-51 chưa có trên máy chủ | Lưu bằng chứng, chưa coi chuỗi bàn giao đã được xác minh | Hồ sơ chờ xác minh gắn K-01 và LG-01; không xóa dữ liệu gốc |
| 11:08, BG-51 hợp lệ được đối chiếu với bằng chứng nhận | Chấp nhận chuỗi đội nhận lúc 08:30, khách nhận K-01 lúc 10:10 | K-01 đã giao; K-02 chưa giao, do đội giữ; LG-01 được kết thúc giao một phần; VĐ-740 chưa giao đủ |
| 11:09, nhận lại đúng mã sự kiện đã xử lý | Trả kết quả cũ, không tạo tác động lần hai | Nhật ký liên kết bản gửi lại; không tăng số kiện giao hoặc số tiền thu |
| 12:00, chưa có xác nhận kho nhận K-02 | Không nhập tồn kho khả dụng chỉ vì đóng LG-01 | Tiếp tục giao trách nhiệm K-02 cho đội đang giữ và theo dõi việc bàn giao về |
| 13:20, kho xác nhận BG-52 cho K-02 | Chuyển trách nhiệm K-02 theo bàn giao hợp lệ | Kho nhận quản lý; K-02 chờ hẹn tiếp, chưa phải đã giao; lần giao mới chỉ lập cho phần chưa giao |
| Có chứng từ thu 4.800.000 đồng và chứng từ nộp 4.500.000 đồng | Hạch toán nghiệp vụ thu một lần, mở lệch nộp 300.000 đồng | Bảng kê LG-01 còn thiếu nộp 300.000 đồng do đầu mối đối soát xử lý; khách còn phải trả 2.400.000 đồng, không bị cộng khoản thiếu nộp |

Bộ đầu ra này được kiểm thử bằng AC-01, AC-04 đến AC-09 bên dưới; hồ sơ ngoại lệ phải có người nhận xử lý và thời hạn theo chính sách đơn vị. Nếu BG-51 tới nhưng không khớp tập kiện hoặc quyền xác nhận, hàng tương ứng **tiếp tục chờ xác minh**, không tự chấp nhận chỉ vì đã có đủ số bản ghi.

**Lý do thiết kế:**

1. **Ba trục trạng thái tách biệt** giữ được kết quả giao một phần mà vẫn theo dõi được K-02; nếu dùng một trạng thái vận đơn duy nhất, điều phối dễ mất việc hẹn lại.
2. **Bằng chứng gắn phiên bản và thẩm quyền** cho phép biết quyết định nào cho phép bắt đầu; không biến dữ liệu đặt lịch thành khẳng định thiết bị phù hợp hoặc công việc an toàn.
3. **Giữ cả thời điểm nghiệp vụ và nhận máy chủ** cho phép kiểm chứng nhánh mất kết nối, còn định danh sự kiện/giao dịch bảo đảm gửi lại không tạo thêm lần giao hay khoản thu.
4. **Hai quan hệ tiền độc lập** phân biệt 2.400.000 đồng chưa thu của khách với 300.000 đồng đội chưa nộp, nên không sửa trạng thái K-01 hoặc thu sai người để cân bảng kê.

## 13. Tiêu chí nghiệm thu tiêu biểu

Các tiêu chí dưới đây kiểm tra kết quả nghiệp vụ, không kiểm tra kỹ thuật bốc xếp.

### AC-01: Không nhầm đặt lịch với sẵn sàng

**Cho trước** công việc có phương án được duyệt và phiếu giữ lịch thiết bị nhưng chưa có xác nhận sẵn sàng bắt buộc, **khi** người dùng yêu cầu bắt đầu, **thì** hệ thống không cho chuyển đang thực hiện, nêu điều kiện còn thiếu và giữ nhiệm vụ điều phối tương ứng. Không tự điền xác nhận thay người có trách nhiệm.

### AC-02: Thay đổi nguồn lực có lưu vết

**Cho trước** công việc đã sẵn sàng, **khi** một nhân sự hoặc thiết bị được thay, **thì** lưu giá trị trước/sau và người yêu cầu; áp dụng quy tắc đánh giá lại phần xác nhận chịu tác động. Người không có quyền không thể tự xác nhận phần chuyên môn cần duyệt.

### AC-03: Kiểm đếm theo kiện tại trung chuyển

**Cho trước** chuyến dự kiến bàn giao K-01 và K-02, **khi** bên nhận chỉ xác nhận K-01, **thì** chỉ K-01 có bàn giao được chấp nhận. K-02 tạo ngoại lệ đối chiếu; không được chuyển cả đơn hoặc cả chuyến thành đã nhận đủ.

### AC-04: Giao một phần có bằng chứng độc lập

**Cho trước** LG-01 có hai kiện và được phép giao tách, **khi** chỉ K-01 có bằng chứng nhận hợp lệ, **thì** K-01 được ghi đã giao; K-02 chưa giao, có lý do và bên quản lý; lần giao thể hiện giao một phần, vận đơn chưa giao đủ.

### AC-05: Gửi lại sự kiện không nhân đôi nghiệp vụ

**Cho trước** máy chủ đã chấp nhận sự kiện giao và giao dịch thu gắn với định danh tương ứng, **khi** thiết bị gửi lại cùng định danh sau mất kết nối, **thì** trả lại kết quả cũ; không sinh thêm bàn giao, kết quả giao, khoản thu hoặc phí. Hai định danh khác nhau nhưng nghi trùng nghiệp vụ phải được đối chiếu theo quy tắc riêng.

### AC-06: Sự kiện đến sai thứ tự

**Cho trước** máy chủ nhận bằng chứng giao trước bản ghi bàn giao từ kho, **khi** chưa đủ chuỗi bằng chứng, **thì** giữ dữ liệu gốc và trạng thái xác minh rõ ràng. **Khi** bản ghi còn thiếu tới và kiểm tra hợp lệ, **thì** dựng lại trạng thái theo thời điểm nghiệp vụ và quan hệ sự kiện, không đảo kết quả chỉ vì thứ tự nhận mạng.

### AC-07: Không đồng nhất trạng thái offline với đã xác nhận

**Cho trước** thiết bị mất kết nối và được phép lưu một thao tác offline, **khi** thao tác đã lưu cục bộ, **thì** hiển thị đang chờ đồng bộ. Điều phối không nhìn thấy đó là xác nhận của máy chủ; sau đồng bộ, thiết bị nhận kết quả chấp nhận hoặc lý do chờ xác minh, không chỉ thông báo “gửi thành công”.

### AC-08: Sai lệch COD không sửa sự thật giao hàng

**Cho trước** K-01 được nhận hợp lệ, thực thu 4.800.000 đồng nhưng chỉ xác nhận đã nộp 4.500.000 đồng, **khi** đối soát, **thì** mở chênh lệch 300.000 đồng thuộc hồ sơ nộp tiền. K-01 vẫn đã giao; nghĩa vụ khách còn lại không tăng vì thiếu tiền nộp của đội giao.

### AC-09: Kiện chưa giao không tự trở về kho

**Cho trước** lần giao kết thúc giao một phần và K-02 còn do đội giao quản lý, **khi** chưa có xác nhận kho nhận lại, **thì** không hiển thị K-02 ở tồn kho có thể phân công tiếp tại kho. Khi có BG-52 hợp lệ, cập nhật trách nhiệm và vị trí theo sự kiện đó.

### AC-10: Điều chỉnh và quyền truy cập

**Cho trước** người dùng yêu cầu sửa kết quả giao hoặc nghĩa vụ COD, **khi** không có quyền tương ứng hoặc thiếu bằng chứng quyết định, **thì** không áp dụng điều chỉnh. Nếu được duyệt, giữ bản gốc, bản điều chỉnh, lý do, người duyệt và tác động liên quan. Người chỉ cần xem tiến độ không được tự động tải ảnh hoặc chữ ký ngoài phạm vi được phép.

## 14. Chỉ số vận hành và sản phẩm phân tích đầu ra

Chỉ số phải giúp tìm nguyên nhân, không khuyến khích bỏ bước xác nhận để tăng tốc độ giao.

- **Tỷ lệ công việc bị giữ do nguồn lực:** số công việc chưa qua cổng nguồn lực trên số công việc được xếp lịch trong kỳ; tách thiếu thông tin, thiếu người, thiếu xác nhận thiết bị và điều kiện địa điểm thay đổi.
- **Tỷ lệ lần giao kết thúc giao một phần:** số lần giao kết thúc giao một phần trên tổng lần giao đã kết thúc; không trộn với tỷ lệ kiện giao thành công vì đơn vị đo khác nhau.
- **Thời gian chờ quyết định ngoại lệ:** từ lúc ghi nhận ngoại lệ tới khi có quyết định được phép thực hiện tiếp. Tách thời gian chờ bên ngoài khỏi thời gian xử lý nội bộ nếu có đủ bằng chứng.
- **Độ trễ đồng bộ:** khoảng thời gian máy chủ nhận so với thời điểm phát sinh có chất lượng thời gian chấp nhận được; các thiết bị lệch đồng hồ cần được phân loại riêng.
- **Tỷ lệ thiếu chuỗi bàn giao/bằng chứng nhận:** số hồ sơ còn thiếu bằng chứng bắt buộc trên số hồ sơ cần đối chiếu, theo mốc chốt số liệu rõ ràng.
- **Chênh lệch COD chưa giải quyết:** theo dõi cả số hồ sơ, số tiền và tuổi hồ sơ; tách chưa thu từ khách khỏi đã thu nhưng chưa nộp đủ.

Sau khi phân tích, BA nên có một bộ đầu ra liên kết được với nhau: từ điển đối tượng và mã trạng thái; sơ đồ luồng kho–trung chuyển–đội giao–người nhận; ma trận quyền quyết định; bảng cổng điều kiện; danh mục sự kiện quét và quy tắc xử lý trùng/sai thứ tự; danh mục bằng chứng; quy tắc COD; các luồng ngoại lệ và bộ tiêu chí nghiệm thu theo từng kiện.

Điểm cốt lõi của luồng hàng cồng kềnh không phải thêm một cờ “hàng nặng” vào vận đơn. Đó là giữ được mối liên hệ giữa **kiện thực tế, công việc được phép thực hiện, nguồn lực đã được xác nhận, bên chịu trách nhiệm và bằng chứng kết quả**, trong cả trường hợp giao bình thường lẫn giao một phần, gián đoạn dữ liệu và lệch tiền thu hộ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cho bắt đầu vì thiết bị đã được giữ lịch | Nhầm kế hoạch với xác nhận sẵn sàng; đội tới nơi nhưng thiếu điều kiện được phép thực hiện | Sai: `đã đặt = sẵn sàng`. Đúng: kiểm tra các xác nhận theo phương án còn hiệu lực, giữ công việc chờ nguồn lực và giao điều phối xử lý phần thiếu |
| Đánh dấu cả vận đơn đã giao khi một kiện được nhận | Gộp đơn, kiện và lần giao thành một đối tượng; phần hàng còn lại mất khỏi hàng đợi | Ghi kết quả từng mã kiện, tổng hợp lần giao là giao một phần và giữ vận đơn chưa giao đủ; phần chưa giao phải có người giữ và hướng xử lý |
| Dùng bản ghi đến máy chủ sau cùng để ghi đè trạng thái | Không xét mất kết nối và chất lượng đồng hồ; bản ghi xuất kho đến muộn có thể làm kiện đã giao quay lại đang vận chuyển | Lưu cả hai thời điểm, đối chiếu quan hệ bàn giao và quyền xác nhận; thiếu bằng chứng thì chờ xác minh, không tự đảo trạng thái |
| Chặn mọi lần quét tiếp theo của cùng mã kiện | Dùng mã kiện làm khóa chống trùng cho mọi sự kiện; lần nhận lại ở kho hoặc lần giao lại hợp lệ bị mất | Chống gửi lại theo định danh sự kiện; phân biệt loại sự kiện, công việc và lần giao. Hai định danh khác nhau nhưng nghi trùng phải được đối chiếu, không xóa tất cả |
| Đóng lần giao rồi tự nhập mọi kiện chưa giao về kho | Nhầm kết thúc công việc với chuyển trách nhiệm; kho có tồn khả dụng không có thật và có thể phân công trùng | Giữ bên quản lý thực tế cho tới khi có bàn giao kho nhận đúng kiện; chỉ cập nhật tồn theo xác nhận nhận kho hợp lệ |
| Chia đều COD theo số kiện hoặc khối lượng | Coi giá trị tiền trùng với đơn vị vật lý; có thể thu sai khi một mặt hàng nằm trong nhiều kiện | Dùng phương án thu theo phần đã được chấp thuận và phiên bản nghĩa vụ; chưa có phương án thì xin quyết định, không tự chia |
| Sửa kiện thành chưa giao để bảng kê COD cân | Trộn bằng chứng nhận hàng với nghĩa vụ nộp tiền; mất sự thật giao và có thể đòi khách trả lại | Giữ kết quả nhận có bằng chứng, mở hồ sơ lệch thu/nộp đúng quan hệ, gắn chứng từ và người xử lý; mọi điều chỉnh phải có lý do, quyền và lưu vết |

## Bài thực hành

Bốn bài dưới đây là dữ liệu giả định **độc lập** với nhau và với DH-740; không cộng dồn tiền hoặc sự kiện giữa các bài. Chỉ phân tích hồ sơ và quy tắc nghiệp vụ, không đề xuất cách thao tác bốc xếp.

### Bài 1. Nhận diện tập kiện tại điểm trung chuyển

**Đầu vào:** DH-810 mua một tủ M-81 gồm hai kiện thành phần K-81A và K-81B. VĐ-810 liên kết cả hai. Bảng kê BG-81 dự kiến bàn giao cả hai từ kho A cho kho B; kho B mới xác nhận nhận K-81A, K-81B chưa xác định đã tới. Chưa có lần giao tới khách và chưa có bằng chứng khách nhận.

**Đầu ra yêu cầu:** lập bảng quan hệ bốn đối tượng đơn–kiện–vận đơn–lần giao; lập kết quả đối chiếu BG-81 theo từng kiện và một yêu cầu xử lý thiếu kiện. Nêu rõ thông tin nào chưa được khẳng định, không tự gán bên quản lý chắc chắn cho kiện đang tranh chấp.

### Bài 2. Đổi điểm nhận sau khi xác nhận nguồn lực

**Đầu vào:** CV-82 cho K-82 có phương án PA-82 phiên bản 1 đã duyệt tại điểm P1, nhân sự được phép đã phân công và thiết bị đã xác nhận sẵn sàng theo quy trình. Trước khi bắt đầu, khách yêu cầu chuyển sang P2. Theo chính sách giả định, đổi địa điểm làm phần xác nhận điều kiện tiếp cận mất hiệu lực cho tới khi người phụ trách có thẩm quyền xem xét lại. Chưa có xác nhận cho P2; quyền của người điều phối không bao gồm duyệt phần chuyên môn này.

**Đầu ra yêu cầu:** ghi quyết định có/không cho bắt đầu, trạng thái phù hợp, tối thiểu bốn dữ liệu phải lưu khi thay đổi và hai tiêu chí Cho trước–Khi–Thì: một tiêu chí chặn và một tiêu chí cho tiếp tục sau phê duyệt. Không tự đặt số người hay lựa chọn thiết bị mới.

### Bài 3. Khôi phục chuỗi bằng chứng sau mất kết nối

**Đầu vào:** K-91 được kho A xác nhận quản lý từ ngày trước. LG-91 chỉ có K-91; hồ sơ nguồn lực và quyền tiếp tục offline đều hợp lệ. Sự kiện BG-91 xác nhận kho giao và đội nhận lúc 09:00 nhưng máy chủ nhận lúc 10:12. E-91 là kết quả khách chấp nhận K-91 lúc 10:00, gắn đúng LG-91, quyền nhận và bằng chứng hợp lệ, đến máy chủ lúc 10:10. Bản gửi lại E-91 đến lúc 10:13 giữ nguyên định danh. Các thời điểm nghiệp vụ được xác minh đáng tin; không có COD trong bài này.

**Đầu ra yêu cầu:** lập bảng phản ứng máy chủ tại 10:10, 10:12, 10:13; nêu trạng thái nào là chờ xác minh, chuỗi trách nhiệm sau đối chiếu và số tác động mới do bản gửi lại. Bổ sung phản ứng nếu BG-91 khi tới lại chứa mã kiện khác.

### Bài 4. Thiết kế nghiệm thu giao một phần và lệch nộp COD

**Đầu vào:** VĐ-104 gồm K-104A và K-104B thuộc DH-104. Tổng COD 4.500.000 đồng, được bên có quyền duyệt thu theo phần: A là 3.000.000 đồng, B là 1.500.000 đồng. LG-104 mang cả hai; các điều kiện công việc đã được xác nhận hợp lệ. Khách chỉ nhận A, có bằng chứng đầy đủ; B được phép hẹn lại và vẫn do đội giao giữ. Chứng từ thu hợp lệ T-104 là 3.000.000 đồng; tiền đã nộp được xác nhận là 2.800.000 đồng, không có điều chỉnh/hoàn tiền. T-104 bị gửi lại đúng định danh một lần. Chưa có xác nhận kho nhận B.

**Đầu ra yêu cầu:** lập kết quả từng kiện, lần giao, vận đơn; tính tiền khách còn phải trả và tiền đội còn phải nộp. Viết bốn tiêu chí nghiệm thu kiểm tra giao tách, gửi lại giao dịch thu, trách nhiệm kiện B và chênh lệch nộp; chỉ rõ đầu mối nghiệp vụ cần nhận việc còn tồn.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:**

| Đối tượng | Ghi nhận phù hợp |
|---|---|
| Đơn DH-810 | Có mặt hàng M-81, cần đủ hai kiện thành phần để đối chiếu đầy đủ mặt hàng |
| Kiện | K-81A đã được kho B xác nhận nhận; K-81B chưa được kho B xác nhận, mở sai lệch bàn giao |
| Vận đơn VĐ-810 | Theo dõi hai kiện, chưa thể kết luận trung chuyển nhận đủ hoặc giao khách hoàn tất |
| Lần giao | Chưa được lập theo dữ kiện, không tạo lần giao giả chỉ từ bảng kê trung chuyển |

Đối chiếu BG-81: dự kiến 2 kiện, xác nhận nhận 1, còn 1 kiện cần xác minh. Giao đầu mối đối chiếu kho A–B tìm bản ghi bàn giao/xác nhận liên quan, giữ lịch sử và trách nhiệm xác minh thay vì khẳng định chắc K-81B ở B. Không có bằng chứng khách nhận nên không kiện nào được ghi đã giao khách; số kiện trong bảng kê là kế hoạch, không phải kết quả kiểm đếm.

**Bài 2:** không cho bắt đầu tại P2; CV-82 chuyển tạm dừng/chờ xác minh thay đổi theo bộ trạng thái đã thống nhất. Lưu ít nhất P1→P2, người yêu cầu và thời điểm, PA-82 phiên bản 1 cùng phần xác nhận bị tác động, người có quyền nhận xử lý; khi được duyệt lưu thêm quyết định/phiên bản áp dụng và xác nhận lại bắt buộc. Không xóa hồ sơ P1 hoặc coi mọi xác nhận cũ đều vô hiệu nếu không bị tác động.

- **Chặn:** Cho trước chưa có xác nhận điều kiện P2, khi điều phối yêu cầu bắt đầu, thì từ chối chuyển đang thực hiện, hiển thị phần thiếu và giao việc tới người có quyền, vì phân công không thay thế phê duyệt.
- **Tiếp tục:** Cho trước người có quyền đã duyệt thay đổi và mọi xác nhận chịu tác động đã có hiệu lực cho P2, khi người được phép xác nhận điều kiện thực tế còn phù hợp và yêu cầu bắt đầu, thì cho chuyển đang thực hiện và ghi tham chiếu hồ sơ mới. Như vậy việc tiếp tục có căn cứ chứ không chỉ bỏ cảnh báo.

**Bài 3:**

| Mốc nhận trên máy chủ | Phản ứng đúng |
|---|---|
| 10:10 nhận E-91 | Giữ bản gốc và bằng chứng, đánh dấu chuỗi thiếu BG-91; chưa khẳng định đã xác minh trọn chuỗi giao |
| 10:12 nhận BG-91 hợp lệ | Đối chiếu cùng kiện/lần giao và quyền; dựng chuỗi kho A → đội lúc 09:00 → khách lúc 10:00, chấp nhận K-91 đã giao và LG-91 giao đủ |
| 10:13 nhận lại E-91 | Trả kết quả đã xử lý, không thêm kết quả nhận hoặc bàn giao; tác động mới bằng 0 |

Thứ tự nhận mạng không phải thứ tự chuyển trách nhiệm. Nếu BG-91 chứa kiện khác, nó không bổ sung bằng chứng còn thiếu cho K-91: giữ hồ sơ K-91 chờ xác minh, giao người xử lý sai lệch và không sửa mã trên bản gốc cho khớp.

**Bài 4:** K-104A đã giao, K-104B chưa giao và đội giao vẫn quản lý; LG-104 giao một phần, VĐ-104 chưa giao đủ. Khách còn phải trả 4.500.000 − 3.000.000 = **1.500.000 đồng**; đội còn phải nộp 3.000.000 − 2.800.000 = **200.000 đồng**. Hai khoản không bù trừ vì có đối tượng nghĩa vụ khác nhau.

1. **Giao tách:** Cho trước quyền giao tách và bằng chứng A hợp lệ, khi chốt kết quả LG-104, thì ghi A đã giao, B chưa giao với lý do hẹn lại, LG-104 giao một phần và VĐ-104 chưa giao đủ; không chuyển cả hai thành đã giao.
2. **Gửi lại khoản thu:** Cho trước T-104 đã được chấp nhận, khi nhận lại cùng định danh, thì số thực thu vẫn 3.000.000 đồng, trả kết quả cũ; không tạo thêm nghĩa vụ hay giao dịch thu.
3. **Trách nhiệm B:** Cho trước chưa có kho xác nhận nhận B, khi đóng lần giao, thì giữ đội giao là bên quản lý và chưa nhập B vào tồn kho khả dụng. Điều phối nhận việc theo dõi bàn giao/hẹn lại vì đóng lần giao không di chuyển kiện.
4. **Đối soát:** Cho trước có chứng từ thu/nộp như đề bài, khi chốt bảng kê, thì mở thiếu nộp 200.000 đồng cho đầu mối đối soát, gắn T-104 và chứng từ nộp; giữ A đã giao và không tăng số khách phải trả để bù khoản thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quét “đến cổng kho” không tương đương kho đã nhận trách nhiệm về kiện?
2. Hoàn tất công việc hỗ trợ tại điểm nhận và khách chấp nhận kiện khác nhau ở bằng chứng nào?
3. Vì sao danh sách nhân sự được phân công không thể thay cho ghi nhận người thực tế tham gia?
4. Điều gì có thể sai nếu áp dụng “bản cập nhật nhận sau cùng luôn thắng” khi thiết bị lệch đồng hồ hoặc mất kết nối?
5. Có thể kết thúc một lần giao trong khi vận đơn chưa giao đủ và tiền chưa đối soát xong không? Cần giữ lại việc gì?
6. Vì sao quyền xem tiến độ không nên tự động cho phép tải toàn bộ ảnh và chữ ký giao hàng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Quét cổng chỉ chứng minh sự kiện tại điểm quét theo ý nghĩa đã đặc tả. Nhận trách nhiệm còn cần đúng tập kiện, kiểm đếm/tình trạng, bên giao–nhận và xác nhận theo chính sách; suy diễn từ vị trí khiến chênh lệch bị che mất.
2. Công việc hỗ trợ cần kết quả và xác nhận thực hiện theo phương án; khách chấp nhận cần bằng chứng đúng kiện, đúng lần giao và người có quyền nhận. Công việc có thể xong nhưng khách từ chối nhận, nên hai kết quả không được tự thay nhau.
3. Phân công là kế hoạch, còn thực tế có thể thay người hoặc thiếu người. Lưu từng người thực hiện, quyền còn hiệu lực và quyết định thay đổi giúp truy vết ai chịu trách nhiệm, không dùng tài khoản chung hoặc chữ ký thay.
4. Sự kiện bàn giao cũ có thể tới muộn và ghi đè kết quả nhận hợp lệ; đồng hồ sai cũng có thể tạo chuỗi tưởng như hợp lý nhưng không có thật. Cần xem thời điểm nghiệp vụ, chất lượng thời gian, quan hệ sự kiện và bằng chứng; thiếu thì chờ xác minh thay vì chọn mốc lớn nhất.
5. Có, nếu chính sách đóng lần giao cho phép và kết quả từng kiện đã được ghi đúng. Phải giữ bên quản lý và hướng xử lý kiện chưa giao, việc thu còn lại/nộp tiền, hồ sơ lệch cùng người nhận xử lý; đóng lần giao không phải đóng mọi nghĩa vụ.
6. Ảnh và chữ ký có thể chứa dữ liệu cá nhân vượt nhu cầu xem tiến độ. Phân quyền theo nhiệm vụ, giới hạn thu thập/xem/tải và thời hạn lưu giảm việc lộ dữ liệu; ảnh cũng chỉ là một thành phần bằng chứng, không mặc nhiên xác nhận nhận hàng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện có mã riêng và liên kết rõ với đơn, vận đơn, mặt hàng/kiện thành phần và các lần giao liên quan.
- [ ] Phạm vi dịch vụ, điểm bàn giao và điều kiện giao tách/COD có phiên bản được bên có quyền chấp thuận; phí chưa duyệt không tự cộng vào COD.
- [ ] Bắt đầu công việc bị chặn khi chỉ có giữ lịch hoặc thiếu xác nhận bắt buộc; chỉ người được phép thực hiện theo phương án được duyệt, không tự suy ngưỡng kỹ thuật.
- [ ] Thay đổi người, thiết bị, tập kiện hoặc địa điểm lưu trước/sau và yêu cầu xác nhận lại đúng phần chịu tác động trước khi tiếp tục.
- [ ] Từng bàn giao có tập kiện thực nhận, hai bên, thời điểm, sai lệch và bên quản lý tiếp; đóng lần giao không tự nhập kiện về kho.
- [ ] Giao một phần được kiểm thử bằng kết quả riêng từng kiện, lý do chưa giao, bằng chứng nhận, lần giao giao một phần và vận đơn chưa giao đủ.
- [ ] Gửi lại cùng định danh sự kiện hoặc giao dịch không tạo thêm bàn giao, khoản thu hay phí; nghi trùng khác định danh có luồng đối chiếu.
- [ ] Nhật ký giữ thời điểm phát sinh và nhận máy chủ; dữ liệu sai thứ tự/thiếu chuỗi hoặc đồng hồ không đáng tin không bị ghi đè âm thầm.
- [ ] Offline hiển thị chờ đồng bộ và chỉ cho phép phạm vi đã được phê duyệt; có kết quả chấp nhận/chờ xác minh sau đồng bộ, không chỉ báo đã gửi.
- [ ] Đối soát tính riêng khách còn phải trả và đội còn phải nộp từ chứng từ hợp lệ; lệch tiền có hồ sơ/người xử lý, không đảo trạng thái giao để cân tiền.
- [ ] POD gắn đúng kiện, lần giao, quyền nhận; ảnh/chữ ký được giới hạn xem, tải và lưu theo nhiệm vụ, không để nhân viên ký thay người nhận.
- [ ] Bộ AC có cả luồng đủ điều kiện, nhánh bị chặn, giao tách, gửi lại, sai thứ tự và lệch COD; mỗi ngoại lệ có điều kiện thoát và đầu mối chịu trách nhiệm.

## Tài liệu tham khảo

Các nguồn an toàn dưới đây dùng để xác định loại trách nhiệm, hồ sơ và thẩm quyền cần hỏi đơn vị vận hành, không thay thế quy trình được duyệt hoặc hướng dẫn pháp lý tại địa bàn áp dụng. Khi tra cứu trên cổng chính thức, dùng đúng tên tài liệu/chương mục nêu dưới đây; bài học không dùng chúng để suy số người, tải cho phép hay phương án thao tác.

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/): tra cứu mục Standards → EPCIS & CBV để tham khảo mô tả sự kiện truy xuất, thời điểm sự kiện, địa điểm và ngữ cảnh nghiệp vụ trong nhật ký bàn giao; không coi chuẩn này là quy tắc COD của doanh nghiệp.
2. [Health and Safety Executive — Manual handling at work](https://www.hse.gov.uk/): tra cứu hướng dẫn Manual handling at work để phân định trách nhiệm đánh giá công việc với trách nhiệm ghi nhận/phê duyệt trong hệ thống khi xử lý hàng cồng kềnh thông thường.
3. [OSHA — 29 CFR 1910.178, Powered industrial trucks](https://www.osha.gov/): tra cứu mục Operator training của tiêu chuẩn này khi doanh nghiệp có sử dụng xe công nghiệp thuộc phạm vi đó, để đặt câu hỏi về hồ sơ đào tạo, quyền vận hành và người xác nhận; không áp tiêu chuẩn Hoa Kỳ mặc nhiên cho mọi địa bàn hoặc mọi loại thiết bị hỗ trợ.
