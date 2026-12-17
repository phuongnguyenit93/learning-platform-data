# Kiểm đếm hàng trước khi rời bưu cục giao để chuyển hoàn

> **Trọng tâm bài học:** Thiết kế chốt kiểm đếm để từng kiện chuyển hoàn được đối chiếu với bảng kê còn hiệu lực, tình trạng thực tế và bằng chứng bàn giao. **Nguyên tắc cốt lõi:** Chỉ xác nhận phần hàng đã nhận diện và chuyển giao có căn cứ; số lượt quét hoặc tổng số bằng nhau không thay thế việc khớp đúng mã kiện và trách nhiệm giữ hàng.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và đơn vị gom khi xác định đơn vị kiểm đếm.
- Tính tập thiếu, thừa và đủ điều kiện xuất từ bảng kê dự kiến và kết quả kiểm thực tế.
- Thiết kế quy tắc chặn hoặc tách ngoại lệ đối với quét trùng, niêm phong bất thường, bản kê cũ và dữ liệu chưa đồng bộ.
- Kiểm chứng từng mốc đã kiểm, đã bàn giao và đã rời bưu cục bằng bằng chứng đúng phạm vi.
- Đối chiếu phần giao thành công và bảng kê COD để không chuyển sai trạng thái hàng hoặc xóa khoản tiền đã thu.

## Mục đích và ranh giới kiểm đếm

Kiểm đếm trước chuyển hoàn là chốt đối chiếu giữa **hàng thực tế tại bưu cục giao**, **danh sách kiện được phép hoàn** và **bằng chứng bàn giao cho chặng tiếp theo**. Công việc này trả lời bốn câu hỏi: kiện nào được đi, thực tế có bao nhiêu kiện, tình trạng từng kiện ra sao và ai chịu trách nhiệm sau khi nhận bàn giao.

Phạm vi bài học là hàng hóa thông thường, không nguy hại, được xử lý theo quy trình được phê duyệt. Không hướng dẫn mở hàng trái thẩm quyền, sửa nhãn để vượt kiểm soát hoặc hợp thức hóa chênh lệch. Quyết định có được hoàn hay phải tiếp tục giao cần có trước bước này; kiểm đếm không tự thay thế quy tắc về số lần giao, yêu cầu của người gửi hoặc phê duyệt hoàn.

Một chuyến hoàn có thể đi từ bưu cục giao tới kho trung chuyển trước khi về người gửi. Vì vậy:

- Bàn giao ra khỏi bưu cục chưa phải người gửi đã nhận lại hàng.
- Quét vào danh sách dự kiến chưa phải đã bàn giao vật lý.
- Đếm đủ số kiện chưa chứng minh đúng mã kiện hoặc đủ hàng bên trong.
- Đối chiếu hàng hoàn không thay thế đối soát tiền COD và phí dịch vụ.

Kết quả cần đạt là một danh sách xuất hoàn xác định được từng kiện, có bằng chứng kiểm đếm, chênh lệch được phân loại và có người nhận trách nhiệm. Những kiện chưa đủ điều kiện phải được giữ lại hoặc xử lý theo ngoại lệ có thẩm quyền, không bị che trong một tổng số “đã khớp”.

## Những đối tượng phải tách biệt

| Đối tượng | Ý nghĩa trong kiểm đếm chuyển hoàn | Không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu phục vụ của khách hàng | Một đơn hàng không nhất thiết bằng một kiện |
| Kiện hàng | Đơn vị vật lý có mã nhận diện để lưu giữ và bàn giao | Hai lượt quét cùng mã không tạo ra hai kiện |
| Vận đơn | Chứng từ hoặc hồ sơ dịch vụ vận chuyển, liên kết theo mô hình của đơn vị vận hành | Một vận đơn có thể quản lý nhiều kiện; không mặc định số vận đơn là số kiện |
| Lần giao | Một lần thực hiện giao tới người nhận, có kết quả và bằng chứng riêng | Lần giao thất bại không tự chứng minh kiện đã được nhập lại bưu cục |
| Lô/bảng kê chuyển hoàn | Nhóm kiện dự kiến hoặc thực tế bàn giao cùng một chặng | Tạo bảng kê không làm thay đổi nơi giữ hàng |
| Bao, lồng hoặc đơn vị gom | Vật chứa nhiều kiện trong khai thác | Một bao không phải một kiện hàng của khách; cần quan hệ bao–kiện |
| Dòng hàng bên trong | Mặt hàng, số lượng theo chứng từ của đơn | Không nhìn thấy nội dung của kiện niêm phong chỉ từ mã quét bên ngoài |

Phân tích nghiệp vụ phải chốt **đơn vị kiểm đếm**. Nếu bàn giao theo kiện thì tổng số cần khớp là số mã kiện hợp lệ khác nhau. Nếu có gom bao, ghi thêm số bao và bảng ánh xạ kiện thuộc bao nào; không thay tổng kiện bằng tổng bao. Khi hợp đồng cho phép giao một phần, phải xác định phần đã giao và phần còn lại bằng mã kiện hoặc chi tiết hàng đã được kiểm soát, không gán toàn bộ đơn sang “hoàn” chỉ vì một phần chưa giao được.

Với kiện còn nguyên niêm phong, kết luận phù hợp là “đúng mã, đúng số kiện, ghi nhận tình trạng ngoài và niêm phong”. Chỉ kết luận đủ số lượng hàng bên trong khi có bước kiểm hàng được phép, chứng từ đối chiếu và người thực hiện có thẩm quyền. Mở kiện để kiểm nội dung, nếu được phép, phải tạo bằng chứng mở, kiểm, đóng gói lại và liên kết nhãn cũ–mới theo quy trình; không làm mất lịch sử nhận diện.

## Chuẩn bị một đợt kiểm đếm

### Chốt danh sách và khu vực vật lý

Bưu cục tập hợp hàng vào khu vực chờ hoàn, tách khỏi hàng tiếp tục giao và hàng chờ làm rõ. Mỗi vị trí cần được nhận biết để tránh một kiện xuất hiện trong hai nhóm. Người phụ trách lập danh sách dự kiến từ các hồ sơ đã có quyết định hoàn và ghi phiên bản, thời điểm chốt, bưu cục xuất, chặng nhận tiếp theo.

Tối thiểu cần có:

- Mã lô hoàn và phiên bản bảng kê.
- Mã kiện, liên kết vận đơn và đơn hàng để tra cứu.
- Lý do hoàn, bằng chứng liên quan và trạng thái phê duyệt nếu quy trình yêu cầu.
- Kết quả lần giao gần nhất đã xác minh; sự kiện nhận hàng trở lại bưu cục.
- Tình trạng bao gói, mã niêm phong nếu có, số lượng kiểm được theo phạm vi được phép.
- Số tiền COD còn phải thu cho phần hàng này, số đã thu và tham chiếu chứng từ tương ứng.
- Người kiểm, người duyệt ngoại lệ, người bàn giao và người nhận theo phân công thực tế.

Thời điểm chốt là ranh giới để tái lập kết quả, không có nghĩa được bỏ qua sự kiện hợp lệ đến muộn. Khi bổ sung, loại bỏ hoặc thay kiện sau chốt, phải tạo phiên bản mới, kiểm lại phần bị ảnh hưởng và xác nhận lại trước khi dùng để bàn giao.

### Xác nhận quyền giữ hàng và điều kiện hoàn

Một mã có trạng thái “chờ hoàn” nhưng hàng đang ở nhân viên giao nhận chưa đủ điều kiện đưa vào số thực có của bưu cục. Cần chứng minh hàng đã được nhận trở lại hoặc xác minh đúng nơi giữ hiện tại.

Tương tự, kiện đang có yêu cầu dừng hoàn hoặc đổi hướng chưa xử lý không được lặng lẽ đi theo danh sách cũ. Người kiểm đếm ghi nhận và chuyển người có quyền giải quyết; họ không tự sửa kết quả lần giao, quyết định hoàn hay số tiền phải thu để làm danh sách khớp.

## Quy trình từ đếm thực tế đến bàn giao

Sơ đồ thể hiện chốt quyết định theo từng kiện; lô có thể tách phần đạt chỉ khi quy trình cho phép và đã có bảng kê mới được xác nhận. Nhánh chờ xử lý không được mặc định là đã có mặt vật lý nếu kiện đang thiếu.

```mermaid
flowchart TD
    A["Chốt danh sách dự kiến và phiên bản"] --> B["Nhận diện kiện và kiểm tình trạng thực tế"]
    B --> C["Đối chiếu mã hai chiều và kiểm điều kiện hoàn"]
    C --> D{"Đủ căn cứ xuất kiện?"}
    D -->|Không| E["Ghi sai lệch, vị trí hoặc nơi giữ cần xác minh"]
    E --> F["Người có thẩm quyền xử lý và kiểm lại phần ảnh hưởng"]
    F --> C
    D -->|Có| G["Chốt bảng kê thực tế còn hiệu lực"]
    G --> H["Đối chiếu lúc xếp hàng và xác nhận thực nhận"]
    H --> I{"Thực nhận khớp phạm vi xác nhận?"}
    I -->|Không| E
    I -->|Có| J["Lưu bằng chứng bàn giao và chuyển trách nhiệm"]
    J --> K["Ghi mốc rời bưu cục khi có bằng chứng riêng"]
```

### 1. Nhận diện và kiểm từng kiện

Đối chiếu mã quét với mã đọc được trên nhãn và danh sách dự kiến. Ghi tình trạng ngoài, dấu hiệu rách, ướt, móp hoặc sai niêm phong nếu có. Ảnh chụp cần đủ hỗ trợ nhận diện và tình trạng; quyền truy cập, thời gian lưu và phạm vi thông tin phải theo quy định của đơn vị, tránh chụp dữ liệu khách hàng không cần thiết.

Nếu nhãn hỏng không đọc được, chuyển kiện sang khu chờ xác minh, dùng thông tin được phép để truy nguồn. Không đoán mã hoặc chọn một mã đang thiếu cho đủ số. Nếu hai vật thể cùng mang một mã, phải ghi nhận xung đột nhận diện; cơ chế chống quét trùng không được làm biến mất kiện vật lý thứ hai.

### 2. Đối chiếu theo mã và theo số lượng

Kiểm cả hai chiều:

- Từ danh sách sang thực tế: từng mã dự kiến đã có tại khu kiểm chưa?
- Từ thực tế sang danh sách: từng kiện tìm thấy đã có căn cứ nằm trong đợt hoàn chưa?

Tổng đúng không đủ: dự kiến ba kiện A, B, C nhưng thực có A, B, D vẫn sai dù cùng là ba. Khi phát hiện sai lệch, đếm lại tại vị trí, rà soát dấu vết nhận–di chuyển–bàn giao liên quan và ghi người chịu trách nhiệm xác minh. Không chuyển ngay kết luận “mất hàng” chỉ từ một lượt tìm chưa thấy.

### 3. Tách kiện đạt và kiện chờ xử lý

Một kiện chỉ thuộc nhóm được phép xuất khi đồng thời:

1. Xác định được danh tính và quan hệ với hồ sơ hoàn.
2. Có mặt, nằm trong quyền quản lý của điểm đang bàn giao.
3. Có quyết định hoàn còn hiệu lực và đúng chặng nhận.
4. Tình trạng bao gói đáp ứng quy trình hoặc có xử lý ngoại lệ được chấp thuận.
5. Không có xung đột nghiệp vụ chưa được giải quyết làm mất căn cứ bàn giao.

Hàng thiếu, hàng thừa, sai mã, hỏng bao hoặc chờ xác minh được quản lý thành danh sách riêng kèm vị trí và người xử lý. Không dùng một trạng thái “lỗi” chung làm mất lý do. Kiện thiếu chỉ là dòng cần xác minh, không phải vật thể đã nằm trong khu cách ly.

### 4. Chốt bảng kê xuất thực tế

Bảng kê cuối chỉ gồm các kiện đã đạt điều kiện. Kiện bị loại khỏi đợt xuất vẫn giữ lịch sử thuộc bản dự kiến, lý do loại và người phê duyệt. Không sửa ngược bản cũ để tạo cảm giác chưa từng có sai lệch.

Ghi rõ số kiện, số đơn vị gom nếu có và quan hệ chứa. Nếu đóng bao sau kiểm, kiểm soát quá trình từ khu đã kiểm tới lúc đóng bao, ghi mã niêm phong và số kiện trong bao. Bao mở lại hoặc thay kiện làm mất hiệu lực xác nhận cũ đối với phần bị tác động, cần kiểm lại và cập nhật phiên bản.

### 5. Kiểm tra lúc xếp hàng và xác nhận bàn giao

Trước khi xác nhận xuất, đối chiếu hàng thực lên phương tiện hoặc sang bên nhận với bản bảng kê cuối. Quét kiểm đếm tại khu chờ không tự chứng minh kiện đã được xếp lên xe. Nếu quy trình chỉ quét ở một chốt, phải có kiểm soát vật lý và xác nhận đủ để chứng minh hàng đã đi qua chốt bàn giao, không chỉ đã có trong khu chờ.

Người giao và người nhận xác nhận phạm vi thực nhận: mã kiện hoặc đơn vị gom kèm danh sách con, tình trạng, thời điểm, chặng đến và các bảo lưu. Số thực nhận ít hơn bảng kê thì chỉ xác nhận phần thực nhận, xử lý phần còn lại trước khi đóng lô hoặc tách đợt theo quy trình. Không buộc người nhận ký tổng số dự kiến khi chưa nhận đủ.

Tách các mốc “đã kiểm đủ”, “đã bàn giao” và “đã rời bưu cục”. Mốc rời bưu cục có thể theo sự kiện xuất cổng hoặc xác nhận vận hành tương ứng; tên trạng thái cần được thống nhất. Điểm trung chuyển hoặc người gửi nhận sau đó là một mốc khác với bằng chứng riêng.

## Đối chiếu bằng dữ liệu và xử lý sự kiện bất thường

### Mô hình đối chiếu tối thiểu

Gọi:

- `D`: tập mã kiện trong danh sách dự kiến đã chốt.
- `T`: tập mã kiện thực tế đã nhận diện trong phạm vi kiểm đếm.
- `H`: tập mã kiện tìm thấy nhưng phải giữ lại vì chưa đạt điều kiện xuất.
- `X`: tập mã kiện được phép xuất sau giải quyết sai lệch, thuộc `D ∩ T` và không thuộc `H`.

Khi chưa có thay đổi được duyệt:

```text
Thiếu so với dự kiến = D \ T
Thừa so với dự kiến  = T \ D
Có mặt đúng dự kiến = D ∩ T
Số lượt quét        ≠ số kiện khác nhau
```

`X` chỉ được mở rộng sau khi bổ sung hợp lệ vào một phiên bản danh sách mới và kiểm tra đầy đủ. Không lấy phần thừa bù cho phần thiếu. Khi đối chiếu theo tập mã, cần xử lý xung đột hai kiện trùng mã trước; tập mã riêng lẻ không phát hiện đủ vấn đề này nếu vận hành chỉ dựa vào bộ lọc quét trùng.

### Nhật ký cần giữ để giải thích kết quả

Nhật ký quét mã nên lưu mã sự kiện, mã kiện, loại thao tác, người dùng, thiết bị, điểm xử lý, thời điểm phát sinh và thời điểm hệ thống nhận. Khi có lô/bảng kê, ghi cả mã lô và phiên bản được thao tác. Những trường này giúp trả lời “người nào đã ghi nhận kiện nào tại chốt nào”, không chỉ “trạng thái hiện tại là gì”.

| Tình huống | Quy tắc nghiệp vụ cần chốt | Kết quả mong muốn |
|---|---|---|
| Cùng một kiện bị quét hai lần tại cùng bước | Xử lý lặp không tăng số kiện hay tạo thêm bàn giao; vẫn lưu dấu vết lần quét | Một kiện được tính một lần trong phạm vi lô |
| Hai kiện vật lý mang cùng mã | Tách thành ngoại lệ nhận diện, không coi là quét lặp bình thường | Chưa xuất khi chưa xác minh được danh tính theo quy trình |
| Một kiện bị đưa vào hai lô đang hiệu lực | Kiểm tra quyền sở hữu lô và chặng đang xử lý | Chỉ một lô được quyền xuất tại thời điểm đó |
| Sự kiện giao thất bại đến sau sự kiện nhận lại bưu cục | Xem thời điểm thực tế, lần giao và chứng cứ; không lấy bản tin đến sau ghi đè vô điều kiện | Lịch sử đúng trình tự nghiệp vụ, không tự đẩy hàng quay lại bước cũ |
| Bản tin cũ “đang giao” đến sau khi đã bàn giao hoàn | Xác định sự kiện thuộc lần giao cũ hay có thao tác mới hợp lệ | Không mở lại lần giao hoặc đảo trách nhiệm chỉ vì thứ tự đồng bộ |
| Thiết bị mất kết nối lúc kiểm | Phân biệt dữ liệu tạm trên thiết bị với dữ liệu đã được máy chủ chấp nhận | Không báo đã xác nhận tập trung khi vẫn còn bản tin chưa đồng bộ |
| Sau chốt phát sinh yêu cầu giữ hàng | Kiểm tra hiệu lực yêu cầu và vị trí hàng, dừng phạm vi bị ảnh hưởng khi còn quyền kiểm soát | Không tiếp tục xuất dựa vào bản kê đã lỗi thời |

Không chọn cứng “thời gian máy quét” làm nguồn sự thật duy nhất vì đồng hồ thiết bị có thể sai. Với sự kiện mâu thuẫn, đối chiếu các lần bàn giao, vị trí thực tế, lần giao và người chịu trách nhiệm. Sửa sai bằng sự kiện điều chỉnh có lý do và thẩm quyền, không xóa lịch sử quét để làm báo cáo đẹp.

### Mất kết nối không phải đã hoàn tất

Trong chế độ thông thường, chỉ chốt xuất khi các sự kiện bắt buộc đã được tiếp nhận và đối chiếu thành công. Màn hình thiết bị phải phân biệt “đã lưu tạm”, “đã đồng bộ” và “bị từ chối/xung đột”. Đồng bộ lại cùng một sự kiện không được cộng thêm kiện hoặc ghi thêm lần chuyển trách nhiệm.

Nếu vận hành có phương án bàn giao khi mất kết nối được phê duyệt, cần quy định sẵn cách nhận diện bảng kê, khóa phạm vi hàng, bằng chứng hai bên, người cho phép và thời hạn đối chiếu sau đó. Không tự tạo phương án ứng biến. Trong thời gian chưa đối chiếu, thể hiện rõ đây là bàn giao theo ngoại lệ chưa hoàn tất xác nhận hệ thống; vẫn phải lưu trách nhiệm vật lý theo chứng từ thực tế. Nếu không có phương án được phép, giữ hàng chờ xử lý kết nối và thông báo người phụ trách.

## Giao một phần, bằng chứng giao hàng và tiền COD

### Không hoàn lại phần đã giao

Khi giao một phần được hợp đồng và quy trình cho phép, bằng chứng giao hàng phải chỉ rõ phần nào người nhận đã nhận, phần nào bị từ chối hoặc chưa giao, số tiền phải thu cho phần được nhận và số thực thu. Nếu thông tin chỉ có ở cấp đơn hàng trong khi đơn có nhiều kiện, chưa đủ cơ sở để tự chọn kiện nào đi hoàn.

Một kiện đã giao thành công không xuất hiện lại trong lô hoàn chỉ vì đơn hàng tổng chưa hoàn thành. Ngược lại, hàng còn lại cần mã nhận diện và số lượng theo phạm vi được phép kiểm. Nếu hàng đã được tách hoặc đóng gói lại hợp lệ, phải có liên kết để truy vết từ phần giao ban đầu sang kiện hoàn hiện tại.

### Tách đối chiếu tiền khỏi đối chiếu hàng

Có ít nhất ba con số khác nhau:

1. COD dự kiến theo dịch vụ và theo phần hàng được nhận.
2. COD thực tế đã thu theo chứng từ giao nhận tiền.
3. Tiền thực tế đã nộp, đã đối soát hoặc còn phải bàn giao theo bảng kê COD.

COD ghi trên nhãn của phần hàng bị hoàn có thể là số lẽ ra thu nếu giao thành công, không phải tiền mặt đang nằm cùng kiện và không tự động là khoản nhân viên phải nộp. Khi chuyển hoàn, không đưa khoản chưa thu vào “đã thu”, không xóa khoản thực tế đã thu và không tự suy ra người gửi được hoàn tiền hoặc phí hoàn là bao nhiêu. Những việc đó theo thỏa thuận dịch vụ và quy trình tài chính riêng.

Khi số tiền trên bằng chứng giao hàng khác bảng kê COD, mở sai lệch tiền với tham chiếu đơn, kiện, lần giao, người thu và chứng từ. Có được chuyển kiện hoàn trong lúc sai lệch tiền còn mở hay không phải có quy tắc rõ của đơn vị: trường hợp được phép cần chỉ định người tiếp tục xử lý tiền; trường hợp bị chặn cần nêu điều kiện gỡ chặn. Không mặc định sửa số tiền cho khớp hoặc giữ mọi kiện vô thời hạn vì một chênh lệch không liên quan.

Trong mô hình bài này, tiền mặt không đi cùng kiện hoàn. Nếu đơn vị có quy trình bàn giao tiền riêng thì phải ghi nhận trên chứng từ và luồng trách nhiệm riêng, không cộng số phong bì tiền vào số kiện hàng hoàn.

## Sản phẩm mẫu: số quét đúng chưa chắc chuyến hoàn đúng

Tất cả mã, thời điểm và số tiền dưới đây là dữ liệu giả định phục vụ học tập. Đợt kiểm được chốt lúc 14:00 tại bưu cục BC-A, dự kiến đi điểm trung chuyển TT-B. Bảng kê `HC-17/v1` có bốn kiện:

| Mã kiện | Bối cảnh đã xác minh | Kết quả kiểm thực tế |
|---|---|---|
| K101-B | Đơn O101 có hai kiện; K101-A đã giao hợp lệ, K101-B được duyệt hoàn | Có mặt, nguyên niêm phong, quét một lần |
| K102 | Người nhận từ chối, đã nhận lại bưu cục, được duyệt hoàn | Có mặt, nguyên niêm phong, bị quét hai lần |
| K103 | Được duyệt hoàn | Có mặt, niêm phong ngoài bất thường; chưa có xác nhận xử lý |
| K104 | Có trên danh sách dự kiến | Chưa tìm thấy ở khu kiểm; cần xác minh vị trí và người giữ |

Ngoài ra, K105 có mặt tại khu kiểm và được quét một lần nhưng không thuộc bảng kê. Sau xác minh ban đầu, K105 vẫn chưa có căn cứ thêm vào đợt hoàn nên giữ riêng. K103 được giữ lại chờ xử lý niêm phong. Chưa có ngoại lệ được duyệt cho K103 hoặc K104.

### Đối chiếu số lượng

Có năm lượt quét: K101-B một lượt, K102 hai lượt, K103 một lượt, K105 một lượt. Nhưng chỉ có bốn kiện vật lý khác nhau được xác nhận tại khu kiểm.

```text
D = {K101-B, K102, K103, K104}       → 4 kiện dự kiến
T = {K101-B, K102, K103, K105}       → 4 kiện tìm thấy
D \ T = {K104}                      → 1 kiện chưa tìm thấy
T \ D = {K105}                      → 1 kiện ngoài danh sách
D ∩ T = {K101-B, K102, K103}         → 3 kiện có mặt đúng dự kiến
X = {K101-B, K102}                   → 2 kiện đủ điều kiện xuất
```

Kết luận không phải “bốn dự kiến, bốn thực tế, đã khớp”. Cũng không phải năm kiện vì có năm lượt quét. Bảng kê `HC-17/v2` chỉ cho xuất hai kiện K101-B và K102, sau khi được xác nhận theo quy trình.

Sau khi bàn giao đúng hai kiện này, kiểm soát vật lý tại khu kiểm là:

- Bốn kiện ban đầu tìm thấy = hai kiện bàn giao + hai kiện giữ lại K103, K105.
- Bốn kiện trong bản dự kiến = hai kiện bàn giao + một kiện giữ lại K103 + một kiện chưa tìm thấy K104.

K104 vẫn là hồ sơ cần xác minh, không được ghi là một kiện đang được giữ tại khu. K105 không được dùng để bù K104. Bản v1, lý do thay đổi và kết quả xác minh phải tra lại được.

### Đối chiếu phần giao và COD

Giả định O101 được phép giao một phần. Số tiền COD được phân bổ và xác nhận cho K101-A là 180.000 đồng, cho K101-B là 120.000 đồng. Bằng chứng giao hàng xác nhận K101-A đã giao và đã thu 180.000 đồng; K101-B chưa giao, chưa thu. K102 dự kiến COD 250.000 đồng nhưng bị từ chối, thực thu bằng 0.

Đối với hai kiện xuất hoàn trong v2:

- Tổng COD dự kiến nếu chúng được giao là 120.000 + 250.000 = **370.000 đồng**.
- Tổng COD thực thu trên chính hai kiện hoàn là **0 đồng**.
- Khoản 180.000 đồng đã thu của K101-A thuộc phần đã giao, vẫn phải đi qua đối soát COD bình thường; không bị xóa khi K101-B hoàn.

Nếu bảng kê nộp tiền của K101-A chỉ ghi 170.000 đồng, sai lệch cần điều tra là **10.000 đồng** so với chứng từ thực thu 180.000 đồng. Không ghi thiếu 370.000 đồng chỉ vì hai kiện hoàn còn mang số COD dự kiến. Quyết định tiếp tục xuất hai kiện hay chờ xử lý tiền phải theo quy tắc gỡ chặn đã xác định, không suy từ số lượng kiện đã khớp.

### Bộ đầu ra hoàn chỉnh của HC-17

Để khép kín ví dụ, giả định bổ sung: người có thẩm quyền đã duyệt tách đợt, v2 thay v1; không có lệnh giữ đang hiệu lực trên K101-B và K102; dữ liệu bắt buộc đã đồng bộ. Trong cùng ngày giả định, kiểm viên NV-K1 chốt kiểm; quản lý QL-A duyệt v2 lúc 14:15; người giao NV-G1 và người nhận chặng BC-A → TT-B là NV-N1 xác nhận bàn giao lúc 14:20 trên biên bản BG-17; nhật ký xuất cổng XC-17 ghi hai kiện rời BC-A lúc 14:25. Các mã nhân sự và bằng chứng này đều là dữ liệu học tập. Kịch bản chính dùng bảng kê nộp COD đúng 180.000 đồng. Nhánh nộp 170.000 đồng ở trên là một ngoại lệ độc lập, không mặc định đã được giải quyết trong kịch bản chính.

| Thành phần đầu ra | Nội dung đã chốt trong kịch bản chính |
|---|---|
| Bảng kê xuất | HC-17/v2, BC-A → TT-B, thay HC-17/v1; kiểm viên NV-K1, QL-A duyệt 14:15; đúng hai kiện K101-B và K102, không gom bao trong ví dụ |
| Dòng K101-B | Thuộc O101, nguyên niêm phong ngoài; có quyết định hoàn và bằng chứng nhận lại; COD thực thu trên phần hoàn bằng 0 |
| Dòng K102 | Nguyên niêm phong ngoài; có quyết định hoàn và bằng chứng nhận lại; hai lượt quét chỉ tính một kiện; COD thực thu bằng 0 |
| Hồ sơ sai lệch | K103 có mặt, giữ tại khu chờ xử lý niêm phong của BC-A; K105 có mặt, giữ riêng vì ngoài bảng kê; K104 chưa xác định vị trí, không ghi là hàng đang giữ tại khu |
| Bằng chứng chuyển giao | BG-17 lúc 14:20: NV-G1 giao, NV-N1 thực nhận K101-B và K102 theo HC-17/v2, cả hai nguyên niêm phong ngoài, không có bảo lưu; trách nhiệm giữ hai kiện chuyển sang NV-N1 cho chặng tới TT-B |
| Kết thúc tại bưu cục | Đã bàn giao hai kiện lúc 14:20 theo BG-17; đã rời BC-A lúc 14:25 theo XC-17, cùng tham chiếu HC-17/v2. Chưa ghi TT-B hoặc người gửi đã nhận |
| Công việc còn mở | QL-A nhận phụ trách xử lý K103, xác minh K104 và xử lý hướng đi K105 tại BC-A; các hồ sơ này không đóng theo việc xuất hai kiện |

Đây là nội dung mẫu của bộ hồ sơ, không phải chứng từ thật: lúc triển khai phải điền người thực hiện, thời điểm và tham chiếu bằng chứng phát sinh thực tế, không sao chép dữ liệu giả định làm xác nhận vận hành.

**Bốn quyết định thiết kế cần giải thích được:**

1. **Lưu v1 cùng v2 thay vì sửa đè:** tái lập được vì sao ban đầu có bốn kiện dự kiến nhưng cuối cùng chỉ xuất hai; tránh mất dấu K104.
2. **Quản lý danh tính trước tổng số:** K105 không bù K104; chống quét lặp K102 không được che khuất trường hợp hai vật thể thật cùng mã.
3. **Tách kiểm đếm, bàn giao và rời điểm:** mỗi mốc cần bằng chứng phù hợp để không chuyển trách nhiệm khi kiện vẫn trên kệ.
4. **Tách phần hàng và phần tiền:** giữ nguyên giao thành công của K101-A và nghĩa vụ đối soát 180.000 đồng; không biến COD dự kiến 370.000 đồng thành tiền đã thu.

Nhánh biên: nếu K103 được xử lý niêm phong hợp lệ sau khi v2 đã bàn giao, không thêm ngược vào v2. Kiểm lại K103 và lập đợt mới hoặc phiên bản còn được phép thay đổi theo quy trình; bằng chứng phải cho thấy kiện này thực sự đi ở đợt nào.

## Tiêu chí nghiệm thu cho chốt kiểm đếm

Các tiêu chí dưới đây kiểm tra được bằng dữ liệu giả lập và quan sát vận hành. Đây là yêu cầu cho chốt nghiệp vụ, không phải kiểm thử kỹ thuật thiết bị.

| Điều kiện | Thao tác hoặc sự kiện | Kết quả cần thấy |
|---|---|---|
| Bản dự kiến có A, B, C; thực tế A, B, D | Người kiểm kết thúc đối chiếu | Hiện C thiếu, D thừa; không cho xác nhận “đủ” chỉ dựa tổng 3 |
| A đã được tính một lần trong lô | Quét lại A tại cùng bước | Tổng kiện không tăng; lưu được dấu vết quét lặp |
| Một kiện A đã ở lô đang hiệu lực | Thêm A vào lô khác | Cảnh báo hoặc chặn theo quy tắc; không tồn tại hai quyền xuất đồng thời |
| K101-A giao thành công, K101-B hoàn hợp lệ | Chốt lô chứa K101-B | Chỉ phần K101-B được hoàn; trạng thái và COD của K101-A không bị đảo |
| Một kiện được quét tại khu chờ nhưng còn trên kệ | Yêu cầu xác nhận đã bàn giao | Chưa được xác nhận chỉ từ lượt quét khu chờ; cần bằng chứng chuyển giao theo quy trình |
| Đã có v2 thay v1 | Người dùng dùng v1 để bàn giao | Phát hiện bản cũ; không đóng lô như thể v1 còn hiệu lực |
| Đã nhận lại hàng sau lần giao thất bại | Bản tin “đang giao” của lần cũ đồng bộ muộn | Không tự đảo trạng thái; đưa xung đột vào xử lý có truy vết nếu cần |
| Kiểm khi mất mạng, chưa đồng bộ | Mở màn hình chốt lô | Thấy rõ dữ liệu chưa xác nhận; chỉ dùng ngoại lệ nếu có phê duyệt hợp lệ |
| Hai kiện vật lý có nhãn cùng mã A | Kiểm thực tế phát hiện hai vật thể | Tạo sai lệch nhận diện; không coi một kiện là bản quét trùng và cho cả hai đi |
| Chứng từ thực thu 180.000, bảng kê nộp 170.000 | Đối chiếu COD | Ghi chênh 10.000 và người xử lý; không sửa tiền về 0 vì một phần đơn được hoàn |

Một kết quả kiểm đếm tốt còn cho phép truy từ dòng trên bảng kê cuối về lượt kiểm, người xác nhận, tình trạng kiện và bằng chứng bàn giao. Khi hỏi “K103 hiện ở đâu, ai đang giữ, vì sao chưa đi?”, hệ thống và khu hàng thực tế phải đưa ra câu trả lời tương thích.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Dự kiến ba, tìm thấy ba nên bấm đủ | Chỉ so tổng, bỏ sót một kiện thiếu và một kiện thừa | So hai chiều theo mã: dự kiến A, B, C; thực có A, B, D thì ghi C thiếu, D thừa, không cho D bù C |
| 2 | Hai lượt quét một mã được cộng hai kiện | Nhầm sự kiện với vật thể, làm phồng số bàn giao | Tính một kiện theo định danh trong đúng phạm vi, giữ nhật ký cả hai lượt; nếu thấy hai vật thể cùng mã thì mở ngoại lệ nhận diện |
| 3 | Chốt cả đơn hoàn vì một kiện bị từ chối | Không liên kết bằng chứng giao hàng theo phần đã nhận, làm đảo trạng thái phần đã giao | O101 phải giữ K101-A giao thành công, chỉ đưa K101-B đủ điều kiện vào lô hoàn |
| 4 | Cho rằng thiết bị báo lưu thành công là máy chủ đã chấp nhận | Không phân biệt lưu tạm với đồng bộ; có thể bàn giao theo bản kê thiếu sự kiện | Hiển thị rõ trạng thái đồng bộ, kiểm kết quả tiếp nhận; nếu chưa có phương án ngoại tuyến được duyệt thì chưa chốt xuất |
| 5 | Dùng bản kê cũ hoặc thêm kiện sau khi hai bên đã ký | Bỏ quản lý phiên bản, khiến chữ ký không còn đúng phạm vi thực nhận | Chặn bản đã bị thay thế; mọi thay đổi hợp lệ phải kiểm lại và xác nhận lại phạm vi bị ảnh hưởng, không sửa đè chứng từ đã hoàn tất |
| 6 | Quét ở khu chờ rồi coi là đã rời bưu cục | Nhầm vị trí kiểm với chốt chuyển giao, chuyển trách nhiệm sớm | Đối chiếu lúc xếp hàng, ghi xác nhận hai bên và mốc rời điểm riêng; thiếu bằng chứng mốc nào thì chưa xác nhận mốc đó |
| 7 | Xóa COD đã thu hoặc ghi tiền chưa thu thành tiền thiếu | Gộp nghĩa vụ tiền của cả đơn vào phần hoàn, tạo sai lệch đối soát giả | So bằng chứng giao hàng với bảng kê COD theo phần giao; thực thu 180.000, nộp 170.000 thì mở lệch 10.000, không ghi lệch 370.000 theo COD dự kiến phần hoàn |

## Bài thực hành

Các bài độc lập dùng dữ liệu giả định, không cộng dồn lô hoặc tiền giữa các bài. Chỉ áp dụng cho hàng thông thường và quy trình được phép.

### Bài 1. Đối chiếu cơ bản và dữ liệu chưa đồng bộ

Một bưu cục có bản dự kiến hoàn HC-22/v1 gồm ba kiện M1, M2, M3. Tại khu kiểm có M1 nguyên vẹn, M2 nguyên vẹn và M4 không nằm trong danh sách. M1 bị quét hai lần. M2 được quét khi thiết bị mất kết nối và sự kiện chưa đồng bộ. M3 chưa tìm thấy. M4 chưa có quyết định hoàn. Đơn vị chưa cho phép bàn giao ngoại tuyến. Không có dữ kiện sai lệch tiền trong tình huống này.

Yêu cầu đầu ra: bảng phân loại từng mã và trả lời đủ bốn ý:

- a. Có bao nhiêu kiện vật lý khác nhau trong khu và bao nhiêu mã dự kiến chưa tìm thấy?
- b. Có thể kết luận đã đủ ba kiện để xuất không? Nêu từng điểm ngăn cản kết luận đó.
- c. Cần làm gì với M2 mà không sửa thời điểm hoặc dựng bằng chứng quét mới?
- d. Nếu sau đó M2 đồng bộ thành công, không có xung đột và đủ điều kiện khác, danh sách có thể xuất gồm những kiện nào? Những việc gì vẫn còn mở?

### Bài 2. Quét lặp hay xung đột nhãn

Bảng kê HC-23/v1 dự kiến N1 và N2. Khu kiểm có ba vật thể: hai thùng đều dán nhãn N1 và một thùng nhãn N2. Nhật ký có ba lượt N1 do một thùng bị quét hai lần, một lượt N2. Cả ba thùng còn niêm phong, chưa bàn giao; không được tự mở hoặc thay nhãn khi chưa xác minh. Đơn vị cho phép tách đợt sau khi duyệt, N2 đã đủ mọi điều kiện còn lại.

Yêu cầu đầu ra: nêu số vật thể, số mã khác nhau, nhóm được đề xuất xuất và nhóm chờ; đề xuất hai kiểm soát để không nhầm xung đột nhãn với sự kiện quét lặp.

### Bài 3. Thứ tự sự kiện và quyền chuyển trách nhiệm

Lô HC-24/v2 có P1 đã kiểm đủ, dữ liệu bắt buộc đã đồng bộ. Nhật ký ghi nhận: lần giao L1 thất bại lúc 09:00; bưu cục nhận lại lúc 10:00; kiểm chờ hoàn lúc 14:00. Lúc 14:10 máy chủ nhận bản tin “đang giao” phát sinh lúc 08:00 của chính L1. Khi xếp hàng, P1 vẫn nằm trên kệ và người nhận chưa ký. Đồng hồ thiết bị trong bài đã được xác minh phù hợp; không có lần giao mới hay yêu cầu đổi hướng.

Yêu cầu đầu ra: xác định trạng thái nghiệp vụ có căn cứ lúc 14:10; nêu cách xử lý bản tin muộn và hai điều kiện/bằng chứng còn thiếu trước khi có thể ghi “đã rời bưu cục”. Không thiết kế theo nguyên tắc bản tin nhận sau luôn thắng.

### Bài 4. Thiết kế nghiệm thu giao một phần và COD

Đơn O500 có Q1 và Q2, được phép giao một phần. Bằng chứng lần giao L5 xác nhận Q1 đã giao, thực thu 240.000 đồng; Q2 bị từ chối, chưa thu, COD dự kiến của Q2 là 160.000 đồng. Bảng kê nộp tiền ghi 230.000 đồng, cùng tham chiếu L5. Q2 đã nhận lại, được duyệt hoàn, nguyên niêm phong và đủ điều kiện kiểm đếm; Q1 không có tại bưu cục. Quy tắc nội bộ trong bài cho phép xuất Q2 khi sai lệch tiền còn mở, miễn có hồ sơ sai lệch và người phụ trách COD nhận xử lý.

Yêu cầu đầu ra: tính chênh lệch tiền, lập dòng xuất hoàn và dòng việc tiền còn mở; viết ba tiêu chí Given–When–Then cho phần hàng, phần tiền và điều kiện cho phép xuất. Không sửa chứng từ gốc để làm hai số bằng nhau.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

- a. Có ba kiện vật lý M1, M2, M4; một mã dự kiến chưa tìm thấy là M3. M1 chỉ tính một kiện dù có hai lượt quét.
- b. Chưa đủ căn cứ xuất theo v1: M3 thiếu, M4 thừa và chưa có quyết định hoàn, M2 chưa có xác nhận đồng bộ. Tổng thực tế bằng tổng dự kiến không làm chúng trở thành cùng một tập kiện.
- c. Giữ M2 trong phạm vi kiểm soát, khôi phục kết nối và đồng bộ sự kiện gốc; đối chiếu kết quả tiếp nhận và xung đột trước khi chốt. Không tạo sự kiện bàn giao giả hoặc coi dữ liệu tạm là xác nhận tập trung.
- d. Sau khi M2 được xác nhận, có thể lập bản được duyệt cho M1 và M2 nếu mọi điều kiện xuất đều đạt. Vẫn phải kiểm lúc xếp hàng, lập bằng chứng bàn giao thực tế và ghi mốc rời bưu cục theo quy trình. M3 tiếp tục được xác minh vị trí/trách nhiệm; M4 giữ riêng để xác định hướng xử lý, không tự biến cả hai thành đã hoàn tất.

Bảng phân loại: M1 có mặt, cần kiểm đủ điều kiện khác; M2 có mặt nhưng chưa đồng bộ; M3 chưa tìm thấy; M4 có mặt ngoài danh sách, chưa được phép hoàn. Cách tách này giữ rõ sự khác nhau giữa tồn vật lý và đủ điều kiện xuất.

**Bài 2.** Có ba vật thể, hai mã khác nhau N1 và N2; bốn lượt quét không phải bốn kiện. Giữ riêng cả hai vật thể mang N1 để người có thẩm quyền xác minh danh tính và lịch sử nhận, không tự chọn một thùng N1 “đúng”. Đề xuất N2 xuất theo bản tách đợt được duyệt; trước khi bàn giao vẫn phải đối chiếu thực nhận. Hai kiểm soát là đối chiếu số vật thể với định danh ngay tại khu kiểm và ghi hồ sơ xung đột nhận diện tách khỏi đánh dấu quét lặp. Chúng ngăn bộ lọc quét trùng che mất vật thể thứ hai.

**Bài 3.** P1 có căn cứ ở mốc đã nhận lại, đã kiểm chờ hoàn, chưa bàn giao. Liên kết bản tin muộn với L1 và giữ cả thời điểm phát sinh/tiếp nhận, không ghi đè trạng thái hiện tại vì nó mô tả giai đoạn trước 09:00. Hai bằng chứng còn thiếu là bàn giao thực tế P1 với xác nhận phạm vi người nhận và bằng chứng rời điểm. Kiểm đếm lúc 14:00 không thay thế hai mốc này, nhất là khi hàng vẫn trên kệ.

**Bài 4.** Chênh lệch cần xử lý là 240.000 − 230.000 = 10.000 đồng thiếu so với chứng từ thực thu. Dòng xuất: Q2, liên kết O500/L5, COD dự kiến 160.000 đồng, thực thu 0, giữ trạng thái Q1 đã giao. Dòng việc tiền: O500/L5/Q1, thực thu 240.000, nộp 230.000, lệch 10.000, hồ sơ còn mở và người phụ trách COD nhận xử lý theo phân công.

- **Given** Q1 đã giao và Q2 được duyệt hoàn, **When** chốt bảng kê Q2, **Then** chỉ Q2 vào lô; không đảo Q1 về chưa giao vì bằng chứng L5 tách rõ hai phần.
- **Given** thực thu 240.000 và nộp 230.000, **When** đối chiếu COD, **Then** tạo lệch 10.000 liên kết chứng từ, giữ số gốc; không dùng COD dự kiến 160.000 của Q2 để tính thiếu.
- **Given** Q2 đủ điều kiện và sai lệch đã có hồ sơ/người nhận xử lý, **When** kiểm điều kiện xuất theo quy tắc của bài, **Then** không chặn riêng vì lệch tiền; nếu chưa có người nhận xử lý thì chưa đủ điều kiện cho phép này. Quy tắc đó không thay bằng chứng bàn giao và rời điểm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số vận đơn không phải luôn là số kiện phải bàn giao?
2. Kiểm đếm kiện nguyên niêm phong có đủ để kết luận đủ mặt hàng bên trong không? Vì sao?
3. Vì sao cần lưu thời điểm phát sinh và thời điểm tiếp nhận sự kiện thay vì chỉ một thời điểm?
4. Điều gì xảy ra với xác nhận đã kiểm nếu bao đã đóng bị mở lại và thay một kiện?
5. Một mã chưa tìm thấy có được ghi là hàng đang giữ tại khu chờ xử lý không?
6. Bàn giao ra khỏi bưu cục giao có đồng nghĩa người gửi đã nhận lại không? Cần bằng chứng gì để phân biệt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không có quan hệ một-một bắt buộc: một vận đơn có thể liên kết nhiều kiện. Cần chốt đơn vị kiểm là kiện và đối chiếu từng định danh, nếu không tổng chứng từ có thể che thiếu hàng.
2. Không. Kiểm bên ngoài chỉ xác nhận nhận diện, số kiện và tình trạng/niêm phong trong phạm vi quan sát. Muốn kết luận nội dung phải có bước kiểm hàng được phép và chứng từ tương ứng, không tự ý mở kiện.
3. Hai thời điểm giúp phát hiện đồng bộ trễ và tái lập thứ tự nghiệp vụ. Tuy nhiên phải đối chiếu lần giao, bằng chứng và độ tin cậy đồng hồ, không mặc định một trong hai là nguồn đúng tuyệt đối.
4. Xác nhận cũ không còn đủ cho phần bị thay đổi. Phải kiểm lại quan hệ bao–kiện, tình trạng, niêm phong mới và phiên bản bảng kê có liên quan trước khi xác nhận tiếp, vì phạm vi được kiểm đã khác.
5. Không. Đó là dòng cần xác minh nơi giữ và trách nhiệm, chưa phải vật thể có mặt tại khu. Ghi đang giữ sẽ làm sai tồn vật lý và đánh lạc hướng người tìm hàng.
6. Không. Chứng từ giao cho chặng tiếp theo chỉ chứng minh phạm vi chặng đó; nhận tại trung chuyển và nhận bởi người gửi là các mốc riêng. Mỗi mốc cần bằng chứng người nhận, hàng thực nhận, tình trạng và thời điểm tương ứng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Đơn vị kiểm đếm được chốt theo kiện; tổng kiện, vận đơn và đơn vị gom không bị dùng thay nhau.
- [ ] Từng mã xuất có căn cứ hoàn còn hiệu lực, đúng chặng và bằng chứng nằm trong quyền quản lý của bên giao.
- [ ] Đối chiếu hai chiều tìm đủ mã thiếu/thừa; không cho phép tổng bằng nhau tự giải phóng chênh lệch mã.
- [ ] Quét lặp không tăng số kiện; hai vật thể cùng mã tạo ngoại lệ nhận diện riêng.
- [ ] Kiện hỏng bao hoặc sai niêm phong có vị trí, người xử lý và điều kiện gỡ chặn rõ, không bị cho đi mặc định.
- [ ] Bảng kê cuối có phiên bản còn hiệu lực; mọi thay đổi sau kiểm được kiểm lại và xác nhận lại đúng phạm vi.
- [ ] Dữ liệu lưu tạm/đồng bộ/xung đột hiển thị tách biệt; bàn giao ngoại tuyến chỉ theo phương án đã phê duyệt.
- [ ] Sự kiện đến muộn được đối chiếu lần giao và bằng chứng, không tự đảo trạng thái hoặc chuyển trách nhiệm theo thứ tự nhận tin.
- [ ] Bằng chứng kiểm, thực nhận và rời bưu cục được phân biệt; người nhận không phải ký tổng dự kiến chưa nhận.
- [ ] Giao một phần giữ đúng phần đã giao; lệch COD có phép tính, chứng từ gốc, người xử lý và quy tắc chặn/gỡ chặn cụ thể.
- [ ] Hồ sơ giữ lại và mã chưa tìm thấy vẫn mở đúng trách nhiệm; quyền xem ảnh/chứng từ chỉ bao gồm thông tin cần thiết.

## Ghi nhớ

Điểm cốt lõi: chốt chuyển hoàn phải khớp **đúng danh tính, đúng số lượng theo đơn vị kiểm, đúng tình trạng và đúng trách nhiệm bàn giao**. Một con số tổng bằng nhau hoặc một lượt quét thành công không thể thay thế cả bốn điều đó.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/) — Tra cấu trúc sự kiện theo đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ để thiết kế dấu vết kiểm đếm, nhận và bàn giao; không bắt buộc đơn vị phải triển khai EPCIS mới làm được các kiểm soát trong bài.
2. [GS1 Việt Nam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc) — Tra nguyên tắc nhận diện đơn vị logistics khi thiết kế nhãn và đối chiếu đơn vị gom. Mã kiện nội bộ trong ví dụ không được tuyên bố là mã SSCC hợp chuẩn.
3. [UPU — Regulations to the Convention, bản 2025](https://www.upu.int/UPU/media/upu/files/aboutUpu/acts/05-actsRegulationsConventionAndPostalPayment/POC-REGL-2025-1%E2%94%80Doc-1.pdf) — Tra phần bưu gửi không phát được và gửi trả trong bối cảnh bưu chính quốc tế; không dùng thay quy trình chuyển hoàn nội địa, hợp đồng dịch vụ hoặc quy định COD của đơn vị.
