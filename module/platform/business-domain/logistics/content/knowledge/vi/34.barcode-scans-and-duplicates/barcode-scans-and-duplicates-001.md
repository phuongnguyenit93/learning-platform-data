# Phân biệt quét để nhận hàng, kiểm đếm, chia chọn và kiểm tra thông tin

> **Trọng tâm bài học:** Phân loại lần quét theo mục đích nhận hàng, kiểm đếm, chia chọn hoặc kiểm tra thông tin để xác định đúng bằng chứng và tác động vận hành. **Nguyên tắc cốt lõi:** Đọc được mã chưa có nghĩa đã nhận trách nhiệm; chỉ ghi nhận tác động khi đúng đối tượng, đúng tác vụ và đủ điều kiện có hiệu lực, không cộng thêm hàng hay tiền do quét lặp.

## Mục tiêu học tập

- Phân biệt bốn mục đích quét và chỉ ra tác động được phép, không được phép của từng mục đích.
- Xác định cấp mã đơn hàng, kiện hàng, vận đơn hoặc đối tượng gom nhóm trước khi lập quy tắc nhận và kiểm đếm.
- Tính số kiện quan sát duy nhất, tập khớp và tập chênh lệch từ nhật ký có lượt đọc lặp.
- Thiết kế quy tắc xử lý nhận một phần, gửi lại bản ghi, xung đột ô chia và cập nhật đến muộn mà không làm sai trách nhiệm giữ hàng.
- Kiểm chứng kết quả trên màn hình, lịch sử và báo cáo bằng tiêu chí nghiệm thu có đầu vào, đầu ra rõ ràng, không suy diễn bằng chứng giao hàng hay thu COD từ lượt quét.

Một tiếng “bíp” chỉ cho biết thiết bị đã đọc được dữ liệu từ mã. Nó chưa trả lời được kiện đang ở đâu, ai đã nhận trách nhiệm, có được cộng vào số lượng tồn hay có đủ điều kiện đưa lên chuyến xe hay không. Trong vận hành logistics, cùng một mã kiện có thể được đọc nhiều lần trong ngày nhưng mỗi lần phục vụ một mục đích khác nhau.

Bài học này tập trung vào cách phân tích bốn mục đích quét trong kho và giao nhận: **nhận hàng, kiểm đếm, chia chọn và kiểm tra thông tin**. Trọng tâm không phải cách máy đọc mã hoạt động, mà là ý nghĩa nghiệp vụ, bằng chứng, quyền quyết định và kết quả cần nghiệm thu của từng thao tác. Các ví dụ áp dụng cho hàng hóa thông thường, theo dõi minh bạch trong phạm vi công việc được phân quyền.

## 1. Mã được đọc không đồng nghĩa với sự kiện đã được xác nhận

Cần tách ba lớp thường bị gộp thành một:

1. **Lần đọc mã:** thiết bị đọc được một chuỗi ký tự tại một thời điểm. Có thể đọc nhầm loại mã hoặc cùng một nhãn hai lần.
2. **Ghi nhận trong tác vụ:** hệ thống xác định mã thuộc đối tượng nào và được đọc trong phiên nhận hàng, đợt kiểm đếm, ca chia chọn hay màn hình tra cứu nào.
3. **Kết quả nghiệp vụ:** sau khi kiểm tra điều kiện, hệ thống chấp nhận, từ chối hoặc đưa vào chờ xác minh. Chỉ kết quả được chấp nhận mới được tạo tác động tương ứng.

Ví dụ, nhân viên đọc mã `K-731-A` khi đang tra cứu. Hệ thống hiển thị “đang chờ nhận tại kho B”. Đây không phải bằng chứng kho B đã nhận kiện. Nếu nhân viên chuyển sang tác vụ nhận hàng, đọc lại mã và hoàn tất các điều kiện nhận, lần quét mới có thể đóng góp vào một giao dịch nhận hàng.

Một tác vụ quét cũng có thể chỉ tạo dòng tạm. Nếu quy trình yêu cầu người phụ trách xác nhận bảng kê cuối phiên, trạng thái chính thức phải chờ bước đó. BA cần ghi rõ thời điểm phát sinh hiệu lực, không mặc định “quét thành công” là “đã nhận chính thức”.

### 1.1. Xác định đúng đối tượng trước khi diễn giải

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn từ một lần đọc mã |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có thể được đóng thành nhiều kiện | Một kiện xuất hiện không chứng minh toàn bộ đơn đã đến kho |
| Kiện hàng | Đơn vị vật lý cần theo dõi và bàn giao, có định danh riêng trong phạm vi hệ thống | Đọc một mã hai lần không chứng minh có hai kiện |
| Vận đơn | Hồ sơ/yêu cầu vận chuyển, liên kết một hoặc nhiều kiện theo mô hình doanh nghiệp | Đọc mã vận đơn không tự cho biết đã kiểm được đủ các kiện liên quan |
| Lần giao | Một lần thực hiện giao nhận tại chặng cuối với kết quả riêng | Nhận kiện tại kho hay chia vào tuyến không phải một lần giao thành công |
| Bao, lồng, pallet hoặc bảng kê | Đối tượng gom nhóm hoặc chứng từ chứa danh sách đối tượng khác | Đọc mã đối tượng gom nhóm không mặc nhiên là đã kiểm từng kiện bên trong |

Nếu vận đơn `VD-731` có hai kiện `K-731-A` và `K-731-B`, giao diện phải nói rõ người dùng vừa đọc **vận đơn** hay **một kiện**. Trường hợp hệ thống cho phép nhận theo bao niêm phong cần có quy tắc riêng về danh sách bao, tình trạng niêm phong, trách nhiệm và mức độ xác nhận. Không được hiển thị “đã quét đủ từng kiện” nếu thực tế chỉ nhận ở cấp bao.

## 2. Bốn mục đích quét trả lời bốn câu hỏi khác nhau

| Mục đích | Câu hỏi nghiệp vụ chính | Ngữ cảnh bắt buộc | Tác động hợp lệ điển hình | Điều không được tự động làm |
|---|---|---|---|---|
| Nhận hàng | Bên nhận có chấp nhận kiện này trong lần bàn giao này không? | Điểm nhận, bên giao/bên nhận, lần bàn giao hoặc chứng từ tham chiếu | Ghi nhận kiện được chấp nhận nhận; cập nhật vị trí/trách nhiệm theo mốc đã quy định | Xác nhận đủ vận đơn khi mới nhận một phần |
| Kiểm đếm | Những kiện nào thực tế được quan sát trong đợt kiểm này so với phạm vi phải kiểm? | Phạm vi, thời điểm chốt, đợt kiểm, danh sách dự kiến hoặc quy tắc đếm tự do | Tạo số liệu quan sát và chênh lệch để đối chiếu | Tự điều chỉnh tồn hoặc chuyển quyền giữ hàng chỉ vì có chênh lệch |
| Chia chọn | Kiện này có được gán/đưa vào đích chia chọn này không? | Ca hoặc tác vụ chia chọn, đích nhận, phiên bản tuyến/kế hoạch có hiệu lực | Xác nhận đưa kiện vào đúng làn, ô, bao hoặc nhóm tuyến theo quy trình | Xem kiện là đã chất lên xe, đã xuất kho hoặc đã giao cho khách |
| Kiểm tra thông tin | Mã này là gì và thông tin hiện có nói gì? | Phạm vi truy cập và thời điểm dữ liệu được cập nhật | Hiển thị thông tin được phép xem, có thể ghi nhật ký truy cập | Đổi trạng thái, cộng số lượng, đổi vị trí hoặc ghi nhận bàn giao |

Bảng này mô tả ranh giới tối thiểu. Từng doanh nghiệp có thể tách thêm bước xác nhận. Ví dụ, quét chia chọn chỉ gợi ý cửa ra; nhân viên phải quét mã cửa và xác nhận đã đặt kiện thì việc gán đích mới có hiệu lực. Điều quan trọng là đặc tả không gọi chung các bước đó là “quét để cập nhật trạng thái”.

Sơ đồ dưới đây dùng quy trình nhận chờ chốt để minh họa. Nó phân loại **tác động**, không thay thế bước kiểm tra quyền và xác thực mã trong từng tác vụ.

```mermaid
flowchart TD
    A["Đọc mã trong tác vụ đang mở"] --> B["Xác định loại mã và đối tượng"]
    B --> C{"Đúng đối tượng và đủ ngữ cảnh?"}
    C -->|Không| X["Báo ngoại lệ, chưa tạo tác động hàng hóa"]
    C -->|Có| D{"Mục đích quét?"}
    D -->|Nhận hàng| E["Kiểm tra lần bàn giao và kiện đã ghi nhận"]
    E --> F["Giữ một dòng kiện tạm, chờ người có quyền chốt"]
    F --> G["Chốt đúng phần thực nhận và trách nhiệm"]
    D -->|Kiểm đếm| H["Ghi tập kiện quan sát duy nhất trong đợt"]
    H --> I["Đối chiếu thiếu và ngoài danh sách, không tự chỉnh tồn"]
    D -->|Chia chọn| J["Kiểm tra điều kiện, tuyến và đích xác nhận"]
    J --> K["Xác nhận một đích hợp lệ hoặc báo xung đột"]
    D -->|Kiểm tra thông tin| L["Hiển thị dữ liệu đúng quyền và độ mới"]
    L --> M["Chỉ ghi truy cập nếu cần, không chuyển trạng thái hàng"]
```

### 2.1. Một mã có thể hợp lệ ở nhiều tác vụ

Chuỗi sau hoàn toàn có thể hợp lệ với cùng một kiện:

```text
Nhận tại cửa kho → Tra cứu thông tin → Kiểm đếm khu lưu tạm → Chia vào tuyến
```

Đó không phải bốn kiện và cũng không mặc nhiên là bốn sự kiện chuyển trạng thái. Quét tra cứu không thay đổi trạng thái; kiểm đếm tạo bằng chứng quan sát; nhận và chia chọn chỉ tạo thay đổi đúng với phạm vi của chúng.

Để quyết định một lần quét có bị trùng hay không, phải biết **trùng trong tác vụ nào, với lần ghi nhận nào và xét tác động gì**. Chỉ so sánh chuỗi mã hoặc khoảng cách thời gian giữa hai lần quét là chưa đủ.

## 3. Quét để nhận hàng: xác nhận kiện trong một lần bàn giao

### 3.1. Đầu vào cần làm rõ

Trong một quy trình nhận theo bảng kê, tác vụ tối thiểu cần xác định:

- Mã lần bàn giao, điểm nhận và phạm vi chứng từ liên quan.
- Danh sách kiện dự kiến, hoặc quy tắc xử lý khi bên giao chưa có danh sách.
- Người/bên đang giao và người/bên được phép nhận.
- Loại nhãn được chấp nhận: mã kiện, mã bao, mã vận đơn hay mã tham chiếu khác.
- Điều kiện chấp nhận: đúng điểm nhận, còn thuộc lần bàn giao, không bị hủy nhận, tình trạng vật lý đáp ứng quy trình.
- Những ngoại lệ phải tách riêng: thiếu kiện, thừa kiện, rách vỡ, sai nhãn hoặc không xác định được chủ thể vận chuyển.

Cần phân biệt **đã thấy kiện ở cửa kho**, **đã chấp nhận nhận** và **đã đóng xác nhận lần bàn giao**. Ba mốc này có thể trùng nhau trong một quy trình đơn giản, nhưng BA phải xác minh thay vì tự gộp.

### 3.2. Tác động sau khi nhận được chấp nhận

Một quy tắc minh họa có thể là:

> Kiện hợp lệ được quét trong phiên nhận sẽ vào danh sách chờ chốt. Khi nhân viên có quyền xác nhận phần nhận thực tế, hệ thống ghi nhận kho nhận trách nhiệm với đúng các kiện được chấp nhận và giữ nguyên ngoại lệ của các kiện còn thiếu.

Theo quy tắc này:

- Quét vào danh sách tạm chưa thay thế xác nhận bàn giao.
- Quét lại cùng kiện trong cùng phần nhận không tạo thêm một kiện.
- Nhận thêm kiện còn thiếu sau đó là một phần nhận bổ sung có tham chiếu rõ ràng, không được sửa ngầm lịch sử phần nhận trước.
- Hủy một dòng nhận chưa chốt khác với điều chỉnh một xác nhận nhận đã có hiệu lực. Điều chỉnh sau chốt phải có lý do, quyền phù hợp và dấu vết trước/sau.

Nếu doanh nghiệp ghi nhận trách nhiệm ngay tại từng lần quét hợp lệ, cần đặc tả rõ đó là quy tắc khác và xác định cách xử lý khi người dùng đóng ứng dụng giữa phiên. Không dùng đồng thời hai cách hiểu cho cùng một màn hình.

### 3.3. Nhận một phần không phải nhận đủ

Giả sử bảng kê `BK-73` có ba kiện `K-731-A`, `K-731-B`, `K-732-A`. Nhân viên chỉ nhận được `K-731-A` và `K-732-A`.

Kết quả đúng tại cấp kiện là hai kiện đã được chấp nhận nhận, một kiện chưa nhận. Kết quả cấp bảng kê phải thể hiện **2/3 kiện, nhận một phần**. Nếu `VD-731` chứa hai kiện A và B thì vận đơn này cũng chỉ mới có một trong hai kiện được nhận, dù kiện thuộc vận đơn khác đã nhận đủ.

Không được dùng số vận đơn đã chạm mã để thay thế số kiện thực nhận. Cũng không lấy trạng thái tổng hợp của đơn hàng để che đi chênh lệch ở cấp kiện.

### 3.4. Thông báo phải phản ánh đúng kết quả

- “Đã đọc mã” chỉ xác nhận đọc thành công, chưa đủ để người giao rời đi.
- “Đã thêm kiện vào danh sách chờ xác nhận” phù hợp khi phiên chưa chốt.
- “Đã nhận kiện trong phần nhận PN-73-1” phù hợp khi giao dịch có hiệu lực và thông báo nêu đúng mã phần nhận.
- “Kiện đã có trong phần nhận này, số lượng không đổi” phù hợp với quét lặp.
- “Kiện không thuộc bảng kê, chờ xác minh” không được đi kèm tăng tổng nhận chính thức.

Một âm báo giống nhau cho mọi kết quả khiến nhân viên khó phân biệt thành công, lặp và ngoại lệ khi làm việc nhanh. Tiêu chí nghiệm thu nên kiểm tra cả nội dung phản hồi lẫn tác động số liệu.

## 4. Quét để kiểm đếm: tạo bằng chứng quan sát, không tự tạo hàng tồn

Kiểm đếm trả lời “đợt này đã quan sát thấy những kiện nào trong phạm vi nào”. Câu trả lời chỉ có nghĩa nếu phạm vi và mốc đối chiếu rõ ràng.

### 4.1. Phạm vi kiểm quan trọng hơn tổng lượt quét

Một đợt kiểm cần xác định:

- Khu vực: cửa nhận, ô lưu, làn chia, bao hoặc khu chờ xuất.
- Tập đối tượng: kiện hay đơn vị khác; có bao gồm hàng ngoại lệ hay không.
- Cách đối chiếu: danh sách kỳ vọng tại mốc chốt, hoặc đếm tự do rồi mới đối chiếu.
- Cách quản lý di chuyển trong khi kiểm: tạm dừng di chuyển, chia vùng kiểm hoặc ghi nhận biến động để đối soát theo cùng mốc.
- Cách xử lý khi một kiện bị đọc nhiều lần hoặc bị thấy tại hai vị trí không tương thích.

Nếu danh sách kỳ vọng đã chốt lúc 09:00 nhưng hàng vẫn di chuyển đến 09:20, không thể gọi mọi khác biệt lúc 09:20 là thất lạc. Cần đối chiếu thêm những giao dịch di chuyển có hiệu lực trong khoảng đó. Dấu thời gian không tự giải quyết được một phạm vi kiểm đếm chưa rõ.

### 4.2. Đếm định danh duy nhất, không đếm tiếng bíp

Với đợt kiểm có định danh riêng cho từng kiện, đặt:

- `E`: tập mã kiện kỳ vọng trong phạm vi đã chốt.
- `O`: tập mã kiện đã được xác thực là quan sát hợp lệ trong đợt kiểm.
- `R`: tổng số lượt đọc mã thô, kể cả lặp và mã không hợp lệ.

Khi đó:

```text
Số kiện quan sát hợp lệ = số phần tử của O
Khớp danh sách         = E ∩ O
Chưa quan sát thấy     = E \ O
Ngoài danh sách        = O \ E
```

`R` không thay thế được số kiện quan sát hợp lệ. Nhãn không thuộc loại kiện, nhãn không nhận diện được hoặc bản đọc đang chờ xác minh cần có nhóm riêng, không tự đưa vào `O`.

Ví dụ `E = {A, B, C}`; các lượt đọc là `A, A, C, D`. Nếu D là một kiện hợp lệ nhưng ngoài phạm vi kỳ vọng, kết quả là:

- 4 lượt đọc thô.
- 3 kiện duy nhất được quan sát: A, C, D.
- 2 kiện khớp danh sách: A và C.
- 1 kiện chưa quan sát: B.
- 1 kiện ngoài danh sách: D.

D không “bù” cho B chỉ vì tổng số kiện quan sát bằng số kiện kỳ vọng. Đây là lý do báo cáo kiểm đếm phải thể hiện tập chênh lệch, không chỉ tổng số.

### 4.3. Khi nào kiểm đếm được phép thay đổi dữ liệu chính thức?

Kết quả kiểm đếm trước hết là bằng chứng để đối chiếu. Nếu cần điều chỉnh vị trí, tồn theo kiện hoặc trách nhiệm giữ hàng, phải có tác vụ xử lý chênh lệch riêng theo quy định của doanh nghiệp.

Ví dụ, kiện D xuất hiện ở khu A trong khi hồ sơ ghi khu B. Có ít nhất ba khả năng cần xác minh: hàng đã di chuyển nhưng giao dịch chưa hoàn tất, người kiểm chọn nhầm khu vực, hoặc nhãn không tương ứng với kiện đang cầm. Không được kết luận ngay rằng khu B đã bàn giao cho khu A.

Nếu cho phép “kiểm đếm đồng thời xác nhận vị trí”, cần đặt tên tác vụ, quyền, điều kiện và bằng chứng rõ ràng. Không giấu chức năng điều chỉnh trong thao tác được mô tả là chỉ đếm.

## 5. Quét để chia chọn: xác nhận tương quan giữa kiện và đích chia

Chia chọn không chỉ trả lời kiện tồn tại. Nó trả lời kiện được đưa vào **đích vận hành nào** theo kế hoạch đang có hiệu lực.

Đích có thể là làn giao nhận, ô phân loại, bao gom hoặc nhóm tuyến. Đích này chưa chắc là xe hay điểm giao cuối cùng. Cần phân biệt “được phân tuyến dự kiến”, “đã đặt vào ô chia”, “đã đóng bao” và “đã bàn giao lên chuyến”.

### 5.1. Dữ liệu cần có để xác nhận đúng đích

Một tác vụ chia chọn nên làm rõ:

1. Kiện đang được chia là kiện nào và đã đủ điều kiện xử lý chưa.
2. Cửa/khu vực thao tác và đích chia hiện tại.
3. Căn cứ chọn đích: kế hoạch vận chuyển, tuyến phục vụ, phiên bản bảng phân tuyến có hiệu lực.
4. Cách xác nhận đặt đúng đích: chỉ đọc mã kiện, đọc thêm mã đích hay cần bước hoàn tất tác vụ.
5. Ngoại lệ: mã không rõ, thiếu dữ liệu tuyến, đổi tuyến, kiện đang bị giữ hoặc đích đã đóng.

Đọc mã kiện để hệ thống **gợi ý làn** chỉ là bước hướng dẫn. Nếu quy trình còn yêu cầu nhân viên thực sự đặt kiện vào làn rồi xác nhận, hệ thống chưa được công bố kiện đã nằm ở làn ngay khi vừa hiện gợi ý.

### 5.2. Quét lặp và chia lại là hai việc khác nhau

| Tình huống | Cách diễn giải | Tác động cần kiểm soát |
|---|---|---|
| Quét lại cùng kiện, cùng tác vụ, cùng đích đã xác nhận | Lặp của một kết quả chia đã có | Không tăng số kiện tại đích lần thứ hai |
| Cùng kiện, cùng tác vụ nhưng quét sang đích khác | Xung đột hoặc yêu cầu đổi đích | Không coi là lặp vô hại và không âm thầm giữ kiện ở hai đích |
| Kiện được đưa ra khỏi đích cũ rồi chia lại theo quyết định hợp lệ | Tác vụ chuyển/chia lại có lý do | Cập nhật liên kết cũ và mới, giữ lịch sử người quyết định |
| Cùng kiện ở một chặng vận chuyển khác | Tác vụ chia mới trong ngữ cảnh mới | Không chặn chỉ vì mã kiện từng được chia tại kho trước |

Số kiện của hai ô chia phải phản ánh quan hệ thành viên hiện hành, không phải tổng số dòng lịch sử. Nếu kiện chuyển hợp lệ từ ô A sang ô B, A giảm một và B tăng một theo thời điểm chuyển có hiệu lực. Dòng lịch sử tại A vẫn được giữ để giải thích đường đi của kiện.

### 5.3. Chặn sai đích khác với điều phối ngoại lệ

Khi mã kiện yêu cầu tuyến N nhưng nhân viên xác nhận ô tuyến M, hệ thống cần phản hồi rõ lý do không chấp nhận. Nếu doanh nghiệp cho phép điều phối đổi tuyến, đó là quyết định được phân quyền, có lý do và căn cứ mới, không phải thao tác quét lần hai để bỏ qua cảnh báo.

Nếu dữ liệu phân tuyến vừa thay đổi, người dùng cần biết mình đang làm theo phiên bản nào. Không nghiệm thu tính đúng chỉ dựa vào màu xanh trên màn hình; phải kiểm tra rằng kết quả chia phù hợp với quy tắc có hiệu lực và đã được lưu đúng đích.

## 6. Quét để kiểm tra thông tin: đọc được nhưng không có hiệu lực chuyển hàng

Tra cứu có thể phục vụ các câu hỏi: kiện thuộc vận đơn nào, điểm đến là đâu, có cảnh báo xử lý không, lần cập nhật gần nhất là lúc nào, ai đang chịu trách nhiệm theo hồ sơ. Thông tin hiển thị phải phù hợp quyền của người đang xem, không mặc nhiên mở toàn bộ dữ liệu người gửi hoặc người nhận cho mọi nhân viên.

Các ranh giới cần ghi rõ:

- Đọc mã trong màn hình tra cứu không nhận hộ hàng từ bên giao.
- Việc hiển thị tên ô hoặc tuyến không xác nhận nhân viên đã đặt kiện vào đó.
- Mở chi tiết vận đơn không cộng vào tiến độ kiểm đếm.
- Xem thông tin COD không tạo khoản tiền đã thu hay đã nộp.
- Xem trạng thái “đang giao” không xác nhận đã có lần giao thành công hay bằng chứng giao hàng.

Hệ thống có thể ghi nhật ký ai tra cứu lúc nào nhằm kiểm toán theo chính sách nội bộ. **Nhật ký truy cập** này khác **nhật ký di chuyển/nhận hàng**. Việc có một dòng nhật ký không đồng nghĩa có sự kiện chuyển trạng thái hàng hóa.

Nếu tra cứu khi mất kết nối, giao diện phải nêu thông tin đang là bản lưu gần nhất và thời điểm đồng bộ. Không dùng dữ liệu cũ như bằng chứng chắc chắn rằng kiện vẫn ở vị trí đó tại thời điểm xem.

## 7. Nhật ký cần đủ ngữ cảnh để phân loại và đối soát

BA không cần thiết kế cách máy quét đọc mã, nhưng phải xác định những dữ kiện giúp giải thích được kết quả vận hành. Có thể diễn đạt nhật ký bằng các nhóm thông tin sau:

| Nhóm dữ kiện | Nội dung điển hình | Câu hỏi có thể trả lời |
|---|---|---|
| Định danh đối tượng | Mã đã đọc, loại mã, mã kiện xác định được, vận đơn liên quan | Nhân viên đọc kiện, vận đơn hay đối tượng gom nhóm? |
| Mục đích và tác vụ | Nhận/kiểm đếm/chia chọn/tra cứu; mã phiên hoặc đợt | Lần đọc này được thực hiện để làm gì? |
| Bối cảnh vận hành | Điểm thao tác, vị trí chọn, đích chia, bảng kê, bên giao/bên nhận khi có | Có đúng phạm vi cần xử lý không? |
| Chủ thể thực hiện | Người thao tác, vai trò, thiết bị hoặc điểm làm việc | Ai thực hiện và có quyền xác nhận không? |
| Thời gian | Thời điểm thao tác và thời điểm hệ thống tiếp nhận; chất lượng thời gian khi cần | Đây là sự kiện cũ đến muộn hay thao tác mới? |
| Kết quả | Đọc được, chờ xác minh, chờ đồng bộ, chấp nhận, từ chối, lặp không đổi | Lần đọc đã có tác động gì? |
| Liên kết nghiệp vụ | Giao dịch có hiệu lực, lần ghi nhận gốc, điều chỉnh/hủy liên quan | Số liệu hiện tại bắt nguồn từ quyết định nào? |
| Bằng chứng và lý do | Tham chiếu xác nhận bàn giao, ghi chú ngoại lệ, lý do đổi đích | Vì sao hệ thống đã nhận hoặc không nhận? |

Đây là mô hình dữ kiện nghiệp vụ, không có nghĩa mọi trường bắt buộc cho mọi mục đích. Tra cứu không cần giả tạo một bên giao/bên nhận. Ngược lại, một sự kiện nhận trách nhiệm không thể được giải thích chỉ bằng mã kiện và một dấu thời gian.

Cần phân biệt vị trí người dùng chọn với vị trí đã được xác nhận theo quy trình. Tương tự, vị trí thiết bị tại thời điểm đọc chỉ là dữ kiện hỗ trợ, không tự chứng minh hàng đã được bàn giao đúng địa điểm.

### 7.1. Ba loại “trùng” không nên gộp

**Gửi lại cùng một ghi nhận:** thiết bị chưa thấy phản hồi nên gửi lại bản ghi cũ. Nếu bản ghi gốc đã được xử lý, phản hồi phải tham chiếu kết quả đó, không tạo tác động thêm.

**Người dùng đọc lại cùng mã:** là hai thao tác thực tế khác nhau. Trong cùng một đợt kiểm, lần thứ hai thường không tăng số kiện duy nhất; ở một tác vụ nhận khác, hệ thống phải kiểm tra xem có phải bàn giao mới hợp lệ hay không.

**Hai kiện vật lý mang cùng mã:** đây là bất thường định danh cần xác minh, không được tự xem là một kiện đã được quét hai lần. Nếu xác nhận thực sự có hai kiện nhưng nhãn trùng, bộ phận vận hành phải xử lý nhận diện theo quy trình, không âm thầm cộng thành hai dưới một định danh.

Do đó, quy tắc “bỏ qua tất cả mã đã quét trong ngày” vừa có thể làm mất sự kiện hợp lệ, vừa có thể che giấu vấn đề nhãn. Quy tắc “quét cách nhau vài giây thì là trùng” chỉ có thể là tín hiệu hỗ trợ kiểm tra, không thay cho ngữ cảnh nghiệp vụ.

## 8. Mất kết nối và cập nhật sai thứ tự: giữ nguyên ý nghĩa của tác vụ

Mất kết nối không làm quét kiểm đếm trở thành quét nhận, cũng không làm quét tra cứu được quyền chuyển trạng thái. Những ranh giới đã xác định phải được giữ khi dữ liệu được gửi lại.

### 8.1. Trạng thái tạm phải nhìn thấy được

Nếu thiết bị cho phép thu thập ngoại tuyến, cần phân biệt:

```text
Đã đọc trên thiết bị → Chờ đồng bộ → Đã tiếp nhận → Đã chấp nhận hoặc cần xử lý
```

Không phải hệ thống nào cũng dùng đủ các mốc này, nhưng người vận hành phải biết việc nào đã có hiệu lực và việc nào còn tạm. Nếu cần tiếp tục chuyển kiện trong thời gian mất mạng, doanh nghiệp phải có quy trình ngoại lệ và trách nhiệm được duyệt; BA không tự đặt ra việc “cứ cho xe đi rồi bổ sung sau”.

Khi đồng bộ, hệ thống kiểm tra lại phạm vi tác vụ, kết quả đã có và các điều kiện có thể đã thay đổi. Bản ghi bị từ chối phải có lý do và đường xử lý, không biến mất khỏi danh sách chờ mà không giải thích.

### 8.2. Không lấy thứ tự nhận dữ liệu làm thứ tự vật lý tuyệt đối

Ví dụ minh họa độc lập:

- Nhân viên A quét nhận lúc 10:00, thiết bị đang ngoại tuyến.
- Nhân viên B quét chia chọn lúc 10:05 và gửi được ngay.
- Bản ghi nhận của A đến hệ thống lúc 10:10.

Có thể kiện thực tế đã qua cửa nhận trước khi vào chia chọn, nhưng hệ thống chỉ biết chắc điều đó sau khi kiểm tra bằng chứng và quy tắc của tác vụ nhận. Không được tự kết luận “chia trước nhận” chỉ vì thời điểm tiếp nhận dữ liệu. Cũng không được tin hoàn toàn đồng hồ trên thiết bị nếu thời gian không đáng tin cậy.

Nếu chia chọn bắt buộc phải có nhận chính thức, một cách xử lý minh họa là giữ kết quả chia ở trạng thái chờ đối chiếu điều kiện nhận; khi nhận được xác nhận hợp lệ, hệ thống mới xét tiếp. Nếu quy trình không cho phép thao tác đó trước xác nhận, cần từ chối và hướng dẫn xử lý ngoại lệ. Chọn cách nào phải được chủ vận hành chốt trước khi triển khai.

Điều không được làm là để bản ghi nhận đến muộn kéo trạng thái hiện hành của kiện từ “đã chia” về “mới nhận” chỉ vì nó là bản cập nhật đến sau. Lịch sử phải giữ được cả hai sự kiện đã được xác thực và thứ tự nghiệp vụ có căn cứ.

### 8.3. Tổng hợp không được vượt quá bằng chứng

Trong giao nhận cuối chặng, một đơn có hai kiện nhưng mới có bằng chứng giao thành công cho một kiện thì phải thể hiện giao một phần theo mô hình đã quy định. Các lượt quét nhận kho, kiểm đếm hoặc chia tuyến của kiện còn lại không bù được bằng chứng giao hàng thiếu.

Tương tự, nếu bảng kê COD ghi tiền cần thu theo vận đơn/đơn hàng, không lấy số lần đọc mã để suy ra số tiền đã thu. Khoản phải thu, khoản thực thu, khoản đã nộp và khoản chênh lệch là các kết quả có bằng chứng riêng. Bốn mục đích quét trong bài không tự xác nhận các khoản đó.

## 9. Sản phẩm mẫu: cùng một kiện, bốn kết quả khác nhau

Tình huống giả định dưới đây dùng để luyện phân loại, không đại diện cho quy trình bắt buộc của mọi doanh nghiệp.

**Dữ kiện:**

- Đơn `DH-84` có vận đơn `VD-84` gồm hai kiện `K-84-A` và `K-84-B`.
- Bảng kê bàn giao `BG-84` dự kiến có cả hai kiện, nhận tại kho Trung Tâm.
- Mỗi kiện có một mã riêng. Nhận có hiệu lực khi người phụ trách chốt phần nhận thực tế.
- Đợt kiểm `KK-84` đối chiếu khu nhận sau chốt, không có di chuyển trong thời gian kiểm.
- Chia chọn được xác nhận khi người dùng hoàn tất gán kiện vào ô đã kiểm tra phù hợp tuyến.

| Bước | Thao tác và quan sát | Kết quả đúng |
|---|---|---|
| 1 | Tra cứu `K-84-A` để xem thuộc bảng kê nào | Hiển thị `BG-84`; chưa có kiện nào được nhận |
| 2 | Trong phiên nhận `BG-84`, quét A rồi quét A lần nữa; không thấy B | Một mã kiện duy nhất trong phần nhận tạm; lần hai báo đã có, không tăng số lượng |
| 3 | Người phụ trách chốt phần nhận có A và ghi thiếu B | A đã nhận; B chưa nhận; bảng kê và vận đơn thể hiện nhận một phần, 1/2 kiện |
| 4 | Trong `KK-84`, đọc A hai lần để kiểm khu nhận | Một kiện quan sát hợp lệ; khớp phạm vi kỳ vọng tại thời điểm này nếu danh sách chỉ gồm A đã nhận |
| 5 | Tra cứu A để xem tuyến đề xuất | Không thay đổi số nhận, số kiểm hoặc vị trí chia |
| 6 | Trong ca chia `CC-84`, xác nhận A vào ô N; sau đó đọc lại A tại cùng ô | A được gán một lần vào N; lần lặp không làm tổng tại N thành hai |
| 7 | Một người khác tra cứu vận đơn `VD-84` | Vẫn thấy trạng thái khác nhau của A và B; không được hiển thị cả vận đơn đã nhận đủ hay đã giao thành công |

Điểm dễ nhầm ở bước 4 là lấy danh sách dự kiến của bảng kê làm danh sách tồn kỳ vọng mà không xét mục tiêu kiểm. Nếu đợt kiểm nhằm kiểm tra phần nhận đã chốt, danh sách có thể chỉ là A. Nếu mục tiêu là tìm đủ hai kiện theo bảng kê, B phải được báo “chưa tìm thấy theo bảng kê”. Cả hai báo cáo đều có thể đúng trong hai phạm vi khác nhau; chúng không được dùng thay thế cho nhau.

Sau bảy bước, hệ thống có nhiều lượt đọc mã nhưng chỉ có một kiện đã nhận và một kiện đã chia. B vẫn là ngoại lệ chưa nhận. Không có dữ kiện nào chứng minh đã giao cho khách hoặc đã thu COD.

### 9.1. Bộ quy tắc và kết quả bàn giao cho nghiệm thu

Trong sản phẩm mẫu này, chốt phạm vi `KK-84` là **các kiện đã được nhận chính thức tại khu nhận ngay trước bước 4**, tức chỉ có A. Các mã A, B trong bảng dưới lần lượt viết gọn cho `K-84-A`, `K-84-B`. Bộ quy tắc sau đủ để kiểm chứng từ thao tác đầu tiên đến báo cáo cuối của ca:

| Quy tắc | Điều kiện | Kết quả có hiệu lực và bằng chứng cần giữ |
|---|---|---|
| QT-01 | Tra cứu A hoặc `VD-84` ở bất kỳ bước nào | Chỉ hiển thị thông tin đúng quyền tại mốc dữ liệu; nhận, kiểm, chia, giao và COD không đổi |
| QT-02 | Trong `BG-84`, đọc A lần đầu hoặc đọc lại trước chốt | Danh sách tạm chỉ chứa A một lần; lượt đọc lại liên kết dòng đã có, không thêm số lượng |
| QT-03 | Người phụ trách chốt phần nhận chứa A, thiếu B | Tạo phần nhận `PN-84-1` có đúng A; ghi người chốt, kho nhận và tham chiếu `BG-84`; B vẫn chưa nhận |
| QT-04 | Đọc A hai lần trong `KK-84` sau chốt | Lượt đọc thô bằng 2; tập quan sát bằng {A}; tập kỳ vọng bằng {A}; khớp 1, chưa quan sát 0, ngoài danh sách 0; không tạo thêm lần nhận |
| QT-05 | Hoàn tất xác nhận A vào ô N thuộc `CC-84`, rồi đọc lặp cùng đích | A là một thành viên hiện hành tại N; giữ căn cứ tuyến và người xác nhận; tổng tại N vẫn bằng 1 |

**Báo cáo cuối ca cho đúng dữ kiện trên:**

| Đối tượng / chỉ số | Giá trị nghiệm thu |
|---|---|
| A | Đã nhận theo `PN-84-1`; sau đó đã chia vào N theo `CC-84` |
| B | Chưa nhận theo `BG-84`; không có trong phần nhận, tập quan sát `KK-84` hoặc ô N |
| `BG-84` và `VD-84` | Nhận một phần 1/2; thiếu B theo bảng kê |
| `KK-84` | Hoàn thành kiểm phạm vi đã chốt gồm A; không có chênh lệch trong phạm vi này |
| Giao hàng / COD | Chưa có bằng chứng giao hàng hoặc giao dịch thực thu; không được suy ra đã giao hay đã thu từ các sự kiện trong ca |

Việc `KK-84` khớp 1/1 **không** đóng ngoại lệ thiếu B của `BG-84`: hai báo cáo trả lời hai câu hỏi khác nhau.

### 9.2. Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Tách cấp kiện khỏi cấp vận đơn:** A có thể được xử lý tiếp mà không biến B thành đã nhận. Trạng thái tổng hợp phải dựa trên đúng hai kiện thuộc `VD-84`, không dựa vào số lượt quét.
2. **Tách dòng nhật ký khỏi giao dịch có hiệu lực:** hai lần đọc A trong phiên nhận vẫn cần giải thích được, nhưng chỉ `PN-84-1` làm phát sinh trách nhiệm nhận. Nhờ đó vừa chống tăng số lượng, vừa không xóa mất bằng chứng thao tác.
3. **Khóa phạm vi đối chiếu của từng tác vụ:** `KK-84` kiểm phần đã nhận, còn `BG-84` kiểm nghĩa vụ bàn giao hai kiện. Điều này ngăn kết luận sai rằng kiểm khớp đồng nghĩa đã nhận đủ bảng kê.
4. **Giữ quan hệ đích chia hiện hành và lịch sử riêng:** số ô N là số kiện đang được gán hợp lệ, không phải số lần đọc; thay đổi tuyến cần quyết định riêng thay vì sửa ngầm một dòng quét.

**Nhánh ngoại lệ sau bước 7:** thiết bị gửi lại xác nhận của `PN-84-1` vì mất phản hồi. Hệ thống phải tham chiếu kết quả `PN-84-1`, A không được nhận lần hai và B không thay đổi. Nếu B thực sự đến sau, người có quyền lập phần nhận bổ sung có tham chiếu `BG-84`, kiểm tra vật lý và chốt riêng; không chỉnh phần nhận cũ thành “đã đủ từ đầu”. Nhánh nhận B chỉ thay đổi kết quả sau khi có xác nhận mới hợp lệ, không viết lại báo cáo tại thời điểm kết thúc bảy bước.

## 10. Chuyển phân biệt nghiệp vụ thành quy tắc nghiệm thu

Trước khi viết tiêu chí, cần chốt ba quyết định: tác vụ nào đang mở, cấp định danh được xử lý và mốc có hiệu lực. Bảng sau dùng quy tắc ví dụ nhận chờ chốt ở phần trước.

| Mã | Điều kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Mã kiện hợp lệ được đọc ở màn hình tra cứu | Có thông tin đúng quyền; số nhận, số kiểm, thành viên ô chia và trạng thái hàng không đổi |
| NT-02 | Đọc lần đầu một kiện dự kiến trong phiên nhận đang mở | Có đúng một dòng nhận tạm; chưa công bố nhận chính thức trước khi chốt |
| NT-03 | Đọc lại cùng kiện trong cùng phần nhận tạm | Báo đã có; không tăng số kiện nhận tạm; người dùng thấy rõ đây không phải một kiện mới |
| NT-04 | Chốt phần nhận 1 trong 2 kiện của vận đơn | Đúng kiện có hiệu lực nhận; vận đơn/bảng kê hiện nhận một phần; kiện còn lại chưa nhận |
| NT-05 | Hai nhân viên cùng xác nhận cùng kiện trong cùng phạm vi nhận | Chỉ có một tác động nhận; cả hai người thấy kết quả nhất quán, không có hai trách nhiệm nhận chồng nhau |
| NT-06 | Kiểm đếm E = {A, B, C}, lượt đọc A, A, C, D và D được xác thực là kiện ngoài danh sách | Hiện 4 lượt đọc, 3 kiện quan sát duy nhất, 2 khớp, thiếu B, thừa D; không tự chỉnh tồn |
| NT-07 | Đọc mã vận đơn trong đợt kiểm chỉ cho phép mã kiện | Thông báo sai cấp mã; không tự đánh dấu toàn bộ kiện của vận đơn là đã kiểm |
| NT-08 | Kiện đã chia vào ô N được đọc lại trong cùng tác vụ, cùng ô | Tổng kiện hiện hành tại N không tăng; lịch sử đủ để giải thích lần lặp |
| NT-09 | Cùng kiện đã ở ô N được xác nhận sang ô M khi chưa có chuyển đích hợp lệ | Không giữ kiện đồng thời ở hai ô; báo xung đột và yêu cầu xử lý đúng quy trình |
| NT-10 | Kiện từng được nhận tại kho trước nay được nhận ở kho sau trong lần bàn giao hợp lệ | Không chặn theo quy tắc trùng mã toàn hệ thống; xét và ghi nhận đúng ngữ cảnh chặng mới |
| NT-11 | Thiết bị gửi lại cùng ghi nhận nhận đã được chấp nhận | Trả lại/tham chiếu kết quả gốc; không phát sinh thêm số lượng hay giao dịch nhận |
| NT-12 | Bản ghi nhận cũ đến sau bản ghi chia đã được xác thực | Không ghi đè trạng thái hiện hành chỉ vì đến sau; lịch sử và kết quả hiện tại nhất quán với quan hệ nghiệp vụ |
| NT-13 | Mã không xác định được hoặc hai kiện vật lý có cùng nhãn | Có ngoại lệ để xác minh; không tự coi hai vật thể là một hay cộng hai kiện chính thức dưới cùng mã |
| NT-14 | Tra cứu bản lưu khi mất mạng | Hiện tính chất dữ liệu lưu gần nhất; không hiển thị như xác nhận vị trí hiện tại theo thời gian thực |
| NT-15 | Người dùng xem khoản COD khi tra cứu kiện | Không thay đổi khoản thực thu, đã nộp hoặc bằng chứng giao hàng |

Tiêu chí nên kiểm tra trên cả màn hình thao tác, báo cáo tổng hợp và lịch sử. Một thông báo “đã bỏ qua trùng” không đạt nếu số kiện trong bảng kê vẫn tăng hai lần. Ngược lại, số tổng đúng chưa đủ nếu lịch sử mất dấu người đã xác nhận hoặc không giải thích được vì sao một kiện bị từ chối.

### 10.1. Các câu hỏi nên chốt với người phụ trách kho

- “Nhận” ở đây là ghi thấy hàng, chấp nhận trách nhiệm hay chốt bảng kê? Mốc nào là mốc chính thức?
- Mỗi kiện có mã duy nhất hay có trường hợp một mã đại diện nhiều kiện? Hệ thống phải biểu đạt trường hợp đó thế nào?
- Khi quét thừa một kiện ngoài bảng kê, ai quyết định nhận bổ sung và chứng từ nào xác nhận?
- Một đợt kiểm lấy danh sách kỳ vọng tại thời điểm nào? Hàng có được di chuyển khi đang kiểm không?
- Đọc mã chia chọn là chỉ dẫn đường đi hay xác nhận đã đặt hàng vào đích? Bằng chứng xác nhận đích là gì?
- Nếu đổi tuyến, ai được quyết định và số liệu đích cũ được thay đổi vào mốc nào?
- Khi mất mạng, tác vụ nào được lưu tạm, tác vụ nào phải dừng hoặc chuyển sang quy trình ngoại lệ?
- Với hàng nhận một phần, ai xử lý phần còn thiếu và ở cấp nào được thông báo đã hoàn tất?

Câu trả lời phải trở thành quy tắc và trạng thái cụ thể. Không dừng ở các cụm “hệ thống tự xử lý”, “chống trùng thông minh” hoặc “đồng bộ sau” vì chúng chưa nói nhân viên có thể làm gì và ai chịu trách nhiệm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Tra cứu thấy đúng kho liền báo “đã nhận” | Gộp thông tin điểm đến với bằng chứng chấp nhận trách nhiệm; bên giao có thể rời đi khi kho chưa xác nhận | Sai: tra cứu → nhận chính thức. Đúng: tra cứu không đổi hàng; mở tác vụ nhận đúng bàn giao và hoàn tất mốc xác nhận đã quy định |
| Dùng tổng lượt đọc làm tổng kiện kiểm | Nhầm quan sát lặp với định danh khác nhau, khiến thiếu kiện bị che bởi số lượt quét | Lưu riêng lượt đọc thô và tập kiện duy nhất theo đợt; với A, A, C phải báo 3 lượt nhưng chỉ 2 kiện, rồi đối chiếu từng mã với danh sách kỳ vọng |
| Chặn mọi mã từng xuất hiện trong ngày | Khóa trùng không có tác vụ/chặng làm mất lần nhận hợp lệ ở kho sau hoặc lượt tra cứu mới | Xét kết quả cần chống lặp theo kiện và phạm vi nghiệp vụ; bản gửi lại tham chiếu kết quả gốc, còn lần bàn giao mới phải xét điều kiện riêng |
| Quét mã vận đơn rồi đánh dấu mọi kiện đã kiểm | Không phân biệt cấp mã, khiến kiện chưa nhìn thấy vẫn có bằng chứng kiểm giả | Kiểm tra loại mã trước khi ghi quan sát; nếu tác vụ yêu cầu mã kiện thì báo sai cấp mã, không mở rộng vận đơn thành các lượt quét từng kiện |
| Xác nhận chia vào ô đồng nghĩa đã chất xe | Gộp hai lần bàn giao khác nhau, làm sai vị trí/trách nhiệm hoặc khiến chuyến xuất kho bị báo đủ sớm | Giữ trạng thái chia và trạng thái bàn giao lên chuyến riêng; chỉ xác nhận chất xe khi tác vụ tương ứng có đủ danh sách và bằng chứng |
| Bản nhận đến muộn ghi đè “đã chia” thành “mới nhận” | Dùng thứ tự hệ thống tiếp nhận làm thứ tự nghiệp vụ; kho có thể xử lý lại một kiện đã qua bước đó | Đối chiếu thời điểm thao tác, tiếp nhận, liên kết và điều kiện hiệu lực; giữ lịch sử nhận, chỉ xét lại kết quả chia theo quy tắc đã chốt, không lùi trạng thái chỉ vì đến sau |
| Quét đủ mã là tự đóng giao hàng hoặc coi COD đã thu | Dùng bằng chứng kho thay cho bằng chứng giao/thu tiền, che giao một phần hoặc lệch tiền | Nghiệm thu giao ở cấp kiện bằng bằng chứng giao hàng phù hợp; khoản phải thu, thực thu, đã nộp và chênh lệch đối chiếu theo chứng từ riêng, không suy ra từ số lượt đọc |

## Bài thực hành

Năm bài dưới đây độc lập, đi từ phân loại đến thiết kế kiểm soát; không cộng dồn dữ liệu giữa các bài. Với mỗi bài, nêu mục đích quét, tác động được phép, thông tin còn thiếu và ít nhất một kết quả sai cần ngăn, cùng đầu ra cụ thể được yêu cầu.

**Bài 1 — Ca A: phân loại thao tác.** Tại cửa kho, nhân viên mở màn hình kiểm tra thông tin và đọc mã một kiện do tài xế đưa tới. Màn hình hiện “điểm nhận: kho hiện tại”. Tài xế hỏi có thể xem như đã bàn giao chưa. **Đầu ra:** viết câu trả lời cho tài xế và liệt kê ba điều cần xác nhận để thực hiện nhận hàng chính thức; không tự giả định đã có chứng từ bàn giao.

**Bài 2 — Ca D: nhận một phần.** Một vận đơn có hai kiện U1 và U2. Phiên nhận chỉ có U1; U1 bị đọc ba lần. Quy tắc nhận có hiệu lực khi người phụ trách chốt đúng phần nhận thực tế, và họ đã chốt. **Đầu ra:** lập ba dòng kết quả cho U1, U2, vận đơn; ghi riêng số lượt đọc và số kiện nhận chính thức, kèm một tiêu chí nghiệm thu chống nhận đủ sai.

**Bài 3 — Ca B: kiểm đếm chênh lệch.** Đợt kiểm khu lưu tạm kỳ vọng ba kiện P, Q, R. Nhân viên đọc P, Q, Q, S. S được xác thực là kiện hợp lệ nhưng không thuộc danh sách kỳ vọng. Không có di chuyển trong lúc kiểm. **Đầu ra:** tính số lượt đọc, tập quan sát duy nhất, tập khớp, tập chưa quan sát, tập ngoài danh sách; nêu việc được và không được làm với S sau kiểm.

**Bài 4 — Ca C: xung đột đích chia.** Trong ca chia chọn, kiện T đã được xác nhận ở ô 04. Nhân viên đọc lại T ở ô 04, sau đó một người khác cố xác nhận T ở ô 07. Chưa có quyết định chuyển ô. **Đầu ra:** lập bảng hai lượt tiếp theo gồm phân loại, tác động số lượng ô và phản hồi; nêu điều kiện để sau này có thể chuyển hợp lệ từ 04 sang 07.

**Bài 5 — Ca E: thiết kế quy tắc cho bản gửi lại.** Thiết bị nhận hàng gửi lại bản ghi đã thành công vì trước đó mất phản hồi. Bản gốc được xác định là xác nhận `XN-E-01` cho kiện E1 trong phần nhận `PN-E`; phần nhận có đúng E1. Sau đó cùng mã kiện được tra cứu ở màn hình khác. Có người đề nghị loại hết cả hai dòng vì “trùng mã”. **Đầu ra:** viết ba tiêu chí Given–When–Then cho bản gửi lại, lượt tra cứu và báo cáo cuối; chỉ rõ liên kết lịch sử phải giữ và tác động số lượng. Không yêu cầu thiết kế giao thức thiết bị.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

**Bài 1 — Ca A:** đây là tra cứu, chưa phải nhận. Câu trả lời phù hợp: “Màn hình này chỉ tra cứu điểm nhận, chưa xác nhận bàn giao; cần người có quyền hoàn tất tác vụ nhận.” Cần xác định (1) tham chiếu lần bàn giao và kiện thực tế, (2) người nhận được phép cùng điểm nhận đúng, (3) điều kiện và mốc xác nhận có hiệu lực theo quy trình. Không thể xác nhận bàn giao chỉ từ thông tin điểm nhận vì dữ liệu kế hoạch không chứng minh kho đã chấp nhận trách nhiệm. Sai cần ngăn là tự chuyển kiện sang “kho đã nhận” do một lượt xem thông tin.

**Bài 2 — Ca D:** U1 đã nhận sau chốt; U2 chưa nhận; vận đơn nhận một phần 1/2. Có 3 lượt đọc nhưng chỉ 1 kiện nhận chính thức. Ba lượt đọc không làm U2 xuất hiện. Cần theo dõi U2 là kiện chưa nhận và xác minh kế hoạch nhận bổ sung; không tự đặt mốc đã nhận cho U2. Tiêu chí mẫu: Given vận đơn có U1 và U2, chỉ U1 có trong phần nhận; When người có quyền chốt sau ba lượt đọc U1; Then chỉ U1 được nhận, tổng nhận bằng 1 và vận đơn vẫn 1/2. Tiêu chí này ngăn cả cách cộng theo lượt quét lẫn cách coi chạm một kiện là đủ vận đơn.

**Bài 3 — Ca B:** có 4 lượt đọc; tập quan sát duy nhất {P, Q, S} gồm 3 kiện; tập khớp {P, Q} gồm 2; chưa quan sát {R}; ngoài danh sách {S}. Đây là bằng chứng kiểm đếm, không tự tạo một giao dịch nhận S hay kết luận R đã mất. Được ghi chênh lệch và giao xác minh nguồn gốc S, tình trạng R; không tự nhận S, sửa tồn hay dùng S bù R. Cần xác minh trước quyết định xử lý vì số tổng bằng nhau không có nghĩa đúng cùng các kiện.

**Bài 4 — Ca C:** lượt đọc lại T ở 04 là lặp trong cùng ngữ cảnh; số kiện tại 04 không tăng, phản hồi “đã có trong ô 04”. Lượt tại 07 là xung đột đích; không tăng 07 hay giảm 04 khi chưa có quyết định hợp lệ, phản hồi nêu T đang được ghi nhận tại 04 và cần xác minh. Cần xác định kiện thực tế ở đâu, có nhầm ô hay không và có quyết định chuyển hợp lệ hay chưa. Nếu chuyển được duyệt, giữ lý do, người có quyền, căn cứ tuyến và bằng chứng hoàn tất; khi chuyển có hiệu lực thì 04 giảm một, 07 tăng một. Sai cần ngăn là giữ T đồng thời trong hai ô hoặc tự chuyển ô không có căn cứ.

**Bài 5 — Ca E:**

- Given `XN-E-01` đã xác nhận E1 trong `PN-E`; When bản ghi xác nhận đó được gửi lại; Then phản hồi tham chiếu kết quả `XN-E-01`, không tạo xác nhận nhận thứ hai, tổng của `PN-E` vẫn bằng 1.
- Given người có quyền mở màn hình tra cứu; When họ đọc E1 sau đó; Then hiển thị thông tin đúng quyền, có thể ghi nhật ký truy cập riêng nhưng không đổi nhận, chia, giao hoặc tiền COD. Đây là thao tác mới có mục đích khác, không phải bản gửi lại.
- Given đã xử lý cả hai thao tác; When đối chiếu báo cáo và lịch sử; Then `PN-E` vẫn có đúng E1 một lần; lần gửi lại liên kết kết quả gốc và lượt tra cứu không bị xóa chỉ vì cùng mã. Giữ dấu vết thay vì xóa cả hai vì cần giải thích được thao tác nào đã có tác động và thao tác nào chỉ xem thông tin.

Sai cần ngăn là vừa cộng nhận hai lần, vừa làm mất lịch sử tra cứu hợp lệ bằng một quy tắc loại trùng theo mã duy nhất. Nếu không xác định được liên kết với bản gốc thì phải xác minh, không suy đoán chỉ từ chuỗi mã.

</details>

## Câu hỏi tự kiểm tra

1. Khi quy trình quy định nhận có hiệu lực lúc chốt, vì sao “đã thêm vào danh sách tạm” và “đã nhận” phải là hai thông báo khác nhau?
2. Vì sao một báo cáo kiểm đếm phải nêu cả phạm vi và tập chênh lệch, thay vì chỉ ghi tổng số kiện?
3. Trong trường hợp được phép nhận theo bao niêm phong, có thể công bố từng kiện con đã được quét riêng không? Cần phân biệt hai loại xác nhận nào?
4. Điều gì còn thiếu để kiện “đã chia vào ô tuyến” được xác nhận là “đã bàn giao lên chuyến xe”?
5. Thời điểm thao tác trên thiết bị có đủ để tự động quyết định thứ tự nghiệp vụ khi bản ghi đến muộn không? Vì sao?
6. Nếu mới có bằng chứng giao hàng cho một trong hai kiện, việc tra cứu khoản COD của vận đơn có đóng được phần giao còn lại hoặc chứng minh đã thu đủ tiền không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Danh sách tạm mới ghi đề xuất nhận, còn chốt mới làm phát sinh trách nhiệm theo quy tắc này. Thông báo khác nhau để người giao và người nhận không hành động như việc bàn giao đã hoàn tất khi vẫn có thể còn ngoại lệ.
2. Cùng một tổng có thể gồm các kiện khác danh sách, hoặc đúng theo phạm vi này nhưng sai nếu đem dùng cho phạm vi khác. Phải nêu mốc chốt, danh sách kỳ vọng và tập thiếu/ngoài danh sách để quyết định xác minh đúng đối tượng, không lấy thừa bù thiếu.
3. Không công bố đã quét riêng từng kiện nếu chỉ quét bao. Cần tách xác nhận nhận ở cấp bao theo danh sách, niêm phong và trách nhiệm đã duyệt khỏi bằng chứng quan sát trực tiếp từng kiện; mức độ bảo đảm không giống nhau.
4. Còn tác vụ bàn giao lên chuyến cùng căn cứ đúng chuyến, danh sách kiện, người/bên giao nhận và bước xác nhận theo quy trình. Ô tuyến là đích chia trong kho, không chứng minh hàng đã lên xe hay đã chuyển trách nhiệm.
5. Không đủ: đồng hồ thiết bị có thể lệch và thao tác có thể chưa được chấp nhận. Cần đối chiếu thời điểm tiếp nhận, tác vụ, liên kết với xác nhận gốc, bằng chứng và điều kiện trước/sau; nếu thiếu căn cứ thì giữ ngoại lệ để xử lý, không tự ghi đè theo một mốc thời gian.
6. Không. Kết quả giao vẫn phải phản ánh cấp kiện và phần chưa có bằng chứng; tra cứu COD chỉ đọc dữ liệu. Khoản thực thu/đã nộp cần chứng từ tương ứng và đối chiếu với khoản phải thu theo thỏa thuận, không suy ra số tiền theo số kiện đã đọc mã hay đã giao.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tác vụ quét có tên mục đích và danh sách tác động được phép; tra cứu không đổi hàng, vị trí hoặc tiền.
- [ ] Mã kiện, vận đơn và đối tượng gom nhóm được nhận diện riêng; thử mã sai cấp không đánh dấu các kiện con đã được kiểm.
- [ ] Mốc nhận có hiệu lực, người được chốt và tham chiếu bàn giao được ghi rõ; dòng tạm không hiển thị như nhận chính thức.
- [ ] Quét lại cùng kiện và gửi lại cùng xác nhận trong đúng phạm vi không làm tăng số lượng; lịch sử vẫn liên kết được kết quả gốc.
- [ ] Báo cáo kiểm đếm tách lượt đọc thô, kiện duy nhất, tập khớp, chưa quan sát và ngoài danh sách theo cùng phạm vi/mốc chốt.
- [ ] Chia vào một đích không tự xác nhận chất xe; thử xung đột hai ô không tạo hai thành viên hiện hành cho cùng kiện trong cùng tác vụ.
- [ ] Nhận bổ sung hoặc chuyển ô sau chốt có quyết định, lý do và dấu vết trước/sau; không sửa ngầm lịch sử phần đã chốt.
- [ ] Thử mất mạng, gửi lại và dữ liệu đến muộn cho thấy trạng thái tạm, lý do từ chối/chờ xử lý; không tự lùi kết quả hợp lệ do thứ tự tiếp nhận.
- [ ] Nhận/giao một phần vẫn hiện phần thiếu ở đúng cấp kiện và vận đơn; thiếu bằng chứng giao hay chứng từ tiền không được bù bằng lượt quét kho hoặc tra cứu COD.
- [ ] Đối chiếu màn hình, báo cáo và nhật ký cho cùng bộ dữ kiện ra kết quả nhất quán; người tra cứu chỉ thấy dữ liệu được phân quyền và biết độ mới của bản lưu.

## Kết luận

Muốn diễn giải một lần quét, phải biết **quét đối tượng gì, để làm gì, trong tác vụ nào và điều kiện nào khiến kết quả có hiệu lực**. Nhận hàng xác nhận phần hàng được chấp nhận trong bàn giao; kiểm đếm tạo bằng chứng hiện diện và chênh lệch; chia chọn xác nhận tương quan kiện với đích vận hành; tra cứu chỉ cung cấp thông tin theo quyền.

Phân biệt đúng bốn mục đích này giúp BA xác định được nơi nào cần chuyển trạng thái, nơi nào chỉ nên ghi quan sát, và nơi nào tuyệt đối không được làm thay đổi hàng hóa hay tiền COD. Nó cũng tạo nền tảng để phân biệt quét lặp vô hại, gửi lại cùng kết quả, chuyển chặng hợp lệ và bất thường cần xác minh mà không đánh đồng tất cả là “mã trùng”.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu định danh và mô hình sự kiện logistics, không thay thế quy tắc nhận trách nhiệm, chốt phiên hoặc đối soát tiền do doanh nghiệp phê duyệt. Bài học không mặc định hệ thống bắt buộc triển khai EPCIS hay dùng SSCC cho mọi kiện.

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis)
   Tra mô hình sự kiện truy xuất và ngữ cảnh đối tượng, thời gian, địa điểm, bước nghiệp vụ để phân biệt dữ liệu quan sát với kết quả vận hành.
2. [GS1 — Core Business Vocabulary (CBV), tra tại kho tài liệu chuẩn GS1](https://ref.gs1.org/)
   Tra từ vựng chuẩn về bước nghiệp vụ và tình trạng đối tượng, hỗ trợ đặt tên nhận, kiểm và chia theo ý nghĩa thay vì gom thành một trạng thái “đã quét”.
3. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc)
   Tra mục đích định danh đơn vị logistics và phạm vi của mã; đối chiếu vì sao đọc một đơn vị gom nhóm không đồng nghĩa đã quan sát riêng mọi kiện con.
