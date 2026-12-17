# Đối chiếu xe đến với lịch chuyến và bảng kê dự kiến

> **Trọng tâm bài học:** Gắn đúng lần xe đến với chuyến, chặng, điểm dỡ và phiên bản bảng kê để ra quyết định cho dỡ có căn cứ. **Nguyên tắc cốt lõi:** Xe đã đến hoặc được phép dỡ không chứng minh kho đã thực nhận đủ kiện; mọi điều chỉnh phải giữ nguồn, thẩm quyền và lịch sử đối chiếu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt lần xe đến, chuyến/chặng, bảng kê và sự kiện nhận kiện để xác định đúng phạm vi bàn giao.
- Xác lập bộ dự kiến theo điểm dỡ và phiên bản bảng kê đã được chấp nhận, không cộng trùng mã kiện.
- Phân loại xe đến đúng cửa sổ, thay xe hợp lệ và sai lệch chặn dựa trên bằng chứng cụ thể.
- Thiết kế hồ sơ đối chiếu và quyết định cho dỡ có điều kiện, chỉ rõ người duyệt và phần việc còn bị chặn.
- Kiểm chứng quy tắc quét trùng, cập nhật sai thứ tự và đối soát sau mất kết nối bằng ca nghiệm thu quan sát được.
- Giữ ranh giới giữa nhận xe, thực nhận kiện, bằng chứng giao hàng và đối chiếu tiền COD khi tra soát.

Một xe đứng trước cổng kho chưa có nghĩa là kho đã nhận đủ hàng của một chuyến. Xe có thể đến đúng nơi nhưng thuộc chuyến khác, dùng biển số thay thế chưa được cập nhật, mang bảng kê cũ hoặc chở ghép hàng của nhiều điểm dỡ. Nếu kho cho dỡ theo thông tin suy đoán, chênh lệch sau đó rất khó quy về đúng lần bàn giao.

Bài học tập trung vào quyết định nghiệp vụ tại đầu vào của kho nhận: **xe này đang thực hiện chặng nào, kho dự kiến nhận những kiện nào theo phiên bản bảng kê nào, và xe có được chuyển sang bước dỡ tải hay phải chờ làm rõ?** Đây là điểm nối giữa điều phối trung chuyển và vận hành kho, chưa phải bước xác nhận đã nhận đủ kiện.

Các mã, thời gian và ngưỡng trong bài là dữ liệu minh họa cho hàng hóa thông thường. Doanh nghiệp phải thống nhất ngưỡng và thẩm quyền riêng; không coi các giá trị minh họa là quy định áp dụng chung.

## 1. Ranh giới của việc đối chiếu khi xe đến

Đầu vào gồm lịch chuyến, thông tin điều chỉnh đã được phê duyệt, bảng kê gửi đến kho nhận và thông tin xe thực tế tại cổng. Đầu ra là một hồ sơ xe đến đã gắn đúng chuyến/chặng, có kết quả đối chiếu và hướng xử lý rõ ràng.

Ba kết luận cần tách biệt:

| Kết luận | Chứng cứ tối thiểu | Không được suy ra |
|---|---|---|
| Xe đã đến kho | Ghi nhận xe tại địa điểm nhận, thời điểm đến và người/thiết bị ghi nhận | Tất cả kiện dự kiến đang nằm trên xe |
| Đủ điều kiện chuyển sang dỡ tải | Đã nhận diện đúng chặng, xác định bộ dự kiến có hiệu lực, xử lý hoặc phê duyệt các sai lệch chặn | Kho đã tiếp nhận quyền quản lý từng kiện |
| Kho đã thực nhận kiện | Sự kiện nhận kiện trong bước dỡ/kiểm nhận, có mã kiện và bằng chứng theo quy trình | Mọi kiện cùng vận đơn đã được nhận, hoặc đơn hàng đã được giao thành công |

Trong bài này, “bộ dự kiến” là danh sách kiện kho nhận phải dùng để đối chiếu cho một chặng và một điểm dỡ, tại một phiên bản đã xác định. “Cho dỡ” là quyết định cho phép bắt đầu công việc; việc xếp được cửa dỡ nào còn phụ thuộc năng lực bến và điều phối kho.

Ranh giới trách nhiệm cũng cần được ghi riêng. Kho có thể chịu trách nhiệm trông giữ xe ở khu chờ nhưng chưa nhận trách nhiệm về số lượng kiện trong thùng. Điểm chuyển trách nhiệm hàng hóa phải theo thỏa thuận bàn giao của doanh nghiệp và bằng chứng thực nhận, không mặc nhiên lấy thời điểm xe qua cổng.

## 2. Phân biệt đối tượng để không gắn nhầm chuyến

### 2.1. Các đối tượng nghiệp vụ

| Đối tượng | Vai trò trong đối chiếu | Ví dụ |
|---|---|---|
| Lịch chuyến | Kế hoạch vận hành, cửa sổ đến, kho nhận và trạng thái điều phối | Lịch `LC-1806-018` đến kho B |
| Chuyến | Một lượt vận chuyển đã được định danh | `CH-018` có thể qua kho A, B rồi C |
| Chặng/điểm dỡ | Phạm vi hàng phải bàn giao tại lần dừng cụ thể | Chặng `CH-018-A-B`, điểm dỡ B |
| Xe và rơ-moóc/thùng, nếu được quản lý riêng | Phương tiện thực hiện, có thể được thay thế hợp lệ | Biển số xe thực tế khác biển số kế hoạch |
| Bảng kê | Tập dòng hàng dự kiến đi theo chặng, có mã và phiên bản | `BK-018-B`, phiên bản 3 |
| Kiện hàng | Đơn vị vật lý cần quét/kiểm nhận ở bước tiếp theo | `K-00081` |
| Vận đơn | Hồ sơ vận chuyển mà một hay nhiều kiện được gắn vào | `VD-405` gồm 3 kiện |
| Đơn hàng | Nhu cầu thương mại, không phải đơn vị đếm lúc nhận xe | Một đơn có thể tách qua nhiều vận đơn |
| Lần giao | Một lần thực hiện giao tại đích cuối | Lần giao thứ hai của `VD-405`, không phải lần xe đến kho B |
| Lần xe đến | Một sự kiện xe trình diện tại kho nhận | `DEN-B-0047` gắn với chặng A–B |

Không đồng nhất “120 dòng bảng kê”, “120 vận đơn” và “120 kiện”. Một dòng có thể đại diện một kiện hoặc một nhóm kiện tùy cấu trúc dữ liệu. Khi dùng tổng kiện, phải nêu rõ tổng được tính theo mã kiện duy nhất và thuộc điểm dỡ nào.

### 2.2. Thứ tự tìm chuyến phù hợp

Nên tìm theo mã chuyến/chặng từ lệnh vận chuyển hoặc mã trình diện, sau đó kiểm tra kho nhận, điểm dỡ, ngày vận hành và trạng thái chuyến. Biển số, người lái và giờ dự kiến là thông tin kiểm chứng, không phải khóa duy nhất.

Lý do không dùng biển số làm khóa chuyến:

- Một xe có thể chạy hai vòng trong cùng ngày.
- Xe được điều chuyển hoặc thay thế trước khi đến kho.
- Một chuyến có thể đổi xe trong hành trình nhưng vẫn cần giữ liên kết hàng hóa và bàn giao.
- Hai lần đến khác nhau của cùng xe không được gộp chỉ vì cùng biển số.

Nếu hệ thống tìm được nhiều chuyến ứng viên, phải để người có thẩm quyền chọn và ghi lý do. Không tự chọn chuyến gần giờ nhất rồi coi như đã xác định đúng chuyến. Một mã chuyến đúng nhưng kho nhận sai cũng không đủ điều kiện tiếp nhận.

## 3. Xác định dữ liệu dự kiến có hiệu lực

### 3.1. Mỗi nguồn trả lời một câu hỏi khác nhau

| Nguồn | Câu hỏi được trả lời | Giới hạn |
|---|---|---|
| Lịch chuyến và lịch sử điều chỉnh | Chuyến có dự kiến đến đây không, vào khoảng nào? | Lịch không chứng minh hàng đã lên xe |
| Lệnh thay xe được duyệt | Biển số thực tế có phải thay thế hợp lệ? | Tin nhắn chưa được xác thực không tự trở thành lệnh duyệt |
| Bảng kê đã chốt tại kho gửi | Những kiện nào được khai báo đi theo chặng? | Chưa phải số thực nhận tại kho đến |
| Bản bảng kê được kho nhận chấp nhận | Kho nhận đang dùng phiên bản nào để đối chiếu? | Có thể chưa bao gồm đề nghị bổ sung đang chờ xử lý |
| Hồ sơ bàn giao đầu đi, niêm phong nếu có | Đầu gửi bàn giao theo phạm vi và tình trạng nào? | Niêm phong phù hợp không thay cho kiểm nhận từng kiện |
| Ghi nhận thực tế tại cổng | Xe nào đã trình diện, lúc nào, ở đâu? | Không chứng minh toàn bộ nội dung trong thùng |

Các nguồn có thể nằm trong TMS, WMS hoặc sổ theo dõi được kiểm soát. Điều quan trọng không phải tên công nghệ mà là vận hành biết nguồn nào được dùng, ai duyệt thay đổi và khi hệ thống mất kết nối thì bằng chứng tạm được lưu ở đâu.

### 3.2. Khóa phiên bản trước khi kết luận

Không nên đối chiếu xe đến với một bảng kê “mới nhất” luôn thay đổi mà không lưu phiên bản. Hồ sơ phải lưu:

- Mã bảng kê, phiên bản và thời điểm chốt tại đầu gửi.
- Thời điểm kho nhận nhận dữ liệu; trạng thái chấp nhận hoặc chờ duyệt.
- Phạm vi chặng và điểm dỡ của bảng kê.
- Tổng mã kiện duy nhất thuộc phạm vi đó.
- Phiên bản làm căn cứ cho lần đối chiếu và người xác lập căn cứ.

Một đề nghị bổ sung bảng kê có thể tới sau xe. Trong tình huống đó, giữ lại kết quả đối chiếu theo bản đã dùng và mở một lần đối chiếu bổ sung khi bản mới được chấp nhận. Không âm thầm thay danh sách dự kiến để làm mất dấu chênh lệch ban đầu.

Ví dụ, bảng kê phiên bản 3 có 120 kiện dành cho kho B. Phiên bản 4 đề nghị thêm 2 kiện nhưng chưa được kho B chấp nhận. Hồ sơ lúc xe đến vẫn ghi “căn cứ phiên bản 3: 120 kiện; có đề nghị phiên bản 4 đang chờ”. Khi bản 4 được chấp nhận, hệ thống tạo kết quả mới với 122 kiện và liên kết kết quả cũ. Việc chấp nhận 122 kiện dự kiến vẫn không có nghĩa kho đã thực nhận 122 kiện.

### 3.3. Xe chở ghép nhiều điểm dỡ

Một xe chở 180 kiện, trong đó 120 kiện cho kho B và 60 kiện đi tiếp kho C. Tại kho B, tổng dự kiến nhận là 120, không phải 180. Những kiện đi C phải được tách phạm vi rõ, không bị báo “thiếu tại B” và không tự chuyển trạng thái thành đã về B chỉ vì xe đã qua cổng.

Nếu nhiều bảng kê cùng đi một xe, cần xác định từng bảng kê thuộc chặng và điểm dỡ nào. Khi tổng hợp, kiểm tra trùng mã kiện giữa các bảng kê. Không cộng hai lần một kiện xuất hiện ở hai bản kê đang cùng được đánh dấu hiệu lực.

## 4. Luồng đối chiếu từ cổng đến quyết định cho dỡ

### Bước 1: Lập hồ sơ xe trình diện

Ghi một mã lần xe đến, kho/cổng, biển số quan sát được, thông tin chuyến được tài xế xuất trình và thời điểm xe thực sự trình diện theo cách đo đã thống nhất. Tách thời điểm xe đến khỏi thời điểm được bố trí cửa dỡ và thời điểm bắt đầu dỡ.

Nếu bảo vệ nhập hồ sơ lúc 08:10 nhưng xe đã trình diện lúc 08:03, cần lưu cả thời điểm sự kiện 08:03 và thời điểm ghi nhận 08:10, cùng nguồn chứng minh theo quy trình. Không tự lấy giờ nhập liệu làm giờ xe đến khi dùng để tính đúng giờ hoặc thời gian chờ.

### Bước 2: Gắn đúng chuyến và chặng

Đối chiếu mã chuyến/chặng, kho nhận, điểm dỡ và ngày vận hành. Kiểm tra chuyến đã bị hủy, đã đóng hoặc đã có lần đến đang hoạt động hay chưa. Nếu chưa xác định được chuyến, lưu hồ sơ ở trạng thái chờ xác minh, không tạo chuyến giả để hợp thức hóa xe đến.

Nếu xe đến nhầm kho, hồ sơ vẫn giữ sự kiện đã trình diện thực tế, nhưng chưa được gắn thành chuyến nhận hàng hợp lệ tại kho đó. Việc đổi điểm dỡ cần quyết định điều phối được phê duyệt.

### Bước 3: Kiểm chứng phương tiện và điều chỉnh

So sánh biển số, các thành phần phương tiện đang được quản lý, đơn vị vận chuyển và thông tin niêm phong nếu chuyến có quản lý niêm phong. Khi khác kế hoạch, tìm quyết định thay thế có hiệu lực cho đúng chuyến, không tái sử dụng phê duyệt của chuyến trước.

Chuẩn hóa cách hiển thị biển số giúp tìm kiếm, ví dụ bỏ khoảng trắng thừa hoặc thống nhất dấu phân cách. Tuy nhiên, không dùng so khớp gần đúng để tự kết luận hai biển số khác ký tự là cùng một xe. Phải giữ giá trị gốc và nguồn xác minh.

### Bước 4: So với cửa sổ đến

Ví dụ doanh nghiệp định nghĩa cửa sổ là từ 07:45 đến 08:30, tính cả hai mốc. Xe đến 08:30 được coi trong cửa sổ; 08:31 là muộn. Nếu dùng một quy tắc khác, phải biểu diễn rõ để tránh mỗi ca trực hiểu một kiểu.

Lưu cả lịch ban đầu và lịch điều chỉnh được duyệt. Xe có thể đúng lịch đã điều chỉnh nhưng muộn so với lịch gốc. Không sửa lịch sau khi xe đến chỉ để chỉ số đúng giờ đẹp hơn. Thời gian chờ cửa dỡ phải được tính riêng, không quy hết thành lỗi đến muộn của nhà vận chuyển.

### Bước 5: Khóa bộ dự kiến để đối chiếu

Kiểm tra có bảng kê được chấp nhận cho chặng hay chưa, bảng kê có đang mâu thuẫn phiên bản không, mã kiện có bị trùng và tổng theo điểm dỡ đã tính đúng chưa. Số tài xế khai báo hoặc số ghi trên giấy là dữ liệu khai báo bổ sung, không ghi vào trường thực nhận.

Thiếu danh sách chi tiết nhưng có tổng kiện vẫn là thiếu một phần dữ liệu: kho có thể biết dự kiến 120 kiện nhưng chưa biết 120 mã nào. Chính sách phải nói rõ có được dỡ vào khu chờ kiểm soát hay bắt buộc chờ danh sách, thay vì mặc định “có tổng là đủ”.

### Bước 6: Phân loại sai lệch và ra quyết định

Kết quả không nên chỉ là một ô “khớp/không khớp”. Cần ít nhất một nhóm tình trạng thời gian, một nhóm tình trạng định danh/phạm vi và danh sách sai lệch dữ liệu hoặc chứng từ. Một xe có thể vừa đến sớm, vừa thay xe hợp lệ, vừa thiếu bảng kê chi tiết.

Người phụ trách ghi quyết định, phạm vi được phép dỡ và điều kiện đi kèm. Trường hợp cho dỡ có điều kiện phải chỉ rõ có được ghi nhận nhận kho chính thức hay chỉ đưa hàng vào khu chờ xử lý; không để nhân viên tự diễn giải tại cửa dỡ.

### Bước 7: Bàn giao hồ sơ cho nhóm dỡ tải

Nhóm dỡ cần nhận mã lần xe đến, chuyến/chặng, bộ dự kiến có phiên bản, khu vực/cửa dỡ, các sai lệch còn mở và người xử lý. Sự kiện bắt đầu dỡ phải tham chiếu hồ sơ này để các kiện được quét không trôi sang chuyến khác.

```mermaid
flowchart TD
    A["Xe trình diện"] --> B["Tạo hoặc tìm hồ sơ lần đến"]
    B --> C["Xác định chuyến, chặng và điểm dỡ"]
    C --> D{"Đã xác định đúng phạm vi?"}
    D -- "Chưa" --> E["Chờ xác minh, ghi sai lệch và chủ xử lý"]
    E --> C
    D -- "Đúng" --> F["Đối chiếu xe, lịch và bảng kê có phiên bản"]
    F --> G{"Còn sai lệch chặn chưa giải quyết?"}
    G -- "Có" --> E
    G -- "Không hoặc đã duyệt ngoại lệ" --> H["Lưu quyết định và phạm vi được phép dỡ"]
    H --> I["Chờ bố trí cửa dỡ"]
    I --> J["Bàn giao hồ sơ cho đội dỡ tải"]
    J --> K["Kiểm nhận kiện theo sự kiện riêng"]
```

Ở nhánh duyệt ngoại lệ, quyền thực hiện chỉ nằm trong phạm vi được ghi ở quyết định. Bước K không kế thừa số thực nhận từ bảng kê; nó tạo kết quả từ mã kiện quan sát và bằng chứng nhận hàng.

## 5. Ma trận sai lệch và thẩm quyền xử lý

Ma trận dưới đây là một phương án thiết kế minh họa. Doanh nghiệp cần phê duyệt thẩm quyền và mức chặn phù hợp với hợp đồng, mặt bằng và cách kiểm soát hàng.

| Tình huống | Điều cần kiểm tra | Quyết định gợi ý | Bằng chứng phải giữ |
|---|---|---|---|
| Đúng chặng, đúng xe, dữ liệu đủ | Bảng kê hiệu lực, không có hồ sơ đến đang hoạt động khác | Đủ điều kiện chờ cửa hoặc cho dỡ | Phiên bản lịch, bảng kê, người quyết định |
| Đến sớm hoặc muộn | Cửa sổ đúng phiên bản, năng lực bến | Điều phối lại lượt; không tự đổi kết luận định danh chuyến | Giờ đến, lịch gốc/lịch điều chỉnh, lý do xếp lượt |
| Khác biển số nhưng có lệnh thay xe hợp lệ | Lệnh áp dụng đúng chuyến và thời điểm | Chấp nhận thay thế, ghi xe thực tế | Mã phê duyệt và thông tin xe trước/sau |
| Khác biển số chưa có xác nhận | Nguy cơ gắn nhầm xe hoặc thiếu cập nhật điều phối | Chờ xác minh, chưa cho dỡ theo luồng chuẩn | Giá trị thực tế, sai lệch, đầu mối phụ trách |
| Không tìm thấy chuyến | Kho, ngày vận hành, mã tài xế cung cấp | Tạo hồ sơ đến chưa gắn chuyến; điều phối xác minh | Thông tin trình diện, kết quả tra cứu/xác nhận |
| Chuyến đã hủy hoặc đã đóng | Có phải dữ liệu cũ, quay lại hay trình diện nhầm? | Chặn mở lại tự động; xử lý ngoại lệ có phê duyệt | Trạng thái trước, lý do và quyết định ngoại lệ |
| Thiếu bảng kê hoặc sai điểm dỡ | Có nguồn đã chốt nhưng chưa đồng bộ không? | Chờ dữ liệu hoặc quy trình dỡ có điều kiện được duyệt | Bản tạm có nguồn, phạm vi được phép, người duyệt |
| Tổng trên giấy khác tổng điện tử | Khác phiên bản, đơn vị đếm hay phạm vi? | Giữ hai giá trị, làm rõ trước khi chốt dự kiến | Nguồn từng giá trị, phiên bản và lý do chọn căn cứ |
| Mã kiện trùng giữa hai bảng kê hiệu lực | Trùng dữ liệu hay thực sự phân nhầm chặng? | Không cộng trùng; mở sai lệch để đầu gửi xác minh | Mã kiện, cả hai bảng kê, kết quả xử lý |
| Niêm phong khác thông tin bàn giao, nếu có | Thay hợp lệ dọc đường hay dấu hiệu bất thường? | Chuyển quy trình kiểm soát ngoại lệ trước khi dỡ | Tình trạng quan sát, chứng cứ, quyết định xử lý |

Không để một người chỉ có quyền nhập cổng tự sửa danh sách kiện đầu gửi. Ngược lại, cũng không buộc nhân viên kho chờ vô thời hạn mà không có người phụ trách. Mỗi sai lệch cần có chủ xử lý, thời điểm ghi nhận, hạn phản hồi theo quy định nội bộ và hướng chuyển cấp khi quá hạn.

Nếu chấp nhận ngoại lệ, phải có mã lý do và phạm vi áp dụng. “Cho xe vào sân chờ”, “cho dỡ vào khu cách ly nghiệp vụ” và “cho tiếp nhận chính thức” là ba quyết định khác nhau. Một nút chung “Duyệt” dễ làm mất ranh giới này.

## 6. Dữ liệu và quy tắc trạng thái có thể nghiệm thu

### 6.1. Một hồ sơ đối chiếu tối thiểu

| Nhóm | Trường tiêu biểu |
|---|---|
| Nhận diện | Mã lần đến, mã chuyến, chặng, kho nhận, điểm dỡ |
| Kế hoạch | Phiên bản lịch, cửa sổ đến gốc, cửa sổ điều chỉnh và phê duyệt |
| Quan sát | Biển số thực tế, thời điểm đến, cổng, người/thiết bị ghi nhận |
| Dự kiến | Mã và phiên bản bảng kê, trạng thái chấp nhận, số mã kiện duy nhất cho điểm dỡ |
| So sánh | Kết quả định danh, kết quả thời gian, danh sách sai lệch, nguồn từng giá trị |
| Quyết định | Chờ xác minh/đủ điều kiện/cho dỡ có điều kiện/từ chối tiếp nhận; người duyệt, lý do, phạm vi |
| Kiểm toán | Mã sự kiện, thời điểm phát sinh, thời điểm máy chủ nhận, quan hệ điều chỉnh, lịch sử trước/sau |

Không cần nhân viên cổng nhập lại mọi thông tin đã có. Màn hình nên hiển thị kế hoạch cạnh thực tế, tô rõ chênh lệch và bắt giải thích đúng trường bị lệch. Lưu số kiện dự kiến và số kiện khai báo ở các trường khác nhau để tránh báo cáo nhầm thành số thực nhận.

### 6.2. Không dồn mọi khía cạnh vào một trạng thái

Có thể tách ba trục:

- **Hồ sơ lần đến:** đã ghi nhận → đã xác định chuyến → chờ xử lý hoặc đã đối chiếu.
- **Quyền bắt đầu dỡ:** chưa cho dỡ → được phép có điều kiện hoặc được phép theo luồng chuẩn.
- **Công việc tại bến:** chờ cửa → vào cửa → đang dỡ → kết thúc dỡ.

Các trạng thái này chỉ minh họa cấu trúc. Điều cốt lõi là xe đã đối chiếu nhưng chờ cửa không bị báo là chưa đến, và xe đã vào cửa không tự làm tất cả kiện trên bảng kê thành đã nhận.

Một hồ sơ có sai lệch chặn chưa giải quyết không được chuyển sang “được phép theo luồng chuẩn”. Nếu được phê duyệt ngoại lệ, hồ sơ phải chỉ rõ sai lệch nào được chấp nhận và quyết định nào còn bị chặn. Hủy hoặc sửa một quyết định phải tạo dấu vết điều chỉnh, không xóa quyết định đã được sử dụng để bắt đầu dỡ.

### 6.3. Quét trùng và cập nhật sai thứ tự

Quét mã chuyến tại cổng có thể chỉ là cách tìm hồ sơ. Không phải mọi lần quét đều tạo một lần xe đến mới. Hệ thống cần phân biệt sự kiện trình diện, tra cứu lại hồ sơ và quét nhận kiện ở cửa dỡ.

Quy tắc đề xuất:

1. Mỗi thao tác gửi lên có mã sự kiện để phát hiện gửi lại cùng một thao tác. Cùng mã sự kiện thì trả lại kết quả cũ, không nhân đôi hồ sơ.
2. Nếu hai thiết bị gửi hai mã sự kiện khác nhau cho cùng chặng đang có lần đến hoạt động tại cùng kho, cảnh báo khả năng trùng và yêu cầu xử lý; không chỉ dựa vào mã sự kiện để coi là hai xe khác nhau.
3. Hai chuyến khác nhau của cùng xe vẫn được ghi nhận riêng. Xe rời đi rồi quay lại phải được phân loại là quay lại thuộc hồ sơ cũ hay một lần đến mới theo quy định, có liên kết để truy vết.
4. Một cập nhật cũ không được ghi đè quyết định mới chỉ vì nó đến máy chủ sau. Phải kiểm tra phiên bản hồ sơ và quan hệ sự kiện, lưu xung đột để xử lý.

Ví dụ, thao tác “đã ghi nhận tại cổng” phát sinh lúc 07:56 nhưng đồng bộ lúc 08:08. Trong khi đó, người điều phối đã xác minh và cho dỡ lúc 08:02. Khi thao tác cổng tới sau, hệ thống bổ sung bằng chứng giờ đến, không kéo hồ sơ từ “đã cho dỡ” về “mới ghi nhận”. Nếu thông tin đồng bộ muộn làm phát hiện xe bị gắn sai chuyến, phải mở xử lý điều chỉnh và cảnh báo người đang dỡ, không tự xóa các sự kiện đã xảy ra.

### 6.4. Mất kết nối không làm mất căn cứ đối chiếu

Thiết bị ngoại tuyến có thể giữ bản lịch và bảng kê đã tải trước đó. Màn hình phải cho biết phiên bản và thời điểm tải, không hiển thị dữ liệu cũ như dữ liệu đã xác minh trực tuyến.

Nếu quy trình cho phép tiếp tục, hồ sơ tạm cần mã sự kiện riêng, giờ sự kiện, nguồn dữ liệu và người phê duyệt dỡ có điều kiện. Nếu không đủ căn cứ định danh hoặc phiên bản quá cũ theo chính sách, xe chuyển khu chờ xác minh. Không cho phép một thông báo “offline” thay thế toàn bộ điều kiện kiểm soát.

Khi có mạng lại, kiểm tra trùng hồ sơ, đối chiếu thay đổi lịch/bảng kê và giữ cả giờ sự kiện lẫn giờ đồng bộ. Chênh lệch phát hiện sau đồng bộ phải được giao người xử lý. Không sửa lùi giờ đến hoặc tăng số kiện đã nhận để làm dữ liệu khớp tự động.

### 6.5. Liên hệ với giao một phần, POD và COD

Thông tin xe đến là một mắt xích trong chuỗi theo dõi, không được dùng thay bằng chứng giao hàng cuối cùng:

- Nếu vận đơn có 3 kiện nhưng kho chỉ thực nhận 2 ở bước dỡ, kết quả là thiếu 1 kiện trong lần bàn giao đó. Không kết luận giao một phần cho người nhận chỉ từ dữ liệu xe đến.
- POD, tức bằng chứng giao hàng, thuộc lần giao cụ thể ở chặng giao cuối. Nó giúp đối chiếu trạng thái đã giao, không phải bằng chứng xe trung chuyển đã nhận đủ tải tại kho.
- Số tiền COD dự kiến gắn với nghĩa vụ thu hộ phải được đối chiếu ở quy trình tiền và chứng từ phù hợp. Xe đã đến không đồng nghĩa đã bàn giao đủ tiền; tổng COD trên bảng kê hàng cũng không thay biên bản/bảng kê bàn giao tiền.
- Khi tra soát một vận đơn, nối theo mã kiện, chuyến/chặng, lần bàn giao, lần giao và bảng kê COD tương ứng. Không dùng một trạng thái chung của đơn hàng để che mất phần kiện hoặc phần tiền còn chưa khớp.

## 7. Sản phẩm mẫu: thay xe hợp lệ, bảng kê bổ sung đến muộn

### 7.1. Dữ kiện và chính sách của tình huống

Kho B dự kiến nhận chặng `CH-018-A-B` ngày 18/06. Cửa sổ đến được duyệt là 07:45–08:30, tính cả hai mốc. Xe kế hoạch mang biển số `51C-245.68`. Điều phối đã duyệt thay bằng xe `51D-731.26` lúc 07:20 cho đúng chặng này.

Bảng kê `BK-018-B` phiên bản 3 đã được kho B chấp nhận lúc 07:30, có 120 mã kiện duy nhất dành cho B. Trên cùng xe còn 60 kiện đi C, không thuộc bảng kê nhận tại B. Phiên bản 4 đề nghị bổ sung 2 mã kiện cho B được phát hành lúc 07:50 nhưng đến 08:02 kho B mới xác minh và chấp nhận.

Chính sách minh họa: khi biết đang có đề nghị bổ sung liên quan đến tải xe, kho ghi nhận xe đã đến nhưng chờ giải quyết phiên bản trước khi cho dỡ. Khu chờ xe không được tính là cửa dỡ.

### 7.2. Diễn biến cần lưu

| Thời điểm | Sự kiện | Cách ghi nhận đúng |
|---|---|---|
| 07:56 | Xe thay thế trình diện | Tạo `DEN-B-0047`, giờ đến 07:56, gắn chặng A–B |
| 07:57 | Nhân viên tra lệnh thay xe và bản kê đã nhận | Biển số khác kế hoạch nhưng thay thế hợp lệ; căn cứ tạm thời là bản 3, 120 kiện |
| 07:58 | Phát hiện bản 4 đang chờ chấp nhận | Mở sai lệch phiên bản; chưa cho dỡ theo chính sách của tình huống |
| 08:02 | Bản 4 được chấp nhận sau xác minh | Tạo kết quả đối chiếu bổ sung: dự kiến 122 kiện cho B, giữ kết quả theo bản 3 |
| 08:04 | Người có quyền cho dỡ theo bản 4 | Lưu người quyết định, bản kê và phạm vi 122 kiện; không ghi thực nhận 122 |
| 08:12 | Có cửa dỡ, xe vào cửa | Kết thúc giai đoạn chờ cửa; bàn giao hồ sơ cho đội dỡ |

Kết luận tại thời điểm cho dỡ:

- Xe đến trong cửa sổ, không phải đến muộn vì phải chờ đến 08:12 mới vào cửa.
- Khác biển số là một điều chỉnh hợp lệ, không phải lỗi xe sai chuyến.
- Bộ dự kiến đang hiệu lực cho dỡ tại B là phiên bản 4, gồm 122 kiện. Có 60 kiện đi C nằm ngoài phạm vi nhận tại B.
- Chưa có kết luận về số kiện thực nhận, tình trạng hư hỏng, POD hay tiền COD bàn giao.

Nếu sau đó đội dỡ quét được 121 mã kiện duy nhất thuộc bản 4 và quét lại một trong 121 mã đó thêm một lần, kết quả không phải 122 kiện thực nhận. Đó là 121 kiện đã quan sát duy nhất và một lần quét lặp; còn một kiện dự kiến chưa có sự kiện nhận. Chênh lệch này được mở ở bước kiểm nhận và gắn về `DEN-B-0047`, không sửa tổng dự kiến xuống 121 để làm khớp.

### 7.3. Thời gian chờ nói lên điều gì?

Từ 07:56 đến 08:12 là 16 phút chờ trước khi vào cửa. Trong đó, 8 phút đầu đến 08:04 liên quan xác minh và quyết định cho dỡ; 8 phút tiếp theo là chờ bố trí cửa. Cách chia này dùng các mốc của tình huống, không mặc nhiên là công thức tính phí lưu xe. Nếu hợp đồng tính thời gian chờ theo mốc khác, báo cáo vận hành và báo cáo tính phí phải ghi rõ khác biệt.

Tách các khoảng giúp BA đặt đúng câu hỏi: chậm do dữ liệu bảng kê tới muộn, do duyệt chậm hay do hết cửa? Một chỉ số “xe chờ 16 phút” đơn lẻ chưa đủ chỉ ra nơi cần cải thiện.

### 7.4. Hồ sơ đầu ra hoàn chỉnh và lý do thiết kế

Sản phẩm bàn giao cho đội dỡ tại 08:12 là hồ sơ dưới đây, đi kèm nhật ký ở mục 7.2. Đây là kết quả nghiệp vụ có thể dùng làm mẫu đặc tả màn hình, dữ liệu lưu và tiêu chí nghiệm thu, không chỉ là lời kết luận “xe khớp”.

| Thành phần | Giá trị đã chốt trong hồ sơ mẫu |
|---|---|
| Định danh lần đến | `DEN-B-0047`; kho nhận B; chặng `CH-018-A-B`; ngày vận hành 18/06 |
| Kế hoạch và quan sát | Xe kế hoạch `51C-245.68`; xe thực tế `51D-731.26`; giờ đến 07:56; cửa sổ được duyệt 07:45–08:30, gồm hai mốc |
| Căn cứ thay xe | Lệnh thay xe đúng chặng được duyệt 07:20; tham chiếu lệnh và người duyệt phải được lưu từ nguồn điều phối |
| Kết quả đối chiếu ban đầu | Bảng kê `BK-018-B` bản 3, 120 kiện cho B; phát hiện đề nghị bản 4 và chờ giải quyết lúc 07:58 |
| Kết quả đối chiếu bổ sung | Cùng bảng kê, bản 4 được chấp nhận 08:02, 122 mã kiện duy nhất cho B; liên kết kết quả bản 3, không ghi đè |
| Phạm vi ngoài lần nhận | 60 kiện đi C không thuộc dự kiến nhận B; không tự tạo sự kiện nhận tại B |
| Quyết định có hiệu lực | 08:04 cho phép dỡ theo bản 4 sau khi sai lệch phiên bản được giải quyết; lưu định danh người có quyền quyết định |
| Bàn giao tại bến | 08:12 vào cửa; đội dỡ nhận mã lần đến, bản 4, phạm vi 122 kiện và lịch sử sai lệch đã xử lý |
| Ranh giới xác nhận | Tại 08:12 chưa có kết quả kiểm nhận kiện, POD hoặc bàn giao tiền COD; không tự điền số thực nhận bằng 122 |
| Ngoại lệ sau dỡ | Nếu nhận 121 mã duy nhất và một lần quét lặp: ghi 121 kiện thực nhận theo quy trình kiểm nhận, mở thiếu 1, liên kết `DEN-B-0047`; giữ dự kiến 122 |

Các định danh người duyệt và lệnh thay xe không có trong dữ kiện minh họa, nên bảng nêu rõ bằng chứng phải lấy từ đâu thay vì dựng một phê duyệt giả. Khi nghiệm thu hồ sơ thật, thiếu các tham chiếu này là chưa đạt điều kiện cho dỡ theo luồng chuẩn.

Ba quyết định thiết kế quan trọng:

1. **Khóa bằng chặng và điểm dỡ, không khóa bằng biển số:** thay xe hợp lệ không làm mất liên kết hàng; đồng thời 60 kiện đi C không bị đưa nhầm vào nghĩa vụ nhận của B.
2. **Giữ hai kết quả có phiên bản và thời điểm:** kho chứng minh được vì sao phải chờ ở 07:58 và vì sao được cho dỡ ở 08:04. Thay bản 3 bằng bản 4 tại chỗ sẽ làm mất căn cứ giải thích khoảng chờ.
3. **Tách quyền dỡ khỏi thực nhận kiện:** đội dỡ có danh sách làm việc rõ ràng, nhưng quyền quản lý từng kiện chỉ được ghi theo bằng chứng kiểm nhận. Vì vậy quét lặp không bù được kiện thiếu, và lần xe đến không đóng thay lần giao hoặc nghĩa vụ COD.

Các tiêu chí chấp nhận đầu-cuối của sản phẩm mẫu:

- **Cho trước** hồ sơ xe đến 07:56 và bản 4 chưa được chấp nhận, **khi** yêu cầu cho dỡ theo luồng chuẩn lúc 07:58, **thì** hệ thống giữ quyết định chờ và ghi sai lệch phiên bản; không tạo thực nhận kiện.
- **Cho trước** bản 4 được chấp nhận 08:02 và lệnh thay xe hợp lệ, **khi** người có quyền cho dỡ 08:04, **thì** quyết định tham chiếu bản 4 với 122 kiện cho B và giữ kết quả bản 3 trong lịch sử.
- **Cho trước** quyền dỡ theo bản 4, **khi** xe vào cửa 08:12 rồi đội dỡ nhận thiếu như ngoại lệ trên, **thì** giờ đến vẫn là 07:56, dự kiến vẫn 122, thực nhận là 121 và thiếu 1 được giao xử lý riêng; không tự đóng trạng thái giao hàng hay đối chiếu COD.

## 8. Kiểm tra yêu cầu bằng các ca nghiệm thu nghiệp vụ

Các ca dưới đây bám vào chính sách minh họa trong bài. Khi triển khai thực tế, cần thay bằng chính sách đã được doanh nghiệp thống nhất.

| Ca | Cho trước và thao tác | Kết quả cần quan sát |
|---|---|---|
| Đúng toàn bộ | Chặng đến đúng kho, xe khớp, bản kê đã chấp nhận, đến trong cửa sổ | Một hồ sơ được gắn chặng; đủ điều kiện chờ cửa; số kiện thực nhận chưa được tự điền |
| Cùng xe, hai chuyến | Biển số đã tới sáng nay nhưng mã chuyến chiều khác | Tạo hồ sơ cho chuyến chiều, không gộp vào chuyến sáng |
| Quét lại để tra cứu | Nhân viên quét cùng mã chuyến sau khi hồ sơ đã mở | Trả hồ sơ đang hoạt động hoặc cảnh báo phù hợp; không tăng số lần đến một cách vô điều kiện |
| Gửi lại khi mạng chập chờn | Thiết bị gửi cùng mã sự kiện hai lần | Chỉ một sự kiện có hiệu lực; hai lần gửi không tạo hai hồ sơ |
| Thay xe hợp lệ | Biển số thực tế khác, có lệnh duyệt đúng chặng | Giữ biển số kế hoạch và thực tế; đánh dấu thay thế hợp lệ, lưu tham chiếu duyệt |
| Không có phê duyệt thay xe | Biển số khác, chỉ có thông tin tài xế tự khai | Chờ xác minh; người nhập cổng không được tự coi là thay thế hợp lệ |
| Tại mốc cuối cửa sổ | Cửa sổ kết thúc 08:30 có tính cả mốc, xe đến 08:30 | Trong cửa sổ; xe đến 08:31 mới bị phân loại muộn |
| Bản kê sai điểm dỡ | Xe đúng chuyến nhưng chỉ có danh sách cho kho C | Chưa có bộ dự kiến hợp lệ cho B; không lấy tổng cho C làm tổng nhận B |
| Cập nhật bản kê sau đối chiếu | Bản 4 được chấp nhận sau khi đã lưu kết quả theo bản 3 | Có kết quả mới liên kết bản cũ, người và thời điểm chấp nhận; không mất lịch sử |
| Sự kiện cũ đến sau | Ghi nhận cổng ngoại tuyến đồng bộ sau quyết định cho dỡ | Bổ sung giờ đến và dấu vết đồng bộ; không tự lùi trạng thái quyết định |
| Nhận thiếu sau khi cho dỡ | Bản kê 122 mã, chỉ 121 mã duy nhất được nhận | Giữ dự kiến 122, ghi thực nhận 121 ở bước kiểm nhận, mở chênh lệch 1; không dùng lần quét lặp bù thiếu |

Một yêu cầu chưa đủ rõ nếu người kiểm thử không biết bản kê nào là căn cứ, ai có quyền chấp nhận xe thay thế, hay “đã đến” có làm thay đổi trạng thái kiện hay không. BA cần biến các điểm đó thành quy tắc có điều kiện, bằng chứng và kết quả quan sát được.

## Lỗi thường gặp và cách sửa

| Lỗi: biểu hiện/cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng biển số để tự chọn chuyến gần giờ nhất | Một xe chạy nhiều vòng hoặc đã đổi xe; hồ sơ và các kiện sau đó bị gắn nhầm chặng | Sai: biển số khớp là cho dỡ → Đúng: xác định mã chuyến/chặng, kho, điểm dỡ và ngày vận hành; nếu nhiều ứng viên, người có quyền xác minh và ghi lý do chọn |
| Bấm “xe đã đến” rồi tự điền đủ kiện đã nhận | Nhầm sự kiện xe với sự kiện hàng; báo cáo đủ hàng trong khi hàng còn trên xe hoặc thiếu khi dỡ | Sai: đến cổng = nhận đủ → Đúng: chỉ cập nhật hồ sơ lần đến; số thực nhận được tạo ở bước kiểm nhận theo mã kiện và bằng chứng |
| Lấy tổng tải cả xe làm tổng nhận tại kho hiện tại | Không phân tách điểm dỡ hoặc đơn vị đếm; hàng đi tiếp bị báo thiếu và làm sai năng lực xử lý | Sai: xe có 180 nên B dự kiến 180 → Đúng: lọc mã kiện duy nhất thuộc B; 120 cho B và 60 cho C phải nằm ở phạm vi riêng |
| Ghi đè bản kê cũ hoặc giảm dự kiến bằng số thực nhận | Muốn làm báo cáo “khớp”; mất dấu dữ liệu có hiệu lực khi quyết định và che chênh lệch bàn giao | Sai: sửa dự kiến 122 xuống 121 → Đúng: giữ 122 theo bản 4, lưu 121 thực nhận riêng, mở thiếu 1 và liên kết phiên bản trước/sau |
| Coi mỗi lần gửi hoặc mỗi lần quét là một lần xe đến mới | Không phân biệt gửi lại thao tác với xe trình diện lần khác; tăng giả lượt đến và tạo hai hồ sơ dỡ | Sai: hai lần gửi cùng sự kiện tạo hai hồ sơ → Đúng: trả kết quả cũ cho cùng mã sự kiện; với mã khác nhưng cùng chặng đang hoạt động thì kiểm tra trùng nghiệp vụ |
| Lấy cập nhật đến máy chủ sau cùng làm trạng thái cuối | Nhầm thứ tự đồng bộ với thứ tự nghiệp vụ; thông tin cổng ngoại tuyến có thể xóa quyết định cho dỡ mới hơn | Sai: 08:08 nhận bản ghi cũ nên kéo trạng thái về “mới đến” → Đúng: lưu giờ phát sinh/giờ nhận, kiểm tra phiên bản và quan hệ sự kiện; bổ sung bằng chứng hoặc mở xung đột, không tự lùi trạng thái |
| Cho dỡ không giới hạn khi màn hình báo mất mạng | Dữ liệu lưu cục bộ có thể cũ và người dùng không thấy phạm vi được phép; hàng bị nhận chính thức theo bảng kê chưa xác minh | Sai: offline nên bỏ mọi bước kiểm soát → Đúng: hiển thị tuổi bản lưu, áp dụng thẩm quyền và giới hạn dỡ có điều kiện; khi có mạng đối soát, không tự hợp thức hóa sai lệch |

## Bài thực hành

Bốn bài dưới đây độc lập; chỉ dùng dữ kiện và chính sách nêu trong từng bài, không cộng dồn số kiện hoặc phê duyệt giữa các bài. Các quy tắc là giả định học tập cho hàng hóa thông thường.

1. **Phân biệt lịch, phạm vi và thực nhận.** Xe trình diện lúc 09:12. Lịch gốc kết thúc cửa sổ lúc 09:00; lịch điều chỉnh kết thúc lúc 09:20 đã được duyệt lúc 08:40 và đã có hiệu lực trước khi xe đến. Trên xe có 90 kiện cho kho B và 40 kiện đi tiếp. Bảng kê được chấp nhận cho B có 90 mã kiện, bản giấy tài xế cầm ghi tổng tải 130. Chưa kiện nào được dỡ. **Đầu ra:** kết luận đúng giờ theo từng lịch; số dự kiến B, tình trạng số thực nhận; danh sách căn cứ cần lưu và điều kiện để giải thích chênh tổng 90/130.

2. **Kiểm tra phạm vi phê duyệt thay xe.** Chặng `CH-032-A-B` ngày 19/06 dự kiến xe `51C-100.01`; xe quan sát là `51D-200.02`. Lệnh tài xế đưa ra có hai biển số này nhưng áp dụng cho `CH-031-A-B` ngày 18/06. Bảng kê đúng chặng `CH-032-A-B` đã chấp nhận, gồm 48 mã kiện cho B; xe đến trong cửa sổ. Chính sách: khác xe chưa có lệnh hợp lệ thì chờ xác minh, nhân viên cổng không có quyền duyệt thay. **Đầu ra:** kết luận riêng về thời gian, bảng kê và phương tiện; quyết định cho dỡ; nội dung sai lệch, đầu mối và bằng chứng để gỡ chặn.

3. **Chống trùng và không lùi trạng thái.** Với chặng `CH-041-A-B`, sự kiện cổng `E-31` phát sinh 07:56 và được gửi hai lần (một lần gửi ban đầu, một lần gửi lại), đều đến máy chủ 08:08. Trước đó điều phối đã xác minh đủ căn cứ và cho dỡ lúc 08:02, hồ sơ đang ở phiên bản 5. Một thiết bị khác gửi `E-32` lúc 08:09, cũng ghi trình diện 07:56 cho cùng chặng tại B; xe chưa rời kho. **Đầu ra:** bảng xử lý ba lượt gửi, số hồ sơ lần đến sau xử lý, giờ đến cần giữ, cách bảo toàn quyết định 08:02 và lý do không thể chỉ kiểm tra mã sự kiện.

4. **Thiết kế đối soát ngoại tuyến.** Thiết bị cổng tải bản kê `BK-055-B` bản 2 lúc 06:40, gồm 20 mã kiện cho B; 8 kiện đi C nằm ngoài phạm vi này. Xe đến B 07:15 khi thiết bị mất mạng. Lệnh chặng trên chứng từ được xác minh đúng. Chính sách cho phép người phụ trách duyệt dỡ có điều kiện vào khu chờ kiểm soát nếu bản lưu không quá 60 phút và chặng đã xác minh; chưa được ghi nhận nhận kho chính thức. Tại máy chủ, bản 3 có thêm một mã kiện cho B đã được chấp nhận 07:10 nhưng thiết bị chưa biết. Có mạng lại lúc 07:40, chưa có kết quả kiểm nhận chính thức. **Đầu ra:** quyết định tối đa được phép lúc 07:15, trường dữ liệu và bằng chứng tạm phải giữ, cách đối soát lúc 07:40 và ba tiêu chí nghiệm thu Cho trước–Khi–Thì. Không tự giả định đã có người phê duyệt hoặc đã dỡ đủ hàng.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án bài thực hành 1–4</summary>

1. **Bài 1:** Xe nằm trong cửa sổ đã điều chỉnh nhưng đến sau mốc kết thúc lịch gốc; giữ cả hai để báo cáo không che mất thay đổi lịch. B dự kiến nhận 90 kiện. Chưa có kết quả kiểm nhận nên không được điền thực nhận 90; nếu phần mềm hiển thị 0 sự kiện nhận thì phải ghi rõ đó chưa phải kết luận kết thúc kiểm nhận với 0 kiện. Tổng tải 130 không mâu thuẫn với 90 khi đã xác minh 40 kiện đi tiếp và hai tổng khác phạm vi. Giữ giờ đến, lịch gốc/điều chỉnh, phê duyệt lúc 08:40, chặng/điểm dỡ, bản kê 90 mã cho B, bản giấy và căn cứ phân tách 40 kiện. Lý do là lịch, phạm vi hàng và thực nhận trả lời ba câu hỏi khác nhau.

2. **Bài 2:** Thời gian trong cửa sổ, bảng kê đúng chặng với dự kiến 48 kiện, nhưng thay xe chưa hợp lệ. Lệnh của chuyến/ngày trước không chứng minh quyền thay trên chuyến hiện tại. Ghi nhận xe đã đến, giữ cả xe kế hoạch và thực tế, mở sai lệch “thiếu phê duyệt thay xe đúng chặng”, giao điều phối có thẩm quyền xác minh; chưa cho dỡ theo chính sách đề bài. Giữ bản lệnh được xuất trình và kết quả kiểm tra, không sửa nó thành lệnh mới. Chỉ gỡ chặn khi có lệnh hợp lệ cho `CH-032-A-B` ngày 19/06 cùng người duyệt, phạm vi và thời điểm có hiệu lực, hoặc quyết định ngoại lệ được chính sách cho phép; bài chưa cung cấp căn cứ đó nên chưa thể kết luận được cho dỡ.

3. **Bài 3:**

   | Lượt gửi | Xử lý | Kết quả có hiệu lực |
   |---|---|---|
   | `E-31` lần đầu tới máy chủ | Gắn bằng chứng giờ đến vào hồ sơ đã có; kiểm tra phiên bản trước khi ghi | Giữ giờ đến 07:56 và dấu vết đồng bộ 08:08; không tạo hồ sơ mới hoặc ghi đè quyết định ở phiên bản 5 |
   | `E-31` gửi lại | Nhận diện cùng mã thao tác và trả kết quả đã xử lý | Không thêm sự kiện có hiệu lực hoặc tăng số lượt xe đến |
   | `E-32` | Phát hiện cùng chặng/kho/lần hoạt động, liên kết bản ghi là trùng sau xác minh thay vì tự tạo lượt mới | Một hồ sơ lần đến; vẫn giữ dấu vết của nguồn thiết bị thứ hai |

   Quyết định cho dỡ 08:02 còn hiệu lực; bản cập nhật cổng cũ chỉ bổ sung bằng chứng, mọi xung đột cần được xem xét riêng. Có thể phát sinh phiên bản lưu mới để bổ sung bằng chứng, nhưng không thay bằng trạng thái cũ. Mã sự kiện chỉ bắt được gửi lại `E-31`; `E-32` khác mã nên còn cần khóa/ngữ cảnh nghiệp vụ để nhận ra cùng lần trình diện.

4. **Bài 4:** Bản lưu tại lúc xe đến có tuổi 35 phút, nằm trong ngưỡng 60 phút; chặng đã xác minh nên đủ điều kiện để người phụ trách xem xét duyệt dỡ vào khu chờ kiểm soát. Chưa có bằng chứng duyệt thì hồ sơ vẫn chờ, không tự cho dỡ. Nếu được duyệt, lưu mã lần đến/sự kiện tạm, giờ đến 07:15, bản 2 tải lúc 06:40, dự kiến tạm 20 mã cho B, 8 kiện ngoài phạm vi, nguồn xác minh chặng, người và giờ duyệt, giới hạn khu chờ và phần nhận chính thức bị chặn. Lúc 07:40 giữ giờ đến cũ và ghi giờ đồng bộ riêng; kiểm tra trùng, phát hiện bản 3 đã có hiệu lực, mở sai lệch tăng 1 kiện rồi lập kết quả đối chiếu mới theo 21 mã cho B. Bản 2 và quyết định dựa trên bản lưu vẫn nằm trong lịch sử. Chưa có kết quả kiểm nhận nên không tự ghi thực nhận 20 hay 21; tiếp nhận chính thức chỉ sau đối soát, quyết định phù hợp và bằng chứng kiểm nhận theo quy trình.

   - **Cho trước** dữ liệu lưu 35 phút và đúng chặng nhưng chưa có người duyệt, **khi** người nhập cổng yêu cầu dỡ, **thì** hồ sơ chờ duyệt và không phát sinh nhận chính thức, vì ngưỡng tuổi dữ liệu không thay thẩm quyền.
   - **Cho trước** có quyết định hợp lệ chỉ cho dỡ vào khu chờ, **khi** bàn giao cho đội dỡ lúc ngoại tuyến, **thì** hồ sơ ghi rõ căn cứ bản 2, 20 mã cho B và giới hạn chưa nhận chính thức; 8 kiện C không bị cộng vào B.
   - **Cho trước** bản 3 đã được máy chủ chấp nhận 07:10, **khi** đồng bộ 07:40, **thì** giữ giờ đến 07:15, tạo đối chiếu bổ sung theo 21 mã và sai lệch tăng 1, không xóa bản 2 hoặc tự sinh kết quả kiểm nhận. Cách này giữ được căn cứ mà ca trực thực sự có khi quyết định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “xe đã đến”, “được phép dỡ” và “đã thực nhận kiện” không thể dùng thay nhau?
2. Vì sao mã biển số chỉ là dữ liệu kiểm chứng, không phải khóa duy nhất để chọn chuyến?
3. Một bản kê số phiên bản lớn hơn vừa được gửi tới kho có tự trở thành bộ dự kiến làm căn cứ không? Vì sao?
4. Đến đúng lịch điều chỉnh nhưng sau cửa sổ lịch gốc có cần giữ kết quả theo lịch gốc không? Dữ liệu đó giúp gì?
5. Chống gửi trùng bằng mã sự kiện có thay được việc kiểm tra hai hồ sơ cùng chặng tại cùng kho không?
6. Hồ sơ xe đến có thể thay POD của một lần giao hoặc chứng minh đã bàn giao đủ tiền COD không? Khi tra soát cần nối những đối tượng nào?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Câu 1:** Đây là ba loại sự kiện/quyết định có chứng cứ khác nhau: xe trình diện, quyền bắt đầu công việc và kết quả quan sát từng kiện. Gộp chúng sẽ làm kho báo đã nhận đủ hàng trước khi kiểm nhận và làm sai ranh giới trách nhiệm.
2. **Câu 2:** Một xe chạy được nhiều chuyến, còn một chuyến có thể được thay xe hợp lệ. Phải dùng định danh chuyến/chặng, kho, điểm dỡ và ngày vận hành rồi kiểm chứng biển số, nếu không sẽ gắn sai lần bàn giao.
3. **Câu 3:** Không. Phải kiểm tra đúng chặng, điểm dỡ và trạng thái chấp nhận theo thẩm quyền. Bản lớn hơn còn chờ xác minh chưa đủ làm căn cứ; cần giữ kết quả theo bản đã dùng và lập kết quả bổ sung khi bản mới được chấp nhận.
4. **Câu 4:** Có. Kết quả theo lịch hiệu lực dùng cho vận hành, còn lịch gốc và phê duyệt điều chỉnh giúp phân tích thay đổi kế hoạch và tránh cải thiện giả chỉ số đúng giờ. Không được sửa lịch gốc cho khớp thực tế.
5. **Câu 5:** Không. Hai thiết bị có thể sinh hai mã sự kiện khác nhau cho cùng lần trình diện; chỉ kiểm tra mã sẽ bỏ sót trùng nghiệp vụ. Cần xem chặng, kho, lần đến đang hoạt động và bằng chứng xe đã rời/quay lại trước khi tạo hồ sơ mới.
6. **Câu 6:** Không. POD gắn với lần giao cụ thể và bằng chứng giao hàng; tiền COD cần bảng kê/chứng từ bàn giao tiền và đối chiếu nghĩa vụ riêng. Tra soát phải nối đơn hàng, vận đơn, mã kiện, chuyến/chặng, lần bàn giao, lần giao có POD và bảng kê COD phù hợp, không dùng trạng thái đến kho để đóng phần hàng hoặc tiền còn lệch.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ có mã lần xe đến và gắn đúng chuyến/chặng, kho, điểm dỡ, ngày vận hành; không tự chọn chỉ bằng biển số.
- [ ] Xe thực tế khác kế hoạch có bằng chứng thay thế đúng chuyến và phạm vi, hoặc còn hiển thị sai lệch chặn chưa được gỡ.
- [ ] Thời điểm xe trình diện, giờ ghi nhận/đồng bộ, giờ cho dỡ và giờ vào cửa được tách biệt, có nguồn để tra cứu.
- [ ] Cửa sổ đến nêu rõ cách tính hai mốc; ca thử đúng tại mốc cuối và ngay sau mốc cuối cho kết quả đúng quy tắc đã duyệt.
- [ ] Bộ dự kiến lưu mã bảng kê, phiên bản, trạng thái chấp nhận, chặng/điểm dỡ; tổng tính theo mã kiện duy nhất, loại hàng đi tiếp.
- [ ] Thay đổi bảng kê tạo kết quả đối chiếu bổ sung liên kết bản cũ; không ghi đè hoặc điều chỉnh dự kiến bằng số thực nhận để xóa chênh lệch.
- [ ] Sai lệch có chủ xử lý, bằng chứng và quyết định; quyền cho dỡ có điều kiện chỉ rõ khu vực/phạm vi và điều còn bị chặn.
- [ ] Ca gửi lại cùng mã sự kiện không tạo thêm kết quả có hiệu lực; hai mã khác nhau cùng lần trình diện được kiểm tra trùng nghiệp vụ.
- [ ] Ca sự kiện cũ đồng bộ sau quyết định mới không làm lùi quyền dỡ; ca mất mạng giữ tuổi bản lưu, người duyệt và kết quả đối soát khi có mạng.
- [ ] Đội dỡ nhận được đúng mã lần đến và bản kê hiệu lực; 121 mã duy nhất cộng một quét lặp không trở thành 122 kiện thực nhận.
- [ ] Ghi nhận xe đến/cho dỡ không tự cập nhật giao thành công, tạo POD hay xác nhận đủ COD; sai lệch hàng và tiền được theo dõi ở đúng hồ sơ liên quan.

## Kết luận

Đối chiếu xe đến đúng không chỉ là kiểm tra một biển số trên lịch. Kết quả phải nối được **lần xe đến → chuyến/chặng → điểm dỡ → phiên bản bảng kê → quyết định cho dỡ**, đồng thời giữ nguyên ranh giới với thực nhận kiện, giao hàng và bàn giao tiền. Khi chuỗi này rõ ràng, quét trùng, cập nhật muộn hoặc thay xe không còn buộc kho phải sửa dữ liệu để làm khớp; mỗi sai lệch có căn cứ và nơi xử lý riêng.

## Tài liệu tham khảo

1. [GS1 — GS1 Logistic Label Guideline và mã SSCC](https://www.gs1.org): Tra cứu hướng dẫn nhãn logistics và định danh đơn vị logistics từ thư viện tiêu chuẩn chính thức để thiết kế đối chiếu theo đơn vị vật lý, không nhầm mã kiện/đơn vị logistics với mã đơn hàng hoặc vận đơn.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện hiển thị chuỗi cung ứng, thời điểm sự kiện/ghi nhận, địa điểm và ngữ cảnh nghiệp vụ khi thiết kế nhật ký xe đến, quét nhận và truy vết bàn giao.
3. [UNECE/UN/CEFACT — UN/EDIFACT, thông điệp IFTMAN (Arrival notice)](https://unece.org/trade/uncefact): Từ thư mục tiêu chuẩn chính thức, tra cứu thông báo hàng/phương tiện đến và dữ liệu tham chiếu vận chuyển; dùng để phân biệt thông báo dự kiến/đã đến với kết quả kiểm nhận thực tế.

Các tiêu chuẩn trên hỗ trợ cách định danh và trao đổi thông tin; chúng không tự quy định ngưỡng chờ, cửa sổ đến hay thẩm quyền cho dỡ của doanh nghiệp. Những quy tắc đó cần được chốt riêng trong quy trình và hợp đồng áp dụng.
