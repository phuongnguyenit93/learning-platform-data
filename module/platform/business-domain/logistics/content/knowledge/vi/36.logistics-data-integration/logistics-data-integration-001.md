# Vai trò của hệ thống quản lý đơn, quản lý kho và quản lý vận tải

> **Trọng tâm bài học:** Phân vai OMS, WMS và TMS theo đối tượng chúng quản lý, bằng chứng chúng xác nhận và công việc mà bộ phận kế tiếp được phép thực hiện. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái hoặc trách nhiệm khi có đúng bằng chứng ở đúng cấp đơn, kiện, vận đơn và lần giao; không lấy kế hoạch, dữ liệu đến sau hay nhãn “đã giao” thay cho xác nhận bàn giao và đối soát COD.

## Mục tiêu học tập

- Phân biệt phạm vi quyết định của OMS, WMS, TMS và bộ phận quản lý thu hộ trong một luồng giao nhận.
- Lập liên kết giữa đơn hàng, dòng hàng, kiện, vận đơn, lần bàn giao và lần giao để tổng hợp kết quả giao một phần đúng cấp.
- Xác định nguồn có thẩm quyền và bằng chứng tối thiểu cho đóng kiện, chuyển trách nhiệm, POD và từng mốc COD.
- Viết quy tắc xử lý quét trùng, sự kiện sai thứ tự và thao tác mất kết nối mà không nhân đôi giao nhận hoặc khoản thu.
- Tính riêng số phải thu, đã thu, đã nộp và chênh lệch; chuyển các quy tắc đó thành tiêu chí nghiệm thu quan sát được.

Một đơn hàng xuất hiện trên màn hình không có nghĩa hàng đã ở kho. Một kiện đã được đóng không có nghĩa đơn vị vận tải đã nhận trách nhiệm. Một vận đơn báo giao xong cũng chưa đủ để kết luận toàn bộ đơn hàng đã hoàn tất hoặc tiền thu hộ đã được đối soát.

Trong logistics, hệ thống quản lý đơn, quản lý kho và quản lý vận tải phải cùng mô tả một dòng công việc, nhưng mỗi hệ thống nhìn dòng công việc đó ở một mức khác nhau. Phân tích đúng vai trò giúp người vận hành biết phải làm gì tiếp theo, ai đang giữ hàng, chứng từ nào chứng minh lần bàn giao và trường hợp nào cần dừng để xử lý. Bài học tập trung vào việc phân chia trách nhiệm và trao đổi dữ liệu giữa các hệ thống, không đi sâu vào công nghệ triển khai.

## 1. Ba câu hỏi nghiệp vụ của OMS, WMS và TMS

Các tên gọi sau được dùng theo nghĩa chức năng. Một doanh nghiệp có thể mua ba sản phẩm riêng, sử dụng các phân hệ trong một nền tảng hoặc để đối tác đảm nhiệm một phần. Tên phần mềm không tự quyết định quyền cập nhật dữ liệu.

| Hệ thống | Câu hỏi chính | Phạm vi công việc thường gặp | Điều hệ thống không được tự suy ra |
|---|---|---|---|
| OMS, hệ thống quản lý đơn | Khách cần nhận gì, bao nhiêu, tại đâu và theo cam kết nào? | Tiếp nhận đơn; kiểm tra điều kiện phục vụ; phân bổ yêu cầu thực hiện; quản lý thay đổi, hủy và phần còn thiếu; tổng hợp kết quả thực hiện đơn | Đã tạo yêu cầu xuất kho không đồng nghĩa hàng đã được lấy, đóng kiện hoặc giao |
| WMS, hệ thống quản lý kho | Hàng thực tế nằm ở đâu và cần được xử lý thế nào trong kho? | Tiếp nhận hàng; ghi nhận số lượng, tình trạng và vị trí; lấy hàng; kiểm đếm; đóng/chia kiện; nhập/xuất qua cửa kho; ghi nhận hàng hoàn | Đã đưa ra khu chờ xuất không đồng nghĩa bên vận tải đã nhận đủ hàng |
| TMS, hệ thống quản lý vận tải | Hàng được vận chuyển bởi ai, qua đâu và kết quả từng chặng là gì? | Lập kế hoạch chuyến, tuyến, nguồn lực; quản lý vận đơn và bảng kê; theo dõi nhận/giao giữa các điểm; quản lý lần giao, bằng chứng giao và yêu cầu hoàn | Có tài xế được phân công không đồng nghĩa tài xế đã nhận hàng; giao thành công không tự chứng minh tiền đã nộp |

Ở doanh nghiệp giao nhận, việc tiếp nhận yêu cầu vận chuyển có thể nằm trong TMS thay vì một OMS độc lập. Kho phân loại trung chuyển có thể dùng một hệ thống khai thác chuyên dụng thay cho WMS của kho lưu trữ. Khi phân tích, cần chỉ ra **chức năng, dữ liệu gốc và người có quyền xác nhận**, không ép quy trình vào tên sản phẩm.

Một cách phân chia hữu ích là:

- OMS giữ ý định và cam kết thực hiện đơn.
- WMS giữ sự thật tác nghiệp tại kho trong phạm vi được giao quản lý.
- TMS giữ kế hoạch vận chuyển và các sự kiện thực hiện vận chuyển.
- Bộ phận tài chính hoặc hệ thống được giao quản lý thu hộ giữ sổ nghĩa vụ, thu, nộp, đối soát và thanh toán COD. TMS có thể là nơi nhập bằng chứng thu nhưng không vì vậy mặc nhiên sở hữu toàn bộ số liệu tài chính.

Đó là điểm xuất phát để thống nhất trách nhiệm, không phải quy tắc bắt buộc cho mọi doanh nghiệp.

## 2. Thống nhất đối tượng trước khi nối trạng thái

Sai khác dữ liệu thường bắt đầu từ việc hai bên cùng gọi một mã là “mã đơn” nhưng đang nói về hai đối tượng khác nhau.

| Đối tượng | Ý nghĩa trong phân tích logistics | Ví dụ quan hệ cần thể hiện |
|---|---|---|
| Đơn hàng | Yêu cầu đáp ứng hàng hóa hoặc dịch vụ cho khách theo các điều kiện đã chấp thuận | Một đơn có nhiều dòng hàng; có thể được thực hiện qua nhiều đợt |
| Dòng hàng | Mặt hàng, số lượng và các thuộc tính cần thiết để thực hiện một phần yêu cầu | Dòng gồm 3 sản phẩm có thể được chia sang 2 kiện |
| Kiện hàng | Đơn vị vật lý được nhận diện để xử lý và bàn giao | Một kiện chứa một hoặc nhiều mặt hàng; có mã kiện riêng |
| Vận đơn | Hồ sơ nghiệp vụ của một yêu cầu vận chuyển theo mô hình dịch vụ đã thống nhất | Có thể gắn một hoặc nhiều kiện; phải biết chính xác các kiện thuộc phạm vi vận đơn |
| Chặng/chuyến | Một đoạn di chuyển hoặc một lần khai thác phương tiện được lập kế hoạch và thực hiện | Một chuyến chở nhiều vận đơn; một kiện có thể đi qua nhiều chặng |
| Lần giao | Một lần thực hiện giao cho người nhận, có kết quả và bằng chứng riêng | Một kiện có thể cần nhiều lần giao; lần thất bại không được ghi đè lịch sử lần sau |
| Bàn giao | Chuyển trách nhiệm quản lý hàng giữa hai bên tại một mốc cụ thể | Kho giao 12 kiện, bên vận tải nhận 11 kiện và lập chênh lệch 1 kiện |
| Khoản COD | Nghĩa vụ thu hộ được phân bổ theo quy tắc kinh doanh đã chốt | Tiền phải thu, đã thu, đã nộp và đã chuyển người bán là các số khác nhau |

Không mặc định quan hệ “một đơn = một kiện = một vận đơn = một lần giao”. Đó chỉ là một trường hợp đơn giản. Với chia kiện, gom hàng, giao nhiều đợt hoặc đổi đơn vị vận chuyển, quan hệ thực tế phức tạp hơn.

Ví dụ, đơn `DH-842` có hai kiện `K-842-01` và `K-842-02`. Nếu vận đơn `VD-842` quản lý cả hai kiện thì thông tin “đã giao” ở cấp vận đơn phải có quy tắc tổng hợp từ kết quả của từng kiện. Nếu đơn vị vận chuyển cấp một vận đơn cho mỗi kiện, OMS phải giữ được cả hai liên kết. Không thể chỉ lưu mã vận đơn đầu tiên rồi coi đó là toàn bộ đơn.

Các quan hệ này cũng phải có lịch sử thay đổi. Khi một kiện bị mở để chia lại theo quy trình được phép, cần biết mã kiện cũ đã ngừng sử dụng, các kiện mới kế thừa nội dung nào và ai chấp thuận. Không dùng lại mã cũ cho một đơn vị vật lý khác khiến lịch sử quét trở nên mơ hồ.

## 3. Phân vai theo dòng hàng từ tiếp nhận đến hoàn tất

### 3.1 Tiếp nhận và cam kết thực hiện

OMS tiếp nhận yêu cầu, địa chỉ, người nhận, dòng hàng, điều kiện giao một phần, thời hạn và nghĩa vụ thu hộ. Thông tin thay đổi phải có phiên bản hoặc mốc hiệu lực rõ ràng để các bên không xử lý theo hai bản yêu cầu khác nhau.

OMS gửi yêu cầu thực hiện cho kho. WMS phản hồi khả năng đáp ứng hoặc kết quả giữ hàng theo quy tắc doanh nghiệp. Cần phân biệt:

- Tồn đang có trong kho.
- Tồn có thể dùng cho đơn mới.
- Lượng đã được giữ cho đơn nhưng chưa lấy.
- Lượng đã lấy nhưng chưa đóng kiện.
- Lượng đã xuất khỏi phạm vi trách nhiệm của kho.

Nếu OMS chỉ nhận “tồn 100” mà không hiểu đó là loại tồn nào, hệ thống có thể tiếp tục nhận đơn trong khi phần lớn hàng đã được giữ cho các đơn khác. Ngược lại, nếu coi mọi yêu cầu giữ hàng là xuất hàng thực tế, báo cáo kho sẽ thiếu so với vật lý.

### 3.2 Lấy hàng, kiểm đếm và đóng kiện

WMS điều phối công việc trong kho: lấy đúng hàng, kiểm số lượng, xử lý thiếu/hỏng và đóng thành các kiện có mã nhận diện. Khi thiếu hàng, WMS phản hồi lượng thực tế đáp ứng được, không tự thay đổi cam kết của OMS với khách.

OMS quyết định hoặc điều phối quyết định về phần thiếu theo chính sách đã có: chờ bổ sung, tách đợt, thay hàng được khách chấp thuận hoặc hủy phần chưa thực hiện. Từ quyết định đó, WMS mới tiếp tục các bước phù hợp.

Dữ liệu đóng kiện phải cho biết ít nhất kiện chứa dòng hàng nào, số lượng bao nhiêu và thuộc yêu cầu thực hiện nào. TMS cần thông tin đủ để tổ chức vận chuyển như số kiện, trọng lượng/kích thước được xác nhận và yêu cầu xử lý thông thường. Không gửi toàn bộ dữ liệu khách hàng cho mọi vai trò nếu không cần cho công việc.

### 3.3 Chờ xuất và bàn giao cho vận tải

TMS có thể lập kế hoạch trước khi kiện sẵn sàng. Trạng thái “đã xếp chuyến” chỉ là kế hoạch, còn “đã nhận từ kho” phải có bằng chứng nghiệp vụ riêng.

Một lần bàn giao cần xác định:

1. Danh sách kiện dự kiến bàn giao.
2. Các kiện bên giao xác nhận đã giao.
3. Các kiện bên nhận thực tế chấp nhận nhận.
4. Chênh lệch số lượng, tình trạng bao bì hoặc sai mã.
5. Mốc chuyển trách nhiệm và người xác nhận theo quy trình.

Nếu bảng kê có 20 kiện nhưng chỉ nhận 19 kiện, không được tự động xác nhận đủ vì phần mềm đã tạo bảng kê. Kiện thiếu phải còn ở trạng thái chờ xác minh, với bên chịu trách nhiệm điều tra được chỉ định. Việc quét ở cửa kho là một tín hiệu; giá trị của tín hiệu đó có đủ để kết luận bàn giao hay không phải được định nghĩa trước.

### 3.4 Trung chuyển và giao cuối

TMS theo dõi chặng đi, điểm đến, lần nhận hàng tại điểm trung chuyển và lần giao cho nhân viên giao nhận. WMS hoặc hệ thống khai thác kho trung chuyển ghi nhận hàng vào, phân loại, đưa ra cửa xuất và hàng chênh lệch tại cơ sở đó.

Ở mỗi điểm, danh sách dự kiến đến chỉ dùng để chuẩn bị nhân lực và vị trí. Chỉ hàng thực nhận mới được ghi nhận theo bằng chứng đã thống nhất. Hàng “đang trên đường đến” không được trở thành hàng đã có sẵn để xuất tiếp chỉ vì chuyến xe đã tới cổng.

Tại giao cuối, TMS quản lý từng lần giao, lý do chưa giao được và bằng chứng giao hàng, thường gọi là POD. OMS nhận kết quả đủ chi tiết để cập nhật phần đã thực hiện, phần còn chờ và thông tin khách được phép xem. Trạng thái nội bộ cần điều tra không nhất thiết phải được hiển thị nguyên văn cho khách.

### 3.5 Hoàn hàng và khép vòng trách nhiệm

Kết quả giao thất bại không tự tạo ra bằng chứng hàng đã hoàn về kho. Luồng hoàn thường có các mốc riêng: đề nghị hoàn, chấp thuận hoàn, bàn giao để hoàn, đang hoàn, kho nhận hoàn và kiểm tra kết quả nhận hoàn.

WMS kiểm hàng hoàn theo số lượng và tình trạng. Hàng hoàn nhận được chưa chắc có thể bán lại ngay; có thể phải kiểm tra, tách khu hoặc chờ quyết định xử lý. OMS cập nhật nghĩa vụ còn lại của đơn và xử lý thương mại theo chính sách. TMS khép chặng hoàn khi đủ bằng chứng nhận, còn thu hộ vẫn cần được theo dõi nếu còn khoản phải nộp hoặc chênh lệch.

### Sơ đồ phối hợp theo bằng chứng

Sơ đồ mô tả luồng chính và nhánh chênh lệch, không quy định các tên trạng thái bắt buộc cho phần mềm. Mỗi lần nhận tại trung chuyển tiếp tục dùng nguyên tắc bàn giao theo kiện như ở cửa kho.

```mermaid
flowchart TD
    O["OMS xác nhận yêu cầu và chính sách"] --> W["WMS giữ hàng, lấy và đóng kiện"]
    W --> P["TMS lập kế hoạch và bảng kê theo kiện"]
    P --> H{"Bằng chứng giao và nhận khớp?"}
    H -->|Không| X["Giữ chênh lệch và chỉ định bên xác minh"]
    X --> H
    H -->|Có| T["TMS xác nhận chuyển trách nhiệm và vận chuyển"]
    T --> D["Ghi từng lần giao và POD theo kiện"]
    D --> A["OMS tổng hợp phần đã giao và phần còn lại"]
    D --> C["Đối soát COD đã thu với đã nộp"]
    D --> R["Xử lý kiện chưa giao hoặc đề nghị hoàn"]
    R --> V["WMS nhận và kiểm hàng hoàn khi thực nhận"]
    V --> A
```

Chỉ các kiện được xác nhận hợp lệ mới đi tiếp qua mốc chuyển trách nhiệm; một kiện thiếu không buộc các kiện đã nhận hợp lệ phải bị ghi là chưa nhận. Hai nhánh kết quả đơn và đối soát tiền chạy riêng vì POD không thay thế chứng từ nộp tiền.

## 4. Ma trận dữ liệu gốc và quyền quyết định

Bảng dưới là một mẫu thỏa thuận cho doanh nghiệp giả định. Cần xác nhận với đơn vị thực tế trước khi dùng làm yêu cầu hệ thống.

| Dữ liệu hoặc quyết định | Nơi xác nhận dữ liệu gốc trong mô hình này | Bên sử dụng kết quả | Kiểm soát cần giữ |
|---|---|---|---|
| Dòng hàng đặt, điều kiện giao một phần, yêu cầu hủy | OMS và người có thẩm quyền phụ trách đơn | WMS, TMS, chăm sóc khách hàng | Thay đổi sau khi xuất phải theo quy trình, không sửa lịch sử đã thực hiện |
| Số lượng thực lấy và kết quả kiểm hàng | WMS tại kho thực hiện | OMS, giám sát kho | Có mã công việc, người xác nhận, lý do thiếu/thừa |
| Nội dung kiện, mã kiện và tình trạng đóng gói | WMS hoặc điểm đóng kiện được giao trách nhiệm | TMS, kho nhận tiếp theo | Giữ quan hệ kiện với dòng hàng; ghi nhận lần chia/đóng lại |
| Kế hoạch tuyến, chuyến và người vận chuyển | TMS | Kho, điều phối, đối tác được phân quyền | Phân biệt kế hoạch với thực hiện |
| Kết quả bàn giao | Bằng chứng được hai bên chấp thuận theo quy trình | WMS, TMS, kiểm soát vận hành | Không lấy xác nhận một phía làm đủ trong trường hợp cần đối chiếu hai phía |
| Kết quả từng lần giao và POD | TMS tiếp nhận từ người thực hiện/đối tác được phép | OMS, chăm sóc khách hàng, xử lý khiếu nại | Xác định kiện nào, người nhận phù hợp và phần nào chưa giao |
| COD phải thu | Quyết định nghiệp vụ đã được duyệt, phát hành qua hệ thống quản lý khoản thu | TMS, nhân viên thu hộ, đối soát | Không tự sửa theo số tiền vừa nhập; kiểm soát thay đổi |
| COD đã thu, đã nộp, đã đối soát, đã chuyển người bán | Các bằng chứng và sổ được phân công cho từng mốc | Tài chính, OMS hoặc báo cáo được cấp quyền | Các mốc độc lập; đối chiếu theo từng khoản và kỳ |

“Dữ liệu gốc” không có nghĩa các hệ thống khác không được lưu bản sao. Nó có nghĩa đã xác định nơi có thẩm quyền xác nhận sự thật đó và cơ chế sửa sai. Nếu hai hệ thống đều được tự sửa số lượng kiện và tự ghi đè cho nhau thì việc tích hợp chỉ lan truyền bất đồng nhanh hơn.

Với mỗi dữ liệu quan trọng, nên trả lời bốn câu: ai được phát hành, ai được yêu cầu sửa, bằng chứng nào cho phép sửa và các bên nhận dữ liệu sửa bằng cách nào.

## 5. Không dùng một trạng thái duy nhất cho mọi sự thật

Một dòng trạng thái như “đang giao” quá ít để mô tả toàn bộ trách nhiệm logistics. Có thể theo dõi các trục độc lập:

| Trục | Ví dụ thông tin | Hệ quả nếu trộn lẫn |
|---|---|---|
| Thực hiện đơn | Chưa thực hiện, thực hiện một phần, thực hiện đủ, hủy phần còn lại | Một kiện đã giao làm cả đơn bị đóng nhầm |
| Vị trí và trách nhiệm giữ hàng | Kho A đang giữ, bàn giao cho tuyến A–B, kho B đã nhận | Không xác định được bên cần tìm kiện khi phát sinh thiếu |
| Kết quả vận chuyển | Đã nhận vận chuyển, đang trung chuyển, đang giao, đã giao, đang hoàn | Hàng giao thất bại bị nhầm với hàng đã hoàn |
| Tình trạng vật lý | Nguyên vẹn, móp/rách bao bì, chờ kiểm tra | Kiện đã đến nơi bị coi là đủ điều kiện giao dù đang cần kiểm tra |
| Thu hộ | Phải thu, đã thu, đã nộp, khớp hoặc lệch, đã chuyển người bán | “Đã giao” bị dùng để khẳng định người bán đã nhận tiền |

Các nhãn trên chỉ minh họa, không phải danh mục trạng thái chung cho mọi doanh nghiệp. Giá trị chính là tách những sự thật có bằng chứng và thời điểm kết thúc khác nhau.

### Quy tắc tổng hợp phải nói rõ cấp đối tượng

Ví dụ với một đơn có hai kiện bắt buộc giao:

- Một kiện giao xong, một kiện còn chờ giao: đơn đang thực hiện một phần.
- Hai kiện giao xong, một khoản thu chưa đối soát: phần giao hàng hoàn tất, phần thu hộ chưa khép.
- Một kiện giao xong, kiện còn lại được chấp thuận hoàn: không gọi là “giao đủ”; kết quả đơn phải thể hiện phần đã giao và phần hoàn/hủy theo chính sách.
- Một kiện chỉ giao được một phần nội dung: chỉ áp dụng nếu dịch vụ cho phép, có định danh nội dung, số lượng và bằng chứng phù hợp. Nếu không cho phép mở kiện giao lẻ, kết quả này phải vào luồng ngoại lệ chứ không tự tạo thành trạng thái hợp lệ.

Không nên áp dụng trạng thái “mới nhất” nhận được cho toàn bộ đơn. Một sự kiện nhận muộn của chặng cũ có thể mang thời điểm tiếp nhận mới hơn sự kiện giao xong nhưng không thay đổi kết quả giao đã được xác nhận.

## 6. Hợp đồng trao đổi dữ liệu theo nghĩa nghiệp vụ

Hợp đồng trao đổi không chỉ là tên trường trên giao diện. Nó phải giải thích mỗi thông điệp có ý nghĩa gì trong vận hành và bên nhận được phép làm gì sau khi tiếp nhận.

### 6.1 Phân biệt yêu cầu và sự kiện

**Yêu cầu** là đề nghị thực hiện một việc, ví dụ OMS yêu cầu kho xuất hai kiện. Yêu cầu có thể được tiếp nhận, từ chối hoặc chờ điều kiện. **Sự kiện** là ghi nhận một việc đã xảy ra theo bằng chứng, ví dụ kho đã xác nhận đóng kiện `K-842-01`.

Tương tự, “đề nghị hủy vận chuyển” không phải “đã hủy vận chuyển”. Nếu hàng đã rời kho, TMS có thể phản hồi cần chặn tại điểm kế tiếp hoặc xử lý theo luồng hoàn. OMS không được chỉ xóa yêu cầu để các bộ phận khác mất dấu kiện đang di chuyển.

### 6.2 Những thông tin cần thống nhất

| Nhóm thông tin | Nội dung cần làm rõ | Tác dụng vận hành |
|---|---|---|
| Định danh | Mã đơn, yêu cầu thực hiện, kiện, vận đơn, chặng, lần giao hoặc lần bàn giao tương ứng | Không gán kết quả cho nhầm cấp đối tượng |
| Danh tính sự kiện | Mã sự kiện từ nguồn và quy tắc nhận diện gửi lại cùng sự kiện | Một thao tác không tạo thêm hai lần nhận hàng hoặc thu tiền |
| Nội dung thay đổi | Loại nghiệp vụ, số lượng, đơn vị tính, mã tiền tệ, kết quả và lý do | Hai bên hiểu cùng một ý nghĩa |
| Thời điểm | Thời điểm nghiệp vụ xảy ra, thời điểm hệ thống nhận; múi giờ và độ tin cậy nếu cần | Xử lý gửi muộn và điều tra chậm cập nhật |
| Nguồn và thẩm quyền | Hệ thống, đơn vị, điểm thao tác, vai trò/người được phép xác nhận | Biết có thể dùng dữ liệu làm bằng chứng hay cần kiểm tra |
| Bằng chứng | Tham chiếu nhật ký quét, biên bản bàn giao, POD, chứng từ/bảng kê COD phù hợp | Truy được vì sao trạng thái thay đổi mà không sao chép dữ liệu nhạy cảm khắp nơi |
| Quan hệ với bản trước | Phiên bản yêu cầu, sự kiện bị điều chỉnh hoặc chứng từ được thay thế | Sửa sai có dấu vết thay vì ghi đè không giải thích |

Không phải mọi sự kiện đều phải mang mọi mã. Sự kiện nhận kiện ở kho cần gắn đúng kiện và lần nhận; không cần bịa một mã lần giao khi chưa có lần giao. Điều kiện bắt buộc phải được mô tả theo từng loại nghiệp vụ.

### 6.3 Phản hồi cần tách tiếp nhận khỏi áp dụng

Thông điệp có thể đến nơi nhưng chưa đủ điều kiện cập nhật trạng thái. Nên phân biệt được ít nhất:

- Đã nhận thông tin: bên nhận có dữ liệu để xử lý.
- Đã áp dụng nghiệp vụ: đối tượng, điều kiện và thẩm quyền hợp lệ; trạng thái hoặc số liệu đã thay đổi theo quy tắc.
- Đã nhận nhưng là bản gửi lại: không làm thay đổi lần nữa, vẫn có phản hồi để nguồn ngừng gửi lại không cần thiết.
- Đang chờ đối chiếu: thiếu liên kết hoặc có mâu thuẫn cần xử lý.
- Bị từ chối: nêu lý do rõ ràng và người/đơn vị cần sửa.

Điều phối không nên nhìn một dấu hiệu “đồng bộ thành công” rồi hiểu rằng kho đã được phép xuất hàng. Giao diện hoặc báo cáo phải cho biết kết quả nghiệp vụ tương ứng, đặc biệt với tác vụ làm chuyển trách nhiệm.

## 7. Ví dụ hoàn chỉnh: giao một phần và thu hộ

Dữ kiện sau là ví dụ giả định độc lập để học cách phối hợp hệ thống, không phải quy định mặc định của một hãng vận chuyển.

### 7.1 Dữ kiện và chính sách áp dụng trong ví dụ

OMS ghi nhận đơn `DH-842` gồm:

| Dòng hàng | Số lượng | Đơn giá | Thành tiền | Kiện sau đóng gói |
|---|---:|---:|---:|---|
| Sản phẩm A | 2 | 200.000 VND | 400.000 VND | `K-842-01` chứa cả 2 sản phẩm A |
| Sản phẩm B | 1 | 150.000 VND | 150.000 VND | `K-842-02` chứa 1 sản phẩm B |
| Tổng | 3 | | 550.000 VND | 2 kiện |

Giả định rõ cho ca này:

- Khách được phép nhận một trong hai kiện trước; không được mở một kiện để giao lẻ nội dung.
- COD chỉ gồm tiền hàng; không có phí giao, giảm giá hay khoản trả trước. Tổng COD là 550.000 VND.
- Mỗi kiện có phần COD cố định được duyệt: kiện 01 là 400.000 VND, kiện 02 là 150.000 VND.
- TMS quản lý một vận đơn `VD-842` gồm hai kiện. Mỗi kết quả giao phải nêu đúng kiện.
- Người có thẩm quyền đã chấp thuận chia đợt. Không suy ra quyền giao một phần từ việc thiết bị cho phép nhập số lượng.

Trong thực tế, nếu có phí vận chuyển, chiết khấu hoặc thanh toán trước thì phải xác định cách phân bổ trước khi cho giao một phần. Không tự chia đều tổng tiền cho số kiện nếu giá trị hàng và chính sách không cho phép.

### 7.2 Các mốc và hệ thống cần phản ánh

| Mốc nghiệp vụ | WMS | TMS | OMS và thu hộ |
|---|---|---|---|
| Kho đóng xong hai kiện | Xác nhận nội dung, mã kiện, vị trí chờ xuất | Có dữ liệu để lập kế hoạch và bảng kê | Đơn đã chuẩn bị đủ, chưa giao |
| Hai bên xác nhận nhận đủ hai kiện | Ghi kết quả xuất theo lần bàn giao | Ghi nhận đã nhận hai kiện và bên giữ hàng mới | Không đổi thành khách đã nhận |
| Lần giao `LG-01`: chỉ giao kiện 01, kiện 02 chưa giao do người nhận đề nghị nhận sau | Không tự nhập lại kiện 02 vào kho | Kiện 01 có POD phù hợp; kiện 02 còn nằm trong trách nhiệm người/điểm giữ thực tế; lưu lý do chưa giao | Đơn giao một phần; COD đã thu cho kiện 01 là 400.000 VND, còn phải thu 150.000 VND |
| Thiết bị gửi lại kết quả của kiện 01 | Không phát sinh lần xuất mới | Nhận diện cùng sự kiện và không tạo kết quả giao thứ hai | Không cộng thêm 400.000 VND |
| Sau đó người thu nộp 390.000 VND cho phần đã thu | Không liên quan tới tồn kho | Giữ liên kết khoản thu với bảng kê nộp tiền nếu thuộc chức năng | Đã thu 400.000 VND, đã nộp 390.000 VND, thiếu nộp 10.000 VND; không đổi số đã thu thành 390.000 VND |
| Lần giao `LG-02`: giao kiện 02, thu 150.000 VND | Không phát sinh xuất kho lần hai cho kiện đã xuất trước đó | Lưu lần giao mới và POD của kiện 02 | Giao đủ; đã thu tổng 550.000 VND; đối soát nộp tiền vẫn chưa hoàn tất nếu chênh lệch cũ chưa được xử lý |

Kiện 02 chưa giao sau `LG-01` phải có vị trí/trách nhiệm tiếp theo cụ thể, ví dụ người giao giữ để quay về điểm tập kết theo quy trình. Nhãn “chưa giao” một mình không đủ để điều phối tìm hàng.

### 7.3 Đọc đúng bốn con số thu hộ

Ngay sau `LG-01` và lần nộp 390.000 VND:

- Nghĩa vụ COD toàn đơn: 550.000 VND.
- Đã thu từ người nhận: 400.000 VND.
- Còn phải thu từ người nhận: 150.000 VND.
- Thiếu nộp so với số đã thu thuộc phạm vi đối chiếu này: 400.000 − 390.000 = 10.000 VND.

Khoản 10.000 VND và khoản 150.000 VND không cùng bản chất. Một khoản là chênh lệch giữa đã thu và đã nộp; khoản kia gắn với kiện chưa giao. Nếu chỉ tính “tổng COD trừ tiền nộp” sẽ ra 160.000 VND nhưng không thể dùng toàn bộ con số đó làm số phải đòi người nhận.

Chưa có dữ kiện về khoản đã chuyển cho người bán, nên không kết luận người bán đã nhận bao nhiêu. Việc chuyển người bán có thể theo kỳ và điều kiện riêng.

### 7.4 Sản phẩm mẫu: bộ quy tắc liên hệ thống để bàn giao cho đội triển khai

Bộ quy tắc sau cùng với ma trận nguồn dữ liệu ở mục 4 và các ca nghiệm thu ở mục 10 tạo thành đầu ra phân tích cho ca `DH-842`. Mọi “áp dụng” đều giả định nguồn được phép, định danh khớp và bằng chứng đạt chính sách; thiếu một điều kiện thì lưu chờ đối chiếu hoặc từ chối có lý do, không tự dựng bằng chứng.

| Mã | Điều kiện hoặc sự kiện | Kết quả phải ghi nhận | Điều không được làm |
|---|---|---|---|
| R1 | OMS duyệt đơn 3 sản phẩm, cho phép giao riêng 2 kiện | WMS nhận yêu cầu thực hiện; giữ liên kết nội dung kiện; COD duyệt lần lượt 400.000 và 150.000 VND | Chia đều COD thành 275.000 VND mỗi kiện |
| R2 | WMS đóng đủ 2 kiện; TMS gán `VD-842` vào chuyến | WMS giữ vị trí chờ xuất; TMS có kế hoạch nhưng chưa xác nhận đã nhận hàng | Dùng việc gán chuyến để tự xuất vật lý |
| R3 | Hai bên chấp thuận bàn giao đủ theo cùng bảng kê | WMS ghi xuất theo lần bàn giao; TMS xác nhận trách nhiệm với cả 2 kiện | Tăng số kiện nếu nhận lại thông điệp xác nhận |
| R4 | `LG-01` có POD kiện 01 và chứng từ thu 400.000 VND | TMS ghi kiện 01 đã giao, kiện 02 chưa giao và người/điểm đang giữ; OMS thực hiện một phần; sổ thu hộ tăng đúng một khoản 400.000 VND | Đóng cả đơn hoặc thu luôn phần 150.000 VND chưa đến mốc thu trong ca này |
| R5 | Nguồn gửi lại cùng sự kiện đã áp dụng ở R4 | Phản hồi đã xử lý; lưu được lịch sử tiếp nhận; giữ nguyên số kiện, lần giao và khoản thu | Phát sinh thêm POD hiệu lực, thông báo hoàn tất hoặc tiền thu |
| R6 | Bảng kê nộp xác nhận 390.000 VND cho khoản đã thu 400.000 VND | Ghi thiếu nộp 10.000 VND, gắn bảng kê, khoản thu và đầu mối đối soát | Sửa đã thu thành 390.000 VND hoặc chuyển 10.000 VND thành nợ của khách |
| R7 | `LG-02` có POD kiện 02 và thu 150.000 VND | OMS giao đủ 3 sản phẩm; TMS giữ riêng 2 lần giao; tổng đã thu 550.000 VND | Tự kết luận đối soát hoặc thanh toán người bán đã hoàn tất |
| R8 | Sự kiện rời kho cũ đến sau POD, hoặc dữ liệu ngoại tuyến mâu thuẫn bên giữ hiện tại | Giữ lịch sử thời điểm; không lùi kết quả đã có bằng chứng; giao người có trách nhiệm xác minh xung đột | Lấy thứ tự tiếp nhận làm quyền ghi đè sự thật vận hành |

**Ảnh chụp kết quả sau R7, khi chưa có thêm chứng từ nộp:** đơn đã giao đủ; `VD-842` có hai kiện đã giao, mỗi kiện truy được POD và lần giao tương ứng. Sổ COD ghi nghĩa vụ 550.000 VND, đã thu 550.000 VND, còn thu khách 0 VND, đã nộp được xác nhận 390.000 VND. Phần 160.000 VND chưa có xác nhận nộp gồm chênh lệch cũ 10.000 VND và khoản mới thu 150.000 VND; không gọi cả 160.000 VND là thiếu nộp quá hạn khi chưa xét kỳ hạn của khoản mới.

**Ba lựa chọn thiết kế và lý do:**

1. Tổng hợp từ kiện và nội dung kiện lên đơn thay vì dùng nhãn cuối của vận đơn, vì hai kiện được giao ở hai lần khác nhau và không được giao lẻ bên trong kiện.
2. Tách dấu hiệu “đã nhận thông điệp” khỏi “đã áp dụng”, vì mất mạng có thể khiến thiết bị gửi lại mà không tạo một hành vi giao/thu mới; cùng mã kiện nhưng khác lần nhận hợp lệ vẫn được lưu.
3. Tách kết quả giao hàng khỏi tiến trình tiền và giữ liên kết chứng từ, vì lỗi nộp thiếu cần truy về bên nộp, không được làm mất bằng chứng khách đã trả tiền.

**Nhánh kết thúc tài chính bổ sung, chỉ áp dụng khi có bằng chứng mới:** giả sử bảng kê `BK-842-B` xác nhận nộp 150.000 VND của `LG-02`, và chứng từ `BS-842-A` xác nhận nộp bù đúng 10.000 VND cho chênh lệch cũ. Khi cả hai được người có quyền đối soát chấp nhận, số đã nộp là 390.000 + 150.000 + 10.000 = 550.000 VND, chênh lệch thu–nộp bằng 0; chênh lệch cũ đóng bằng chứng từ bổ sung, không bằng cách xóa lịch sử. Chưa có chứng từ chuyển người bán nên mốc đó vẫn chưa được kết luận. Nếu chỉ có lời hứa nộp bù thì giữ đối soát mở, không áp dụng nhánh kết thúc này.

## 8. Nhật ký quét mã: dùng làm bằng chứng có điều kiện

Một bản ghi quét cho biết một mã đã được ghi nhận tại một thao tác. Để biến nó thành sự thật nghiệp vụ cần biết mã thuộc kiện nào, thao tác gì, điểm nào, người nào và trong lần xử lý nào.

### Quét trùng

Cần phân biệt hai trường hợp:

- Thiết bị gửi lại đúng một sự kiện vì chưa nhận được phản hồi: không phát sinh hiệu lực nghiệp vụ lần hai.
- Nhân viên quét cùng kiện thêm một lần thật: có thể là thao tác lặp hoặc một lần kiểm tra hợp lệ. Không được xóa bỏ chỉ vì cùng mã kiện; phải xét loại thao tác, điểm, chặng và lần công việc.

Do đó, quy tắc “mỗi mã kiện chỉ được nhận một lần trong toàn hành trình” là sai. Một kiện có thể được nhận ở nhiều điểm khác nhau, nhưng không được cộng thành hai kiện trong cùng một lần bàn giao.

### Cập nhật sai thứ tự

Giả sử kho đích đã xác nhận nhận kiện, sau đó hệ thống mới nhận được bản ghi xuất khỏi kho nguồn bị gửi chậm. Không tự đổi kiện về “vừa rời kho nguồn”. Cần giữ cả hai sự kiện với thời điểm xảy ra và thời điểm nhận; đối chiếu quan hệ chặng, tính hợp lệ và lịch sử trách nhiệm.

Nếu thiếu sự kiện trung gian nhưng đã có bằng chứng đích đáng tin cậy, doanh nghiệp cần quy tắc rõ: chấp nhận trạng thái hiện tại kèm cảnh báo thiếu lịch sử, hay giữ chờ đối chiếu cho loại bàn giao này. Không tự tạo một xác nhận nhận hàng giả để làm cho chuỗi trạng thái trông đầy đủ.

### Mất kết nối

Thiết bị có thể lưu thao tác khi không có mạng nếu quy trình cho phép. Khi đó, người vận hành cần biết đâu là bản ghi cục bộ chờ gửi và đâu là kết quả trung tâm đã chấp nhận. Thông tin hiển thị cho khách phải phản ánh độ trễ phù hợp.

Khi kết nối trở lại, gửi lại không được làm tăng số lượng kiện, số lần giao thành công hoặc số tiền đã thu. Nếu phát sinh xung đột, chẳng hạn một điểm khác đã xác nhận giữ cùng kiện, bản ghi phải vào xử lý ngoại lệ. Không dùng thứ tự đến sau để tự động thắng xung đột trách nhiệm.

### Cập nhật sai

Nếu người được phép xác nhận đã chọn nhầm kết quả, việc sửa phải chỉ ra bản ghi cũ, lý do, người phê duyệt khi cần và ảnh hưởng xuống các hệ thống. Giữ dấu vết điều chỉnh; không xóa POD hoặc sửa bảng kê tiền để che một chênh lệch. Bằng chứng mới cũng cần được kiểm tra, không mặc nhiên đáng tin chỉ vì được tải lên sau.

## 9. POD, bàn giao và COD là ba lớp đối chiếu khác nhau

Ba loại bằng chứng này liên quan nhưng không thay thế nhau:

| Bằng chứng | Câu hỏi giúp trả lời | Điều chưa đủ để kết luận |
|---|---|---|
| Nhật ký quét và bảng kê bàn giao | Kiện nào được ghi nhận ở đâu; bên nào nhận theo lần bàn giao? | Người nhận cuối đã nhận đúng hàng hay tiền đã được thu |
| POD | Lần giao nào, giao kiện nào, kết quả gì, được xác nhận theo hình thức được chấp thuận nào? | Tiền thu hộ đã được nộp và chuyển cho người bán |
| Bảng kê và chứng từ COD | Thu cho khoản nào, đã nộp bao nhiêu, bên nào xác nhận, còn lệch bao nhiêu? | Hàng hoàn đã về kho hoặc tình trạng vật lý của kiện |

Mẫu POD cụ thể phụ thuộc dịch vụ và quy định áp dụng. Về phân tích nghiệp vụ, cần chỉ rõ bằng chứng tối thiểu, người được phép nhận, cách xử lý từ chối hoặc thiếu bằng chứng và quyền xem thông tin. Không mặc định mọi đơn đều phải chụp giấy tờ cá nhân hoặc lưu vị trí chi tiết liên tục. Chỉ dùng dữ liệu theo dõi minh bạch, được phép và cần thiết cho giao nhận, đối soát, khiếu nại.

Nếu POD báo giao thành công nhưng nhật ký bàn giao còn thiếu một đoạn, không được tự coi là không có vấn đề. Cần xác định thiếu cập nhật hay có xung đột thực sự. Nếu bảng kê COD có tiền nhưng chưa tìm được lần giao liên quan, đưa vào khoản chờ ghép/đối chiếu, không gán tùy tiện cho đơn có cùng số tiền.

## 10. Các tiêu chí nghiệm thu tập trung vào vận hành

Tiêu chí dưới đây minh họa kết quả quan sát được, sử dụng chính mô hình giả định đã nêu. Chúng cần được điều chỉnh theo chính sách thực tế thay vì sao chép nhãn trạng thái nguyên xi.

### Ca 1: OMS yêu cầu xuất nhưng kho mới chuẩn bị

**Cho trước:** đơn đủ điều kiện thực hiện; WMS đã nhận yêu cầu và chưa xác nhận bàn giao.

**Khi:** TMS lập chuyến và gán hai kiện vào kế hoạch.

**Cần đạt:** kho vẫn thấy công việc bàn giao chưa xong; TMS phân biệt được “đã lập kế hoạch” với “đã nhận hàng”; OMS không hiển thị khách đã nhận. Có thể truy từ đơn tới hai kiện dự kiến mà không phát sinh xác nhận xuất vật lý giả.

### Ca 2: Bàn giao thiếu một kiện

**Cho trước:** bảng kê dự kiến có hai kiện; bên nhận chỉ xác nhận một kiện.

**Khi:** kết thúc kiểm đếm theo quy trình xử lý thiếu.

**Cần đạt:** chỉ kiện thực nhận được ghi nhận chuyển trách nhiệm theo bằng chứng; kiện còn lại có chênh lệch và đầu mối xử lý; không đánh dấu cả vận đơn đã nhận đủ. Hai hệ thống tra cứu được cùng lần bàn giao và biết vì sao số lượng khác nhau.

### Ca 3: Giao một phần đúng chính sách

**Cho trước:** hai kiện của `DH-842`, COD phân bổ như ví dụ, được phép giao từng kiện.

**Khi:** `LG-01` xác nhận giao kiện 01 với POD phù hợp và thu 400.000 VND.

**Cần đạt:** OMS ghi đơn thực hiện một phần; TMS giữ kiện 02 chưa giao với lý do và trách nhiệm hiện tại; khoản còn phải thu từ người nhận là 150.000 VND. Không kết luận toàn bộ vận đơn hoặc đơn hàng đã giao đủ chỉ từ kết quả của kiện 01.

### Ca 4: Cùng sự kiện được gửi lại

**Cho trước:** kết quả giao kiện 01 đã được áp dụng.

**Khi:** cùng sự kiện được gửi lại sau gián đoạn kết nối.

**Cần đạt:** tổng đã thu vẫn là 400.000 VND, số kiện giao vẫn là một; không tạo thêm lần giao thành công, thông báo khách hoặc bút toán thu tương đương. Nguồn nhận được phản hồi đủ để biết sự kiện đã được xử lý, còn lịch sử tiếp nhận phục vụ điều tra vẫn tra cứu được.

### Ca 5: Sự kiện chặng cũ đến muộn

**Cho trước:** kiện đã có xác nhận nhận tại điểm đích hợp lệ.

**Khi:** bản ghi rời điểm nguồn của đúng chặng đó đến sau.

**Cần đạt:** giữ được thời điểm xảy ra và tiếp nhận của cả hai bản ghi; không lùi vị trí/trách nhiệm hiện tại về điểm nguồn; trường hợp có mâu thuẫn được đưa ra đối chiếu. Không dùng một bản ghi muộn để xóa kết quả giao đã có bằng chứng.

### Ca 6: Giao trong lúc mất kết nối

**Cho trước:** quy trình cho phép ghi nhận ngoại tuyến và thiết bị đã lưu kết quả có bằng chứng.

**Khi:** thiết bị chưa gửi được, sau đó gửi thành công và gửi lại lần nữa.

**Cần đạt:** người thao tác phân biệt trạng thái chờ gửi và đã được chấp nhận; hệ thống trung tâm không báo đã nhận dữ liệu trước khi thực nhận; sau đồng bộ chỉ có một hiệu lực giao/thu. Nếu dữ liệu không đủ hoặc xung đột, có đầu mối xử lý thay vì im lặng bỏ mất bản ghi.

### Ca 7: Lệch tiền nộp so với tiền đã thu

**Cho trước:** đã thu 400.000 VND cho kiện 01; bảng kê nộp chỉ xác nhận 390.000 VND, không có phí được khấu trừ trong ca này.

**Khi:** đối soát khoản tương ứng.

**Cần đạt:** thể hiện thiếu nộp 10.000 VND với bên xử lý và bằng chứng liên quan; không giảm nghĩa vụ thu của kiện 02; không sửa số đã thu cho khớp tiền nộp; chưa đóng đối soát phần chênh lệch khi chưa có quyết định/bằng chứng giải quyết.

### Ca 8: Khách hủy phần chưa giao khi hàng đang ở tuyến

**Cho trước:** kiện 01 đã giao, kiện 02 đang do đơn vị vận tải giữ; khách đề nghị hủy phần kiện 02.

**Khi:** OMS gửi yêu cầu xử lý theo chính sách.

**Cần đạt:** hệ thống không xóa kiện 02 hoặc giả định hàng đã về kho; yêu cầu hủy và kết quả chấp thuận được phân biệt; nếu chuyển hoàn thì có hành trình và xác nhận nhận hoàn riêng. Kết quả giao kiện 01 và khoản tiền đã thu vẫn được bảo toàn.

## 11. Khi phân tích, tìm chỗ đứt trách nhiệm thay vì chỉ tìm chỗ thiếu giao diện

Các dấu hiệu sau thường cho thấy phân vai chưa rõ:

- Kho nói “đã xuất” nhưng vận tải nói “chưa nhận”, trong khi không có bảng kê chênh lệch hoặc mốc chuyển trách nhiệm chung.
- Nhân viên phải sửa trạng thái đơn để phản ánh một kiện thiếu, vì hệ thống không lưu cấp kiện.
- TMS gửi một trạng thái cuối cho vận đơn nhiều kiện nhưng không nói kiện nào đã giao.
- OMS chấp nhận hủy bằng cách xóa yêu cầu, còn kiện vẫn đang được vận chuyển.
- Báo cáo COD gộp phải thu, đã thu và đã nộp thành một cột “đã thanh toán”.
- Thiết bị báo hoàn tất cục bộ nhưng điều phối không biết dữ liệu còn chờ gửi.
- Dữ liệu từ đối tác đến chậm làm hệ thống thay vị trí hiện tại bằng vị trí của chặng cũ.

Với mỗi vấn đề, việc cần làm trước tiên là xác định sự thật nào đang bị thiếu hoặc bị hiểu sai, ai có quyền xác nhận, bằng chứng ở đâu và bộ phận nào phải hành động tiếp. Thêm một kết nối chỉ có ích khi các câu trả lời này đã thống nhất.

Các chỉ số theo dõi nên gắn với hậu quả vận hành: số lần bàn giao còn chênh lệch; thời gian từ thao tác thực tế đến khi bên cần dùng nhìn thấy; số kiện chưa có bên giữ rõ ràng; số kết quả giao thiếu POD theo quy định; số khoản COD chưa ghép được; số chênh lệch đã quá hạn xử lý. Khi đo độ trễ, cần tách thời gian mất kết nối, thời gian truyền nhận và thời gian chờ xác minh nghiệp vụ để giao đúng người xử lý.

Không nên đặt mục tiêu “100% trạng thái luôn giống nhau” giữa OMS, WMS và TMS. Ba hệ thống quản lý các đối tượng khác nhau nên trạng thái có thể khác tên và khác mức chi tiết. Mục tiêu đúng là **các sự thật liên quan không mâu thuẫn, có thể truy nguyên và đủ để người tiếp theo hành động an toàn**.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| OMS báo hoàn tất cả đơn khi nhận “đã giao” của một kiện | Không lưu cấp kiện và phạm vi vận đơn; khách còn thiếu hàng nhưng đơn đã bị đóng | Sai: dùng nhãn vận đơn cho cả đơn. Đúng: ghép kiện với dòng hàng, tính phần đã giao và phần còn lại theo chính sách giao một phần |
| Kho xuất trách nhiệm ngay khi TMS phân công tài xế | Trộn kế hoạch với xác nhận thực nhận; khi thiếu hàng không biết đầu mối tìm | Chỉ dùng mốc bàn giao được chấp thuận; so bảng kê dự kiến với kiện thực nhận và ghi riêng chênh lệch |
| Hai lần gửi cùng kết quả làm tăng hai khoản COD | Không thống nhất danh tính sự kiện; gây báo cáo tiền cao hơn tiền thực thu | Giữ mã nguồn và mã sự kiện theo thỏa thuận, trả kết quả đã xử lý khi gửi lại; kiểm chứng một sự kiện chỉ có một hiệu lực giao/thu |
| Gán vị trí hiện tại theo bản ghi đến sau cùng | Nhầm thời điểm tiếp nhận với thời điểm nghiệp vụ; kiện ở đích bị đưa lại về nguồn trên màn hình | Lưu cả hai thời điểm, xét đúng chặng và bằng chứng; bản ghi cũ đến muộn bổ sung lịch sử, xung đột thật phải có người xác minh |
| Thiết bị ghi cục bộ nhưng điều phối thấy “đã đồng bộ” | Không phân biệt chờ gửi, tiếp nhận và áp dụng; điều phối quyết định trên dữ liệu trung tâm chưa có | Hiển thị ba mốc riêng và lý do chờ/từ chối; gửi lại giữ định danh, có danh sách ngoại lệ để người phụ trách xử lý |
| Sửa số đã thu bằng số đã nộp cho báo cáo hết lệch | Trộn chứng từ thu và chứng từ nộp; làm mất dấu tiền thiếu, có thể đòi lại người nhận | Giữ nguyên bằng chứng thu; ghi khoản thiếu/thừa theo bảng kê và người chịu trách nhiệm, đóng lệch bằng điều chỉnh được duyệt hoặc nộp bổ sung |
| Tăng tồn khả dụng ngay khi duyệt hoàn | Coi quyết định hoàn là đã nhận hàng vật lý; kho hứa giao hàng chưa quay về | Tách duyệt hoàn, bàn giao hoàn, kho thực nhận và kiểm chất lượng; chỉ đưa lượng đủ điều kiện vào tồn khả dụng theo chính sách |

## Bài thực hành

Các bài dưới đây là bốn ca giả định độc lập, không cộng dữ liệu giữa các bài. Chỉ dùng hàng thông thường và các thao tác, bằng chứng được người có thẩm quyền cho phép.

### Bài 1. Phân vai và định danh

**Đầu vào:** đơn `DH-910` có 2 sản phẩm A giá 120.000 VND/sản phẩm trong `K-910-A` và 1 sản phẩm B giá 80.000 VND trong `K-910-B`. Vận đơn `VD-910` bao gồm cả hai kiện; được phép giao riêng từng kiện nhưng không mở kiện giao lẻ. COD bằng tiền hàng từng kiện, không có khoản điều chỉnh; tổng COD 320.000 VND, chưa giao và chưa thu. WMS báo đóng xong; TMS mới gán tài xế. Mô hình nguồn dữ liệu áp dụng theo mục 4.

**Đầu ra:** lập liên kết đơn–kiện–vận đơn, nêu nơi xác nhận yêu cầu đơn, nội dung kiện, kế hoạch chuyến, POD và đối soát COD; tính phần COD cho từng kiện và cho biết có đủ căn cứ chuyển trách nhiệm khỏi kho chưa.

### Bài 2. Đếm đúng trong bàn giao có quét trùng

**Đầu vào:** bảng kê `BG-711` dự kiến `K-711-1`, `K-711-2`, `K-711-3`. Nguồn được phép gửi `R01` xác nhận bên nhận có kiện 1, gửi lại đúng `R01`, rồi gửi `R02` cho kiện 2. Bên giao báo đã giao 3 kiện; bên nhận chỉ ký nhận kiện 1 và 2. Chính sách yêu cầu xác nhận khớp hai bên để chuyển trách nhiệm từng kiện; trước bàn giao, kho nguồn là bên giữ được xác nhận.

**Đầu ra:** bảng kết quả theo từng kiện, số kiện thực nhận, số còn lệch, tác động của bản gửi lại; chỉ rõ bên chịu trách nhiệm trên hồ sơ và bộ phận cần điều tra kiện 3. Phân biệt hồ sơ trách nhiệm hiện tại với kết luận hàng vật lý chắc chắn đang ở đâu.

### Bài 3. Xử lý sai thứ tự và ngoại tuyến

**Đầu vào:** kiện `K-712`, COD bằng 0. Sự kiện `E32` xác nhận kho B nhận từ kho A lúc 10:00, trung tâm áp dụng lúc 10:05. `E31` ghi rời A lúc 09:00 nhưng đến trung tâm lúc 10:20, cùng chặng và không mâu thuẫn chứng từ. Sau đó `LG-712` giao thành công lúc 11:00; thiết bị được phép ghi ngoại tuyến, POD đạt yêu cầu. Sự kiện `E33` của lần giao đến trung tâm lúc 12:00, được áp dụng; đúng bản `E33` đến lại lúc 12:01. Mỗi lần tiếp nhận `E33` đều có phản hồi kết quả xử lý về thiết bị ngay trong mốc giờ đó. Các giờ cùng ngày, cùng múi giờ và các nguồn đều được phép.

**Đầu ra:** ghi trạng thái trung tâm và trạng thái thiết bị ở các mốc 10:20, 11:10 và 12:01; nêu tác động của `E31` và bản gửi lại `E33`; viết hai tiêu chí nghiệm thu về độ trễ và số hiệu lực giao. Không tạo các lần di chuyển hoặc giao hàng không có trong đầu vào.

### Bài 4. Thiết kế kết quả liên hệ thống khi giao một phần và thiếu nộp

**Đầu vào:** `DH-713` gồm `K-713-A` có COD 300.000 VND và `K-713-B` có COD 200.000 VND, một vận đơn `VD-713`. Chính sách cho phép giao riêng kiện, không có phí/giảm giá/trả trước. Kiện A đã giao ở `LG-713-1` với POD hợp lệ và thu đủ 300.000 VND; bảng kê `BK-713` xác nhận đã nộp 295.000 VND, không được khấu trừ khoản nào. Kiện B giao thất bại ở `LG-713-2` và được bàn giao lại điểm tập kết C theo biên bản hợp lệ. Khách yêu cầu hủy B, OMS chưa duyệt, TMS mới lập đề nghị hoàn, kho chưa nhận hoàn. Không có khoản thu nào cho B hoặc chứng từ chuyển người bán.

**Đầu ra:** bảng kết quả cho OMS, WMS, TMS và thu hộ; tính đã thu, còn thu theo nghĩa vụ hiện hành và thiếu nộp. Viết ít nhất ba tiêu chí Cho trước–Khi–Cần đạt cho giao một phần, đối soát và hàng hoàn; nêu bằng chứng còn thiếu để chuyển các mốc đang mở. Không tự coi đề nghị hủy là giảm nghĩa vụ COD đã được duyệt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `DH-910` liên kết hai kiện `K-910-A`, `K-910-B`; `VD-910` quản lý cả hai và sau này phải gắn riêng từng lần giao/POD. OMS xác nhận yêu cầu và điều kiện giao; WMS xác nhận nội dung kiện; TMS xác nhận kế hoạch và tiếp nhận POD từ người thực hiện được phép; bộ phận quản lý thu hộ đối soát theo chứng từ. COD kiện A là 2 × 120.000 = 240.000 VND, kiện B là 80.000 VND, tổng 320.000 VND. Chưa chuyển trách nhiệm: đóng xong và gán tài xế đều chưa phải bằng chứng hai bên chấp thuận giao nhận.

**Bài 2.**

| Kiện | Kết quả kiểm chứng | Trách nhiệm trên hồ sơ |
|---|---|---|
| `K-711-1` | Có `R01` và xác nhận khớp hai bên; bản `R01` gửi lại không tăng số lượng | Chuyển cho bên nhận một lần |
| `K-711-2` | Có `R02` và xác nhận khớp hai bên | Chuyển cho bên nhận một lần |
| `K-711-3` | Bên giao báo có, bên nhận chưa nhận; chưa đủ xác nhận khớp | Giữ kho nguồn là bên trách nhiệm đã xác nhận, mở chênh lệch |

Số thực nhận là 2, còn lệch 1, không đếm 3 từ ba lượt tiếp nhận thông điệp. Kho nguồn và đầu mối nhận cần đối chiếu bảng kê, nhật ký xuất/nhận và biên bản chênh lệch. Hồ sơ trách nhiệm kiện 3 không chứng minh vật lý kiện chắc chắn còn ở kho; vị trí thực tế đang phải xác minh. Giữ cả thông tin bên giao báo đã giao 3 và bên nhận nhận 2, không sửa cho khớp giả.

**Bài 3.**

| Mốc | Trung tâm | Thiết bị ghi nhận lần giao |
|---|---|---|
| 10:20 | B đã nhận theo `E32`; `E31` bổ sung lịch sử rời A, không lùi vị trí về A | Chưa có kết quả `LG-712`, vì lần giao chỉ xảy ra lúc 11:00; không có dữ kiện để suy ra các nhãn màn hình khác |
| 11:10 | Chưa có xác nhận giao cuối, vẫn hiển thị bằng chứng gần nhất là B nhận và mốc cập nhật | Đã ghi giao thành công cục bộ, POD đang chờ gửi |
| 12:01 | Có đúng một hiệu lực giao từ `E33`; bản gửi lại không sinh lần giao mới | Đã nhận phản hồi kết quả xử lý theo giả định của đề; không còn báo kết quả này chưa gửi |

Tiêu chí 1: Cho trước `E33` còn ở thiết bị ngoại tuyến, khi điều phối tra cứu trung tâm lúc 11:10, cần đạt không báo trung tâm đã nhận POD, còn thiết bị thể hiện chờ gửi. Tiêu chí 2: Cho trước `E33` đã áp dụng lúc 12:00, khi nhận lại lúc 12:01, cần đạt số hiệu lực giao vẫn là 1 và nguồn nhận được phản hồi đã xử lý. Kết luận giao cuối chỉ xuất hiện ở trung tâm sau khi tiếp nhận và kiểm tra bằng chứng, không vì biết trước thời điểm trên thiết bị.

**Bài 4.**

| Phạm vi | Kết quả cần thể hiện |
|---|---|
| OMS | Thực hiện một phần; yêu cầu hủy B đang chờ quyết định, không xóa phần B |
| WMS | Chưa nhận hoàn nên không tăng tồn hoàn hoặc tồn khả dụng |
| TMS | A đã giao tại `LG-713-1`; B chưa giao tại `LG-713-2`, C giữ theo biên bản; đề nghị hoàn chưa phải đã hoàn |
| Thu hộ | Nghĩa vụ 500.000 VND; đã thu 300.000 VND; còn thu theo nghĩa vụ chưa điều chỉnh 200.000 VND; đã nộp 295.000 VND; thiếu nộp 300.000 − 295.000 = 5.000 VND; chưa có dữ kiện chuyển người bán |

Số còn thu 200.000 VND phản ánh nghĩa vụ chưa điều chỉnh, không phải chỉ dẫn tiếp tục đòi khách trả khi yêu cầu hủy đang chờ xét. Công việc cần làm là quyết định và phát hành thay đổi nghĩa vụ nếu hủy được chấp thuận; 5.000 VND thiếu nộp phải xử lý riêng.

- Cho trước A có POD và thu đủ, khi áp dụng kết quả, cần đạt OMS chỉ ghi giao một phần, TMS giữ riêng tình trạng B và tiền đã thu chỉ là 300.000 VND.
- Cho trước `BK-713` xác nhận 295.000 VND, khi đối soát 300.000 VND đã thu, cần đạt lệch thiếu 5.000 VND với bên xử lý, không giảm số đã thu hoặc cộng lệch vào nghĩa vụ của khách.
- Cho trước B mới có đề nghị hoàn, khi xem WMS, cần đạt tồn khả dụng chưa tăng; chỉ khi có nhận hoàn thực tế và kiểm đủ điều kiện mới xét nhập khả dụng.

Các mốc còn thiếu gồm quyết định duyệt/từ chối hủy và điều chỉnh nghĩa vụ của người có quyền, chấp thuận và chuỗi bàn giao hoàn đến kho, kết quả kiểm hàng, chứng từ xử lý 5.000 VND và chứng từ chuyển người bán nếu muốn khép mốc đó. Các bằng chứng này giải quyết những sự thật khác nhau nên không thay thế cho nhau.

</details>

## Câu hỏi tự kiểm tra

Thử trả lời trước khi xem gợi ý:

1. WMS báo hai kiện đã đóng xong, TMS đã gán tài xế. Có thể báo “đơn vị vận tải đã nhận đủ” chưa?
2. Một vận đơn có hai kiện, một kiện đã giao. Cần dữ liệu nào để OMS cập nhật đúng?
3. Một bản ghi quét ở điểm nguồn đến sau bản ghi nhận ở điểm đích. Vì sao không được lấy bản ghi đến sau làm vị trí mới nhất?
4. Trong ví dụ `DH-842`, sau khi đã thu 400.000 VND nhưng mới nộp 390.000 VND, có nên yêu cầu khách trả thêm 160.000 VND không?
5. Kiện giao thất bại đã được chấp thuận hoàn. WMS có thể lập tức tăng tồn khả dụng không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Chưa. Đóng kiện và phân công là các mốc chuẩn bị. Cần xác nhận bàn giao theo điều kiện chuyển trách nhiệm đã thống nhất.
2. Danh sách kiện thuộc vận đơn, kiện thực giao, số lượng/nội dung liên quan, kết quả lần giao, POD, quy tắc giao một phần và phân bổ COD nếu có. Không chỉ cần nhãn “đã giao”.
3. Thời điểm tiếp nhận khác thời điểm sự kiện xảy ra. Bản ghi của chặng cũ đến muộn không chứng minh hàng quay về nguồn; cần xét hành trình, tính hợp lệ và bằng chứng.
4. Không. Khách còn phải trả 150.000 VND cho kiện chưa giao theo dữ kiện. Khoản 10.000 VND là chênh lệch thu–nộp cần xử lý với bên chịu trách nhiệm, không tự chuyển thành nghĩa vụ của khách.
5. Không. Chấp thuận hoàn chưa chứng minh hàng đã được kho nhận, kiểm và đủ điều kiện đưa vào tồn khả dụng.

</details>

## Checklist nghiệm thu

- [ ] Truy từ một đơn nhiều kiện tới đủ nội dung kiện, vận đơn và từng lần giao mà không đồng nhất các mã này.
- [ ] Chỉ ra nơi có quyền xác nhận yêu cầu, đóng kiện, kế hoạch chuyến, chuyển trách nhiệm, POD và COD; không có hai bên tự ghi đè cùng sự thật.
- [ ] Kiểm thử gán chuyến nhưng chưa bàn giao: OMS và TMS không báo hàng đã được bên vận tải nhận.
- [ ] Đối chiếu bảng kê thiếu một kiện: chỉ kiện hợp lệ chuyển trách nhiệm, kiện thiếu có đầu mối và hồ sơ chênh lệch.
- [ ] Kiểm thử giao một phần: tổng lượng đã giao và COD tương ứng đúng kiện, phần còn lại có vị trí/trách nhiệm và lý do.
- [ ] Gửi lại cùng sự kiện: số kiện, hiệu lực lần giao, thông báo hoàn tất và khoản thu không tăng lần hai.
- [ ] Tiếp nhận sự kiện chặng cũ đến muộn: giữ hai thời điểm và lịch sử, không lùi kết quả hiện tại có bằng chứng.
- [ ] Thử mất kết nối: người dùng phân biệt chờ gửi, đã nhận và đã áp dụng; bản ghi xung đột có người xử lý.
- [ ] Đối soát COD tách phải thu, đã thu, đã nộp, chuyển người bán và chênh lệch; không lấy thiếu nộp làm tiền khách phải trả.
- [ ] Chỉ tăng tồn hoàn khả dụng sau bằng chứng kho thực nhận và kết quả kiểm đạt chính sách, không sau riêng quyết định hoàn.
- [ ] Mọi sửa sai truy được bản gốc, lý do, người có quyền và hệ thống nhận điều chỉnh; không xóa POD hoặc chứng từ để che lệch.
- [ ] POD, nhật ký theo dõi và dữ liệu khách chỉ chia sẻ minh bạch trong phạm vi được phép và cần thiết cho công việc.

## Tổng kết

OMS, WMS và TMS phối hợp tốt khi cùng giữ được quan hệ từ yêu cầu của khách tới từng kiện, từng lần bàn giao và kết quả giao nhận. Sự liên thông đó phải tiếp tục tới thu hộ và hoàn hàng, thay vì dừng ở một nhãn “hoàn tất” không có đủ bằng chứng.

## Tài liệu tham khảo

Các nguồn sau dùng để tra khái niệm và cấu trúc nghiệp vụ; chính sách giao một phần, quyền chuyển trách nhiệm và phân bổ COD vẫn phải được doanh nghiệp xác nhận. Với cổng tài liệu lớn, tra đúng tên sản phẩm/tài liệu nêu dưới đây và phiên bản doanh nghiệp sử dụng, không coi ví dụ của nhà cung cấp là quy định chung.

1. [Oracle Help Center — Oracle Fusion Cloud SCM, Order Management](https://docs.oracle.com/en/). Tra tài liệu Order Management về đơn bán, dòng thực hiện và điều phối hoàn tất để phân định cam kết đơn với hoạt động kho, vận tải.
2. [SAP Help Portal — Extended Warehouse Management và Transportation Management](https://help.sap.com/). Tra các phần xử lý kho, giao nhận hàng, đơn vị xử lý và kế hoạch/thực hiện vận tải để đối chiếu ranh giới WMS–TMS theo chức năng.
3. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cấu trúc sự kiện hiển thị chuỗi cung ứng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ để mô tả nhật ký nhận–xuất và truy nguyên bàn giao; không dùng chuẩn sự kiện thay cho chính sách chuyển trách nhiệm.
4. [UN/CEFACT — Buy-Ship-Pay Reference Data Model](https://unece.org/trade/uncefact). Tra mô hình dữ liệu tham chiếu mua–vận chuyển–thanh toán để đối chiếu quan hệ chứng từ thương mại, vận chuyển và tài chính giữa các hệ thống.
