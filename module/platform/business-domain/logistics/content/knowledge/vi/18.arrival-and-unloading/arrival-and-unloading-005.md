# Xử lý thiếu bao, thiếu kiện và kiện không có trong bảng kê

> **Trọng tâm bài học:** Đối soát bao và kiện theo đúng chặng, phiên bản bảng kê và bằng chứng nhận, rồi theo dõi từng ngoại lệ đến khi có kết luận. **Nguyên tắc cốt lõi:** Hiện diện vật lý không đồng nghĩa được phép khai thác; không bù kiện ngoài bảng kê cho kiện thiếu, không đếm chồng bao–kiện và không xóa lịch sử để làm khớp số liệu.

## Mục tiêu học tập

- Phân biệt thiếu bao, thiếu kiện và kiện ngoài bảng kê theo phạm vi bàn giao cụ thể.
- Tính số kiện khớp, chưa nhận và ngoài bảng kê bằng tập mã định danh, không cộng chồng với số bao.
- Thiết kế luồng giữ hàng, xác minh và nhận bổ sung có người phụ trách, bằng chứng và điều kiện đóng ngoại lệ.
- Kiểm chứng quy tắc nhận khi quét trùng, bản tin đến sai thứ tự hoặc thiết bị chưa đồng bộ.
- Viết tiêu chí nghiệm thu tách trạng thái nhận chuyến, quyền khai thác hàng và nghĩa vụ thu hộ khi có giao một phần.

Khi nhận một chuyến trung chuyển, câu hỏi không chỉ là “xe đã đến chưa?” mà còn là “đơn vị nhận đã thực sự nhận những bao, kiện nào, so với cam kết bàn giao nào?”. Một xe có thể đã dỡ xong nhưng vẫn còn bao chưa tìm thấy, một bao có thể đã nhận nhưng chưa kiểm đếm nội dung, và một kiện có mặt tại kho có thể chưa có căn cứ để nhập vào luồng khai thác của kho đó.

Bài này tập trung vào cách phân tích nghiệp vụ ngoại lệ tại điểm nhận chuyến: xác lập số phải nhận, ghi nhận số thực nhận, phân loại chênh lệch và theo dõi việc xử lý đến khi có kết luận. Mục tiêu là không làm mất dấu hàng hóa, không biến thao tác quét thành bằng chứng nhận hàng không có thật và không đóng chuyến bằng cách làm cho số liệu “khớp” một cách hình thức.

## 1. Xác định đúng đối tượng đang thiếu hoặc thừa

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không phải một đối tượng

| Đối tượng | Ý nghĩa trong tình huống nhận chuyến | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách hàng; có thể được thực hiện bằng nhiều kiện | Thiếu một kiện không đồng nghĩa toàn bộ đơn hàng đã mất |
| Kiện hàng | Đơn vị hàng vật lý được nhận diện để vận chuyển và kiểm đếm | Một lần quét không nhất thiết là một kiện mới |
| Vận đơn | Hồ sơ/chứng từ vận chuyển; quan hệ với kiện phụ thuộc mô hình của doanh nghiệp | Không mặc định một vận đơn luôn có đúng một kiện |
| Bao hoặc lồng chứa | Đơn vị gom nhiều kiện để vận chuyển; bài này dùng “bao” để gọi ngắn gọn | Đã nhận bao không có nghĩa đã kiểm đếm từng kiện bên trong |
| Chuyến | Một lượt vận chuyển có điểm đi, điểm đến và các chặng/bàn giao xác định | Xe đã đến không có nghĩa đã hoàn tất đối soát hàng |
| Lần giao | Một nỗ lực giao cho người nhận cuối, có kết quả và bằng chứng riêng | Không tạo lần giao thất bại chỉ vì kiện chưa đến kho đích |

Nếu mô hình vận đơn nhiều kiện được sử dụng, phải có mã kiện hoặc số thứ tự kiện dưới vận đơn. Quét cùng mã vận đơn cho hai thùng không đủ để hệ thống biết đó là hai kiện hợp lệ hay một lần quét trùng.

### 1.2. Ba loại ngoại lệ cần tách riêng

**Thiếu bao:** Bao có trong danh sách phải bàn giao của chặng nhận nhưng chưa có bằng chứng nhận vật lý hợp lệ tại điểm nhận. Các kiện thuộc bao đó có thể được biểu diễn là “chưa nhận theo bao”, nhưng không vì thế phát sinh thêm một lô thiếu độc lập ngoài chính các kiện này.

**Thiếu kiện:** Kiện có trong tập phải nhận nhưng chưa được nhận theo phương thức được chấp nhận. Có thể thiếu kiện rời, thiếu kiện sau khi mở bao kiểm đếm hoặc thiếu các kiện nằm trong bao chưa đến. Phải giữ rõ nguyên nhân và mức độ xác minh.

**Kiện không có trong bảng kê:** Kiện đang có mặt vật lý nhưng không thuộc tập dự kiến của bảng kê/chặng đang đối soát. Nó có thể đi nhầm chuyến, thuộc bảng kê bổ sung chưa đồng bộ, được gán sai chặng, bị sai nhãn hoặc chưa xác định được hồ sơ. “Không có trong bảng kê” chưa phải kết luận hàng vô chủ hay cho phép giao tiếp.

“Thiếu” và “thừa” ở đây là kết quả so sánh với một phạm vi cụ thể, không phải kết luận trách nhiệm hay bồi thường. Không bù trừ một kiện không có trong bảng kê cho một kiện bị thiếu chỉ vì tổng số lượng sau bù bằng nhau.

## 2. Chốt căn cứ đối soát trước khi kết luận chênh lệch

### 2.1. Bảng kê phải gắn với chặng, điểm nhận và phiên bản

Bảng kê dùng đối soát cần xác định được:

- Mã chuyến, mã chặng/bàn giao, điểm gửi và điểm nhận.
- Mã bảng kê, phiên bản đã phát hành hoặc đã chốt cho chặng đó.
- Danh sách bao, kiện rời và thành viên của từng bao tại thời điểm có hiệu lực.
- Dấu hiệu bàn giao tại nguồn: quét xuất, đóng bao, mã niêm phong, xác nhận giao cho đơn vị vận chuyển, nếu quy trình có sử dụng.
- Các điều chỉnh được phê duyệt, người phê duyệt và quan hệ với phiên bản trước.

Danh sách kế hoạch xếp xe khác danh sách đã phát hành để bàn giao. Nếu nguồn mới chỉ lập kế hoạch nhưng chưa xác nhận xuất, đơn vị nhận vẫn phải ghi nhận lệch so với kế hoạch khi cần, đồng thời thể hiện “chưa đủ bằng chứng xuất tại nguồn”; không mặc nhiên quy thành thất lạc trên đường.

Với chuyến nhiều điểm dỡ, chỉ lấy phần hàng phải bàn giao tại điểm nhận hiện tại. Một bao còn trên xe để đi điểm sau không phải bao thiếu của điểm đang dỡ. Ngược lại, một kiện cần dỡ tại đây nhưng đi tiếp do bỏ sót vẫn là chênh lệch cần theo dõi.

### 2.2. Không sửa lịch sử để xóa chênh lệch

Khi điểm gửi bổ sung chứng từ sau lúc xe đến, cần phân biệt:

1. **Dữ liệu đến muộn:** Bản bổ sung đã được phê duyệt trước đó nhưng hệ thống nhận chưa đồng bộ.
2. **Điều chỉnh mới:** Quyết định thay đổi được đưa ra sau khi phát hiện chênh lệch.
3. **Gán nhầm phạm vi:** Nhân viên đang mở sai chuyến, sai chặng hoặc sai điểm nhận.

Cả ba trường hợp có cách xử lý khác nhau. Hệ thống phải lưu bảng kê gốc, bảng kê/điều chỉnh bổ sung, thời điểm nhận dữ liệu và kết quả tính lại. Không được tự thêm kiện lạ vào bảng kê gốc hoặc xóa kiện thiếu chỉ để đóng chuyến.

### 2.3. Phương thức nhận bao quyết định mức độ xác nhận kiện

Có hai phương thức nghiệp vụ thường gặp; doanh nghiệp phải chọn và quy định rõ phạm vi áp dụng:

- **Nhận theo bao niêm phong:** Xác nhận mã bao, niêm phong và tình trạng bên ngoài. Nội dung được theo dõi theo quan hệ đóng bao có hiệu lực; không tuyên bố đã quét kiểm đếm từng kiện. Có thể cho phép vận hành tiếp theo bao nếu quy trình chấp nhận hình thức này.
- **Mở bao nhận từng kiện:** Đối chiếu danh sách thành viên với các kiện thực tế quét nhận. Chỉ sau bước kiểm đếm này mới kết luận thiếu nội dung của bao theo kết quả kiểm đếm.

BA cần tách “nhận theo bao” khỏi “đã xác minh từng kiện” trong dữ liệu và báo cáo. Nếu niêm phong bất thường, mã bao không khớp hoặc quy trình yêu cầu kiểm đếm, phải đưa bao vào luồng kiểm tra thích hợp thay vì tự động xác nhận toàn bộ kiện bên trong.

## 3. Đếm đúng và không đếm chồng

Gọi:

- `E`: tập mã kiện phải nhận theo bảng kê hiệu lực của chặng.
- `R`: tập mã kiện có bằng chứng nhận hợp lệ theo phương thức đang áp dụng.
- `U`: tập mã kiện đã quan sát có mặt vật lý nhưng chưa xác minh được danh tính hoặc tư cách nhận.

Khi các kiện đã được nhận diện chắc chắn:

```text
Kiện khớp bảng kê        = E ∩ R
Kiện phải nhận chưa nhận = E \ R
Kiện nhận ngoài bảng kê  = R \ E
```

Trong kiểm đếm từng kiện, `R` chỉ chứa các kiện đã có sự kiện nhận được chấp nhận. Trong nhận theo bao, nếu hệ thống quy đổi thành viên vào `R`, phải gắn nguồn xác nhận là `NHẬN_THEO_BAO` và vẫn tách khỏi số kiện đã quét riêng. Không cộng thêm số kiện được suy ra từ bao một lần nữa khi chúng được quét tại công đoạn mở bao sau đó.

`U` không tự động được đưa vào số kiện khớp hoặc dùng để giảm số thiếu. Kiện không đọc được mã vẫn cần mã ghi nhận tạm và vị trí lưu để tránh biến mất khỏi kiểm soát. Khi xác minh xong, liên kết mã tạm với mã chính và loại bỏ việc đếm hai bản ghi như hai kiện vật lý.

Chỉ tiêu `R \ E` không thay cho danh sách ngoài bảng kê **quan sát được**: một kiện đã đọc được mã nhưng còn chờ xác minh tư cách nhận có thể vẫn ở `U`. Báo cáo phải phân biệt hàng chỉ mới quan sát/giữ chờ với hàng đã được chấp nhận nhận giữ ngoài bảng kê theo quy trình; cả hai đều không làm tăng số kiện khớp nếu không thuộc `E`.

Ở cấp bao, dùng tập bao phải nhận và tập bao nhận thực tế để tính chênh lệch riêng. Không cộng “1 bao thiếu” với “2 kiện thuộc bao thiếu” thành “3 đơn vị hàng thiếu”. Nếu báo cáo cần quy đổi, phải công bố đơn vị: số bao thiếu, số kiện bị ảnh hưởng, số kiện đã kiểm đếm và số kiện chưa xác minh.

### Ví dụ kiểm đếm

Đây là dữ liệu giả định cho bài học. Chuyến `C-072`, chặng `HUB-A → HUB-B`, có bảng kê đã phát hành `BK-072-v1`:

| Đơn vị bàn giao | Thành phần phải nhận |
|---|---|
| Bao `B-01` | `K-01`, `K-02`, `K-03` |
| Bao `B-02` | `K-04`, `K-05` |
| Kiện rời | `K-06` |

Điểm nhận áp dụng kiểm đếm từng kiện. Khi kết thúc lượt dỡ đầu tiên:

- Bao `B-01` có mặt, được ghi nhận tình trạng niêm phong và mở kiểm đếm; chỉ thấy `K-01`, `K-02`.
- Chưa tìm thấy bao `B-02`.
- Nhận được kiện rời `K-06`.
- Phát hiện thêm `K-07`, không có trong bảng kê này. Danh tính kiện đã đọc được nhưng chưa có căn cứ đưa vào chặng.

Kết quả đúng:

| Chỉ tiêu | Kết quả | Diễn giải |
|---|---:|---|
| Bao phải nhận | 2 | `B-01`, `B-02` |
| Bao thực nhận | 1 | `B-01` |
| Bao thiếu | 1 | `B-02` |
| Kiện phải nhận | 6 | `K-01` đến `K-06` |
| Kiện khớp đã kiểm đếm | 3 | `K-01`, `K-02`, `K-06` |
| Kiện phải nhận chưa nhận | 3 | `K-03`, `K-04`, `K-05` |
| Trong đó thiếu sau mở bao | 1 | `K-03` |
| Trong đó chưa nhận do thiếu bao | 2 | `K-04`, `K-05`; liên kết vụ thiếu `B-02` |
| Kiện ngoài bảng kê quan sát được | 1 | `K-07`; giữ tại khu chờ xác minh |

Có bốn kiện vật lý đã quan sát, nhưng chỉ ba kiện khớp. Không báo “thiếu hai kiện” bằng phép lấy sáu trừ bốn. Cũng không báo bốn đơn vị thiếu bằng cách cộng một bao và ba kiện.

## 4. Luồng xử lý tại sàn dỡ tải

```mermaid
flowchart TD
    A["Mở phiên theo chuyến, chặng và bảng kê hiệu lực"] --> B["Ghi nhận bao, niêm phong và quét kiện"]
    B --> C{"Kết quả kiểm tra lượt quét?"}
    C -->|"Khớp và hợp lệ"| D["Ghi một hiệu lực nhận"]
    C -->|"Trùng cùng lần nhận"| E["Lưu dấu vết, không tăng số lượng"]
    C -->|"Ngoài bảng kê hoặc chưa rõ mã"| F["Giữ tại vị trí kiểm soát và mở ngoại lệ"]
    D --> G["Kết thúc lượt dỡ, đối soát theo đơn vị đếm"]
    E --> G
    F --> G
    G --> H{"Đã đủ dữ liệu đồng bộ và kiểm tra?"}
    H -->|"Chưa"| I["Giữ số liệu tạm, xử lý thiết bị còn dữ liệu"]
    I --> G
    H -->|"Đủ"| J["Chốt nhận đủ hoặc chốt có ngoại lệ"]
    J --> K["Xác minh, nhận bổ sung hoặc quyết định điều chuyển"]
    K --> L["Đóng từng ngoại lệ bằng bằng chứng được duyệt"]
```

Nhánh ghi nhận hợp lệ không bỏ qua kiểm soát mất kết nối: lượt quét mới lưu trên thiết bị chỉ là chờ chấp nhận. Việc giải phóng xe là quyết định riêng, không phải đường tắt từ số liệu tạm sang kết luận đã nhận đủ.

### Bước 1: Mở phiên nhận và ghi nhận điều kiện bàn giao

Nhân viên nhận chọn đúng chuyến/chặng, kiểm tra bảng kê hiệu lực và ghi nhận xe, cửa dỡ, thời điểm bắt đầu, nhân sự giao nhận. Ghi mã niêm phong và tình trạng quan sát được theo quy trình. Bất thường cần bằng chứng thì chụp ảnh hoặc lập biên bản trước khi thay đổi hiện trạng trong khả năng vận hành cho phép.

Không dùng một ô ghi chú tự do làm nơi duy nhất lưu “thiếu bao”. Mỗi chênh lệch phải có đối tượng, loại lệch, phiên nhận và trạng thái xử lý có thể truy vấn.

### Bước 2: Quét và phân loại kết quả ngay khi dỡ

Mỗi lượt quét cần được phân vào một trong các kết quả:

- Khớp đơn vị phải nhận, được chấp nhận.
- Đã nhận trước đó trong cùng ngữ cảnh, trả kết quả quét trùng.
- Mã hợp lệ nhưng ngoài bảng kê/phạm vi, mở hoặc liên kết hồ sơ chênh lệch.
- Mã không đọc được, không tồn tại hoặc chưa xác định được đối tượng, ghi nhận tạm.
- Không thể quyết định do thiếu dữ liệu hay mất kết nối, giữ trạng thái chờ xác minh.

Đối với kiện ngoài bảng kê, hệ thống ghi nhận **đang giữ vật lý tại điểm nhận** nhưng chưa cấp quyền chia chọn, giao tiếp hoặc hoàn về. Một số quy trình có thể cho phép xử lý sau xác minh; quyền đó phải gắn với quyết định có thẩm quyền, không tự có từ việc quét mã.

### Bước 3: Kết thúc lượt dỡ và lập danh sách chênh lệch sơ bộ

Tìm lại trên xe, kiểm tra khu dỡ, bao tương cận, khu chờ và các điểm nhận liên quan theo phạm vi được phân công. Mục tiêu là loại trừ bỏ sót thao tác trước khi kết luận thiếu. Nhật ký tìm kiếm ghi nơi đã kiểm tra, người kiểm tra và kết quả; không đánh dấu “đã tìm” nếu chưa thực hiện.

Khi còn thiết bị chưa gửi dữ liệu, danh sách phải thể hiện số liệu tạm thời. “Chưa thấy trong hệ thống” có thể là chưa dỡ, chưa quét hoặc đã quét nhưng chưa đồng bộ; ba tình huống này không được gộp thành mất hàng.

### Bước 4: Xác minh và phân công xử lý

Mỗi hồ sơ chênh lệch cần người phụ trách, thời hạn phản hồi theo quy trình nội bộ, bên cần cung cấp bằng chứng và hành động tiếp theo. Hồ sơ thiếu bao liên kết các kiện thành viên bị ảnh hưởng. Nếu phát hiện thiếu kiện riêng sau khi bao được tìm thấy, cập nhật kết quả kiểm đếm và mở/giữ vụ việc phù hợp, không nhân đôi số lượng.

Điểm nhận đối chiếu với điểm gửi hoặc điều phối: hàng có thực sự được xuất trên chuyến này không, có bảng kê bổ sung hay có chuyển tải được phê duyệt không. Người điều tra không được tự sửa dữ liệu nguồn thay cho bằng chứng.

### Bước 5: Quyết định luồng hàng và kết thúc theo phạm vi

Có thể cho hàng khớp tiếp tục khai thác để không giữ cả chuyến, trong khi hàng chênh lệch vẫn bị chặn theo đối tượng. Điều kiện này cần được thiết kế rõ: phần hàng nào được giải phóng, ai phê duyệt, số lượng được nhận và danh sách còn mở.

Tách ít nhất ba mốc:

1. Xe đã dỡ xong hoặc đã được giải phóng theo quy định.
2. Phiên nhận đã chốt số thực nhận và danh sách ngoại lệ.
3. Mọi chênh lệch đã có kết luận được phê duyệt.

Đạt mốc đầu hoặc mốc thứ hai không tự động đạt mốc thứ ba. Nếu quy trình cho “đóng nhận có ngoại lệ”, giao diện và báo cáo phải nói rõ như vậy, không hiện “khớp đủ”.

## 5. Quy tắc riêng cho từng loại chênh lệch

### 5.1. Thiếu bao

- Xác minh mã bao, chặng phải nhận, lần bàn giao gần nhất và thành viên tại thời điểm đóng bao.
- Giữ danh sách kiện bị ảnh hưởng dưới cùng hồ sơ thiếu bao; không tự đổi từng kiện sang “đã mất”.
- Nếu tìm thấy bao tại kho gửi, ghi vị trí thực tế và bằng chứng, xử lý vận chuyển tiếp bằng một lần bàn giao mới hoặc điều chỉnh được phép. Không tạo sự kiện nhận tại kho đích khi bao còn ở nguồn.
- Nếu bao ở một điểm nhận khác, liên kết hồ sơ hai đầu và quyết định điều chuyển; mỗi chặng điều chuyển vẫn cần bằng chứng bàn giao.
- Nếu tìm thấy bao tại điểm nhận hiện tại, quét nhận ở thời điểm thực tế, cập nhật tình trạng và kiểm đếm theo quy trình. Vụ thiếu bao có thể được giải quyết nhưng một vụ thiếu nội dung mới vẫn có thể còn mở.

Một bao có mã trùng trên hai vật thể cần được xử lý như xung đột nhận diện, không coi vật thể thứ hai là “quét trùng” rồi bỏ qua. Chống trùng sự kiện không thay thế việc kiểm tra hàng vật lý.

### 5.2. Thiếu kiện sau mở bao hoặc thiếu kiện rời

Với kiện thiếu sau mở bao, bằng chứng hữu ích gồm danh sách đóng bao, mã niêm phong nguồn và đích, tình trạng bao khi nhận, thời điểm mở và kết quả kiểm đếm. Với kiện rời, đối chiếu lần quét xuất, vị trí xếp và các lần bàn giao liên quan nếu có.

Các kết luận khác nhau phải được mã hóa riêng, chẳng hạn:

- Đã tìm thấy và nhận bổ sung.
- Xuất nhầm chuyến/điểm nhận, đang điều chuyển.
- Sai dữ liệu đóng bao hoặc bảng kê, đã có điều chỉnh được phê duyệt.
- Chưa xác định được vị trí, tiếp tục điều tra.
- Đã có kết luận mất theo quy trình có thẩm quyền.

Không để một nút “đóng lỗi” dùng chung cho cả việc đã tìm thấy hàng và việc chấp nhận một tổn thất. Hai kết quả có tác động vận hành, chăm sóc khách hàng và tài chính khác nhau.

### 5.3. Kiện không có trong bảng kê

Trước hết lưu mã kiện, ảnh nhãn nếu cần, vị trí giữ, chuyến được quan sát khi dỡ và người tiếp nhận. Nếu kiện có hồ sơ hợp lệ, chỉ dùng thông tin cần thiết để đối chiếu; không mặc định được phép sửa địa chỉ, người nhận hay số tiền COD.

| Nguyên nhân xác minh | Hướng xử lý | Bằng chứng kết thúc ngoại lệ |
|---|---|---|
| Chọn nhầm phiên nhận | Chuyển liên kết đến đúng phiên theo quyền, giữ dấu vết quét ban đầu | Xác định phiên/chặng đúng và ghi nhận nhận hợp lệ |
| Có bảng kê bổ sung chưa đồng bộ | Đồng bộ hoặc tiếp nhận bản có hiệu lực, tính lại chênh lệch | Phiên bản, người duyệt, thời điểm hiệu lực; không chỉ có lời xác nhận |
| Hàng đi nhầm điểm/chuyến | Giữ có kiểm soát, điều phối chặng tiếp theo | Quyết định điều chuyển và bằng chứng bàn giao mới |
| Sai hoặc hỏng nhãn | Xác minh danh tính, gắn lại nhãn theo quyền | Liên kết mã tạm, mã cũ và mã chính; tránh tạo thêm kiện |
| Chưa tìm được hồ sơ | Tiếp tục khu chờ xác minh, phân công truy vết | Kết luận có căn cứ hoặc chuyển xử lý theo quy trình được duyệt |

Một kiện ngoài bảng kê được nhận giữ không nhất thiết được “nhận vào chuyến” đang mở. Hệ thống cần hỗ trợ việc ghi nhận vị trí và trách nhiệm giữ hàng mà không làm sai bảng kê của chuyến.

## 6. Trạng thái, sự kiện và trách nhiệm bàn giao

### 6.1. Không ép toàn bộ nghiệp vụ vào một trường trạng thái

Nên phân biệt các chiều thông tin:

| Chiều | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Tiến độ phiên nhận | Đang dỡ, chờ đồng bộ, đã chốt có ngoại lệ | Công việc nhận chuyến đến đâu? |
| Hiện diện/vị trí kiện | Chưa xác định, đang giữ tại HUB-B, đã bàn giao tiếp | Hàng đang ở đâu theo bằng chứng mới nhất? |
| Căn cứ nhận | Quét kiện, nhận theo bao, ghi nhận tạm | Mức độ xác minh là gì? |
| Chênh lệch | Thiếu, ngoài bảng kê, đã giải quyết | So với phạm vi nào thì lệch? |
| Xử lý vụ việc | Mới mở, đang xác minh, chờ phê duyệt, đã kết luận | Ai phải làm gì tiếp theo? |

Một kiện có thể vừa “đang giữ tại HUB-B” vừa “ngoài bảng kê, chờ quyết định điều chuyển”. Nếu chỉ có trạng thái “đã nhập kho”, hệ thống có thể vô tình cho kiện đi giao dù chưa được phép.

### 6.2. Một số quy tắc chuyển trạng thái cần làm rõ

- Chỉ sự kiện nhận đã qua kiểm tra ngữ cảnh mới làm tăng số thực nhận hợp lệ.
- Kết thúc lượt dỡ có thể tạo chênh lệch sơ bộ; xác nhận thiếu cần đạt điều kiện đồng bộ và kiểm tra theo quy trình.
- Phát hiện chênh lệch không tự động chuyển trách nhiệm mất hàng cho lái xe hoặc điểm gửi.
- Kiện tìm thấy sau khi chốt nhận phải có sự kiện bổ sung và cách cập nhật/mở lại vụ việc. Không lùi thời gian để làm như đã nhận đủ từ đầu.
- Đóng vụ việc do nhận bổ sung cần tham chiếu sự kiện nhận bổ sung; đóng do chỉnh bảng kê cần tham chiếu quyết định điều chỉnh.
- Sự kiện điều chỉnh không được xóa sự kiện quét gốc. Khi nhập nhầm, giữ vết hủy hiệu lực hoặc đảo giao dịch với lý do và người duyệt.

Bên đang giữ hàng vật lý, bên phụ trách điều tra và bên chịu trách nhiệm tổn thất là ba vai trò khác nhau. Kho đích có thể giữ một kiện đi nhầm trong lúc điều phối chủ trì xác minh. Trách nhiệm tổn thất chỉ được kết luận qua quy trình và bằng chứng áp dụng, không từ một phép trừ số lượng.

### 6.3. Dữ liệu tối thiểu của một sự kiện nhận

Ví dụ dưới đây mô tả một sự kiện nghiệp vụ, không phải giao diện tích hợp bắt buộc:

```json
{
  "event_id": "RCV-B-000147",
  "event_type": "PARCEL_OBSERVED_AT_UNLOAD",
  "trip_id": "C-072",
  "leg_id": "HUB-A-HUB-B",
  "receiving_session_id": "RS-072-B",
  "manifest_id": "BK-072",
  "manifest_version_seen": 1,
  "parcel_id": "K-07",
  "container_id": null,
  "location_id": "HUB-B/HOLD-02",
  "occurred_at": "2026-04-12T08:15:00+07:00",
  "received_at": "2026-04-12T08:17:00+07:00",
  "operator_id": "NV-08",
  "device_id": "SCN-03",
  "result": "UNMANIFESTED_HOLD",
  "exception_id": "EX-072-03"
}
```

Trong ví dụ, `K-07` đã được quan sát và giữ ở khu chờ, chưa được xác nhận là kiện hợp lệ của bảng kê. Cần thêm trường tham chiếu bằng chứng, phương thức nhận hoặc quyền phê duyệt khi tình huống yêu cầu. Thời điểm phát sinh và thời điểm máy chủ nhận khác nhau giúp giải thích dữ liệu đến muộn; thứ tự đến máy chủ không tự quyết định thứ tự bàn giao thực tế.

## 7. Quét trùng, sai thứ tự và mất kết nối

### 7.1. Quét trùng có hai cấp kiểm tra

**Trùng kỹ thuật:** Cùng `event_id` được gửi lại do thiết bị thử lại. Kết quả phải có tính lặp an toàn: trả lại kết quả đã xử lý, không tăng số lượng, không mở vụ việc mới.

**Lặp thao tác:** Hai nhân viên hoặc hai thiết bị quét cùng kiện bằng hai sự kiện khác nhau. Hệ thống đối chiếu kiện, công đoạn, phiên nhận và lần bàn giao. Nếu cùng một lần nhận, chỉ ghi nhận một hiệu lực nhận, lưu lần quét lặp để truy vết. Nếu là bàn giao mới có thật, không được loại bỏ chỉ vì mã kiện đã từng được quét ở quá khứ.

Nếu hai người đồng thời quét một kiện ngoài bảng kê, quy tắc đồng thời phải ngăn việc sinh hai hồ sơ chênh lệch độc lập cho cùng đối tượng và ngữ cảnh. Hồ sơ phát sinh lặp nếu có cần được liên kết/hợp nhất có dấu vết.

### 7.2. Dữ liệu đến sai thứ tự

Ví dụ, sự kiện nhận ở HUB-B đã lên hệ thống nhưng sự kiện xuất ở HUB-A đến muộn. Không tự động kéo vị trí kiện quay về HUB-A khi nhận bản tin xuất. Lưu sự kiện muộn, đối chiếu chặng, quan hệ bàn giao, thời điểm nghiệp vụ và chất lượng đồng hồ thiết bị. Nếu có mâu thuẫn không thể phân giải tự động, đưa vào luồng xác minh thay vì chọn bản tin đến sau làm đúng.

Tương tự, sự kiện đồng bộ bảng kê bổ sung không được âm thầm xóa hồ sơ ngoài bảng kê. Có thể chuyển hồ sơ sang “đã giải quyết do bổ sung hợp lệ”, nhưng cần giữ bằng chứng vì sao lúc quét kiện bị chặn và lúc nào căn cứ nhận thay đổi.

### 7.3. Mất kết nối khi dỡ

Ứng dụng có thể lưu cục bộ các lượt quét theo chính sách vận hành. Khi đó cần:

- Hiển thị bản bảng kê đang dùng và số sự kiện chưa đồng bộ.
- Phân biệt “đã lưu trên thiết bị” với “đã được hệ thống chấp nhận”.
- Cấp mã sự kiện ổn định để gửi lại không gây đếm trùng.
- Lưu danh sách thiết bị/phiên còn dữ liệu chờ, hoặc quy trình xác nhận thay thế nếu có thiết bị lỗi.
- Khi kết nối lại, kiểm tra theo dữ liệu có hiệu lực, xử lý xung đột và thông báo kết quả cho người vận hành.

Không kết luận thiếu cuối cùng chỉ từ màn hình máy chủ trong lúc thiết bị nhận vẫn còn dữ liệu chưa gửi. Nếu buộc phải giải phóng xe, ghi nhận quyết định giải phóng riêng, phạm vi số liệu tạm và người phê duyệt. Trường hợp mất thiết bị hoặc không thể đồng bộ phải có cơ chế thu hồi dữ liệu/đối chiếu thay thế được kiểm soát, không mặc định “không gửi được” nghĩa là “không nhận”.

## 8. Chứng từ, bằng chứng và tiền thu hộ

### 8.1. Bộ bằng chứng gắn với từng lần bàn giao

Tùy quy trình, hồ sơ có thể gồm bảng kê hiệu lực, nhật ký quét, mã niêm phong, ảnh tình trạng hàng, biên bản kiểm đếm/chênh lệch, xác nhận giao nhận và lịch sử điều chuyển. Mỗi tài liệu cần liên kết đúng chuyến, chặng và đối tượng; một ảnh chụp chung không tự chứng minh đủ từng mã kiện.

Nếu một bên không xác nhận hoặc không có mặt, lưu rõ tình trạng đó và dùng quy trình xử lý tương ứng. Không giả lập chữ ký hay để một người xác nhận thay hai bên mà không thể hiện vai trò và căn cứ cho phép.

Bằng chứng giao hàng cho người nhận cuối (POD) không thay thế bằng chứng nhận chuyến tại kho. Nếu sau này POD cho thấy kiện đã được giao, đó là căn cứ truy vết bổ sung; không được âm thầm xóa khoảng đứt trong chuỗi bàn giao. Khi một vận đơn nhiều kiện chỉ giao được một phần, vẫn phải phân biệt các kiện đã giao và kiện đang thiếu, cùng lần giao và bằng chứng tương ứng.

### 8.2. Chênh lệch hàng không phải chênh lệch tiền

Một kiện thiếu có số COD dự kiến không có nghĩa tài xế hoặc kho đã thu số tiền đó. Chỉ lập/điều chỉnh khoản phải nộp COD dựa trên quy tắc thu tiền, kết quả giao, bằng chứng thanh toán và bảng kê tiền phù hợp.

Ví dụ giả định: một đơn có hai kiện, tổng COD dự kiến là 900.000 đồng, nhưng một kiện chưa đến kho đích. Không tự chia thành 450.000 đồng mỗi kiện, không tự giảm còn một nửa và không đánh dấu đã thu. Nếu doanh nghiệp cho giao một phần, cần có quy tắc được phê duyệt về phần hàng được giao, số tiền phải thu trong lần giao đó và số dư còn lại. Nếu không cho giao một phần, chặn luồng giao tương ứng nhưng vẫn giữ số thực nhận từng kiện tại kho.

Nếu kiện ngoài bảng kê xuất hiện kèm thông tin COD hoặc bảng kê tiền khác, lưu hai chênh lệch hàng/tiền có liên kết khi có căn cứ. Không sửa số tiền để làm khớp kiện, và không dùng tiền thừa để xóa một khoản hàng thiếu. Phân tích nhận chuyến phải bảo vệ được ranh giới giữa trách nhiệm giữ hàng và trách nhiệm giữ/nộp tiền.

## 9. Điều kiện nghiệm thu nghiệp vụ cho chức năng xử lý chênh lệch

Các tiêu chí dưới đây là ví dụ để cụ thể hóa quy tắc logistics; giá trị thời hạn xử lý và thẩm quyền cần được doanh nghiệp xác nhận.

| Tình huống | Kết quả cần nghiệm thu |
|---|---|
| Chốt lượt dỡ với `B-02` chưa nhận | Hiện một bao thiếu, hai kiện bị ảnh hưởng theo bao; không tính thành ba đối tượng thiếu cùng đơn vị |
| Mở `B-01` chỉ có `K-01`, `K-02` | `K-03` chưa nhận; không tự xác nhận đủ chỉ vì đã quét mã bao |
| Quét `K-07` ngoài bảng kê | Lưu hiện diện và vị trí giữ, tạo/liên kết ngoại lệ; không tự chuyển sang hàng sẵn sàng chia chọn |
| Gửi lại cùng sự kiện nhận ba lần | Chỉ có một hiệu lực nhận và một thay đổi số lượng |
| Hai thiết bị quét `K-06` cùng lúc | Một kiện được tính nhận; lần quét lặp được trả kết quả rõ ràng |
| Thiết bị còn sự kiện chưa đồng bộ | Bảng thiếu được ghi là tạm; không cho kết luận đủ/thiếu cuối cùng mà không đạt điều kiện hoặc không có xử lý ngoại lệ có thẩm quyền |
| Sự kiện xuất đến sau sự kiện nhận | Không tự lùi vị trí; giữ lịch sử và xử lý quan hệ bàn giao theo quy tắc |
| Bảng kê bổ sung hợp lệ chứa `K-07` | Tính lại trên phiên bản mới, giải quyết ngoại lệ có căn cứ, giữ lịch sử phiên bản cũ |
| Chỉnh sửa bảng kê chưa được duyệt | Không làm thay đổi tập phải nhận chính thức |
| Tìm thấy `B-02` sau khi đã chốt có ngoại lệ | Thêm sự kiện nhận thực tế, cập nhật vụ việc và các kiện bị ảnh hưởng; không đổi giờ nhận về quá khứ |
| Một kiện mã tạm được xác minh là `K-03` | Liên kết mã, cập nhật kết quả theo bằng chứng; không đếm hai kiện |
| Đề nghị đóng vụ việc nhưng chưa có kết luận | Hệ thống yêu cầu căn cứ, người duyệt và kết quả xử lý; không chỉ yêu cầu nhập ghi chú |
| Một kiện trong vận đơn nhiều kiện chưa nhận | Không tự chuyển toàn bộ vận đơn sang đã nhận đủ hoặc thất lạc toàn bộ |
| Có chênh lệch hàng và COD | Hai sổ theo dõi giữ đúng căn cứ, không tự bù trừ hoặc ghi đã thu từ số COD dự kiến |

Các phép kiểm cần kiểm tra cả dữ liệu, màn hình vận hành và hàng đợi tiếp theo. Ví dụ, hiển thị “khu chờ” là chưa đủ nếu dịch vụ chia chọn vẫn nhận kiện ngoài bảng kê như hàng hợp lệ.

## 10. Sản phẩm mẫu: bộ quy tắc và hồ sơ nhận có ngoại lệ

### 10.1. Đầu vào và diễn biến đầu–cuối

Ca giả định này độc lập với `C-072`. Chuyến `C-089`, chặng `HUB-M → HUB-N`, phiên `RS-089-N` dùng bảng kê đã phát hành `BK-089-v1`, kiểm đếm từng kiện. Bao `BN-01` chứa `PN-01`, `PN-02`; bao `BN-02` chứa `PN-03`, `PN-04`; kiện `PN-05` đi rời. Tập phải nhận có năm kiện; nguồn đã có xác nhận xuất và quan hệ đóng bao. Giám sát nhận được quyền chốt có ngoại lệ sau kiểm tra; điều phối được quyền duyệt điều chuyển. Đây là phân quyền giả định của ca, không phải quy định chung.

1. **Lượt dỡ đầu:** Nhận `BN-01`, mở chỉ thấy `PN-01`; nhận rời `PN-05`. Chưa thấy `BN-02`; thấy thêm `PN-09` không có trong bảng kê, giữ tại `HUB-N/HOLD-01`. Các thiết bị đã đồng bộ và tìm lại lần đầu không có thêm hàng.
2. **Chốt có ngoại lệ:** Ghi hai kiện khớp trong năm kiện phải nhận; ba kiện chưa nhận là `PN-02`, `PN-03`, `PN-04`. Báo riêng một bao thiếu `BN-02` và một kiện ngoài bảng kê `PN-09`. Phần hàng khớp được phép tiếp tục khai thác theo quy trình giả định; các hồ sơ ngoại lệ vẫn mở.
3. **Xác minh bổ sung:** Tìm được `BN-02` trong khu chờ cửa dỡ của HUB-N, quét nhận và kiểm đếm đủ `PN-03`, `PN-04`. Điều phối xác minh `PN-09` phải tới HUB-P, duyệt chặng điều chuyển `N-P-09`; ghi xác nhận giao–nhận mới khi kiện rời HUB-N. Không thêm `PN-09` vào `BK-089-v1`.
4. **Hoàn tất:** Tìm được `PN-02` tại khu kiểm tra nhãn ở HUB-N; đối chiếu danh tính, ghi sự kiện nhận bổ sung tại thời điểm thực tế. Giám sát kiểm tra bằng chứng và đóng vụ thiếu kiện. Kết quả nhận của chặng gốc là năm trên năm kiện, không còn bao thiếu; kiện đi nhầm đã có bàn giao điều chuyển riêng. Lịch sử từng thời điểm vẫn cho thấy phiên từng được chốt có ngoại lệ.

### 10.2. Sản phẩm đầu ra bàn giao cho đội triển khai

**Sổ ngoại lệ hoàn chỉnh của ca:** Mọi dòng thuộc phiên `RS-089-N`, bảng kê `BK-089-v1`. Giám sát `GS-01` phụ trách và duyệt kết quả nhận bổ sung; điều phối `DP-01` phụ trách và duyệt điều chuyển theo phân quyền giả định. Các mã và mốc dưới đây là dữ liệu minh họa; thời điểm đóng phải tham chiếu sự kiện thực tế, không sửa thời điểm lượt dỡ ban đầu.

| Hồ sơ | Đối tượng và liên kết | Bằng chứng/hành động | Trạng thái cuối và điều kiện đạt | Người duyệt / mốc đóng |
|---|---|---|---|---|
| `EX-089-01` | Thiếu `BN-02`, ảnh hưởng `PN-03`, `PN-04` | Nhật ký tìm lại; sự kiện nhận bao `EV-089-03`; biên bản kiểm đếm `COUNT-089-02` | Đã giải quyết do nhận bổ sung; hai kiện có hiệu lực nhận riêng, bao thiếu về 0 | `GS-01` / sau kiểm đếm đủ `COUNT-089-02` |
| `EX-089-02` | Thiếu `PN-02` sau mở `BN-01` | Biên bản mở bao; xác minh nhãn; sự kiện nhận `EV-089-04` | Đã giải quyết do tìm thấy và nhận; không ghi lùi giờ hoặc kết luận tổn thất | `GS-01` / sau chấp nhận `EV-089-04` |
| `EX-089-03` | `PN-09` ngoài bảng kê, ban đầu ở `HOLD-01` | Quan sát ban đầu; xác minh chặng đúng; duyệt `DEC-089-09`; bàn giao `HAND-089-NP` | Đã xử lý bằng bàn giao điều chuyển; chỉ rời khu giữ khi đạt điều kiện duyệt và bàn giao | `DP-01` / sau xác nhận `HAND-089-NP` |

**Bộ tiêu chí Given–When–Then để nghiệm thu:**

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả bắt buộc |
|---|---|---|---|
| `AC-01` | `BK-089-v1` gồm năm kiện, chỉ nhận hợp lệ `PN-01`, `PN-05`, đồng bộ và tìm lại đã hoàn tất | Giám sát chốt nhận có ngoại lệ | Có 2 kiện khớp, 3 kiện chưa nhận; 1 bao thiếu liên kết 2 trong 3 kiện, không cộng thành 4 kiện thiếu |
| `AC-02` | `PN-09` ngoài bảng kê và chưa có quyết định điều chuyển | Nhân viên quét tại cửa dỡ | Lưu hiện diện, vị trí giữ và một ngoại lệ; không cho chia chọn/giao tiếp chỉ từ lượt quét |
| `AC-03` | `EX-089-01` đang mở | Nhận `BN-02` rồi kiểm đếm đủ hai mã thành viên | Bao thiếu về 0, kiện khớp tăng từ 2 lên 4; đóng hồ sơ có tham chiếu cả nhận bao và kiểm đếm |
| `AC-04` | `PN-09` được xác minh đi HUB-P, chưa được bàn giao | Điều phối duyệt `DEC-089-09` | Cho chuẩn bị điều chuyển nhưng vẫn ghi HUB-N đang giữ; chỉ xác nhận rời vị trí khi có bàn giao mới |
| `AC-05` | Bốn kiện khớp, `PN-02` chưa nhận | Nhận bổ sung `PN-02` đã xác minh danh tính | Tăng thành 5/5; đóng `EX-089-02` bằng sự kiện mới, giữ nguyên lịch sử chốt có ngoại lệ |
| `AC-06` | `EV-089-04` đã được chấp nhận | Thiết bị gửi lại cùng sự kiện hoặc nhân viên quét lặp cùng lần nhận | Trả kết quả đã nhận/quét lặp phù hợp; vẫn 5/5, không phát sinh hồ sơ thiếu hay nhận mới |

### 10.3. Vì sao chọn thiết kế này và xử lý biên

1. **Cố định phạm vi so sánh:** Dùng `BK-089-v1` và chặng `M → N` giúp giải thích vì sao `PN-09` vẫn là hàng ngoài bảng kê dù có mã hợp lệ. Ca điều chuyển không được lẫn vào số phải nhận của chặng gốc.
2. **Liên kết bao–kiện thay vì cộng số vụ:** Hồ sơ `EX-089-01` quản lý một bao và hai kiện bị ảnh hưởng. Khi bao được nhận, kiểm đếm quyết định kết quả của từng kiện, không tự phát sinh thêm hai lần nhận ngoài kết quả kiểm đếm.
3. **Tách giữ hàng khỏi quyền đi tiếp:** `PN-09` có vị trí kiểm soát nhưng chưa có quyền khai thác. Việc duyệt điều chuyển cũng chưa phải bằng chứng hàng đã rời kho, nên phải chờ `HAND-089-NP`.
4. **Đóng hồ sơ bằng kết quả cụ thể:** Nhận bổ sung, điều chuyển và kết luận tổn thất là các kết quả khác nhau; ca này không có căn cứ kết luận tổn thất hoặc thay đổi COD. Từng lần đóng tham chiếu bằng chứng và thẩm quyền thay vì chỉ nhập ghi chú.

**Nhánh biên thay thế, không cộng với diễn biến chính:** Nếu tìm được `BN-02` nhưng chỉ có `PN-03`, ghi đã nhận bao, nhận thêm một kiện và giữ `PN-04` chưa nhận. Khi đó số khớp là 3/5 trước khi tìm `PN-02`; hồ sơ thiếu bao được giải quyết nhưng phải liên kết vụ thiếu nội dung `PN-04` còn mở. Không cho thao tác “đã tìm bao” tự đóng mọi thiếu kiện hoặc biến kết quả thành 4/5.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Lấy số phải nhận trừ tổng kiện có mặt, kể cả kiện lạ | Bù hàng sai danh tính, che thiếu thực tế | So tập mã theo chặng: 6 phải nhận, 3 khớp, 1 ngoài bảng kê vẫn thiếu 3, không phải 2 |
| 2 | Cộng một bao thiếu với hai kiện thành viên thành ba kiện thiếu | Trộn đơn vị đo, phóng đại chênh lệch và báo cáo trách nhiệm | Báo 1 bao thiếu, 2 kiện bị ảnh hưởng; liên kết cùng vụ và công bố đơn vị từng cột |
| 3 | Quét mã bao rồi đánh dấu mọi kiện đã kiểm đếm | Nhầm mức xác minh; bỏ sót thiếu nội dung khi mở bao | Lưu căn cứ nhận theo bao riêng; chỉ gắn “đã kiểm đếm kiện” khi đạt quy trình kiểm từng mã |
| 4 | Gửi lại sự kiện offline làm tăng số nhận; hoặc bản tin xuất đến sau kéo kiện về nguồn | Dùng bản tin đến sau thay cho sự kiện bàn giao có ngữ cảnh | Lặp an toàn theo mã sự kiện, chống quét lặp cùng lần nhận; kiểm chặng/thời điểm và xác minh mâu thuẫn trước khi đổi vị trí |
| 5 | Chốt thiếu cuối cùng khi một thiết bị còn dữ liệu | Đồng nhất màn hình máy chủ với thực nhận, tạo vụ mất giả | Gắn số liệu tạm, đối chiếu thiết bị còn chờ; nếu phải giải phóng xe thì lưu quyết định riêng, không xác nhận nhận đủ |
| 6 | Thêm kiện lạ vào bảng kê gốc hoặc xóa ngoại lệ sau đồng bộ bổ sung | Mất dấu căn cứ tại lúc quét, cho hàng chưa rõ quyền đi tiếp | Giữ phiên bản và sự kiện gốc; ghi xác minh trên bản bổ sung hợp lệ rồi giải quyết hồ sơ có tham chiếu |
| 7 | Thiếu một kiện thì chuyển cả vận đơn thành mất hoặc tự chia đôi COD | Nhầm đơn hàng/vận đơn với từng kiện và nghĩa vụ thu tiền | Theo dõi từng mã kiện; chỉ cho giao một phần khi có quy tắc được duyệt, số phải thu và POD theo lần giao; không tự chia COD |

## Bài thực hành

Các bài độc lập, trừ chuỗi diễn biến bên trong Bài 4. Các bộ dữ liệu đều giả định; không cộng số lượng giữa các bài.

### Bài 1. Lập bảng chênh lệch theo đúng đơn vị đếm

Chuyến `T-110` áp dụng kiểm từng kiện. Bảng kê hiệu lực có bao `A-10` chứa `P-11`, `P-12`; bao `A-20` chứa `P-13`, `P-14`; kiện rời `P-15`. Thực tế nhận `A-10`, mở thấy đủ hai kiện; chưa thấy `A-20`; nhận `P-15` và thấy thêm `P-99` có mã đọc được nhưng ngoài bảng kê. Đồng bộ đã hoàn tất.

**Yêu cầu đầu ra:** (a) Lập bảng số bao phải nhận/thực nhận/thiếu và kiện phải nhận/khớp/chưa nhận/ngoài bảng kê quan sát được; (b) liệt kê mã kiện chưa nhận và vị trí giữ đề xuất cho `P-99`; (c) chỉ ra một phép cộng hoặc bù trừ sai cần ngăn trên báo cáo.

### Bài 2. Đối soát sự kiện lặp và đến muộn

Chuyến `T-220`, phiên `RS-220`, phải nhận hai kiện `Q-21`, `Q-22` bằng quét từng kiện. Máy chủ đã chấp nhận sự kiện `EV-21` nhận `Q-21`. Thiết bị D2 đang offline có sự kiện `EV-22` quét cùng `Q-21` trong đúng lần nhận đó và `EV-23` nhận `Q-22`; sau nối lại, `EV-23` bị gửi lại hai lần. Cuối cùng, bản tin xuất `Q-22` ở nguồn đến máy chủ muộn hơn bản tin nhận, nhưng thời điểm nghiệp vụ và chặng khớp việc xuất trước nhận.

**Yêu cầu đầu ra:** (a) Nêu số liệu máy chủ và cách gắn nhãn trước đồng bộ; (b) lập kết quả cho `EV-22`, `EV-23`, các bản gửi lại và bản tin xuất muộn; (c) nêu số khớp/chưa nhận cuối cùng và hai bằng chứng cần giữ để kiểm tra lại.

### Bài 3. Thiết kế chặn giao một phần và bảo vệ COD

Chuyến `T-330` đã chốt có ngoại lệ: vận đơn `V-330` của đơn `O-330` gồm hai kiện `R-31`, `R-32`; kho đã kiểm nhận `R-31`, còn thiếu `R-32`. Tổng COD dự kiến của đơn là 900.000 đồng, chưa có lần giao hay bằng chứng thu tiền. Chính sách cho phép giao một phần **chỉ khi** người có thẩm quyền duyệt danh sách kiện và số phải thu của từng lần giao, tổng số phải thu được phân bổ không vượt 900.000 đồng; hiện chưa có phê duyệt. Sau đó có đề nghị duyệt giao `R-31`, thu 300.000 đồng cho lần `L-331`, giữ phần dự kiến còn lại 600.000 đồng. Không giả định đề nghị đã được duyệt hoặc người nhận đã trả tiền.

**Yêu cầu đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then, phủ: trước phê duyệt, sau phê duyệt hợp lệ, cập nhật giao một phần và tình huống POD ghi giao `R-31` nhưng bảng kê COD chỉ ghi thực thu 250.000 đồng. Nêu số lệch cần xác minh, chứng cứ và bên phụ trách; không tự thay giá trị dự kiến hoặc kết luận ai đã giữ tiền.

### Bài 4. Tổng hợp nhận bổ sung, bảng kê muộn và hồ sơ chưa khép

Tiếp tục dùng trạng thái cuối lượt dỡ đầu của `C-072` ở mục 3: sáu kiện phải nhận, ba kiện khớp, thiếu `K-03`, `K-04`, `K-05`, chưa thấy `B-02`, `K-07` ở khu chờ. Xét từng diễn biến theo đúng thời điểm, không cộng thành các vụ mất độc lập:

1. Sau khi chốt lượt dỡ có ngoại lệ, phát hiện thiết bị `SCN-04` còn một sự kiện nhận `K-06` chưa gửi. Thiết bị khác đã gửi nhận `K-06` thành công trước đó.
2. Điều phối xác minh `K-07` thuộc một bảng kê bổ sung đã được duyệt cho chặng này trước khi xe đến, nhưng bản bổ sung chưa có tại thiết bị nhận. Nhân viên sau đó xác minh đủ điều kiện, ghi nhận chấp nhận kiện và vị trí theo quy trình.
3. Tìm thấy `B-02` tại khu chờ bên cạnh cửa dỡ. Khi kiểm đếm, đủ `K-04`, `K-05`.
4. `K-03` vẫn chưa tìm được. Điểm gửi mới chỉ cung cấp danh sách đóng bao, chưa có kết luận nguyên nhân.

**Yêu cầu đầu ra:** (a) Lập bảng sau mỗi diễn biến với số phải nhận, số khớp, số chưa nhận và trạng thái ngoại lệ; (b) quyết định có được xóa vụ ngoài bảng kê `K-07` hay không; (c) kết luận có thể gọi chuyến “đã nhận đủ” chưa; (d) liệt kê bằng chứng và vai trò cần xác định để đóng vụ cuối cùng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**1. Đáp án Bài 1 — bảng theo hai cấp đơn vị**

| Chỉ tiêu | Kết quả |
|---|---|
| Bao phải nhận / thực nhận / thiếu | 2 / 1 / 1 (`A-20`) |
| Kiện phải nhận / khớp / chưa nhận | 5 / 3 / 2 |
| Kiện khớp | `P-11`, `P-12`, `P-15` |
| Kiện chưa nhận | `P-13`, `P-14`, cùng liên kết bao thiếu `A-20` |
| Kiện ngoài bảng kê quan sát được | 1 (`P-99`) |

Giữ `P-99` tại vị trí có kiểm soát, ví dụ khu chờ xác minh được gán mã, lưu người giữ và phiên nhận; chưa cho khai thác. Không lấy 5 trừ 4 kiện có mặt để báo thiếu 1 vì `P-99` không thay thế hai mã đang thiếu. Không cộng 1 bao với 2 kiện thành 3 kiện thiếu vì chúng mô tả cùng phần hàng ở hai cấp.

**2. Đáp án Bài 2 — một hiệu lực cho một lần nhận**

Trước đồng bộ, máy chủ có 1/2 kiện khớp, `Q-22` chưa có sự kiện được chấp nhận tại máy chủ; phải gắn nhãn số liệu tạm do D2 còn dữ liệu. `EV-22` là quét lặp cùng lần nhận `Q-21`, giữ nhật ký nhưng không tăng lượng. `EV-23` được chấp nhận một lần cho `Q-22`; hai bản gửi lại cùng mã trả kết quả cũ, không tạo thêm nhận. Bản tin xuất muộn được lưu vào chuỗi bàn giao trước nhận theo chặng và thời điểm nghiệp vụ đã cho, không kéo vị trí về nguồn.

Cuối cùng là 2/2 khớp, 0 chưa nhận. Giữ nhật ký có mã sự kiện, thiết bị, thời điểm nghiệp vụ/nhận máy chủ và kết quả chống trùng; giữ bảng kê hiệu lực cùng liên kết xuất–nhận theo chặng. Chúng giải thích vì sao nhiều lượt gửi chỉ tạo hai kiện nhận hợp lệ.

**3. Đáp án Bài 3 — tiêu chí theo từng lần giao**

- Given chưa có phê duyệt giao một phần, When yêu cầu tạo lệnh giao `R-31`, Then chặn giao theo chính sách đã cho; vẫn ghi kho đã nhận `R-31`, chưa nhận `R-32` và không tự gán 450.000 đồng/kiện.
- Given quyết định hợp lệ duyệt `L-331` giao `R-31` thu 300.000 đồng, When phát hành lần giao, Then lưu quyết định, danh sách kiện và số phải thu 300.000 đồng; phần dự kiến còn lại là 600.000 đồng. Việc phân bổ chưa phải ghi nhận đã thu.
- Given `L-331` đang thực hiện, When có POD hợp lệ chứng minh chỉ giao `R-31`, Then ghi kết quả theo kiện và lần giao đó; `V-330` chưa hoàn tất toàn bộ, `R-32` vẫn đang thiếu. POD không tự tạo chứng từ nộp tiền.
- Given số phải thu của `L-331` là 300.000 đồng và bảng kê ghi thực thu 250.000 đồng, When đối soát, Then mở lệch tiền 50.000 đồng cần xác minh, liên kết POD, quyết định phân bổ, chứng từ thu và bảng kê COD. Bộ phận đối soát COD chủ trì theo phân quyền đã khảo sát, phối hợp người giao và kho/điều phối; không sửa số phải thu thành 250.000 đồng để xóa lệch hoặc kết luận ngay cá nhân chiếm giữ tiền.

Các tiêu chí tách ba căn cứ: hàng đã ở kho, hàng giao theo POD và tiền ghi nhận thực thu. Tổng phân bổ 300.000 + 600.000 = 900.000 đồng không chứng minh khách đã thanh toán đủ; cũng không biến lệch tiền thành hàng thiếu.

**4. Đáp án Bài 4 — kết quả lũy tiến trong cùng tình huống**

| Sau diễn biến | Phải nhận | Khớp | Chưa nhận | Hồ sơ/bằng chứng thay đổi |
|---|---:|---:|---:|---|
| 1. Quét muộn `K-06` | 6 | 3 | 3 | Lưu quét lặp và kết quả chống trùng; không tạo hiệu lực nhận mới |
| 2. Bổ sung hợp lệ, chấp nhận `K-07` | 7 | 4 | 3 | Giữ bản cũ; giải quyết ngoại lệ `K-07` bằng bản bổ sung và sự kiện xác minh/chấp nhận |
| 3. Nhận `B-02`, kiểm đủ | 7 | 6 | 1 | Bao thiếu về 0; `K-04`, `K-05` hết chưa nhận theo bao; giữ bằng chứng kiểm đếm |
| 4. `K-03` vẫn chưa tìm thấy | 7 | 6 | 1 | Vụ thiếu `K-03` còn mở; danh sách đóng bao mới chỉ là bằng chứng hỗ trợ |

Sự kiện muộn của `K-06` là lần quét lặp cùng lần nhận, không làm số kiện tăng. Lưu dấu vết gửi muộn và kết quả chống trùng. Khi bản bổ sung của `K-07` được kiểm tra hợp lệ và đủ điều kiện nhận, tập phải nhận mới có bảy kiện; sự kiện quan sát trước đó vẫn còn. Ghi việc xác minh/chấp nhận mới để chuyển kiện khỏi khu chờ, giải quyết vụ ngoài bảng kê có căn cứ, không xóa lịch sử.

Nhận `B-02` làm số bao thiếu về không. Kiểm đếm đủ hai kiện làm `K-04`, `K-05` hết trạng thái chưa nhận theo bao; không cộng lại chúng như những vụ mất độc lập. Cuối cùng sáu kiện khớp là `K-01`, `K-02`, `K-04`, `K-05`, `K-06`, `K-07`, còn thiếu `K-03`, nên không được gọi chuyến là đã nhận đủ.

Danh sách đóng bao chưa tự chứng minh trách nhiệm của bên nào. Đóng vụ cuối phải có kết luận phù hợp: sự kiện nhận bổ sung nếu tìm thấy; quyết định điều chỉnh bảng kê/đóng bao nếu dữ liệu sai; hoặc hồ sơ kết luận tổn thất được phê duyệt nếu đủ căn cứ. BA cần xác định người chủ trì truy vết, người có quyền duyệt từng loại kết luận và người kiểm soát bằng chứng; không mặc định lái xe hay điểm gửi là bên chịu trách nhiệm mất hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kiện có mã hợp lệ và có mặt tại cửa dỡ vẫn có thể bị chặn chia chọn?
2. Nhận bao niêm phong khác kiểm đếm từng kiện ở mức bằng chứng nào?
3. Khi nào hai lượt quét cùng mã kiện không phải là quét trùng cần loại hiệu lực?
4. Vì sao giải phóng xe và kết thúc mọi hồ sơ chênh lệch phải là hai mốc riêng?
5. Bảng kê bổ sung được duyệt trước xe đến nhưng đồng bộ sau lúc quét có làm lượt quét ban đầu “chưa từng là ngoại lệ” không?
6. POD giao một kiện của vận đơn nhiều kiện có chứng minh đã nhận đủ chuyến và thu đủ COD không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Mã hợp lệ mới xác định danh tính, không chứng minh kiện thuộc bảng kê/chặng này hoặc đã được duyệt điều chuyển. Phải lưu vị trí giữ và xác minh căn cứ trước khi cấp quyền đi tiếp, nếu không hàng đi nhầm có thể tiếp tục sai luồng.
2. Nhận bao xác nhận đơn vị gom, niêm phong và tình trạng theo quy trình, không chứng minh nhân viên đã quan sát từng mã kiện. Kiểm đếm từng kiện tạo bằng chứng nội dung cụ thể; báo cáo cần giữ nguồn xác nhận để không tuyên bố mức kiểm chứng cao hơn thực tế.
3. Khi chúng thuộc hai lần bàn giao/công đoạn hợp lệ khác nhau, chẳng hạn nhận tại HUB-N rồi bàn giao điều chuyển sang HUB-P. Chống trùng phải xét ngữ cảnh, không khóa vĩnh viễn một mã kiện sau lần quét đầu.
4. Xe có thể dỡ xong trong khi kiện lạ còn chờ xác minh hoặc kiện thiếu đang truy vết. Quyết định giải phóng xe giải quyết tài nguyên vận tải, còn đóng vụ việc đòi kết luận và bằng chứng; gộp hai mốc sẽ che trách nhiệm xử lý còn tồn tại.
5. Không. Lượt quét đã bị chặn theo dữ liệu có tại lúc đó vẫn phải được lưu; bản bổ sung, thời điểm hiệu lực/đồng bộ và lần tính lại giải thích vì sao hồ sơ được giải quyết sau này. Xóa lịch sử sẽ làm mất căn cứ của quyết định vận hành ban đầu.
6. Không. POD chỉ chứng minh phạm vi kiện/lần giao được ghi nhận; không thay thế chuỗi bàn giao tại kho hoặc chứng từ thu/nộp COD. Cần đối soát từng kiện và từng lần giao với quy tắc thu tiền, không suy từ giao một phần sang hoàn tất toàn bộ.

</details>

## Checklist nghiệm thu

- [ ] Tập phải nhận xác định đúng chuyến, chặng, điểm nhận và phiên bản bảng kê có hiệu lực; hàng đi điểm sau không bị tính thiếu tại điểm hiện tại.
- [ ] Mỗi bao có danh sách thành viên theo thời điểm bàn giao; thử thiếu bao cho ra số bao thiếu và kiện bị ảnh hưởng riêng, không cộng chồng.
- [ ] Nhận theo bao và kiểm từng kiện có căn cứ xác nhận riêng; nhận bao không tự sinh bằng chứng đã quét mọi kiện.
- [ ] Số khớp/chưa nhận tính theo danh tính kiện; kiện ngoài bảng kê hoặc mã tạm không tự giảm số thiếu.
- [ ] Kiện ngoài bảng kê có mã ghi nhận, vị trí giữ và người chịu trách nhiệm; chặn thực tế ở luồng chia chọn/giao tiếp khi chưa được duyệt.
- [ ] Gửi lại cùng sự kiện và hai thiết bị quét cùng lần nhận chỉ tạo một hiệu lực; hai lần bàn giao hợp lệ khác nhau không bị loại nhầm.
- [ ] Thiết bị còn dữ liệu làm báo cáo mang nhãn tạm; quyết định giải phóng xe không tự chốt đủ/thiếu cuối cùng.
- [ ] Bản tin xuất đến muộn không tự lùi vị trí; mâu thuẫn chặng hoặc đồng hồ có luồng xác minh và người xử lý.
- [ ] Bản bổ sung/điều chỉnh có phê duyệt, lưu phiên bản gốc, kết quả tính lại và lý do giải quyết ngoại lệ, không xóa quét gốc.
- [ ] Tìm thấy bao rồi phát hiện thiếu nội dung vẫn để vụ thiếu kiện mở; mỗi đóng vụ có loại kết luận, bằng chứng và người duyệt đúng quyền.
- [ ] Vận đơn nhiều kiện có kết quả từng kiện; giao một phần chỉ được phát hành khi đạt chính sách, số phải thu theo lần giao được phê duyệt.
- [ ] POD, bảng kê COD và chứng từ thu/nộp đối soát riêng với chênh lệch hàng; có kiểm thử lệch tiền, không tự bù hoặc ghi thu từ COD dự kiến.

## Kết luận

Xử lý thiếu bao, thiếu kiện và kiện ngoài bảng kê là quản lý sự khác biệt giữa **cam kết bàn giao**, **hiện diện vật lý** và **bằng chứng được chấp nhận**. BA cần giữ đúng đơn vị đếm, phiên bản bảng kê, quan hệ bao–kiện và chuỗi trách nhiệm. Một thiết kế tốt cho phép phần hàng hợp lệ tiếp tục vận hành, nhưng không che khuất hàng thiếu, không cho hàng chưa rõ căn cứ đi tiếp và không biến việc đóng nhận chuyến thành việc tự động kết luận mất hàng hoặc thu đủ tiền.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   Tra cứu mô hình sự kiện truy xuất, thời điểm phát sinh/ghi nhận, địa điểm và quan hệ gom/tách đơn vị hàng để thiết kế bằng chứng nhận bao, nhận kiện và điều chuyển.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/)
   Tra cứu từ vựng chuẩn về bước nghiệp vụ như nhận hàng, kiểm tra, đóng gói và trạng thái liên quan khi thống nhất ý nghĩa các sự kiện đối soát.
3. [GS1 — General Specifications](https://ref.gs1.org/standards/genspecs/)
   Tra cứu nhận diện đơn vị logistics bằng SSCC và nguyên tắc mang mã trên nhãn; dùng khi phân biệt định danh bao/đơn vị logistics với định danh kiện và xử lý mã trùng, nhãn lỗi.

Các chuẩn hỗ trợ nhận diện và trao đổi bằng chứng, không tự quy định thẩm quyền đóng vụ thiếu hàng, bồi thường, giao một phần hoặc phân bổ COD của doanh nghiệp. Các quy tắc đó phải được xác nhận trong quy trình vận hành và hợp đồng áp dụng.
