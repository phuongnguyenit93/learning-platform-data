# Đối chiếu hàng dỡ xuống với hàng còn trên phương tiện

> **Trọng tâm bài học:** Đối chiếu theo danh tính từng kiện ở điểm nhận và trên phương tiện tại cùng mốc chốt, thay vì chỉ so sánh tổng số dỡ với bảng kê. **Nguyên tắc cốt lõi:** Mỗi kiện phải có một vị trí cuối được xác minh; việc đúng vị trí, đúng kế hoạch dỡ/giữ và được nhận trách nhiệm là các điều kiện riêng cần đủ bằng chứng trước khi đóng đối chiếu.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định đơn vị đếm và phạm vi đối chiếu tại một điểm dừng.
- Tính các tập thiếu, ngoài bảng kê, mâu thuẫn vị trí và sai phân luồng từ danh sách mã kiện đã xác minh.
- Thiết kế quy tắc xử lý quét trùng, xếp trả, cập nhật sai thứ tự và thiết bị ngoại tuyến mà không làm sai vị trí cuối.
- Đặc tả điều kiện đóng bình thường, giữ mở và đóng có ngoại lệ, gắn với bằng chứng bàn giao và thẩm quyền.
- Kiểm chứng tiêu chí nghiệm thu cho dỡ một phần, hiệu chỉnh sau chốt và ranh giới giữa đối chiếu hàng, POD và COD.

Một chuyến đến điểm trung chuyển thường không dỡ toàn bộ hàng. Có kiện phải nhập tại điểm đang nhận, có kiện tiếp tục đi, có kiện được đưa xuống rồi xếp trả lại xe. Vì vậy, “đã quét đủ số kiện dỡ” chưa chứng minh hàng trên xe đã được kiểm soát. Phải đối chiếu đồng thời **kiện đang ở điểm nhận** và **kiện thực sự còn trên phương tiện**, trên cùng phạm vi chuyến và cùng mốc chốt.

Bài học tập trung vào cách BA logistics mô hình hóa phép đối chiếu này: chọn đối tượng đếm, xác định bằng chứng, phát hiện sai lệch, xử lý sự kiện quét và đặt điều kiện đóng biên bản dỡ tải. Các mã, số lượng và thời điểm trong ví dụ là dữ liệu giả định phục vụ học tập.

## 1. Quyết định nghiệp vụ cần được hỗ trợ

Tại cuối một lần dỡ tải, người phụ trách phải trả lời được:

- Những kiện dự kiến dỡ tại đây đã nằm ở đúng khu vực nhận chưa?
- Những kiện dự kiến đi tiếp có thực sự còn trên đúng phương tiện không?
- Có kiện thiếu, kiện ngoài bảng kê, kiện bị ghi nhận đồng thời ở hai nơi hoặc kiện chưa xác định vị trí không?
- Bên nhận đã nhận trách nhiệm đối với kiện nào, hay mới chỉ xác nhận sự hiện diện vật lý?
- Có được đóng bình thường, phải giữ mở để xử lý, hay được đóng có ngoại lệ theo thẩm quyền đã quy định?

Đầu ra không chỉ là một tổng số. Một kết quả có thể sử dụng trong vận hành cần có:

1. Bảng kê gốc cùng phiên bản và kế hoạch dỡ/giữ lại áp dụng cho điểm dừng.
2. Danh sách kiện ở điểm nhận và danh sách kiện còn trên xe tại mốc chốt.
3. Danh sách sai lệch theo từng mã kiện, bằng chứng và người chịu trách nhiệm xử lý.
4. Kết quả bàn giao, quyết định đóng và điều kiện cho phương tiện đi tiếp.

**Không đồng nhất đóng hoạt động dỡ tải với hoàn tất chuyến.** Xe có thể đã dỡ xong tại một điểm nhưng còn nhiều điểm giao tiếp theo. Tương tự, xe đến kho không có nghĩa các đơn hàng trên xe đã được giao thành công cho người nhận cuối.

## 2. Chọn đúng đối tượng: đếm kiện, không đếm đơn hay lượt quét

| Đối tượng | Vai trò trong đối chiếu | Lỗi thiết kế cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại; có thể gồm nhiều kiện | Đếm một đơn là một kiện hoặc hoàn tất cả đơn khi mới nhận một kiện |
| Kiện hàng | Đơn vị vật lý có mã định danh được đối chiếu | Gộp hai kiện vì cùng đơn hoặc tính hai lần một kiện do quét lại |
| Vận đơn | Chứng từ/mã tham chiếu vận chuyển theo mô hình của doanh nghiệp | Mặc định một vận đơn luôn tương ứng đúng một kiện |
| Chuyến/chặng vận chuyển | Phạm vi vận chuyển gắn với phương tiện, lộ trình và điểm dừng | Trộn hàng của chuyến trước hoặc lần ghé trước vào lần nhận hiện tại |
| Lần giao | Một lần thực hiện giao cho người nhận theo quy trình giao cuối | Tăng số lần giao thất bại chỉ vì kiện chưa dỡ xuống tại trung chuyển |
| Bao, lồng, pallet | Đơn vị gom chứa nhiều kiện | Cộng số bao vào số kiện con, làm tăng tổng giả |

BA cần chốt quan hệ định danh với vận hành. Nếu mã vận đơn bao phủ nhiều kiện, danh sách phải có mã kiện con hoặc khóa nhận diện tương đương. Không thể đối chiếu chính xác vị trí vật lý chỉ bằng một mã dùng chung cho nhiều kiện.

Khi xe có bao niêm phong, cần tách hai mức bằng chứng:

- Đã xác nhận một bao cụ thể còn nguyên niêm phong và đang ở trên xe.
- Đã kiểm đếm từng kiện con trong bao.

Xác nhận ở mức bao không tự động trở thành kiểm đếm vật lý từng kiện con. Có thể tính số kiện theo khai báo trong bao để phục vụ kế hoạch, nhưng phải ghi rõ đó là **số khai báo**, không phải số đã kiểm đếm. Nếu doanh nghiệp cho phép bàn giao bao nguyên niêm phong, kết quả bàn giao phải nêu đúng cấp đơn vị và căn cứ này.

## 3. Cố định phạm vi và dữ liệu trước khi so sánh

Một phạm vi đối chiếu nên được nhận diện bởi tổ hợp: chuyến, chặng, phương tiện hoặc khoang hàng, điểm dừng và lần ghé. Chỉ biển số xe là chưa đủ vì cùng xe có thể thực hiện nhiều chuyến trong ngày.

### Dữ liệu đầu vào tối thiểu

| Nhóm | Nội dung cần có | Vì sao cần |
|---|---|---|
| Bảng kê đến | Mã bảng kê, phiên bản, danh sách mã kiện, đơn vị đếm | Là đường cơ sở để phát hiện thiếu và thừa |
| Phân công tại điểm dừng | Kiện dự kiến dỡ, kiện dự kiến đi tiếp, chỉ dẫn đổi tuyến đã được duyệt | Phát hiện dỡ nhầm dù tổng số vẫn đúng |
| Hiện diện vật lý | Mã kiện, vị trí quan sát, thời điểm, cách kiểm tra, người kiểm | Phân biệt hàng trên xe với hàng ở bãi dỡ/khu cách ly |
| Nhật ký dịch chuyển | Từ đâu, đến đâu, mã sự kiện, thứ tự nghiệp vụ, chuyến và người thao tác | Phân biệt dỡ xuống với xếp trả lên và quét trùng |
| Bàn giao | Bên giao, bên nhận, kiện được nhận trách nhiệm, ngoại lệ kèm theo | Không biến thao tác quét thành chữ ký nhận hàng |
| Trạng thái thiết bị | Thiết bị còn ngoại tuyến, lô chưa đồng bộ, lỗi gửi dữ liệu | Không chốt từ dữ liệu còn thiếu |

Bảng kê gốc phải được giữ theo phiên bản đã nhận. Khi có thay đổi hợp lệ, lưu phiên bản điều chỉnh, người duyệt, lý do và phần thay đổi. Không xóa kiện thiếu khỏi bảng kê hoặc thêm kiện thừa vào bảng kê gốc chỉ để làm báo cáo cân.

Cần phân biệt hai thời điểm:

- **Mốc nghiệp vụ:** trạng thái vật lý cần phản ánh, chẳng hạn sau khi hoàn tất dỡ và trước khi đóng cửa khoang.
- **Mốc dữ liệu:** thời điểm hệ thống đã nhận và xử lý các sự kiện liên quan đến mốc nghiệp vụ đó.

Một báo cáo lập lúc thiết bị chưa gửi hết dữ liệu chỉ là báo cáo tạm. Nếu hàng tiếp tục dịch chuyển sau khi kiểm đếm, phải cập nhật hoặc kiểm lại phần bị ảnh hưởng; không dùng một ảnh chụp tồn cũ để xác nhận tình trạng xe lúc rời bến.

## 4. Mô hình đối chiếu theo danh tính kiện

Xét trường hợp cơ sở: điểm dừng chỉ dỡ hàng, không nhận thêm kiện mới từ nguồn khác. Đếm ở cùng cấp kiện, với mỗi mã kiện đại diện đúng một đơn vị vật lý.

Ký hiệu:

- `M`: tập mã kiện trong bảng kê đến đã cố định phiên bản.
- `E`: tập kiện được chỉ định dỡ tại điểm này.
- `K`: tập kiện được chỉ định giữ trên xe để đi tiếp.
- `U`: tập kiện được xác minh đang ở điểm nhận tại mốc chốt, gồm khu dỡ, khu chờ nhận hoặc khu cách ly có định vị rõ.
- `R`: tập kiện được xác minh còn trên phương tiện tại cùng mốc chốt.

Theo kế hoạch, `E` và `K` phải phân chia đầy đủ `M`: không bỏ sót và không phân một kiện vào cả hai nhóm. Nếu chưa xác định được một kiện phải dỡ hay giữ, đó là lỗi đầu vào cần làm rõ, không phải kiện được phép bỏ qua.

`U` không phải danh sách mọi kiện đã từng được quét dỡ. Một kiện đã dỡ rồi xếp trả lên trước mốc chốt phải thuộc `R`, không đồng thời thuộc `U`. `U` cũng chưa có nghĩa toàn bộ kiện đã được bên kho ký nhận; vị trí vật lý và trách nhiệm bàn giao là hai chiều thông tin khác nhau.

### Các tập sai lệch cần tính riêng

```text
Thiếu so với bảng kê         = M \ (U ∪ R)
Ngoài bảng kê               = (U ∪ R) \ M
Mâu thuẫn vị trí             = U ∩ R
Dự kiến dỡ nhưng còn trên xe = E ∩ R
Dự kiến giữ nhưng đã ở bãi   = K ∩ U
```

Ký hiệu `\` là phép lấy các phần tử thuộc tập bên trái nhưng không thuộc tập bên phải.

Hai điều kiện nền để cân vật lý là:

```text
U ∩ R = rỗng
M = U ∪ R
```

Nhưng cân vật lý vẫn chưa đủ để xác nhận dỡ đúng kế hoạch. Đóng bình thường còn cần `U = E` và `R = K`, cùng bằng chứng bàn giao và các điều kiện vận hành đã thống nhất.

Phép kiểm số lượng `|M| = |U| + |R|` chỉ là kiểm tra hỗ trợ sau khi đã loại mâu thuẫn vị trí. Một kiện ngoài kê có thể bù đúng số cho một kiện thiếu. Hai kiện đổi chỗ dỡ/giữ có thể làm mọi tổng số đều đúng nhưng hàng lại đi sai tuyến.

**Không suy ra tồn xe chỉ bằng phép trừ.** Lấy số trên bảng kê trừ số dỡ chỉ tạo ra số tồn kỳ vọng. Muốn gọi là tồn xe thực tế phải có bằng chứng kiểm tra trên xe phù hợp với đơn vị bàn giao. Nếu một khoang chưa được tiếp cận hoặc chưa có xác nhận hợp lệ, cần ghi là chưa xác minh, không mặc định số còn lại là đúng.

### Khi có xếp thêm hoặc xếp trả

Nếu cùng điểm dừng có nhận thêm hàng mới, tách danh sách bổ sung đã duyệt `N` và đối chiếu theo phạm vi mở rộng `M ∪ N`. Danh sách bổ sung phải có nguồn bàn giao và bằng chứng tiếp nhận; không được dùng nó để hợp thức hóa kiện lạ chưa rõ nguồn.

Một kiện thuộc `M` được dỡ rồi xếp trả lên không phải kiện mới của `N`. Nhật ký chuyển vị trí phải giữ cả hai thao tác nhưng tồn cuối chỉ chứa một kiện. Với vận hành vừa dỡ vừa xếp, cần quản lý ranh giới nghiệp vụ hoặc sổ dịch chuyển đầy đủ để không gán nhầm hàng mới xếp vào tồn của chuyến đến.

## 5. Từ hiện trường đến biên bản chốt

```mermaid
flowchart TD
    A["Cố định chuyến, lần ghé và phiên bản bảng kê"] --> B["Ghi nhận dỡ, xếp trả và vị trí thực tế"]
    B --> C["Xác minh phần còn trên xe và phần ở điểm nhận"]
    C --> D{"Đủ dữ liệu và thứ tự sự kiện đáng tin cậy?"}
    D -->|Chưa| E["Giữ kết quả tạm; đồng bộ hoặc xác minh dự phòng"]
    E --> C
    D -->|Đủ| F["So danh tính kiện, phân luồng và trách nhiệm"]
    F --> G{"Còn sai lệch hoặc điều kiện chặn đóng?"}
    G -->|Không| H["Đủ xác nhận bàn giao: đóng bình thường"]
    G -->|Có| I["Lập hồ sơ; xử lý và kiểm lại phần bị ảnh hưởng"]
    I -->|Đã xử lý| C
    I -->|Chưa xử lý| J{"Được phép và đủ phê duyệt ngoại lệ?"}
    J -->|Không| K["Giữ mở; áp dụng quy tắc chặn rời bến"]
    J -->|Có| L["Đóng có ngoại lệ; giữ người xử lý và điều kiện đi tiếp"]
```

Sơ đồ không cho phép bỏ qua bước xác minh chỉ vì tổng số đã bằng nhau. Nhánh đóng có ngoại lệ chỉ tồn tại khi doanh nghiệp đã quy định trường hợp được phép, người duyệt và bằng chứng thay thế tương ứng.

### Bước 1: Khóa đường cơ sở và phân khu

Người nhận chuyến xác nhận đúng xe, đúng chuyến, bảng kê và điểm dừng. Khu dỡ cần phân biệt với hàng đã có trong kho và hàng chờ xếp đi chuyến khác. Nếu hàng của nhiều chuyến dùng chung bãi, mỗi quan sát phải có liên kết đủ rõ đến chuyến đang đối chiếu.

### Bước 2: Ghi nhận dỡ và các chuyển vị trí

Khi một kiện đi từ xe xuống khu nhận, ghi nhận hướng dịch chuyển. Kiện hư hỏng có thể vào khu cách ly, nhưng vẫn phải được tính ở vị trí vật lý đã xác minh. Một ảnh hư hỏng không thay thế việc xác nhận mã kiện; một lần quét mã cũng không chứng minh kiện không hư hỏng.

Nếu dỡ nhầm kiện đi tiếp, tạo thao tác xếp trả có liên kết với kiện và chuyến. Không xóa lần dỡ ban đầu khỏi lịch sử.

### Bước 3: Xác minh hàng còn trên xe

Thực hiện đối chiếu theo phương pháp được chấp thuận cho loại đơn vị bàn giao: kiểm đếm từng kiện, kiểm tra danh sách bao niêm phong hoặc kết hợp. Kết quả phải nêu phạm vi đã kiểm tra. Câu “xe còn bốn kiện” không thay thế danh sách bốn mã kiện khi việc kiểm đếm yêu cầu ở cấp kiện.

Nếu phát hiện hai nhãn cùng mã trên hai kiện vật lý khác nhau, đây không phải quét trùng thông thường. Cần tách giữ, lập ngoại lệ định danh và dùng mã tạm có kiểm soát nếu quy trình cho phép; không gộp thành một kiện để cân số.

### Bước 4: Đối chiếu và xử lý sai lệch

Hệ thống so sánh danh tính, phân công dỡ/giữ và cấp đơn vị đếm. Vận hành xác minh hiện trường, lập bằng chứng, phân công người xử lý. Mỗi sai lệch cần có trạng thái riêng để một kiện thừa không che khuất một kiện thiếu.

### Bước 5: Chốt bàn giao và quyết định đi tiếp

Biên bản cần ghi kiện nào được nhận bình thường, kiện nào nhận kèm bất thường, kiện nào còn trên xe và kiện nào chưa xác định. Người có thẩm quyền quyết định theo quy tắc đã thống nhất. Không cho phép một nút “hoàn tất dỡ” tự động biến mọi kiện trên bảng kê thành hàng đã nhập kho.

## 6. Sản phẩm mẫu: số lượng đúng nhưng đối chiếu vẫn thất bại

Giả sử chuyến `TR-042`, lần ghé `STOP-02`, xe `XE-042`, khoang `K1` có bảng kê `BK-042-v3`, gồm 12 kiện `P01` đến `P12`, không có nhận thêm hàng mới tại điểm này. Mốc kiểm ban đầu là 09:30 trong ca giả định.

- Dự kiến dỡ: `P01` đến `P08`, tổng 8 kiện.
- Dự kiến giữ trên xe: `P09` đến `P12`, tổng 4 kiện.
- Kiểm tra tại mốc chốt cho thấy:

| Vị trí thực tế | Mã kiện | Số kiện |
|---|---|---:|
| Điểm nhận `U` | P01, P02, P03, P04, P05, P06, P09, P13 | 8 |
| Trên xe `R` | P07, P10, P11, P12 | 4 |

Tổng thực tế quan sát được là `8 + 4 = 12`, bằng bảng kê. Tuy nhiên:

| Mã kiện | Kết luận | Xử lý cần khởi tạo |
|---|---|---|
| P07 | Phải dỡ nhưng vẫn trên xe | Xác minh chỉ dẫn, dỡ xuống đúng khu vực nếu kế hoạch không đổi |
| P08 | Không thấy ở cả hai vị trí | Mở sai lệch thiếu/chưa xác định vị trí; tìm và đối chiếu chứng từ bàn giao trước đó |
| P09 | Phải đi tiếp nhưng nằm ở bãi dỡ | Ngăn nhập nhầm, xếp trả có ghi nhận và kiểm tra lại trên xe |
| P13 | Kiện ngoài bảng kê | Tách giữ có định vị, xác minh nguồn và chứng từ; chưa gán vào đơn/vận đơn khác để cân số |

`P07` và `P09` là sai lệch phân luồng, không phải thiếu vật lý trên toàn phạm vi. `P08` chưa được tìm thấy không đồng nghĩa đã có kết luận mất hàng. `P13` được tìm thấy không làm hết sai lệch của `P08`.

Nếu sau đó tìm được `P08` trong khoang còn chưa kiểm tra và đưa xuống đúng khu nhận, dỡ `P07`, xếp trả `P09`, thì:

```text
U mới = P01–P08 và P13           → 9 kiện
R mới = P09–P12                  → 4 kiện
Thiếu so với BK-042-v3           → 0 kiện
Ngoài BK-042-v3                  → P13
```

Việc tổng thực tế lúc này tăng thành 13 không phải lỗi tính toán: kiểm tra bổ sung đã tìm được kiện trước đó chưa quan sát thấy. Bảng kê gốc vẫn là 12 kiện. P13 vẫn cần xử lý ngoại lệ; không được báo “khớp hoàn toàn” hay sửa bảng kê gốc thành 13 mà không có căn cứ được duyệt.

### Hoàn tất kịch bản và biên bản đầu ra

Để hoàn tất ca giả định này, bổ sung các dữ kiện sau: toàn bộ sự kiện liên quan đã được xử lý, vị trí cuối được kiểm tra lại và kho chấp thuận nhận trách nhiệm `P01`–`P08`. `P13` ở khu cách ly `Q-01`, đã có biên bản lưu giữ ngoại lệ với kho; chưa được nhập như hàng bình thường hoặc gắn vào vận đơn khác. Giả định quy trình nội bộ cho phép đóng có ngoại lệ đối với kiện ngoài kê đã được lưu giữ có kiểm soát, và trưởng ca có quyền duyệt trường hợp đó. Nếu doanh nghiệp không có quy tắc này, kết quả phải giữ mở.

| Trường trong biên bản mẫu `BB-TR042-S02-01` | Giá trị chốt |
|---|---|
| Phạm vi | `TR-042`, lần ghé `STOP-02`, xe `XE-042`, khoang `K1`; mốc chốt kiểm lại 09:45 sau toàn bộ thao tác khắc phục |
| Đường cơ sở | `BK-042-v3`, 12 mã `P01`–`P12`; dỡ `P01`–`P08`, giữ `P09`–`P12`; không có bổ sung `N` |
| Ở điểm nhận `U` | `P01`–`P08` tại khu nhận; `P13` tại `Q-01`; tổng 9 mã, mỗi mã chỉ có một vị trí cuối |
| Còn trên xe `R` | `P09`, `P10`, `P11`, `P12`; tài xế/người bàn giao xác nhận danh sách sau xếp trả |
| Kết quả tính tập | Thiếu: rỗng; ngoài kê: `{P13}`; mâu thuẫn vị trí: rỗng; dỡ thiếu và dỡ nhầm theo kế hoạch hiện hành: rỗng |
| Bàn giao | Kho nhận `P01`–`P08` theo danh sách ký nhận; `P13` được lưu giữ riêng theo hồ sơ ngoại lệ, không coi là đã nhận bình thường theo bảng kê |
| Bằng chứng | Danh sách kiểm tại hai vị trí; sự kiện dỡ bổ sung `P07`, `P08`; sự kiện xếp trả `P09`; xác nhận bàn giao và xác nhận hết lô dữ liệu chờ |
| Ngoại lệ còn mở | `EX-TR042-P13`: xác minh nguồn `P13`; trưởng ca giao điều phối xử lý trước cuối ca; liên kết biên bản lưu giữ và vị trí `Q-01` |
| Quyết định | **Đóng có ngoại lệ**, không phải “đã khớp”; trưởng ca duyệt theo quyền giả định nêu trên; chỉ cho xe đi tiếp sau khi xác nhận các điều kiện rời bến riêng cũng đã đạt |

Luồng đầu-cuối vì vậy gồm: khóa bảng kê → kiểm cả hai vị trí → phát hiện bốn kiện cần xử lý → dỡ/xếp trả và tìm bổ sung → kiểm lại → ký nhận theo phạm vi thực tế → duyệt ngoại lệ `P13`. Hồ sơ nguồn `P13` vẫn tiếp tục được theo dõi sau khi đóng hoạt động dỡ tải; không vì thế đóng toàn chuyến hoặc cập nhật giao thành công cho đơn hàng.

### Ba điểm phân tích thiết kế

1. **So sánh danh tính trước tổng số:** Phát hiện riêng `P08` thiếu và `P13` ngoài kê dù tổng ban đầu bằng 12; đây là điều kiện để không cho kiện lạ bù cho kiện chưa thấy.
2. **Tách hiện diện, kế hoạch và trách nhiệm:** `P13` có vị trí được chứng minh nhưng không thuộc kế hoạch; biên bản lưu giữ không biến nó thành hàng nhận bình thường. Tương tự, xếp trả `P09` phải có bằng chứng cuối trên xe.
3. **Giữ nguyên đường cơ sở và phiên bản quyết định:** Dùng `BK-042-v3` để giải trình mọi sai lệch; chỉ dẫn điều chỉnh nếu có phải được duyệt, không sửa lịch sử để làm cân báo cáo. Ngoại lệ có người phụ trách và hạn xử lý nên không bị mất sau khi cho xe đi tiếp.

### Tiêu chí nghiệm thu cho sản phẩm mẫu

| Mã | Given – When – Then |
|---|---|
| AC-01 | **Given** danh sách quan sát ban đầu là 8 mã tại điểm nhận và 4 mã trên xe như trên, **When** chạy đối chiếu, **Then** hiển thị riêng `P07`, `P08`, `P09`, `P13` với đúng loại sai lệch và từ chối đóng bình thường, dù tổng bằng 12. |
| AC-02 | **Given** đã khắc phục `P07`, `P08`, `P09` và xác minh `P13` tại `Q-01`, **When** chốt biên bản, **Then** kết quả vẫn có `{P13}` ngoài kê, bảng kê gốc vẫn 12 và chỉ ghi đóng có ngoại lệ khi có đủ quyền, hồ sơ lưu giữ và phê duyệt. |
| AC-03 | **Given** còn một lô dữ liệu ngoại tuyến chưa được đối soát hoặc chưa có phê duyệt cho `P13`, **When** yêu cầu đóng bình thường, **Then** hệ thống giữ kết quả tạm/chưa đủ điều kiện, chỉ rõ điều kiện thiếu và không tự đánh dấu nhận đủ. |

## 7. Nhật ký quét: phân biệt lượt đọc với dịch chuyển có hiệu lực

Một bản ghi sự kiện có ích cho đối chiếu có thể gồm:

```text
Mã sự kiện, mã kiện, chuyến/chặng/lần ghé
Loại thao tác: dỡ xuống / xếp trả / kiểm tra hiện diện / nhận bàn giao
Vị trí nguồn, vị trí đích
Thời điểm thực hiện, thời điểm máy chủ nhận
Thiết bị, người thao tác, thứ tự cục bộ hoặc quan hệ với sự kiện trước
Kết quả tiếp nhận, lý do từ chối, bằng chứng liên quan
```

Các trường này nhằm trả lời câu hỏi vận hành, không chỉ phục vụ lưu log kỹ thuật. Đặc biệt, “kiểm tra hiện diện” không mặc nhiên là “chuyển vị trí”, và “nhận được dữ liệu” không mặc nhiên là “nghiệp vụ hợp lệ”.

### Quét trùng

Có hai tình huống khác nhau:

- Thiết bị gửi lại cùng mã sự kiện do chưa nhận phản hồi: chỉ ghi hiệu lực một lần; vẫn có thể lưu dấu lần truyền lại để hỗ trợ kiểm tra.
- Người dùng quét cùng kiện lần nữa bằng sự kiện mới: không cộng thêm một kiện; phải xem đây là kiểm tra lại, thao tác lặp không hợp lệ hay dịch chuyển thực sự theo ngữ cảnh.

Không dùng quy tắc “mỗi kiện chỉ được xuất hiện một lần trong cả chuyến” để lọc trùng, vì kiện có thể dỡ, xếp trả và dỡ lại hợp lệ. Cần kiểm soát hiệu lực từng sự kiện, đồng thời xác định một vị trí cuối cho mỗi kiện.

### Sự kiện đến sai thứ tự

Ví dụ sau diễn ra trước mốc chốt trong ca giả định trên:

| Sự kiện | Kiện | Thứ tự nghiệp vụ trên cùng thiết bị | Thời điểm thực hiện | Máy chủ nhận | Ý nghĩa |
|---|---|---:|---|---|---|
| EV-201 | P07 | 201 | 09:11 | 09:25 | Dỡ xuống; thiết bị lưu ngoại tuyến |
| EV-202 | P07 | 202 | 09:16 | 09:17 | Xếp trả lên xe |

Nếu quan hệ thứ tự và bằng chứng hợp lệ, vị trí cuối sau hai sự kiện là **trên xe**. Khi EV-201 đến muộn, hệ thống bổ sung vào lịch sử trước EV-202, không chuyển P07 ngược về bãi dỡ chỉ vì EV-201 vừa đến máy chủ.

Không thể luôn dựa vào giờ trên thiết bị: đồng hồ có thể sai, hoặc hai thiết bị cùng thao tác trên một kiện. Khi các nguồn không tạo được thứ tự đáng tin cậy, phải đánh dấu xung đột và xác minh hiện trường, không âm thầm chọn bản ghi có giờ lớn nhất.

### Mất kết nối

Thiết bị phải thể hiện rõ bản ghi đang chờ đồng bộ, đã đồng bộ hay bị từ chối. Trong lúc chưa đủ dữ liệu, bảng đối chiếu ở trạng thái tạm; số nhận thành công của máy chủ không phải số đã dỡ tại hiện trường.

Trước chốt cần xác nhận các thiết bị tham gia đã gửi hết phần liên quan hoặc áp dụng phương án dự phòng được duyệt, chẳng hạn kiểm đếm và ký biên bản thủ công rồi đối soát bổ sung. Nếu cho đóng có ngoại lệ vì còn dữ liệu chờ, phải có người duyệt, phạm vi, cách theo dõi và hạn xử lý. Không tạo cảm giác “khớp” bằng việc bỏ qua thiết bị ngoại tuyến.

## 8. Quản lý ngoại lệ và trách nhiệm bàn giao

| Ngoại lệ | Việc cần xác minh trước | Cách ghi nhận phù hợp |
|---|---|---|
| Kiện dự kiến dỡ còn trên xe | Có thay đổi tuyến/điểm nhận được duyệt không? | Dỡ bổ sung hoặc ghi chỉ dẫn mới; giữ lịch sử kế hoạch cũ |
| Kiện đi tiếp bị dỡ xuống | Đang ở khu nào, đã bị nhập/xếp chuyến khác chưa? | Chặn xử lý tiếp không phù hợp, xếp trả có bằng chứng |
| Kiện thiếu ở cả hai danh sách | Phạm vi kiểm tra đủ chưa, có lô dữ liệu chờ hoặc sai mã không? | Mở hồ sơ chưa xác định vị trí, giao người tìm và thời hạn xử lý |
| Kiện ngoài bảng kê | Mã có hợp lệ không, có chứng từ hoặc bàn giao nguồn không? | Định vị riêng, chờ xác minh; bổ sung chỉ khi có thẩm quyền và căn cứ |
| Kiện được ghi ở cả hai nơi | Có dữ liệu cũ, xếp trả chưa xử lý hoặc nhãn trùng không? | Tạm ngừng kết luận vị trí, kiểm tra vật lý và xử lý xung đột |
| Kiện hỏng nhưng đủ mã | Bên nhận có chấp nhận kèm bất thường không? | Tính đúng vị trí, ghi tình trạng và biên bản riêng; không báo thiếu giả |
| Bao niêm phong không khớp | Sai mã bao, tình trạng niêm phong hay thành phần khai báo? | Ghi đúng cấp đã kiểm tra; mở kiểm có kiểm soát theo quy trình nếu cần |

Hồ sơ sai lệch nên chứa mã kiện/đơn vị gom, loại sai lệch, trạng thái trước và sau xác minh, vị trí đã kiểm, bằng chứng, người đang xử lý, hạn xử lý và liên kết biên bản. Không thay ảnh cũ bằng ảnh mới làm mất dấu diễn biến.

Vai trò cần phân định rõ:

- Tài xế hoặc người bàn giao xác nhận phần hàng giao xuống và phần còn trên xe.
- Nhân viên dỡ ghi nhận thao tác, vị trí và bất thường quan sát được.
- Bên nhận kho xác nhận phần hàng tiếp nhận trách nhiệm, kể cả điều kiện nhận kèm bất thường.
- Điều phối xác nhận kế hoạch tuyến, chỉ dẫn dỡ/giữ và các thay đổi trong phạm vi được giao.
- Người phụ trách có thẩm quyền quyết định ngoại lệ và cho phép đi tiếp theo quy định của đơn vị.

Quyền của từng vai trò là dữ liệu cần được chốt với doanh nghiệp. Không mặc định người được quét mã cũng có quyền sửa bảng kê, xác nhận mất hàng hay cho xe rời bến.

## 9. Quy tắc trạng thái không được làm mất sự thật nghiệp vụ

Nên quản lý ít nhất ba chiều độc lập:

1. **Vị trí vật lý:** trên xe, khu dỡ, khu cách ly, vị trí khác đã xác minh hoặc chưa xác định.
2. **Trách nhiệm:** đang chờ bàn giao, đã được bên nhận chấp thuận, đang có tranh chấp/ngoại lệ.
3. **Tiến độ đối chiếu:** đang kiểm, chờ đồng bộ, có sai lệch, đã khớp hoặc đóng có ngoại lệ được duyệt.

Ví dụ, một kiện có thể đang ở khu cách ly, đã được kho nhận kèm biên bản hỏng và vẫn nằm trong một phiên đối chiếu còn mở vì kiện khác chưa tìm thấy. Một trường trạng thái duy nhất kiểu “đã nhận/chưa nhận” không diễn đạt đủ tình huống này.

### Dỡ một phần

Nếu chỉ 6 trong 8 kiện phải dỡ đã được xác minh tại kho, cập nhật đúng 6 kiện. Hai kiện còn lại giữ vị trí và trạng thái thực tế; phiên đối chiếu chưa được đóng bình thường. Việc nhận một phần phải lan truyền lên đơn hàng/vận đơn theo quy tắc tổng hợp từ các kiện, không cập nhật hàng loạt chỉ vì dùng chung mã đơn.

### Sửa ghi nhận sai

Khi quét nhầm xe, nhầm điểm dừng hoặc nhầm hướng dịch chuyển, tạo hiệu chỉnh có lý do và thẩm quyền. Lưu quan hệ giữa bản ghi sai và bản ghi sửa. Nếu kết quả đối chiếu đã chốt bị ảnh hưởng, phải mở lại hoặc phát hành phiên bản điều chỉnh theo quy trình; không âm thầm thay số trong biên bản đã ký.

### Ranh giới với POD và COD

Biên bản nhận tại kho/chặng trung chuyển là bằng chứng bàn giao ở chặng đó, không phải bằng chứng giao hàng cho người nhận cuối (POD). Không tạo trạng thái giao thành công hoặc tăng lần giao chỉ từ sự kiện dỡ tải.

Đối chiếu kiện cũng không thay cho đối soát tiền thu hộ (COD). Kiện chưa dỡ không đồng nghĩa khách chưa trả tiền; kiện đã dỡ không đồng nghĩa tài xế đã nộp đủ tiền. Nếu có mâu thuẫn giữa trạng thái kiện, POD và bảng kê COD, mở đối soát liên kết đúng đơn, vận đơn, kiện và lần giao. Không sửa tiền phải thu hoặc số tiền đã nộp chỉ để làm cho báo cáo hàng hóa khớp. Bàn giao tiền, nếu có, là nghiệp vụ riêng với bằng chứng và người chịu trách nhiệm riêng.

## 10. Đặc tả điều kiện đóng và tiêu chí nghiệm thu

BA nên tách ít nhất ba kết quả: **đóng bình thường**, **chưa đủ điều kiện đóng**, và **đóng có ngoại lệ được duyệt** nếu doanh nghiệp cho phép. Với trường hợp cơ sở của bài học, đóng bình thường đòi hỏi:

- Đúng phạm vi, bảng kê và chỉ dẫn đang có hiệu lực.
- Mỗi kiện có đúng một vị trí cuối được xác minh; không có vùng hoặc đơn vị bắt buộc kiểm tra còn bỏ ngỏ.
- Không có kiện thiếu, ngoài kê hoặc mâu thuẫn vị trí chưa xử lý.
- Kiện dỡ và kiện giữ đúng kế hoạch hiện hành.
- Dữ liệu liên quan đã hoàn tất đồng bộ/xử lý, không còn xung đột chưa giải quyết.
- Xác nhận bàn giao và tình trạng hàng đáp ứng quy tắc tiếp nhận; không còn bất thường chặn đóng theo chính sách vận hành.

Đóng có ngoại lệ không phải đổi nhãn sai lệch thành “đã khớp”. Phải giữ danh sách ngoại lệ, người duyệt, lý do, điều kiện đi tiếp và người tiếp tục xử lý. Quy tắc nào tuyệt đối chặn rời bến cần được đặc tả riêng; không suy ra từ việc phần mềm cho đóng màn hình.

### Các tình huống nghiệm thu trọng yếu

| Tình huống đầu vào | Kết quả bắt buộc quan sát được |
|---|---|
| Dỡ đúng E, tồn xe đúng K, đủ xác nhận và dữ liệu | Cho đóng bình thường; lưu danh sách và phiên bản căn cứ |
| Tổng số bằng kê nhưng có P08 thiếu và P13 ngoài kê | Vẫn hiện hai sai lệch; không cho đóng bình thường |
| Hai kiện đổi chỗ dỡ/giữ | Hiện cả dỡ thiếu tại điểm này và dỡ nhầm hàng đi tiếp |
| Cùng mã sự kiện được truyền lại ba lần | Chỉ một hiệu lực nghiệp vụ; số kiện không tăng |
| Cùng kiện được quét kiểm tra lại bằng sự kiện khác | Không tự thêm kiện hoặc chuyển vị trí nếu không có thao tác hợp lệ |
| Dỡ rồi xếp trả có thứ tự xác minh được | Vị trí cuối là trên xe; giữ đủ lịch sử hai thao tác |
| Sự kiện dỡ đến sau sự kiện xếp trả nhưng xảy ra trước | Không đảo ngược vị trí cuối theo giờ nhận dữ liệu |
| Hai thiết bị báo cùng kiện ở hai vị trí, chưa xác minh được thứ tự | Đánh dấu xung đột và yêu cầu xác minh; không tự chọn một bên |
| Thiết bị còn lô ngoại tuyến chưa xử lý | Báo cáo tạm; chặn đóng bình thường cho đến khi đủ căn cứ |
| Có 5 kiện con khai báo trong một bao chưa mở | Phân biệt một bao đã xác nhận với năm kiện khai báo; không trình bày là đã kiểm từng kiện |
| Nhận được một phần kiện của cùng đơn | Chỉ cập nhật kiện đã xác nhận; không chuyển cả đơn sang đã nhận đủ |
| Kiện đủ mã nhưng hư hỏng | Không tạo thiếu giả; ghi tình trạng, vị trí và cách chấp nhận bất thường |
| Ghi nhận dỡ bị sửa sau khi biên bản đã chốt | Có dấu vết hiệu chỉnh và quy trình mở lại/điều chỉnh kết quả |
| Có chênh lệch tiền COD trong khi hàng hóa khớp | Giữ kết quả hàng hóa theo bằng chứng; mở đối soát COD riêng, không tự bù tiền |

## 11. Thông tin cần hiện trên màn hình đối chiếu

Một màn hình hữu ích cho điều hành nên đặt các số sau cạnh nhau nhưng không gộp ý nghĩa:

- Số trên bảng kê và số dự kiến dỡ/giữ.
- Số mã kiện duy nhất đã xác minh ở điểm nhận và trên xe.
- Số kiện chưa xác định vị trí, ngoài kê, mâu thuẫn vị trí, dỡ nhầm và chưa dỡ đúng kế hoạch.
- Số thiết bị/lô dữ liệu còn chờ, thời điểm cập nhật và mốc nghiệp vụ đang được phản ánh.
- Phần đã được nhận trách nhiệm và phần chỉ mới có bằng chứng hiện diện.

Từng chỉ số phải mở được danh sách mã kiện tương ứng. Các nhóm sai lệch có thể giao nhau nên không cộng trực tiếp chúng để gọi là “tổng kiện lỗi”. Ví dụ, một kiện ngoài kê đồng thời có xung đột vị trí vẫn chỉ là một kiện trong số kiện bị ảnh hưởng; khi báo tổng cần đếm hợp mã kiện duy nhất.

Với lịch sử nhiều lần dỡ/xếp trả, lượt thao tác có thể lớn hơn số kiện. Báo cáo năng suất thao tác được dùng số lượt, còn báo cáo đối chiếu hàng phải dùng số kiện duy nhất theo trạng thái cuối. Hai chỉ số phục vụ hai quyết định khác nhau.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Thấy 8 kiện ở bãi và 4 kiện trên xe là kết luận khớp bảng kê 12 | Chỉ so tổng nên bỏ qua kiện thiếu bị kiện ngoài kê bù số | Sai: `8 + 4 = 12 → đóng`. Đúng: so từng mã, tính thiếu/ngoài kê/giao vị trí trước, rồi mới kiểm tổng hỗ trợ. |
| 2 | Tính tồn xe bằng bảng kê trừ số lượt quét dỡ | Không kiểm thực tế; quét lặp hoặc kiện xếp trả làm sai tồn | Sai: 12 kê, 8 lượt quét nên tồn 4 đã xác minh. Đúng: yêu cầu danh sách `R` được kiểm trên xe và nêu cấp kiểm kiện hay bao niêm phong. |
| 3 | Mỗi lần thiết bị gửi lại đều tăng số kiện nhận | Nhầm lượt truyền với dịch chuyển có hiệu lực, gây nhận thừa ảo | Khóa hiệu lực theo mã sự kiện trong phạm vi xác định; giữ dấu lần truyền nhưng không cộng lại. Sự kiện mới cùng kiện phải kiểm hướng và trạng thái trước. |
| 4 | Sự kiện dỡ đến máy chủ sau cùng luôn ghi đè vị trí | Lấy giờ nhận thay thứ tự nghiệp vụ nên kiện đã xếp trả lại hiện ở bãi | Dùng quan hệ thứ tự đáng tin cậy; sự kiện đến muộn được đặt đúng lịch sử. Nếu hai nguồn mâu thuẫn thì giữ xung đột, kiểm hiện trường trước khi kết luận. |
| 5 | Sửa bảng kê gốc để xóa kiện thiếu hoặc thêm kiện lạ | Làm mất căn cứ bàn giao và che trách nhiệm xử lý | Giữ phiên bản gốc; tạo hồ sơ thiếu/ngoài kê. Chỉ áp dụng điều chỉnh có căn cứ, người duyệt và liên kết phần thay đổi. |
| 6 | Quét ở bãi đồng nghĩa kho đã nhận đủ hoặc đơn đã giao thành công | Trộn hiện diện với trách nhiệm và POD; dỡ một phần bị nâng thành giao cả đơn | Chỉ cập nhật kiện có bằng chứng; ký nhận theo danh sách thực tế, tổng hợp trạng thái đơn/vận đơn từ từng kiện và tách sự kiện giao cuối. |
| 7 | Cho đóng khi máy chủ không báo lỗi dù máy quét còn ngoại tuyến | Thiếu sự kiện chưa gửi nên kết quả có vẻ khớp nhưng không đầy đủ | Hiển thị lô chờ/thiết bị liên quan; chặn đóng bình thường cho tới khi đủ dữ liệu hoặc áp dụng dự phòng đã duyệt, kèm kiểm lại và phê duyệt đúng phạm vi. |

## Bài thực hành

Các bài độc lập, sử dụng dữ liệu giả định. Mỗi bài yêu cầu đối chiếu ở cấp kiện; không lấy mã đơn hoặc số lượt quét thay cho số kiện.

### Bài 1. Tách sai lệch khi tổng số vẫn khớp

Một bảng kê giả định có 6 kiện `A1` đến `A6`. Dự kiến dỡ `A1`, `A2`, `A3`, `A4`; giữ `A5`, `A6`. Không có hàng mới xếp tại điểm dừng. Sau khi dữ liệu đã đồng bộ đầy đủ và vị trí đã được kiểm tra:

- Ở điểm nhận: `A1`, `A2`, `A5`, `A7`.
- Trên xe: `A3`, `A6`.
- Kho mới ký nhận trách nhiệm đối với `A1`, `A2`. `A5`, `A7` đang nằm ở khu chờ xác minh.

Hãy xác định:

1. Vì sao tổng 6 kiện chưa đủ để kết luận khớp?
2. Kiện nào thiếu so với bảng kê, ngoài bảng kê, dỡ nhầm và chưa dỡ đúng kế hoạch?
3. Có được ghi nhận kho đã nhận đủ bốn kiện trong danh sách dỡ thực tế không?
4. Cần làm gì trước khi xem xét đóng bình thường?

**Đầu ra:** Bảng mã kiện – loại sai lệch – hành động; danh sách đã nhận trách nhiệm và kết luận có/không đủ điều kiện đóng bình thường.

### Bài 2. Quét lặp và sự kiện đến muộn

Chuyến `TR-B`, lần ghé `S1`, bảng kê gồm `B1`, `B2`, `B3`; dự kiến dỡ `B1`, `B2` và giữ `B3`. Ban đầu cả ba ở trên xe. Trên cùng thiết bị có chuỗi nghiệp vụ đáng tin cậy: sự kiện `EV-B10` dỡ `B1` (thứ tự 10); `EV-B11` xếp trả `B1` (11); `EV-B12` dỡ `B2` (12). Máy chủ nhận theo thứ tự `EV-B11`, `EV-B12`, `EV-B10`, rồi nhận lại đúng mã `EV-B10` thêm hai lần. Cuối ca đã nhận đủ dữ liệu; kiểm tra vật lý xác nhận `B1`, `B3` trên xe, `B2` ở điểm nhận. Không có thay đổi kế hoạch.

**Yêu cầu đầu ra:** Liệt kê sự kiện có hiệu lực, `U`, `R`, số kiện ở mỗi nơi; giải thích cách xử lý hai lần gửi lại và sự kiện đến muộn; xác định điều kiện còn chặn đóng bình thường.

### Bài 3. Dỡ một phần khi thiết bị chưa đồng bộ

Chuyến `TR-C` có `C1`–`C5`, phải dỡ `C1`, `C2`, `C3`; giữ `C4`, `C5`. Cả ba kiện phải dỡ cùng đơn `ORD-C`. Máy chủ có sự kiện dỡ và xác nhận kho nhận trách nhiệm `C1`, `C2`; `C4`, `C5` đã được xác minh còn trên xe. Một máy quét báo còn một sự kiện dỡ `C3` ngoại tuyến; chưa xác minh được vị trí cuối hoặc chữ ký nhận `C3`. Quy trình bài này không cho đóng ngoại lệ khi chưa xác định vị trí. Tài xế yêu cầu hoàn tất vì “đã quét đủ ba kiện”.

**Yêu cầu đầu ra:** Lập bảng trạng thái tạm cho `C1`–`C5`, quyết định đóng và cách hiển thị tiến độ đơn `ORD-C`. Viết hai tiêu chí Given–When–Then: khi dữ liệu còn chờ, và khi dữ liệu về nhưng thiếu xác nhận nhận trách nhiệm.

### Bài 4. Thiết kế biên bản có ngoại lệ và ranh giới COD

Chuyến `TR-D`, lần ghé `S-D1`, xe `XE-D` có bảng kê `BK-D-v1` gồm `D1`–`D4`; dỡ `D1`, `D2`, giữ `D3`, `D4`. Sau kiểm lại và hoàn tất đồng bộ: `U={D1,D2,D9}`, `R={D3,D4}`. Kho đã ký nhận `D1`, `D2`; `D9` ngoài kê nằm ở khu cách ly `Q-D`, có biên bản lưu giữ riêng. Quy trình giả định cho phép trưởng ca duyệt đóng có ngoại lệ đối với kiện ngoài kê đã kiểm soát, nhưng hiện chưa duyệt; không còn điều kiện chặn rời bến nào khác. Một bảng kê COD độc lập của chặng giao cuối trước đó ghi phải nộp 2.400.000 đồng, bằng chứng nộp tiền chỉ xác nhận 2.300.000 đồng; chưa rõ nguyên nhân chênh lệch.

**Yêu cầu đầu ra:** Soạn bản ghi chốt gồm ít nhất phạm vi/bảng kê, `U`, `R`, các tập sai lệch, bàn giao, ngoại lệ, người xử lý/hạn xử lý đề xuất và quyết định hiện tại. Nêu điều kiện để chuyển sang đóng có ngoại lệ; viết ba tiêu chí Given–When–Then cho chốt bình thường, duyệt ngoại lệ và tách đối soát COD. Không tự bù tiền, xác nhận mất tiền hoặc gắn `D9` vào đơn khác.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–4</summary>

**Bài 1.** Tổng hiện diện là 6 nhưng `A4` thiếu, `A7` ngoài kê; `A3` phải dỡ nhưng còn trên xe và `A5` phải đi tiếp nhưng nằm ở điểm nhận. Không có mâu thuẫn vị trí vì `U ∩ R` rỗng. Mỗi mã phải được trình bày riêng trong bảng sai lệch: tìm/xác minh `A4`; tách giữ và làm rõ nguồn `A7`; dỡ `A3`, xếp trả `A5` nếu kế hoạch không đổi. Chỉ `A1`, `A2` đã có xác nhận kho nhận trách nhiệm; `A5`, `A7` mới có bằng chứng hiện diện. Chưa đủ điều kiện đóng bình thường. Phải xử lý các sai lệch, kiểm lại hai vị trí sau xử lý và hoàn tất bàn giao; không dùng `A7` bù cho `A4` hay sửa bảng kê gốc.

**Bài 2.** Có ba sự kiện có hiệu lực: dỡ `B1`, xếp trả `B1`, dỡ `B2`. Hai bản gửi lại `EV-B10` không tạo hiệu lực mới nên có năm lượt nhận dữ liệu nhưng vẫn chỉ ba thao tác có hiệu lực. Sắp lịch sử theo quan hệ thứ tự 10 → 11 → 12 đã xác minh, không theo giờ máy chủ nhận. Vị trí cuối là `U={B2}` (1 kiện), `R={B1,B3}` (2 kiện); không thiếu, không ngoài kê, không mâu thuẫn. `B1` thuộc nhóm phải dỡ nhưng còn trên xe nên chưa thể đóng bình thường; cần dỡ có bằng chứng, kiểm lại và hoàn tất xác nhận bàn giao. Gửi lại hoặc đặt `EV-B10` đúng lịch sử không được tự chuyển vị trí cuối `B1` khỏi xe.

**Bài 3.** `C1`, `C2`: điểm nhận, đã nhận trách nhiệm; `C3`: chưa xác minh vị trí cuối, chưa có xác nhận nhận trách nhiệm; `C4`, `C5`: trên xe, tiếp tục đi theo kế hoạch. Báo cáo phải là tạm/chờ đồng bộ, đơn `ORD-C` mới xác nhận 2/3 kiện tại kho, không phải giao thành công. Không được dùng một sự kiện chưa xử lý làm bằng chứng đã nhận đủ. Chưa đủ điều kiện đóng và quy trình bài này không có nhánh duyệt ngoại lệ cho trường hợp đó.

- **AC-1:** Given máy quét còn sự kiện `C3` chờ gửi, When yêu cầu đóng, Then từ chối đóng bình thường, hiển thị lô chờ và `C3` chưa xác minh, giữ xác nhận `C1`, `C2` không thay đổi.
- **AC-2:** Given sự kiện `C3` đã về, hợp lệ và có bằng chứng vị trí tại kho nhưng chưa có ký nhận trách nhiệm, When đối chiếu, Then cập nhật vị trí `C3` nhưng vẫn báo thiếu điều kiện bàn giao, không tự ký nhận thay người nhận hoặc chuyển cả đơn sang nhận đủ trách nhiệm.

**Bài 4.** Bản ghi dùng `TR-D`, lần ghé `S-D1`, xe `XE-D`, `BK-D-v1`; `U={D1,D2,D9}`, `R={D3,D4}`. Thiếu rỗng, ngoài kê `{D9}`, giao vị trí rỗng, dỡ nhầm và dỡ thiếu rỗng. Giữ bảng kê gốc bốn kiện; kho nhận bình thường `D1`, `D2`, lưu giữ `D9` tại `Q-D` theo hồ sơ riêng. Mở ngoại lệ xác minh nguồn `D9`; có thể đề xuất điều phối xử lý trước cuối ca, nhưng phải ghi là đề xuất cho tới khi được giao chính thức. Hiện tại: chưa đủ điều kiện đóng, chờ phê duyệt; không được báo đã đóng có ngoại lệ khi trưởng ca chưa duyệt. Sau khi có duyệt hợp lệ, người xử lý/hạn xử lý được xác nhận và điều kiện rời bến vẫn đạt, mới chuyển đóng có ngoại lệ; `{D9}` vẫn hiện trong kết quả, không biến thành đã khớp.

- **AC-1:** Given còn `{D9}` ngoài kê, When yêu cầu đóng bình thường, Then từ chối dù các kiện trong bảng kê đều đúng vị trí và có bàn giao.
- **AC-2:** Given hồ sơ lưu giữ đủ, trưởng ca đúng quyền đã duyệt và đã phân công theo dõi, When chốt theo nhánh ngoại lệ, Then lưu quyết định đóng có ngoại lệ, người duyệt, lý do, người xử lý/hạn xử lý và giữ nguyên phiên bản bảng kê.
- **AC-3:** Given phải nộp COD 2.400.000 đồng nhưng mới có bằng chứng 2.300.000 đồng, When chốt đối chiếu kiện, Then mở đối soát COD riêng cho chênh lệch 100.000 đồng, liên kết đúng hồ sơ chặng giao cuối; không sửa số kiện, số phải nộp hoặc xác nhận đã nộp đủ để che chênh lệch. Kết quả hàng hóa dựa trên chứng cứ hàng hóa, không dựa trên việc cân tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn có ba kiện không thể được dùng như một đơn vị vật lý duy nhất trong phép đối chiếu cấp kiện?
2. Khi `|M| = |U| + |R|`, có thể bỏ qua kiểm tra `U ∩ R` và danh tính từng mã không? Vì sao?
3. Xác nhận bao niêm phong có năm kiện khai báo khác kiểm đếm năm kiện con ở điểm nào?
4. Vì sao một kiện đã quét ở bãi chưa chắc đã được kho nhận trách nhiệm hoặc được giao thành công cho người nhận cuối?
5. Nếu hai thiết bị tạo sự kiện trái nhau và không có thứ tự đáng tin cậy, tại sao không chọn bản ghi máy chủ nhận sau cùng?
6. Đóng có ngoại lệ khác “đã khớp” thế nào, và điều gì cần làm nếu hiệu chỉnh sau chốt làm thay đổi kết quả đã ký?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Xem đáp án Câu 1–6</summary>

1. **Vận đơn là tham chiếu vận chuyển, kiện là đơn vị vật lý.** Ba kiện có thể ở ba vị trí hoặc được nhận từng phần; cần mã kiện riêng hoặc khóa tương đương để không gộp mất kiện chưa được xác minh.
2. **Không.** Hai mã khác nhau có thể bù số giữa thiếu và ngoài kê; một mã trùng hai vị trí cũng làm số lượng sai nghĩa. Cần kiểm tập danh tính, giao vị trí và phân luồng trước khi dùng tổng như kiểm tra hỗ trợ.
3. **Khác cấp bằng chứng.** Kiểm bao chứng minh mã bao, vị trí và tình trạng niêm phong theo phương pháp được duyệt; số năm kiện vẫn là khai báo nếu chưa kiểm con. Chỉ bàn giao theo cấp bao nếu quy trình chấp thuận và ghi rõ căn cứ, không ghi là đã kiểm từng kiện.
4. **Ba sự kiện phục vụ ba trách nhiệm khác nhau.** Quét có thể chỉ chứng minh hiện diện ở khu chờ hoặc khu cách ly; kho cần chấp thuận bàn giao theo danh sách. Giao thành công còn cần bằng chứng giao cuối/POD đúng lần giao, không được suy từ dỡ trung chuyển.
5. **Giờ nhận chỉ nói về truyền dữ liệu.** Mất kết nối có thể làm thao tác cũ đến muộn; chọn bản ghi cuối sẽ đảo vị trí sai. Khi không xác định được quan hệ nghiệp vụ, phải mở xung đột và kiểm hiện trường trước khi chốt.
6. **Đóng có ngoại lệ giữ nguyên sai lệch cùng phê duyệt và người theo dõi, không tuyên bố mọi điều kiện đều khớp.** Nếu hiệu chỉnh ảnh hưởng biên bản đã ký, cần lưu dấu sửa có lý do/thẩm quyền và mở lại hoặc phát hành phiên bản điều chỉnh theo quy trình; không sửa lặng lẽ kết quả cũ.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi xác định đủ chuyến/chặng, phương tiện/khoang, điểm dừng và lần ghé; không lẫn chuyến trước.
- [ ] Bảng kê gốc có mã/phiên bản; tập dự kiến dỡ và giữ phân chia đầy đủ, không giao nhau, ở cùng cấp đơn vị đếm.
- [ ] Danh sách tại điểm nhận và trên xe có mã kiện, vị trí, mốc chốt và bằng chứng xác minh; phần chưa tiếp cận được ghi rõ là chưa xác minh.
- [ ] Báo cáo tính riêng thiếu, ngoài kê, mâu thuẫn vị trí, dỡ thiếu và dỡ nhầm; mỗi chỉ số mở được danh sách mã tương ứng.
- [ ] Ca thử tổng số khớp nhưng có một kiện thiếu và một kiện ngoài kê vẫn bị chặn đóng bình thường.
- [ ] Truyền lại cùng mã sự kiện không cộng hiệu lực; dỡ/xếp trả hợp lệ cùng kiện vẫn giữ đủ lịch sử và đúng một vị trí cuối.
- [ ] Ca sự kiện đến muộn không đảo vị trí theo giờ nhận; hai nguồn mâu thuẫn không rõ thứ tự được chuyển xác minh.
- [ ] Thiết bị/lô dữ liệu chờ hiển thị rõ; đóng bình thường bị chặn khi dữ liệu chưa đủ và không có căn cứ dự phòng phù hợp.
- [ ] Nhận một phần chỉ cập nhật kiện có bằng chứng và danh sách nhận trách nhiệm; không tự hoàn tất toàn đơn/vận đơn hoặc tạo POD.
- [ ] Biên bản phân biệt hiện diện với nhận trách nhiệm, ghi rõ tình trạng hỏng và cấp kiểm bao/kiện nếu có.
- [ ] Đóng ngoại lệ lưu đúng người duyệt, phạm vi, lý do, điều kiện đi tiếp, người xử lý và hạn xử lý; hiệu chỉnh sau chốt có dấu vết/phiên bản.
- [ ] Lệch COD được đối soát riêng với chứng từ tiền và liên kết đúng hồ sơ; không thay số kiện hoặc bù tiền để làm cân báo cáo hàng.

## Tổng kết

Điểm cốt lõi: **đối chiếu đúng là chứng minh từng kiện đang ở đâu, có nên ở đó không và ai đang chịu trách nhiệm, chứ không chỉ làm cho hai tổng số bằng nhau.** Đóng hoạt động dỡ tải, hoàn tất chuyến, giao hàng thành công và đối soát COD là các quyết định khác nhau, mỗi quyết định cần bằng chứng đúng phạm vi.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình chia sẻ sự kiện truy xuất, danh tính đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ; dùng để thiết kế ý nghĩa nhật ký dỡ/xếp trả, không chỉ lưu lượt đọc mã.
2. [GS1 — Logistic Label Guideline, tra trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra cứu nhãn logistics và SSCC cho đơn vị logistics; dùng làm rõ định danh bao/pallet và cấp bằng chứng, tránh nhầm đơn vị gom với kiện con đã kiểm đếm.
3. [UNECE/UN/CEFACT — UN/EDIFACT, thông điệp RECADV](https://unece.org/trade/uncefact): Tra cứu Receiving Advice và cách mô tả xác nhận nhận hàng, tham chiếu chứng từ và chênh lệch nhận; dùng tham khảo cấu trúc trao đổi kết quả nhận so với bảng kê.

Các nguồn trên hỗ trợ chuẩn hóa định danh, sự kiện và thông điệp; không thay thế quy trình nội bộ về người được duyệt ngoại lệ, nhận trách nhiệm hoặc cho phép phương tiện rời bến.
