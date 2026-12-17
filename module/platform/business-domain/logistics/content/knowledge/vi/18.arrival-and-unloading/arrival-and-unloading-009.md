# Lập xác nhận chênh lệch giữa điểm gửi chuyến và điểm nhận chuyến

> **Trọng tâm bài học:** Lập hồ sơ đối chiếu giữa điểm gửi và điểm nhận bằng danh tính kiện, phiên bản bảng kê và bằng chứng của đúng lần bàn giao. **Nguyên tắc cốt lõi:** Tách sự kiện đã quan sát khỏi kết luận nguyên nhân, trách nhiệm và tiền thu hộ; mỗi phản hồi chỉ có giá trị với đúng dòng và phiên bản được xác nhận.

## Mục tiêu học tập

- Xác định tập kiện kỳ vọng và tập kiện thực nhận đã xác minh của đúng chuyến, chặng và phiên dỡ.
- Tính số kiện khớp, thiếu, thừa theo danh tính và phân biệt số kiện với số dòng vấn đề.
- Lập bản xác nhận có căn cứ, phản hồi từng dòng, người giữ hàng và hành động tiếp theo.
- Thiết kế quy tắc xử lý quét trùng, dữ liệu ngoại tuyến, cập nhật sai thứ tự và điều chỉnh sau chốt mà không mất lịch sử.
- Kiểm chứng tiêu chí nghiệm thu khi nhận một phần, chưa có phản hồi hai bên hoặc có dấu hiệu lệch COD độc lập với chênh lệch hàng.

## 1. Xác nhận chênh lệch cần giải quyết điều gì?

Khi một chuyến đến kho, số kiện dỡ xuống có thể không khớp với danh sách điểm gửi đã bàn giao: thiếu kiện, thừa kiện, nhầm điểm nhận, sai mã, sai thuộc tính hoặc bao bì không còn nguyên trạng. Mục đích của xác nhận chênh lệch là biến những quan sát đó thành một hồ sơ có thể đối chiếu giữa hai điểm, truy được bằng chứng và theo dõi đến khi xử lý xong.

Một xác nhận tốt phải trả lời được:

- Điểm gửi đã bàn giao những kiện nào, trên chuyến và chặng nào, theo phiên bản bảng kê nào?
- Điểm nhận thực tế đã tiếp nhận những kiện nào và tình trạng từng kiện ra sao?
- Những dòng nào hai bên đã thống nhất, dòng nào còn bất đồng hoặc chưa đủ chứng cứ?
- Ai đang giữ hàng, ai cần bổ sung thông tin, việc tiếp theo là gì?
- Khi phát hiện thêm bằng chứng, kết luận được sửa thế nào mà không mất lịch sử?

**Xác nhận chênh lệch không đồng nghĩa với kết luận mất hàng, quy trách nhiệm bồi thường hoặc xác nhận đã giao cho người nhận cuối.** Chẳng hạn, một kiện chưa tìm thấy lúc đóng phiên dỡ có thể vẫn ở trên xe hoặc đã bị đưa nhầm sang khu vực khác. Tài liệu phải ghi đúng mức độ biết được: “chưa ghi nhận tại điểm nhận”, thay vì tự động đổi thành “đã mất tại điểm gửi”.

Trong bài này, “điểm gửi” và “điểm nhận” là hai đầu của một lần bàn giao trên một chặng vận chuyển. Chúng có thể là kho gom, trung tâm trung chuyển hoặc bưu cục. Đối tượng là hàng hóa thông thường trong quy trình vận chuyển hợp lệ.

### Phân biệt các đối tượng trước khi so sánh

| Đối tượng | Ý nghĩa trong nghiệp vụ này | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu thực hiện dịch vụ của khách hàng | Dùng số đơn thay cho số kiện phải bàn giao |
| Kiện hàng | Đơn vị vật lý được nhận diện và xử lý trong chuyến | Đếm số lần quét thành số kiện |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng hóa với dịch vụ và hành trình theo mô hình của doanh nghiệp | Mặc định một vận đơn luôn chỉ có một kiện |
| Chuyến, chặng | Phạm vi vận chuyển mà hai điểm đang đối chiếu | Gộp kết quả của hai chuyến chỉ vì cùng xe |
| Lần giao | Một lần tổ chức giao tới người nhận cuối, có kết quả và bằng chứng riêng | Xem việc kho nhận đủ một kiện là giao thành công cho khách |
| Xác nhận chênh lệch | Hồ sơ so sánh bàn giao giữa hai điểm, gồm các dòng sai lệch và phản hồi | Dùng trạng thái của hồ sơ thay cho mọi trạng thái hàng hóa |

Quan hệ giữa đơn hàng, vận đơn và kiện phải lấy từ dữ liệu nghiệp vụ thực tế. Một đơn nhiều kiện có thể được nhận một phần. Không vì một kiện đến kho mà chuyển tất cả các kiện cùng đơn sang “đã nhận”, và cũng không vì một kiện thiếu mà phủ nhận những kiện đã nhận có bằng chứng.

## 2. Chốt phạm vi và mốc đối chiếu

### 2.1. Chọn đúng danh sách kỳ vọng

Danh sách kỳ vọng không phải mọi kiện từng được lập kế hoạch lên xe. Đó là danh sách được xác định có hiệu lực cho lần bàn giao đang xét, thường dựa trên bảng kê xuất chuyến đã chốt cùng bằng chứng bàn giao ở đầu gửi.

Tối thiểu cần khóa phạm vi bằng:

- Mã chuyến và mã chặng hoặc mã lần bàn giao.
- Điểm gửi, điểm nhận và điểm dỡ hàng đang xét.
- Mã bảng kê, phiên bản và thời điểm chốt danh sách.
- Danh sách mã kiện có hiệu lực, cùng liên kết bao/chứa nếu có.
- Mã phiên dỡ tải tại điểm nhận và thời điểm chốt kiểm đếm.

Một xe chạy qua nhiều kho không có nghĩa mọi kiện trên xe đều phải dỡ ở kho hiện tại. Kiện có điểm dỡ ở chặng tiếp theo không phải “kiện thiếu” của điểm đang nhận. Nếu bảng kê chứa cả hành trình, phải lọc đúng tập kiện thuộc lần bàn giao này trước khi tính.

Khi điểm gửi đề nghị thêm hoặc bớt kiện sau khi đã chốt bảng kê, đó là một yêu cầu điều chỉnh có người phê duyệt và bằng chứng, không phải sửa âm thầm danh sách cũ. Hồ sơ chênh lệch phải tiếp tục chỉ rõ nó đã đối chiếu với phiên bản nào. Chỉ áp dụng bản mới sau khi kiểm tra phạm vi, quyền điều chỉnh và tác động đến các xác nhận đã có.

### 2.2. Phân biệt dữ liệu quét với thực tế tiếp nhận

Nhật ký quét là bằng chứng đầu vào, không phải lúc nào cũng là kết luận tiếp nhận. Một thiết bị có thể quét hai lần, đọc nhầm mã, ghi nhận tại sai khu vực hoặc đồng bộ muộn.

Cần tách ba lớp:

1. **Sự kiện gốc:** tất cả lần quét, kể cả trùng hoặc bị từ chối, có thời gian, người thao tác, thiết bị và kết quả xử lý.
2. **Quan sát cần kiểm chứng:** mã đã đọc nhưng chưa chứng minh được kiện thực sự được dỡ và bàn giao cho điểm nhận.
3. **Dữ liệu tiếp nhận đã xác minh:** các kiện hiện diện và được xác lập trách nhiệm giữ hàng tại điểm nhận, kể cả kiện đang tạm giữ vì thừa hoặc hư hỏng.

Một kiện ngoài bảng kê đang nằm tại khu tạm giữ của kho vẫn phải được ghi nhận là hàng thực tế kho đang giữ. Tuy nhiên, việc đó không tự động hợp thức hóa kiện thành hàng nhận đúng chuyến hoặc cho phép xuất tiếp. Cần phân biệt “đã tiếp nhận vật lý, chờ xác minh” với “đã nhận khớp và đủ điều kiện xử lý tiếp”.

Kiện chưa rõ mã, nhãn không đọc được hoặc chỉ thấy trên ảnh phải nằm trong danh sách chờ định danh. Không tạo mã giả như một kiện đã xác minh để làm khớp tổng số.

### 2.3. Chọn đơn vị so sánh phù hợp

Đối chiếu ở cấp kiện khi danh sách bàn giao quy định cấp kiện. Nếu hai bên bàn giao bao/túi nguyên niêm phong, cần ghi rõ xác nhận mới chứng minh việc nhận bao/túi hay đã kiểm đến từng kiện bên trong.

Ví dụ, nhận đủ 5 bao không chứng minh đã nhận đủ 150 kiện nếu chưa mở bao và chưa có căn cứ xác nhận nội dung. Nếu phạm vi bàn giao là bao nguyên niêm phong, ghi nhận trạng thái bao theo phạm vi đó; kết quả kiểm đếm kiện sau mở bao là bằng chứng liên quan, không được giả làm dữ liệu đã quan sát từ trước.

## 3. Xác định và phân loại chênh lệch

### 3.1. So sánh danh tính trước, tổng số sau

Trong cùng phạm vi bàn giao và cùng cấp đơn vị:

- `E`: tập mã kiện duy nhất có hiệu lực trong danh sách kỳ vọng.
- `A`: tập mã kiện duy nhất đã xác minh được tiếp nhận vật lý tại điểm nhận.
- `Thiếu = E \ A`.
- `Thừa = A \ E`.
- `Khớp danh tính = E ∩ A`.

“Thừa” ở đây chỉ có nghĩa không thuộc tập kỳ vọng của lần bàn giao này. Kiện có thể là hàng đi nhầm chuyến, hàng đúng chuyến nhưng sai bản kê, hoặc hàng của một lần bàn giao khác. Cần điều tra trước khi đặt nguyên nhân cuối cùng.

Hai phép đối chiếu số lượng dùng để kiểm tra tính nhất quán:

```text
Số kiện kỳ vọng = Số kiện khớp danh tính + Số kiện thiếu
Số kiện tiếp nhận đã xác minh = Số kiện khớp danh tính + Số kiện thừa
```

Không chỉ lấy `số nhận - số gửi`. Nếu gửi 100 kiện và nhận 100 kiện nhưng một kiện bị thay bằng một kiện khác, tổng số vẫn khớp trong khi có một dòng thiếu và một dòng thừa.

Các phép tính trên chỉ áp dụng cho kiện đã định danh đúng cấp. Nếu còn hàng chưa rõ mã, hồ sơ phải thể hiện riêng số đơn vị vật lý chưa định danh và mức độ chưa hoàn tất kiểm đếm. Không trình bày tổng từ tập mã như tổng đầy đủ của mọi hàng đang hiện diện.

### 3.2. Các nhóm chênh lệch thường gặp

| Nhóm | Dấu hiệu | Nội dung phải xác minh trước khi kết luận |
|---|---|---|
| Thiếu kiện | Có trong `E`, chưa có trong `A` | Đã dỡ hết xe chưa; có dữ liệu ngoại tuyến chưa đồng bộ; kiện có nằm ở khu khác hoặc còn ở điểm gửi không |
| Thừa kiện | Có trong `A`, không có trong `E` | Đúng chuyến, đúng điểm dỡ, đúng phiên bản bảng kê và đúng mã kiện chưa |
| Sai hoặc chưa rõ định danh | Mã mờ, hai nhãn, mã không tồn tại hoặc một mã xuất hiện trên hai vật thể | Nhãn gốc, nhãn thay thế, ảnh và quan hệ đổi mã đã được phê duyệt |
| Sai tình trạng | Móp, rách, ướt, dấu hiệu mở niêm phong | Tình trạng trước xuất, lúc mở xe, lúc dỡ và thời điểm chuyển trách nhiệm |
| Lệch thuộc tính đo | Khối lượng hoặc kích thước nhận khác thông tin bàn giao | Cùng đơn vị, cùng cấp bao gói, cùng phương pháp đo và thiết bị phù hợp chưa |
| Lệch dữ liệu bàn giao | Điểm dỡ, liên kết bao, trạng thái hoặc phiên bản bảng kê không nhất quán | Nguồn dữ liệu có thẩm quyền và lịch sử điều chỉnh |

Một kiện có thể thuộc nhiều nhóm. Kiện vừa rách bao bì vừa lệch khối lượng tạo hai vấn đề cần theo dõi, nhưng vẫn chỉ là một kiện vật lý. Không cộng số dòng vấn đề để suy ra tổng số kiện bị ảnh hưởng.

Với khối lượng, cần định nghĩa độ lệch có dấu và điều kiện cảnh báo. Ví dụ quy ước nội bộ cho một loại hàng trong tình huống đào tạo:

```text
Độ lệch khối lượng = Khối lượng đo tại nhận - Khối lượng bàn giao
Cảnh báo nếu |Độ lệch khối lượng| > 0,5 kg
```

Ngưỡng trên chỉ là giả định của ví dụ, không phải chuẩn chung. Quy tắc thực tế có thể phụ thuộc dịch vụ, loại bao gói, sai số thiết bị hoặc ngưỡng tương đối. Chưa đo không được lưu là `0 kg`; chưa có bằng chứng tình trạng cũng không được coi là “nguyên vẹn”.

### 3.3. Nguyên nhân, tình trạng và trách nhiệm là ba thông tin khác nhau

- **Tình trạng quan sát:** kiện không có ở khu tiếp nhận khi chốt kiểm đếm.
- **Nguyên nhân đang xem xét:** có thể chưa được xếp lên xe hoặc dỡ nhầm điểm.
- **Kết luận trách nhiệm:** chỉ được ghi sau bước xác minh và quyết định đúng thẩm quyền.

Hệ thống cần cho phép nguyên nhân “chưa xác định”. Ép nhân viên chọn một bên chịu trách nhiệm ngay khi mở hồ sơ sẽ làm dữ liệu thiếu trở thành dữ liệu quy lỗi không có căn cứ.

## 4. Quy trình lập và thống nhất xác nhận

```mermaid
flowchart TD
    A["Chọn chuyến, chặng và phiên dỡ"] --> B["Khóa căn cứ bảng kê và cấp kiểm đếm"]
    B --> C["Đối chiếu sự kiện quét với hàng vật lý"]
    C --> D{"Còn dữ liệu chưa xác minh?"}
    D -->|Có| E["Ghi bản tạm và danh sách cần bổ sung"]
    E --> C
    D -->|Không| F["Lập từng dòng thiếu, thừa và sai tình trạng"]
    F --> G["Gửi đúng phiên bản để điểm gửi phản hồi"]
    G --> H{"Các dòng được phản hồi thế nào?"}
    H -->|Đồng ý đúng phạm vi| I["Lưu nội dung thống nhất từng dòng"]
    H -->|Bất đồng hoặc thiếu căn cứ| J["Giữ phần chưa thống nhất và giao việc xác minh"]
    H -->|Quá hạn| K["Nhắc việc hoặc chuyển cấp, không tự ghi đồng ý"]
    I --> L["Người có quyền chốt bản ghi nhận đúng phạm vi"]
    J --> L
    K --> L
    L --> M["Tiếp tục tìm hàng và xử lý các việc còn mở"]
    M --> N{"Có bằng chứng mới làm đổi nội dung?"}
    N -->|Có| O["Tạo điều chỉnh liên kết bản cũ, xác nhận lại phần đổi"]
    N -->|Không| P["Hoàn tất từng việc khi có bằng chứng xử lý"]
    O --> G
```

Sơ đồ cho phép chốt bản ghi nhận một phía hoặc có phản hồi một phần **chỉ khi quy trình và người có quyền cho phép**; tên bản phải nêu rõ giới hạn đó. Chuyển cấp vì quá hạn không thay thế chữ xác nhận của điểm gửi, còn hoàn tất công việc xử lý là mốc khác với chốt hồ sơ.

### Bước 1: Mở hồ sơ đúng lần bàn giao

Nhân viên nhận chọn chuyến/chặng và phiên dỡ, kiểm tra hai điểm bàn giao, bảng kê có hiệu lực và trạng thái kết thúc dỡ tải. Hệ thống phát hiện hồ sơ đang mở cùng phạm vi để tránh mỗi ca trực lập một bản trùng.

Nếu mới kiểm một phần, có thể lập bản nháp hoặc thông báo tạm thời. Bản đó phải hiện rõ “chưa kết thúc kiểm đếm”, thời điểm quan sát và phần chưa kiểm. Không trình bày số thiếu tạm thời như kết luận cuối phiên.

### Bước 2: Tổng hợp kiểm đếm và thu thập bằng chứng

Đối chiếu danh sách kỳ vọng với dữ liệu tiếp nhận đã xác minh. Nhân viên kiểm tra quét trùng, mã lạ, kiện chưa định danh, ảnh tình trạng và số đơn vị còn chờ dỡ. Những dòng nghi ngờ phải có thao tác xác minh, không được tự động xóa để tổng số đẹp hơn.

Tùy loại chênh lệch, bằng chứng có thể gồm:

- Bảng kê xuất và xác nhận bàn giao ở đầu gửi.
- Sự kiện quét xuất, quét dỡ và quét nhập tại từng điểm.
- Ảnh nhãn kiện, ảnh tình trạng bao bì hoặc dấu niêm phong.
- Phiếu cân, số đo và thông tin thiết bị đo.
- Ghi nhận kiểm tra khoang xe hoặc khu vực dỡ theo quy trình của đơn vị.
- Phản hồi điểm gửi, người vận chuyển và người nhận ca tại kho.

Ảnh phải gắn được với kiện, phiên dỡ và thời điểm quan sát. Một ảnh chung không thấy nhãn có thể hỗ trợ nhận biết tình trạng khu vực, nhưng chưa đủ để khẳng định tình trạng của một mã kiện cụ thể. Chỉ lưu thông tin cần thiết, hạn chế đưa dữ liệu người nhận cuối không liên quan vào ảnh hoặc bản chia sẻ giữa hai điểm.

### Bước 3: Lập từng dòng chênh lệch và phân công xử lý

Mỗi dòng ghi điều kỳ vọng, điều thực tế, loại vấn đề, bằng chứng và mức độ xác minh. Đồng thời ghi nơi hàng đang được giữ và hành động tạm thời: nhận bình thường, nhận có điều kiện, tách khu chờ xác minh hoặc chờ kiểm đếm bổ sung.

Với kiện thiếu, “nơi đang giữ” có thể chưa biết; chỉ ghi nơi cuối cùng có bằng chứng bàn giao. Không tự gán điểm nhận đang giữ một kiện chỉ vì kiện đó nằm trong bảng kê đến kho.

Người lập gửi xác nhận cho đúng đầu mối của điểm gửi. Nếu cần ý kiến người vận chuyển, phải xác định phần thông tin họ có quyền xem và phần bàn giao cần họ phản hồi. Người giữ hàng và người chịu trách nhiệm điều tra có thể là hai vai trò khác nhau.

### Bước 4: Thu phản hồi theo từng dòng

Điểm gửi có thể:

- Đồng ý số liệu hoặc tình trạng được nêu.
- Cung cấp chứng cứ làm thay đổi một phần nhận định.
- Không đồng ý, kèm lý do và bằng chứng.
- Yêu cầu bổ sung thông tin vì chưa đủ căn cứ.

Một hồ sơ có thể có 4 dòng đã thống nhất và 1 dòng còn tranh chấp. Không ép toàn bộ hồ sơ thành “hai bên đồng ý” chỉ vì đã có một người ký. Phản hồi phải ghi rõ phiên bản, dòng nào và nội dung nào được đồng ý: số lượng, tình trạng, phương án xử lý hay kết luận trách nhiệm.

**Hết thời hạn phản hồi không tự trở thành đồng ý.** Nếu quy trình nội bộ cho phép chuyển cấp khi quá hạn, hồ sơ chuyển sang chờ xử lý quá hạn, vẫn giữ nguyên dấu hiệu chưa có phản hồi. Thời hạn phải được cấu hình theo quy trình áp dụng, không mặc định coi im lặng là xác nhận chung.

### Bước 5: Chốt phiên bản xác nhận và tiếp tục xử lý

Khi đủ điều kiện, người có quyền chốt phiên bản xác nhận. Mốc này khóa nội dung đã xác nhận và lưu dấu người xác nhận. Nếu mới có một phía xác nhận, tên và trạng thái phải phản ánh đó là ghi nhận của một phía; không gắn nhãn “xác nhận hai bên”.

Có thể chốt sự kiện “đã ghi nhận thiếu tại điểm nhận” trong khi việc tìm hàng vẫn đang mở. Vì vậy cần tách:

| Trục trạng thái | Ví dụ trạng thái | Câu hỏi được trả lời |
|---|---|---|
| Hồ sơ xác nhận | Nháp, đã gửi đối chiếu, cần bổ sung, đã chốt, bị thay thế | Phiên bản thông tin nào đang có hiệu lực? |
| Phản hồi từng dòng | Chưa phản hồi, đồng ý, không đồng ý, chờ bằng chứng | Hai bên thống nhất đến đâu? |
| Xử lý chênh lệch | Đang tìm, đã tìm thấy, chờ điều chuyển, đã hoàn tất xử lý | Công việc sau ghi nhận đã xong chưa? |
| Tình trạng kiện tại kho | Đã nhận khớp, tạm giữ xác minh, giữ do hư hỏng | Kho có được xử lý tiếp kiện này không? |

“Đã chốt hồ sơ” không được tự động “đóng công việc tìm hàng”. “Đã tìm thấy” cũng chưa chắc “đã giao lại đúng kho”; cần bằng chứng điều chuyển và tiếp nhận mới nếu hàng phải di chuyển.

### Bước 6: Điều chỉnh bằng phiên bản có liên kết

Khi có chứng cứ mới sau khi chốt, tạo bản điều chỉnh hoặc phiên bản thay thế theo quy trình. Giữ bản trước để tra cứu, nêu lý do, người đề xuất, người duyệt, bằng chứng mới và các dòng bị tác động. Phản hồi của hai bên ở bản cũ không tự áp sang nội dung vừa thay đổi.

Ví dụ, tìm thấy kiện thiếu ở một kho khác không có nghĩa kiện đã được nhận tại kho đích vào thời điểm ban đầu. Bản điều chỉnh có thể cập nhật vị trí và phương án thu hồi, đồng thời vẫn giữ nguyên sự thật lịch sử: tại mốc chốt dỡ ban đầu, kho đích chưa nhận được kiện.

## 5. Cấu trúc thông tin tối thiểu của hồ sơ

### 5.1. Phần đầu hồ sơ

| Nhóm dữ liệu | Nội dung nên có | Mục đích |
|---|---|---|
| Định danh | Mã hồ sơ, số phiên bản, mã hồ sơ gốc hoặc bản bị thay thế | Tránh nhầm bản và tránh tạo trùng |
| Phạm vi | Chuyến, chặng/lần bàn giao, điểm gửi, điểm nhận, phiên dỡ | Không trộn các lần bàn giao |
| Căn cứ | Mã và phiên bản bảng kê, mốc chốt dữ liệu, cấp đơn vị kiểm đếm | Tái hiện được phép so sánh |
| Tổng hợp | Số kỳ vọng, số thực nhận đã xác minh, số khớp, thiếu, thừa, số chưa định danh | Hiểu kết quả và phần chưa chắc chắn |
| Tiến độ | Trạng thái hồ sơ, tiến độ phản hồi, hạn phản hồi và đầu mối xử lý | Theo dõi công việc tồn |
| Xác nhận | Người, đơn vị, thời điểm, phạm vi nội dung được xác nhận | Biết ai đã xác nhận điều gì |

### 5.2. Phần dòng chênh lệch

Một dòng cần có mã ổn định để nhận phản hồi và đính bằng chứng ngay cả khi thứ tự hiển thị thay đổi. Các trường quan trọng gồm:

- Mã kiện; mã vận đơn và đơn hàng liên quan để tra cứu, không thay cho mã kiện.
- Mã bao/chứa khi cần, cùng cấp đơn vị đang đối chiếu.
- Loại chênh lệch, giá trị kỳ vọng, giá trị thực tế và đơn vị đo.
- Mô tả quan sát; thời điểm và địa điểm phát hiện.
- Mã sự kiện nguồn, tham chiếu ảnh/tài liệu và người xác minh.
- Nguyên nhân sơ bộ, nguyên nhân đã kết luận nếu có; không dùng chung một trường.
- Phản hồi từng bên, nội dung còn bất đồng và người có quyền kết luận.
- Nơi giữ hiện tại nếu đã biết, hành động tạm thời và việc tiếp theo.
- Trạng thái xử lý, bằng chứng hoàn tất và liên kết hồ sơ điều chỉnh.

Trường không có dữ liệu phải phân biệt “chưa thu thập”, “không áp dụng” và “đã kiểm nhưng chưa xác định”. Một ô trống không nên bị hệ thống hiểu là đã đạt.

### 5.3. Quyền thao tác gắn với trách nhiệm thực tế

Nhân viên dỡ có thể ghi nhận quan sát nhưng không nhất thiết được kết luận bồi thường. Điểm gửi được phản hồi số liệu bàn giao của mình, không được sửa sự kiện gốc của điểm nhận. Người chốt cần có quyền phù hợp với loại và mức độ chênh lệch.

Các điều kiện khóa cần rõ ràng:

- Không chốt bản cuối nếu chưa chọn căn cứ bảng kê hoặc chưa phân biệt bản ghi tạm thời với kết quả kết thúc kiểm đếm.
- Không ghi đồng ý thay cho bên chưa phản hồi.
- Không sửa âm thầm dòng đã xác nhận hoặc xóa chứng cứ đã dùng để chốt.
- Không giải phóng kiện tạm giữ chỉ bằng việc đổi trạng thái hồ sơ; cần đủ điều kiện xử lý hàng và người cho phép.
- Mọi thao tác thay đổi kết quả phải có người thực hiện, thời điểm và lý do.

## 6. Sản phẩm mẫu: thiếu hai kiện nhưng tổng số chỉ lệch một

### 6.1. Dữ kiện

Chuyến `C-042`, chặng từ kho `A` đến kho `B`, được đối chiếu theo bảng kê `BK-042`, phiên bản `3`. Đây là tình huống minh họa; mã và ngưỡng chỉ dùng trong bài học.

Tại mốc chốt bàn giao ở kho A, danh sách có 8 kiện:

| Đơn hàng | Vận đơn | Các kiện thuộc lần bàn giao |
|---|---|---|
| DH-01 | VD-01 | K01, K02, K03, K04 |
| DH-02 | VD-02 | K05, K06 |
| DH-03 | VD-03 | K07, K08 |

Trong tình huống này, mỗi đơn có một vận đơn; đó là dữ kiện của ví dụ, không phải ràng buộc cho mọi hệ thống logistics.

Kho B kết thúc dỡ và xác minh đang giữ 7 kiện có mã `K01, K02, K03, K04, K05, K06, K09`. Những thông tin bổ sung:

- `K03` có hai lần quét nhưng kiểm tra vật lý chỉ có một kiện; đó là quét trùng, không phải hai kiện.
- Sự kiện quét `K06` được đồng bộ muộn do mất kết nối. Trước khi chốt hồ sơ, kho B đã kiểm chứng kiện hiện diện và đưa vào dữ liệu tiếp nhận của đúng phiên dỡ.
- `K09` không có trong phiên bản 3 của bảng kê này, đã được nhận giữ riêng chờ xác minh.
- `K05` rách bao bì, có ảnh nhìn rõ mã và ghi nhận tình trạng khi dỡ.
- `K04` có khối lượng bàn giao `4,0 kg`, đo tại nhận `4,8 kg`. Ví dụ dùng ngưỡng cảnh báo chênh tuyệt đối lớn hơn `0,5 kg`, sau khi đã kiểm tra cùng cấp bao gói và đơn vị.
- Chưa có bằng chứng kho B tiếp nhận `K07` hoặc `K08`.

### 6.2. Kết quả đối chiếu

```text
E = {K01, K02, K03, K04, K05, K06, K07, K08}
A = {K01, K02, K03, K04, K05, K06, K09}

Khớp danh tính: K01, K02, K03, K04, K05, K06  => 6 kiện
Thiếu:          K07, K08                      => 2 kiện
Thừa:           K09                           => 1 kiện

Kiểm tra: 8 = 6 + 2; 7 = 6 + 1
Chênh tổng số: 7 - 8 = -1 kiện
Độ lệch khối lượng K04: 4,8 - 4,0 = +0,8 kg > ngưỡng 0,5 kg
```

Không được viết “thiếu một kiện” chỉ vì chênh tổng bằng `-1`. Kết quả đúng là thiếu hai mã và thừa một mã. Trong sáu kiện khớp danh tính, K04 và K05 vẫn có vấn đề về thuộc tính hoặc tình trạng. “Khớp danh tính” không đồng nghĩa với “đạt mọi điều kiện tiếp nhận”.

### 6.3. Các dòng cần lập

| Dòng | Kiện | Nội dung ghi nhận | Xử lý ban đầu và việc cần đối chiếu |
|---|---|---|---|
| CL-01 | K07 | Có trong bảng kê, chưa ghi nhận tiếp nhận tại B khi chốt | A cung cấp căn cứ xuất; kiểm tra vị trí cuối có bằng chứng và luồng dỡ |
| CL-02 | K08 | Có trong bảng kê, chưa ghi nhận tiếp nhận tại B khi chốt | Xử lý độc lập với K07; không mặc định hai kiện cùng nguyên nhân |
| CL-03 | K09 | Đang do B giữ, không thuộc bảng kê đối chiếu | Tạm giữ; kiểm tra nhãn, chuyến nguồn, điểm dỡ và căn cứ điều chuyển |
| CL-04 | K05 | Đã nhận đúng mã nhưng rách bao bì | Ghi nhận có điều kiện; giữ chứng cứ và kiểm tra theo quy trình tình trạng |
| CL-05 | K04 | Đã nhận đúng mã, chênh khối lượng +0,8 kg | Xác minh số đo, bao gói, thiết bị; chưa tự kết luận thất thoát |

K03 không tạo dòng “thừa kiện” chỉ do có hai bản ghi quét. Lần quét trùng vẫn được lưu với kết quả xử lý. K06 không còn là kiện thiếu trong bản được chốt sau khi chứng cứ tiếp nhận đã được xác minh, nhưng phải còn dấu vết sự kiện đến muộn và người xác minh.

Có 5 dòng chênh lệch trong ví dụ này. Đây là kết quả riêng của dữ kiện, không phải công thức rằng mỗi kiện luôn chỉ sinh một dòng.

### 6.4. Cách thể hiện phản hồi

Giả sử A đồng ý việc K09 không thuộc bảng kê đang xét và đồng ý số đo đã ghi của K04, nhưng cho biết đã bàn giao K07 và đang bổ sung chứng cứ. Khi đó:

- CL-03 có thể thống nhất sự kiện thừa so với bảng kê, nhưng việc xác định chuyến đúng của K09 vẫn mở.
- CL-05 có thể thống nhất số đo, chưa đồng nghĩa thống nhất nguyên nhân hoặc trách nhiệm.
- CL-01 vẫn cần đối chiếu; bằng chứng quét xuất của A không tự chứng minh B đã nhận.
- CL-02 và CL-04 không được coi là đồng ý nếu A chưa phản hồi hai dòng đó.

Một câu tóm tắt phù hợp là: “Hai bên đã thống nhất nội dung nêu tại CL-03 và số đo tại CL-05; các nội dung còn lại tiếp tục đối chiếu.” Không dùng “hai bên xác nhận toàn bộ chênh lệch” trong trường hợp này.

### 6.5. Bản ghi nhận hoàn chỉnh và kết quả đầu-cuối

Để hoàn thiện sản phẩm của tình huống, đặt mã hồ sơ `XN-C042-01`, phiên dỡ `DO-B-042` và quy ước trưởng ca B có quyền chốt bản ghi nhận của B, không có quyền ký thay A. Những mã bổ sung này chỉ là định danh minh họa trong bài. Bằng chứng sử dụng là bảng kê phiên bản 3, nhật ký quét đã kiểm chứng K03/K06, ảnh nhãn và bao bì K05, kết quả cân K04 cùng phản hồi A nêu tại mục 6.4; không suy ra chứng cứ tiếp nhận cho K07/K08.

| Trường đầu hồ sơ | Giá trị được lập |
|---|---|
| Mã, phiên bản | XN-C042-01, phiên bản 1 |
| Phạm vi | C-042; chặng A → B; phiên dỡ DO-B-042; đối chiếu cấp kiện |
| Căn cứ và mốc quan sát | BK-042 phiên bản 3; kết thúc dỡ tại B sau khi xác minh dữ liệu muộn K06 |
| Tổng hợp | Kỳ vọng 8; thực nhận đã định danh 7; khớp danh tính 6; thiếu 2; thừa 1; chưa định danh 0 theo dữ kiện mẫu |
| Vấn đề tình trạng/thuộc tính | K05 rách bao bì; K04 lệch +0,8 kg; tổng cộng 5 dòng vấn đề trên 5 mã kiện khác nhau |
| Kết quả xác nhận | B chốt bản ghi nhận; A đã phản hồi một phần, không phải xác nhận toàn bộ của hai bên |
| Người và phạm vi chốt | Trưởng ca B chốt quan sát của B; đầu mối A chỉ thống nhất nội dung CL-03 và số đo CL-05 |
| Tiến độ xử lý | Các việc tìm hàng, xác minh và quyết định xử lý hàng vẫn mở theo từng dòng |
| Tiền và kết quả giao cuối | Không phát sinh xác nhận thu COD, bồi thường hay giao thành công từ hồ sơ này |

| Dòng | Kỳ vọng → thực tế và căn cứ | Phản hồi ở phiên bản 1 | Nơi giữ và hành động tiếp theo |
|---|---|---|---|
| CL-01/K07 | Có trong BK-042/v3 → chưa nhận tại B ở mốc chốt; chưa có chứng cứ nhận tại B | A cho biết đã bàn giao, đang bổ sung chứng cứ; chưa thống nhất nội dung thiếu | Nơi giữ hiện tại chưa biết; A bổ sung căn cứ xuất, B kiểm tra luồng dỡ; chưa kết luận mất |
| CL-02/K08 | Có trong BK-042/v3 → chưa nhận tại B ở mốc chốt | A chưa phản hồi; không được kế thừa phản hồi K07 | Nơi giữ hiện tại chưa biết; giao đầu mối A/B xác minh riêng K08 |
| CL-03/K09 | Không thuộc BK-042/v3 → B đã kiểm chứng đang giữ vật lý | A đồng ý không thuộc bảng kê đang đối chiếu, chưa xác định chuyến đúng | B giữ riêng chờ xác minh; chỉ điều chuyển khi có căn cứ và quyền cho phép |
| CL-04/K05 | Có đúng mã → bao bì rách; ảnh thấy mã và tình trạng lúc dỡ | A chưa phản hồi tình trạng | B giữ có điều kiện; bảo toàn ảnh, kiểm tra tình trạng và xin quyết định xử lý theo quy trình |
| CL-05/K04 | Khối lượng bàn giao 4,0 kg → nhận 4,8 kg; chênh +0,8 kg vượt ngưỡng mẫu | A đồng ý số đo đã ghi, chưa đồng ý nguyên nhân hay trách nhiệm | B đang giữ; kiểm tra phép đo và bao gói trước khi kết luận hoặc cho xử lý tiếp |

Luồng đầu-cuối của bản mẫu là: B khóa BK-042/v3 và kiểm chứng hàng → lập 5 dòng → gửi phiên bản 1 cho A → lưu phản hồi từng nội dung → trưởng ca B chốt **bản ghi nhận có phản hồi một phần** → duy trì nhiệm vụ mở như bảng trên. Đầu ra hoàn chỉnh của bước lập xác nhận là hồ sơ có thể bàn giao cho ca sau, không phải lời khẳng định mọi chênh lệch đã được giải quyết. Thời điểm lập, phản hồi và chốt phải được hệ thống lưu theo thao tác thực tế; bài không đặt giờ giả để thay thế nhật ký.

Ba lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Khóa căn cứ thay vì chạy theo bảng kê mới nhất:** phép so sánh luôn tái hiện được 8 kỳ vọng và 7 thực nhận. Nếu A đề nghị thêm K09 vào bảng kê mới, CL-03 không tự biến mất trước khi đề nghị được phê duyệt.
2. **Dùng mã dòng và phạm vi đồng ý:** CL-05 đồng ý số đo không trở thành đồng ý bồi thường; ca sau đọc đúng phần còn mở mà không cần suy luận từ một chữ “đã ký”.
3. **Tách giữ hàng khỏi tiến độ hồ sơ:** K09 vẫn do B giữ dù không thuộc bảng kê, còn K07 chưa biết nơi giữ. Chốt hồ sơ không cấp quyền xuất K09 hay biến K07 thành đã nhận.

Nhánh ngoại lệ sau chốt: giả sử ngày tiếp theo K07 được tìm thấy ở kho khác nhưng B chưa nhận bổ sung. Liên kết bằng chứng vị trí và công việc thu hồi với CL-01, chưa đổi thành “B đã nhận”. Nếu sau đó B nhận bổ sung có chứng cứ, lập điều chỉnh liên kết XN-C042-01/v1, ghi mốc nhận mới và xác nhận lại phần thay đổi; giữ nguyên quan sát thiếu tại mốc cũ, để K08 tiếp tục mở và không tạo kết quả giao cuối hoặc khoản thu COD. Đây là hai mốc xử lý kế tiếp, không phải sửa lại lịch sử của phiên dỡ DO-B-042.

## 7. Dữ liệu muộn, nhận một phần và tiền thu hộ

### 7.1. Quét trùng và gửi lại yêu cầu

Cần xử lý cả hai dạng trùng:

- **Gửi lại cùng sự kiện:** thiết bị hoặc ứng dụng gửi lại do chưa nhận được phản hồi. Cùng mã sự kiện không được tạo thêm một lần tiếp nhận hoặc một dòng chênh lệch mới.
- **Quét lại cùng kiện:** có thể là thao tác lặp, kiểm tra lại, hoặc một hành động khác hợp lệ. Phải xét loại thao tác, phạm vi bàn giao và thực tế hàng hóa, không xóa tất cả chỉ vì cùng mã kiện.

Nếu hai vật thể cùng mang mã K03, đó là nghi vấn trùng định danh, không được gom thành một kiện rồi cho qua. Tạm giữ và định danh lại theo quy trình có chứng cứ. Quy tắc đếm một mã duy nhất chỉ an toàn khi đã xác minh mã tương ứng đúng một kiện vật lý trong phạm vi.

Gửi lại yêu cầu tạo hồ sơ sau lỗi mạng cũng phải trả về hồ sơ đã tạo hoặc kết quả tương đương, thay vì tạo hai xác nhận cùng nội dung. Nếu cho phép nhiều hồ sơ trong một lần bàn giao, phải có phạm vi hoặc liên kết bổ sung rõ ràng, không dùng chúng như những bản cuối cạnh tranh.

### 7.2. Mất kết nối và sự kiện đến sai thứ tự

Mỗi sự kiện nên giữ ít nhất thời điểm thao tác do thiết bị ghi, thời điểm máy chủ nhận, thiết bị, người thao tác và mã sự kiện. Khi đồng hồ thiết bị sai hoặc người dùng chọn nhầm phiên dỡ, thời gian do thiết bị ghi không đủ để tự động quyết định kết quả.

Ví dụ, quét nhập được máy chủ nhận trước quét dỡ do thứ tự đồng bộ đảo ngược. Hệ thống không được tự lùi trạng thái kiện chỉ vì sự kiện dỡ đến sau; cũng không được kết luận nhập không hợp lệ chỉ dựa vào thứ tự nhận bản tin. Phải kiểm tra ý nghĩa nghiệp vụ, phạm vi, bằng chứng và quan hệ giữa các sự kiện.

Với K06 trong ví dụ:

- Nếu hồ sơ còn nháp, bổ sung bằng chứng đã xác minh và tính lại thiếu/thừa; cho người lập thấy nội dung thay đổi.
- Nếu hồ sơ đã gửi, cập nhật bằng phiên bản theo quy trình và thông báo các dòng bị tác động cho bên đối chiếu; không giữ phản hồi cũ cho dòng đã đổi.
- Nếu hồ sơ đã chốt, tạo điều chỉnh có liên kết, không sửa lùi âm thầm bản đã ký.
- Nếu chưa đủ căn cứ gắn sự kiện muộn vào phiên dỡ này, để chờ xác minh thay vì tự xóa dòng thiếu.

Mốc chốt phải thể hiện mức hoàn tất dữ liệu. Nếu một thiết bị còn ngoại tuyến và chưa đối soát, người chốt cần thấy cảnh báo. Quy trình phải quy định được phép chốt bản tạm, chờ đồng bộ hay chuyển cấp trong trường hợp nào, thay vì giả định mọi sự kiện đã tới.

### 7.3. Tiếp nhận một phần và giao một phần

Nếu K07 được tìm thấy và tiếp nhận bổ sung vào hôm sau, cần liên kết lần nhận bổ sung với hồ sơ thiếu ban đầu. Không ghi lùi ngày nhận hoặc cho rằng K08 cũng đã được nhận vì cùng vận đơn VD-03.

Kho nhận được một phần kiện của đơn khác với người mua nhận một phần hàng. Việc kho nhập K07 không tạo bằng chứng giao hàng cuối. Chỉ kết quả của lần giao tương ứng cùng bằng chứng giao hàng được chấp nhận mới hỗ trợ cập nhật kết quả giao theo quy tắc dịch vụ.

Khi xem xét bằng chứng giao hàng để tìm kiện, cần xác minh đúng mã kiện, vận đơn, lần giao và thời điểm. Một bằng chứng cho K07 không tự bao phủ K08. Bằng chứng phát sinh sau chặng đang đối chiếu có thể giúp truy vết, nhưng không được dùng để bịa ra một lần bàn giao trước đó chưa có căn cứ.

### 7.4. Không suy chênh lệch COD từ chênh lệch kiện

Thông tin COD trên vận đơn là nghĩa vụ thu theo điều kiện dịch vụ, không phải chứng cứ tiền đã thu hoặc tiền đã bàn giao. Xác nhận thiếu kiện ở kho không tự làm phát sinh “thiếu tiền thu hộ” của nhân viên giao hàng.

Ví dụ, VD-03 có hai kiện K07 và K08, tổng COD dự kiến `850.000 đồng`. Không được chia đôi thành `425.000 đồng/kiện` rồi gán số đó cho từng dòng thiếu khi chưa có quy tắc phân bổ được phê duyệt. Cũng không được xác nhận người nhận đã trả `850.000 đồng` chỉ vì một kiện của vận đơn có sự kiện giao.

Nếu có dấu hiệu lệch tiền, mở hoặc liên kết đối soát COD riêng, dùng đúng:

- Kết quả từng lần giao và bằng chứng giao hàng hợp lệ.
- Quy tắc thu khi giao một phần, miễn/giảm hoặc thay đổi số phải thu đã được chấp thuận.
- Bảng kê tiền thực thu, các khoản đã bàn giao và điều chỉnh có căn cứ.
- Người giữ tiền, thời điểm chuyển giao và chứng từ liên quan.

Đồng ý dòng chênh lệch hàng hóa không tự đồng nghĩa đồng ý công nợ COD, bồi thường hoặc khấu trừ. Các quyết định tài chính phải có phạm vi và phê duyệt riêng.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Các quy tắc dưới đây là điểm cần làm rõ với vận hành kho, điều phối và các đầu mối đối chiếu, không phải mặc định mọi doanh nghiệp có cùng thời hạn hoặc quyền hạn.

| Mã | Quy tắc cần thể hiện trong yêu cầu | Điều kiện kiểm tra |
|---|---|---|
| QT-01 | Một bản xác nhận luôn gắn với phạm vi và phiên bản bảng kê cụ thể | Mở lại bản đã chốt vẫn thấy được danh sách căn cứ cũ dù bảng kê hiện tại đã đổi |
| QT-02 | Thiếu/thừa dựa trên mã kiện đã xác minh, không dựa riêng vào chênh tổng | Trường hợp đổi một kiện lấy một kiện khác vẫn có một dòng thiếu và một dòng thừa |
| QT-03 | Quét trùng không làm tăng số kiện; nghi vấn trùng nhãn không được tự bỏ qua | Phân biệt được gửi lại bản tin, quét lặp và hai vật thể dùng chung mã |
| QT-04 | Tình trạng, phản hồi hai bên và tiến độ xử lý được theo dõi riêng | Chốt ghi nhận không tự đóng nhiệm vụ tìm kiện hoặc giải phóng hàng giữ |
| QT-05 | Kết quả đã chốt được điều chỉnh có lịch sử | Không mất nội dung, người xác nhận và bằng chứng của bản trước |
| QT-06 | Kiện ngoài bảng kê có nơi giữ và điều kiện xuất tiếp rõ ràng | K09 có biên nhận giữ riêng nhưng chưa được chuyển sang luồng xuất thông thường |
| QT-07 | Không tự chuyển trạng thái toàn đơn/vận đơn từ một kiện | K07 nhận bổ sung không làm K08 thành đã nhận và không sinh giao thành công |
| QT-08 | Đối chiếu COD dựa vào chứng từ thu và bàn giao tiền riêng | Dòng thiếu K07 không tự tạo khoản thiếu tiền hoặc khấu trừ |

### Các tình huống nghiệm thu trọng yếu

**Tình huống A: Tổng số khớp nhưng sai thành phần**

- Cho trước bảng kê gồm K01 và K02; kho thực nhận K01 và K09 đã xác minh.
- Khi lập xác nhận, hệ thống hiển thị 2 kỳ vọng, 2 thực nhận, 1 khớp, 1 thiếu và 1 thừa.
- Không được hiển thị “không có chênh lệch” chỉ vì hai tổng đều bằng 2.

**Tình huống B: Mạng chập chờn làm gửi lại sự kiện**

- Cho trước một sự kiện tiếp nhận K03 đã được xử lý thành công.
- Khi thiết bị gửi lại cùng mã sự kiện, tổng tiếp nhận không tăng và không tạo thêm dòng xác nhận.
- Người kiểm tra vẫn thấy kết quả xử lý lại để phân biệt mất dữ liệu với thao tác lặp.

**Tình huống C: Đồng bộ muộn trước và sau khi chốt**

- Cho trước K06 đang được ghi thiếu, sau đó có bằng chứng tiếp nhận hợp lệ thuộc phiên dỡ.
- Khi hồ sơ chưa chốt, thay đổi được phản ánh theo cơ chế phiên bản và quyền áp dụng; người dùng thấy dòng bị tác động.
- Khi hồ sơ đã chốt, bản cũ không đổi; bản điều chỉnh thể hiện căn cứ mới và liên kết với bản trước.
- Nếu chứng cứ chưa được xác minh, không tự xóa dòng thiếu.

**Tình huống D: Phản hồi một phần hoặc không phản hồi**

- Cho trước hồ sơ có 5 dòng, điểm gửi chỉ đồng ý 2 dòng.
- Khi xem tổng hợp, hệ thống chỉ ghi 2 dòng đã thống nhất và thể hiện rõ nội dung được đồng ý.
- Các dòng khác còn mở; qua hạn thì chuyển nhắc việc/chuyển cấp theo quy trình, không tự gắn đồng ý.

**Tình huống E: Hai người cùng chỉnh một bản**

- Cho trước người A và người B cùng mở phiên bản 1; A gửi phiên bản mới trước.
- Khi B gửi dữ liệu dựa trên phiên bản cũ, hệ thống yêu cầu xem lại thay đổi thay vì ghi đè.
- Phản hồi của điểm gửi phải bám đúng phiên bản đã nhận, không bị gắn nhầm sang bản mới.

**Tình huống F: Nhận bổ sung một phần**

- Cho trước K07 và K08 đều thiếu, sau đó chỉ K07 được tiếp nhận có bằng chứng.
- Khi cập nhật xử lý, dòng K07 liên kết lần nhận bổ sung; dòng K08 vẫn mở.
- Không đổi thời điểm nhận ban đầu, không đánh dấu toàn vận đơn đã nhận đủ và không tạo kết quả giao cuối.

**Tình huống G: Chênh lệch nhiều loại trên một kiện**

- Cho trước một kiện vừa rách vừa lệch khối lượng, đã nhận đúng mã.
- Khi tổng hợp, kiện được đếm một lần trong số thực nhận và một lần trong số kiện bị ảnh hưởng, nhưng có đủ các dòng hoặc thuộc tính vấn đề cần xử lý.
- Báo cáo phải phân biệt số kiện bị ảnh hưởng với số dòng chênh lệch.

**Tình huống H: Thay bảng kê sau khi đối chiếu**

- Cho trước hồ sơ đã gửi theo phiên bản 3, điểm gửi đề nghị phiên bản 4 thêm K09.
- Khi đề nghị chưa được phê duyệt, hồ sơ cũ không tự mất dòng thừa K09.
- Khi bản mới được chấp nhận theo quy trình, tạo cập nhật có căn cứ và giữ lịch sử để giải thích vì sao kết quả thay đổi.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Báo thiếu 1 vì gửi 8, nhận 7 | Chỉ nhìn chênh tổng nên che mất việc có 2 mã thiếu và 1 mã thừa | So sánh E và A theo mã trước; ghi thiếu K07/K08, thừa K09 rồi kiểm tra hai phương trình số lượng |
| 2 | Đếm hai lần quét K03 thành hai kiện, hoặc gom hai vật thể trùng mã thành một | Nhầm bản tin với đơn vị vật lý làm sai tồn kho và mất dấu hàng | Kiểm tra mã sự kiện, loại thao tác và vật thể; gửi lại cùng sự kiện không tăng số nhận, còn hai vật thể cùng nhãn phải tạm giữ xác minh định danh |
| 3 | Dùng bảng kê hiện tại để tính lại bản xác nhận đã chốt | Không khóa phiên bản khiến lịch sử thiếu/thừa thay đổi mà hai bên không biết | Lưu BK-042/v3 trong bản xác nhận; bản kê sửa chỉ tác động qua đề nghị được duyệt và điều chỉnh có liên kết |
| 4 | Một chữ ký hoặc hết hạn phản hồi làm cả hồ sơ thành “hai bên đồng ý” | Không lưu phạm vi phản hồi nên ý kiến một phần bị mở rộng thành chấp thuận trách nhiệm | Gắn phản hồi với mã dòng, phiên bản và nội dung; quá hạn chỉ nhắc/chuyển cấp, không tự ký thay hoặc suy ra đồng ý |
| 5 | Xóa dòng thiếu trong bản đã chốt khi sự kiện ngoại tuyến tới, hoặc lùi trạng thái nhập vì quét dỡ đến sau | Xử lý theo thứ tự nhận bản tin và ghi đè lịch sử khiến không giải thích được diễn biến | Giữ thời điểm thao tác và thời điểm nhận; kiểm chứng đúng phiên dỡ, lập điều chỉnh sau chốt và không tự lùi trạng thái từ sự kiện dỡ đến muộn |
| 6 | Chốt hồ sơ rồi cho xuất K09; nhận K07 rồi đánh dấu cả VD-03 đã nhận đủ hoặc đã giao | Gộp trạng thái hồ sơ, giữ hàng, vận đơn và lần giao nên giải phóng hàng sai hoặc báo giao khống | Tách các trục trạng thái; kiểm tra điều kiện xuất cho từng kiện, K08 vẫn thiếu và kết quả giao cuối phải có lần giao cùng bằng chứng riêng |
| 7 | Chia COD 850.000 đồng thành hai phần bằng nhau và gán cho hai kiện thiếu | Dùng số kiện suy nghĩa vụ tiền khi chưa có quy tắc thu; dễ gây khấu trừ không có căn cứ | Không tự phân bổ; đối chiếu số phải thu được duyệt, bằng chứng lần giao, thực thu và bảng kê bàn giao tiền trong hồ sơ COD riêng |

## Bài thực hành

Các bài dưới đây là bốn tình huống độc lập, không cộng số liệu giữa các bài. Mã và giờ trong đề chỉ dùng cho bài tương ứng.

### Bài 1. Đối chiếu cơ bản theo danh tính

Một lần bàn giao đã kết thúc dỡ, không còn dữ liệu chờ xác minh. Bảng kê có hiệu lực gồm `{P01, P02, P03}`; kho nhận đúng ba vật thể có mã `{P01, P02, P04}`. Tình trạng hàng bình thường, mỗi mã ứng với một kiện.

**Yêu cầu đầu ra:** Liệt kê tập khớp, thiếu, thừa; viết hai phương trình kiểm tra số lượng; soạn một câu ghi nhận khách quan thay cho “nhận đủ 3/3, không chênh lệch”.

### Bài 2. Bản tạm có hàng chưa định danh

Một lần bàn giao khác có danh sách kỳ vọng `{X01, X02, X03, X04}`. Kho xác minh giữ `{X01, X02, X05}`; X02 bị rách bao bì. Có thêm một đơn vị vật lý chưa đọc được mã. Điểm gửi chưa phản hồi. Hồ sơ mới là bản tạm vì còn thiết bị chưa đồng bộ.

**Yêu cầu đầu ra:** Trả lời bốn ý: (a) các mã thiếu, thừa và khớp danh tính hiện đã xác định; (b) lý do chưa thể tuyên bố kiểm đếm cuối cùng toàn bộ hàng; (c) X02 có cần dòng chênh lệch dù khớp mã không; (d) có được ghi “hai bên xác nhận thiếu X03, X04” không. Nêu rõ nội dung tạm thời và phần còn cần xác minh.

### Bài 3. Bằng chứng muộn sau chốt và thứ tự sự kiện đảo ngược

Chuyến `C-077` có tập kỳ vọng `{M01, M02, M03}`. Tại 10:00, dữ liệu đã xác minh của phiên dỡ gồm M01 và M02. Trưởng ca chốt bản ghi nhận một phía phiên bản 1 lúc 10:02, ghi M03 chưa được nhận theo thông tin khi đó. Các bản tin sau thuộc cùng ngày và cùng phiên dỡ:

| Mã sự kiện | Kiện, thao tác | Giờ thao tác | Giờ máy chủ nhận | Kết quả kiểm chứng |
|---|---|---|---|---|
| E31 | M03, tiếp nhận | 09:58 | 10:05 | Đã xác minh hàng có tại B từ 09:58, thiết bị mất mạng |
| E31 gửi lại | M03, tiếp nhận | 09:58 | 10:06 | Cùng sự kiện E31, không có lần nhận vật lý mới |
| N22 | M02, nhập kho | 09:57 | 09:57 | Đã xử lý hợp lệ trước khi chốt |
| D22 | M02, dỡ hàng | 09:56 | 10:07 | Bổ sung bằng chứng bước dỡ trước N22, không có chuyển động mới |

**Yêu cầu đầu ra:** Mô tả cách giữ bản 1 và tạo bản điều chỉnh; tính kết quả sau kiểm chứng E31; chỉ rõ tác động của E31 gửi lại và D22 lên số kiện, trạng thái. Liệt kê dữ liệu phải giữ để giải thích vì sao thông tin thay đổi sau 10:02 mà không ghi lùi hay xóa dấu vết.

### Bài 4. Thiết kế nghiệm thu nhận một phần và tách COD

Chuyến `C-088` có bảng kê kỳ vọng `{N01, N02}`. Ngày đầu B nhận `{N01, N03}` đã xác minh; N03 đang giữ riêng. A chỉ đồng ý N03 không thuộc bảng kê, chưa phản hồi về N02. B chốt bản ghi nhận một phía theo đúng quyền. Ngày tiếp theo B nhận bổ sung N02 có chứng cứ. N01 và N02 thuộc VD-088 có COD dự kiến toàn vận đơn `900.000 đồng`.

Ở một lần giao sau đó, `LG-01` có bằng chứng hợp lệ chỉ cho N01, được duyệt giao một phần và thu `300.000 đồng`. Bảng kê ghi thực thu `300.000 đồng`, có chứng từ bàn giao tiền `250.000 đồng`, chưa có khoản điều chỉnh được duyệt. Không có bằng chứng giao N02 cho người nhận cuối.

**Yêu cầu đầu ra:** Viết đúng 5 tiêu chí Given–When–Then, lần lượt kiểm chứng: phản hồi một phần; điều kiện giữ/xuất N03; nhận bổ sung N02 không sửa lịch sử; phạm vi kết quả giao LG-01; đối soát COD riêng. Trong tiêu chí COD, tính khoản cần làm rõ và nêu điều không được suy ra từ COD dự kiến `900.000 đồng`.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1:** Khớp `{P01, P02}` = 2 kiện; thiếu `{P03}` = 1; thừa `{P04}` = 1. Hai kiểm tra là `3 kỳ vọng = 2 khớp + 1 thiếu` và `3 thực nhận = 2 khớp + 1 thừa`. Có thể ghi: “Tại mốc kết thúc dỡ, điểm nhận giữ P01, P02, P04; chưa ghi nhận tiếp nhận P03; P04 là kiện ngoài bảng kê đang đối chiếu.” Hai tổng bằng nhau không chứng minh danh tính khớp, nên vẫn phải mở hai dòng vấn đề.

2. **Bài 2:** (a) Khớp X01/X02, thiếu tạm X03/X04, thừa tạm X05 theo dữ liệu đã định danh. (b) Một đơn vị chưa rõ mã có thể làm thay đổi tập so sánh; thiết bị chưa đồng bộ có thể còn chứng cứ. Vì vậy báo cáo riêng 3 kiện có mã đã xác minh và 1 đơn vị vật lý chờ định danh, không tuyên bố đã đối chiếu đầy đủ mọi hàng. (c) X02 khớp danh tính nhưng vẫn có vấn đề bao bì cần dòng ghi nhận và ảnh gắn đúng kiện. (d) Không được ghi xác nhận của hai bên khi A chưa phản hồi; chỉ ghi quan sát tạm thời của B, chưa kết luận mất hàng hay trách nhiệm bồi thường. Mỗi kết luận phải phản ánh đúng mức bằng chứng đang có.

3. **Bài 3:** Giữ nguyên bản 1 và người chốt lúc 10:02. Tạo bản điều chỉnh liên kết bản 1, nêu E31 được kiểm chứng sau chốt và xác nhận lại phần thay đổi theo quy trình. Sau bổ sung chứng cứ, tập nhận đã xác minh là `{M01, M02, M03}`: kỳ vọng 3, khớp 3, thiếu 0, thừa 0. Bản mới làm rõ M03 thực tế được nhận 09:58 nhưng thông tin chưa được xác minh trong bản 1; đây không phải nhận bổ sung vật lý sau 10:02. E31 gửi lại không tăng số nhận; D22 chỉ bổ sung bằng chứng trình tự dỡ trước nhập, không kéo M02 từ đã nhập về đang dỡ. Giữ mã sự kiện, loại thao tác, kiện, phiên dỡ, giờ thao tác, giờ máy chủ nhận, người/thiết bị, căn cứ xác minh, phiên bản cũ/mới và lý do điều chỉnh. Nhờ vậy không sửa thời gian nghiệp vụ để che thời gian dữ liệu đến muộn.

4. **Bài 4:** Một bộ 5 tiêu chí đạt yêu cầu là:

   | # | Given — Cho trước | When — Khi | Then — Thì và lý do |
   |---|---|---|---|
   | 1 | Bản đầu có N02 thiếu, N03 thừa; A chỉ đồng ý N03 ngoài bảng kê | Tổng hợp phản hồi | Chỉ dòng N03 mang nội dung A đã đồng ý; N02 chưa phản hồi. Không ghi “hai bên xác nhận toàn bộ”, vì phản hồi không bao phủ N02 |
   | 2 | N03 đã nhận vật lý, giữ riêng và chưa xác minh điểm đến/quyền điều chuyển | Người dùng chốt hồ sơ hoặc yêu cầu xuất | Chốt không tự cấp quyền xuất; N03 còn do B giữ, cần căn cứ và người có quyền cho phép trước khi điều chuyển |
   | 3 | N02 thiếu ở mốc ngày đầu, có chứng cứ B nhận vào ngày tiếp theo | Ghi nhận nhận bổ sung | Liên kết lần nhận mới và điều chỉnh với dòng thiếu; giữ mốc thiếu ban đầu và mốc nhận mới, không ghi lùi ngày |
   | 4 | LG-01 chỉ có bằng chứng giao N01 và đã được duyệt giao một phần | Cập nhật kết quả giao | Chỉ xác nhận phần giao của N01 trong LG-01; N02 không thành đã giao, dù B đã nhận bổ sung, vì nhận tại kho không thay bằng chứng giao cuối |
   | 5 | Được duyệt thu 300.000, thực thu 300.000, chứng từ bàn giao 250.000 đồng | Đối soát tiền | Hồ sơ COD riêng theo dõi `300.000 - 250.000 = 50.000 đồng` chưa có chứng từ bàn giao. Không tự coi là mất tiền, không lấy `900.000 - 250.000` thành thiếu tiền và không chia đều COD cho hai kiện, vì số dự kiến toàn vận đơn không phải số đã thu của LG-01 |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải ghi cả phiên bản bảng kê lẫn phiên dỡ trong một xác nhận chênh lệch?
2. Một kiện đã khớp danh tính có nhất thiết đủ điều kiện đưa vào luồng xuất tiếp không? Vì sao?
3. “Gửi lại cùng mã sự kiện” khác gì “hai vật thể cùng mã kiện” về cách xác minh và đếm hàng?
4. Điểm gửi đồng ý giá trị cân có đồng nghĩa đã đồng ý nguyên nhân hoặc bồi thường không?
5. Hồ sơ đã chốt nhưng còn một dòng đang tìm hàng có mâu thuẫn không? Cần thể hiện thế nào?
6. Bằng chứng giao hàng cho một kiện và bảng kê bàn giao tiền trả lời hai câu hỏi khác nhau nào? Vì sao không dùng riêng bằng chứng giao để kết luận đã bàn giao COD đủ?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Câu 1:** Phiên bản bảng kê xác định danh sách kỳ vọng đã dùng; phiên dỡ xác định quan sát thực nhận. Thiếu một trong hai thì dễ so dữ liệu của các lần bàn giao khác nhau hoặc không tái hiện được kết quả sau khi bảng kê đổi.
2. **Câu 2:** Không. Khớp mã chỉ chứng minh kiện có trong cả E và A; kiện vẫn có thể rách, lệch số đo hoặc bị giữ để kiểm tra. Quyền xuất tiếp phải dựa thêm vào tình trạng, quyết định xử lý và điều kiện của kho.
3. **Câu 3:** Gửi lại cùng sự kiện là lặp truyền dữ liệu, không có lần nhận mới nên không tăng số lượng. Hai vật thể cùng mã là nghi vấn định danh vật lý; cần giữ riêng và kiểm chứng nhãn, không được gom một cách máy móc rồi làm mất dấu vật thể thứ hai.
4. **Câu 4:** Không. Hai bên có thể đồng ý số đo nhưng còn bất đồng phương pháp, nguyên nhân hoặc trách nhiệm. Phải lưu nội dung đồng ý cụ thể, còn quyết định bồi thường theo phạm vi và thẩm quyền riêng.
5. **Câu 5:** Không mâu thuẫn nếu “chốt” chỉ khóa bản ghi nhận tại một mốc. Trạng thái hồ sơ và tiến độ xử lý từng dòng phải tách riêng; dòng đang tìm vẫn có đầu mối, hành động tiếp theo và bằng chứng hoàn tất cần bổ sung.
6. **Câu 6:** Bằng chứng giao xác định phần hàng đã giao trong đúng lần giao; bảng kê và chứng từ tiền xác định số đã thu, ai đang giữ và số đã bàn giao. Có giao không chứng minh tiền đã chuyển đủ, nên phải đối chiếu thêm nghĩa vụ thu được duyệt và chứng từ bàn giao tiền.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ chỉ rõ chuyến, chặng/lần bàn giao, hai điểm, phiên dỡ và cấp đơn vị so sánh; kiện của điểm dỡ khác không lọt vào E.
- [ ] Có mã và phiên bản bảng kê làm căn cứ; mở lại bản chốt vẫn tái hiện được danh sách cũ sau khi bảng kê hiện tại thay đổi.
- [ ] Kết quả khớp/thiếu/thừa xác định theo mã đã xác minh và thỏa hai phương trình số lượng; số dòng vấn đề được báo riêng với số kiện ảnh hưởng.
- [ ] Hàng chưa định danh và thiết bị chưa đối soát được hiển thị riêng; bản tạm không bị trình bày như kết quả kiểm đếm đầy đủ.
- [ ] Kiểm thử gửi lại sự kiện không tăng số nhận; tình huống hai vật thể cùng mã được đưa vào xác minh thay vì tự gộp.
- [ ] Mỗi dòng có kỳ vọng, thực tế, bằng chứng gắn đúng kiện/phiên dỡ, người xác minh, nơi giữ nếu biết và việc tiếp theo; không tự gán nơi giữ cho kiện thiếu.
- [ ] Phản hồi bám đúng phiên bản, mã dòng và nội dung đồng ý; kiểm thử không phản hồi/quá hạn không sinh xác nhận thay bên gửi.
- [ ] Dữ liệu đến muộn hoặc sai thứ tự không ghi đè bản chốt hay tự lùi trạng thái; bản điều chỉnh có liên kết, lý do và xác nhận lại phần đổi.
- [ ] Nhận bổ sung một kiện giữ nguyên lịch sử và không cập nhật toàn vận đơn, lần giao hoặc kết quả giao cuối thiếu bằng chứng.
- [ ] Chốt hồ sơ không tự đóng nhiệm vụ tìm hàng hoặc giải phóng hàng tạm giữ; quyền xem bằng chứng và quyền quyết định xử lý phù hợp vai trò.
- [ ] Nếu liên quan COD, số phải thu đã duyệt, thực thu và tiền đã bàn giao được đối chiếu riêng bằng chứng từ; không phân bổ tiền theo số kiện khi chưa có quy tắc.

## Ghi nhớ

Điểm cốt lõi của nghiệp vụ là giữ được một chuỗi giải thích nhất quán: **căn cứ bàn giao → thực nhận đã xác minh → từng chênh lệch → phản hồi đúng phạm vi → xử lý và điều chỉnh có lịch sử**. Tổng số giúp kiểm tra, nhưng danh tính kiện, bằng chứng và phạm vi xác nhận mới quyết định hồ sơ có dùng được trong vận hành hay không.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy vết về đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ để thiết kế liên kết bằng chứng xuất/nhận; sự kiện vẫn cần được diễn giải theo đúng lần bàn giao.
2. [GS1 — GS1 Logistic Label Guideline, tra cứu tại danh mục tiêu chuẩn](https://www.gs1.org/standards): Tham khảo nhận diện đơn vị logistics và SSCC trên nhãn để phân biệt đơn vị bao/chứa với kiện bên trong; chỉ áp dụng cách mã hóa phù hợp mô hình của doanh nghiệp.
3. [UNECE / UN/CEFACT — UN/EDIFACT, thông điệp RECADV (Receiving advice message)](https://unece.org/trade/uncefact): Tra cứu thông điệp thông báo tiếp nhận và các nội dung sai khác khi nhận hàng, làm cơ sở đối chiếu trường thông tin giữa bên gửi và bên nhận.

Các nguồn dùng để đối chiếu cấu trúc dữ liệu và nhận diện, không mặc định quy định thời hạn phản hồi, ngưỡng khối lượng, quyền chốt hay trách nhiệm bồi thường của tình huống đào tạo.
