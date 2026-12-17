# Đối chiếu tiền mặt nộp quỹ với khoản chuyển vào ngân hàng

> **Trọng tâm bài học:** Đối chiếu từng lô tiền mặt đã xuất quỹ với tiền gốc ngân hàng thực ghi Có, đồng thời tách thiếu quỹ khỏi tiền đang chuyển và phí ngân hàng. **Nguyên tắc cốt lõi:** Chỉ xác nhận phần tiền có chuỗi bằng chứng và phân bổ hợp lệ; không ghép theo tổng tiền tình cờ bằng nhau, không dùng tiền thừa chưa rõ nguồn để che thiếu hụt.

## Mục tiêu học tập

- Phân biệt tiền COD đã thu tại lần giao, tiền quỹ thực nhận, tiền đã xuất quỹ và tiền đã ghi Có ngân hàng.
- Tính tồn quỹ theo sổ, chênh lệch kiểm kê và tiền đang chuyển tại cùng một mốc chốt.
- Thiết kế quy tắc phân bổ một-một, nhiều-một và một-nhiều mà không vượt số tiền khả dụng của mỗi bên.
- Xác định bằng chứng và trạng thái phù hợp khi ghi Có đến muộn, nhập sao kê trùng, cập nhật sai thứ tự hoặc giao dịch bị đảo.
- Viết tiêu chí nghiệm thu và hồ sơ bàn giao xử lý chênh lệch mà không tự quy trách nhiệm hay dựng chứng từ.

Một tuyến giao nhận có thể báo đã thu đủ COD, nhân viên giao nhận có thể đã ký nộp tiền, nhưng tài khoản ngân hàng của đơn vị vận chuyển vẫn chưa nhận đủ. Ba thông tin này mô tả ba điểm kiểm soát khác nhau, không phải ba cách gọi của cùng một trạng thái.

Bài học tập trung vào việc nối **tiền mặt đã được quỹ kiểm đếm, tiếp nhận** với **tiền thực sự ghi Có vào đúng tài khoản ngân hàng**, trong nghiệp vụ logistics thông thường. Mục tiêu là xác định tiền đang ở đâu, bằng chứng nào chứng minh từng lần bàn giao, khoản nào chỉ lệch thời điểm và khoản nào cần điều tra. Đối soát phải giữ nguyên dấu vết, không dùng một khoản thu khác để che thiếu hụt và không coi tiền đã vào ngân hàng là bằng chứng đã thanh toán cho chủ hàng.

## 1. Xác định đúng đối tượng và ranh giới đối chiếu

### Ba lớp tiền cần tách riêng

| Lớp nghiệp vụ | Điều được xác nhận | Bằng chứng chính | Chưa thể kết luận |
|---|---|---|---|
| Thu COD tại lần giao | Người nhận đã trả số tiền nào, bằng phương thức nào | Kết quả lần giao, bằng chứng giao hàng, chứng từ thu tiền | Quỹ đã nhận tiền hay ngân hàng đã nhận tiền |
| Nhận tiền mặt vào quỹ | Quỹ đã kiểm đếm và chấp nhận số tiền nào từ người nộp | Phiếu thu quỹ, bảng kê COD, biên bản kiểm đếm và xác nhận bàn giao | Toàn bộ tiền đó đã vào ngân hàng |
| Nộp tiền vào ngân hàng | Tiền đã rời quỹ theo chứng từ nào và ngân hàng đã ghi Có bao nhiêu | Phiếu xuất/nộp tiền, chứng từ bàn giao, chứng từ ngân hàng và sao kê | Chủ hàng đã được chi trả COD |

Trong bài này, “khoản chuyển vào ngân hàng” là khoản phát sinh từ việc đưa tiền mặt của quỹ vào tài khoản được chỉ định. Tiền khách hàng chuyển khoản trực tiếp, tiền từ tài khoản nội bộ, vốn bổ sung hoặc tiền hoàn từ đối tác có thể cùng xuất hiện trên sao kê, nhưng không tự động thuộc tập đối chiếu này.

Một khoản thu COD bằng chuyển khoản phải đi theo luồng đối soát không dùng tiền mặt. Nếu người nhận thanh toán kết hợp tiền mặt và chuyển khoản, bảng kê phải tách hai phần; chỉ phần tiền mặt đã được quỹ tiếp nhận được đưa vào luồng này.

### Không dùng nhầm mã nghiệp vụ

- **Đơn hàng** diễn tả yêu cầu mua bán hoặc thực hiện giao nhận của chủ hàng. Số tiền COD có thể được điều chỉnh theo thỏa thuận được phê duyệt.
- **Kiện hàng** là đơn vị vật lý được đóng gói, quét và bàn giao. Một lần quét kiện không chứng minh phát sinh thêm tiền.
- **Vận đơn** là đối tượng quản lý vận chuyển. Quan hệ giữa đơn hàng, kiện và vận đơn phải theo mô hình của đơn vị, không mặc định luôn là một-một.
- **Lần giao** là một lần thực hiện giao tại một thời điểm cụ thể. Giao không thành công rồi giao lại là hai lần giao, không phải hai khoản phải thu độc lập.
- **Dòng thu COD** ghi nhận khoản thực thu gắn với căn cứ thu hợp lệ. Đây mới là điểm xuất phát để phân bổ tiền trên bảng kê.
- **Phiếu thu quỹ** và **lô nộp ngân hàng** là các đối tượng tài chính vận hành. Một phiếu thu có thể gộp nhiều dòng thu; một lô nộp có thể gộp tiền từ nhiều phiếu thu.

Ví dụ, một đơn có hai kiện, được giao qua hai lần giao theo chính sách cho phép giao một phần. Số tiền được thu ở từng lần phải được xác định rõ từ phân bổ đã phê duyệt. Không lấy tổng COD ban đầu nhân với số kiện đã quét hoặc số lần giao thành công. Khi tiền đã vào quỹ, giữ liên kết ngược tới các dòng thu để truy vết, nhưng đối chiếu ngân hàng chủ yếu theo lô nộp và chứng từ tiền, không theo số lượng trạng thái “đã giao”.

## 2. Chuỗi bằng chứng từ tuyến giao đến ngân hàng

```mermaid
flowchart TD
    A["Lần giao và bằng chứng thu tiền"] --> B["Dòng thu COD và bảng kê nộp tiền"]
    B --> C["Quỹ kiểm đếm và xác nhận thực nhận"]
    C --> D["Lô xuất quỹ và bàn giao đi nộp"]
    D --> E["Chứng từ bên tiếp nhận tiền"]
    E --> F["Đối chiếu với ghi Có ngân hàng"]
    G["Sao kê có mã giao dịch và tài khoản"] --> H["Kiểm tra trùng và phân loại giao dịch"]
    H --> F
    F --> I{"Đủ căn cứ và đủ số tiền?"}
    I -->|Có| J["Phân bổ hợp lệ và xác nhận khớp đủ"]
    I -->|Chưa| K["Khớp phần có căn cứ và giữ phần chờ"]
    K --> L["Hồ sơ chênh lệch và đầu mối xác minh"]
    L -->|Có bằng chứng bổ sung| F
    J -->|Có giao dịch đảo| L
```

Mỗi mũi tên phải có căn cứ về số tiền, thời điểm, người/bộ phận bàn giao và người/bộ phận tiếp nhận. Tạo lô nộp dự kiến chưa chứng minh tiền đã rời quỹ; tải ảnh chứng từ chưa chứng minh ngân hàng đã ghi Có.

### Các nhóm dữ liệu tối thiểu

| Đối tượng | Dữ liệu cần có | Mục đích |
|---|---|---|
| Dòng thu COD | Mã dòng thu; mã lần giao; liên kết đơn/vận đơn; số thực thu; loại tiền; phương thức; thời điểm; bằng chứng | Tránh đưa tiền không phải tiền mặt hoặc tiền thu trùng vào bảng kê |
| Phiếu thu quỹ | Mã phiếu; quỹ/điểm nhận; ca; người nộp; số khai nộp; số kiểm đếm được chấp nhận; loại tiền; thời điểm; người xác nhận | Xác định số tiền quỹ thực sự chịu trách nhiệm sau bàn giao |
| Phân bổ phiếu thu | Mã phiếu; mã dòng thu; số phân bổ; phiên bản và lịch sử điều chỉnh | Nối tiền với nghĩa vụ COD mà không nhân đôi khoản thu |
| Lô nộp ngân hàng | Mã lô duy nhất; quỹ nguồn; tài khoản đích; loại tiền; số xuất quỹ; thời điểm xuất; người giao/nhận; chứng từ | Theo dõi tiền rời quỹ và chuyển trách nhiệm giữ tiền |
| Chi tiết nộp ngân hàng | Mã chứng từ; tham chiếu lô; số tiền được xác nhận; ngân hàng/tài khoản; thời điểm; tài liệu kèm theo | Phân biệt số đề nghị nộp và số đã được bên tiếp nhận xác nhận |
| Giao dịch ngân hàng | Tài khoản; mã giao dịch gốc; ghi Có/ghi Nợ; số tiền; loại tiền; ngày hạch toán; ngày giá trị nếu có; nội dung; tham chiếu; dấu vết nhập | Xác nhận tiền thực ghi nhận và phát hiện nhập sao kê trùng |
| Phân bổ đối chiếu | Mã lô/chứng từ; mã giao dịch ngân hàng; số tiền ghép; căn cứ; người duyệt; thời điểm | Hỗ trợ ghép gộp hoặc ghép tách mà vẫn kiểm soát tổng tiền |
| Hồ sơ chênh lệch | Mã vụ việc; số tiền; loại lệch; bằng chứng; đầu mối; hạn xử lý; kết luận được duyệt | Tránh để khoản lệch biến mất khi kết thúc ca hoặc kỳ |

Không cần phổ biến toàn bộ số tài khoản hoặc dữ liệu người nhận cho mọi nhân sự vận hành. Màn hình xử lý chỉ nên hiển thị dữ liệu cần thiết; quyền xem chi tiết, xác nhận tiền và duyệt điều chỉnh phải được phân công rõ.

### Thời điểm sự kiện không phải thời điểm nhập hệ thống

Cần giữ riêng thời điểm thu tại tuyến, thời điểm quỹ nhận, thời điểm tiền rời quỹ, ngày ngân hàng hạch toán và thời điểm hệ thống nhận dữ liệu. Một giao dịch tải về hôm nay có thể thuộc ngày hạch toán trước đó. Nhật ký quét đồng bộ muộn không được tự đẩy tiền từ ngân hàng quay lại trạng thái “chưa thu”.

Báo cáo phải ghi rõ múi giờ và mốc chốt của từng bên. Thời hạn kỳ vọng tiền vào ngân hàng là quy tắc theo lịch làm việc, phương thức nộp và thỏa thuận thực tế; không mặc định mọi khoản nộp cuối ngày đều phải ghi Có ngay trong ngày đó.

## 3. Tách số dư quỹ, tiền đang chuyển và tiền đã vào tài khoản

Đối chiếu có hai cầu nối liên tiếp. Nếu bỏ một cầu nối, hệ thống dễ gán nhầm nguyên nhân thiếu tiền.

### Cầu nối A: tiền vào và ra khỏi quỹ

Với cùng một quỹ, một loại tiền và một kỳ chốt:

```text
Tồn quỹ cuối kỳ theo sổ
  = Tồn quỹ đầu kỳ
  + Tiền mặt thực nhận đã được quỹ chấp nhận trong kỳ
  + Các khoản nhập quỹ hợp lệ khác
  - Tiền xuất quỹ đi nộp ngân hàng trong kỳ
  - Các khoản xuất quỹ hợp lệ khác

Chênh lệch kiểm kê quỹ
  = Tiền mặt kiểm đếm cuối kỳ - Tồn quỹ cuối kỳ theo sổ
```

“Thực nhận” không phải số nhân viên giao nhận khai trên bảng kê. Nếu khai nộp 6.000.000 đồng nhưng quỹ chỉ đếm được 5.800.000 đồng, phần được quỹ nhận và phần thiếu phải có chứng từ riêng, theo quy trình phê duyệt. Không ghi nhận quỹ đã nhận đủ chỉ để bảng kê có dấu hoàn tất.

Các khoản nhập/xuất khác phải có loại nghiệp vụ và chứng từ rõ ràng. Không cho nhập một dòng “điều chỉnh cân quỹ” không có căn cứ để đưa chênh lệch về không.

### Cầu nối B: tiền xuất quỹ và tiền ngân hàng ghi Có

```text
Tiền đang chuyển cuối kỳ
  = Tiền đang chuyển đầu kỳ
  + Tiền đã xuất quỹ đi nộp ngân hàng trong kỳ
  - Tiền gốc ngân hàng ghi Có đã ghép đúng luồng trong kỳ
  - Tiền được hoàn về quỹ có chứng từ trong kỳ
```

Công thức này dùng cho phạm vi không có đảo giao dịch; nếu có giao dịch đảo phải phản ánh thành biến động riêng. Ghi Có bị ngân hàng đảo sẽ làm tăng lại phần đang chuyển hoặc đưa khoản đó sang hồ sơ chờ xác minh, tùy kết quả điều tra. Chỉ giảm tiền đang chuyển khi có bằng chứng tiền đã vào tài khoản hoặc đã hoàn về đúng nơi, không giảm vì người thao tác chọn “đóng”.

Phí ngân hàng là khoản phí riêng. Nếu sao kê ghi Có 18.000.000 đồng và ghi Nợ phí 20.000 đồng, tiền gốc đã vào tài khoản vẫn là 18.000.000 đồng. Biến động ròng của tài khoản là 17.980.000 đồng, nhưng không được kết luận thiếu 20.000 đồng tiền nộp. Ngược lại, nếu chỉ thấy ghi Có 17.980.000 đồng mà không có chứng từ giải thích phần còn lại, không được tự suy đoán đó là phí để khớp đủ.

Nếu phương thức dịch vụ thực sự ghi Có sau khấu trừ, chỉ được quy đổi sang tiền gốc khi có chứng từ xác nhận số gốc và phí theo thỏa thuận. Khoản phí được xử lý ở luồng chi phí; không tự ý trừ khỏi nghĩa vụ phải trả COD cho chủ hàng.

### Không cộng hai lần cùng một khoản tiền

Tiền đã rời quỹ nhưng chưa được ngân hàng ghi Có chỉ được trình bày ở nhóm đang chuyển, không đồng thời ở tồn quỹ. Tiền đã ghi Có thì giảm phần đang chuyển tương ứng. Một khoản gộp vào nhiều báo cáo vẫn chỉ được sử dụng một lần trong tổng kiểm soát.

Trạng thái thu hộ của chủ hàng là chiều theo dõi riêng. Quỹ đủ tiền, lô nộp khớp ngân hàng và chủ hàng được thanh toán là ba kết quả có liên quan nhưng không thay thế cho nhau.

## 4. Cách ghép lô nộp với giao dịch ngân hàng

### Chọn đúng tập dữ liệu trước khi ghép

1. Chốt tài khoản nhận, loại tiền, quỹ nguồn, mốc dữ liệu và các khoản đang chuyển đầu kỳ.
2. Lấy lô đã có bằng chứng xuất quỹ, không lấy lô mới được lập kế hoạch.
3. Loại giao dịch sao kê bị nhập trùng; giữ liên kết đến bản nhập và mã giao dịch gốc để có thể kiểm tra lại.
4. Phân loại giao dịch ngân hàng thành ghi Có nộp tiền mặt, khoản thu khác, phí, đảo và chưa xác định. Mục chưa xác định chưa được xem là tiền COD đã khớp.
5. Ghép theo bằng chứng tham chiếu, rồi kiểm tra tổng số tiền, tài khoản, loại tiền và tính hợp lý của thời gian.

Mã lô phải có tính duy nhất trong phạm vi được quy định. Nếu nhiều bưu cục tự đánh số “001”, phải có thêm định danh bưu cục/quỹ hoặc dùng mã chung không trùng. Nội dung chuyển tiền tự do có thể bị cắt hoặc nhập sai, nên không thể là bằng chứng duy nhất trong mọi trường hợp.

### Thứ tự ưu tiên khi xác định ứng viên

| Mức căn cứ | Cách dùng | Quy tắc an toàn |
|---|---|---|
| Tham chiếu duy nhất từ lô/chứng từ sang giao dịch ngân hàng | Có thể tự động ghép nếu đầy đủ điều kiện đã thống nhất | Vẫn kiểm tra tài khoản, loại tiền, số tiền chưa phân bổ và giao dịch đảo |
| Bảng kê ngân hàng hoặc đơn vị thu nhận có phân rã rõ từng lô | Hỗ trợ ghép nhiều-một hoặc một-nhiều | Lưu bảng phân rã và tổng phân bổ, không chỉ lưu kết quả “đã khớp” |
| Cùng số tiền và khoảng thời gian phù hợp nhưng thiếu tham chiếu | Đưa vào danh sách đề nghị kiểm tra | Không tự động chốt khi còn nhiều ứng viên hoặc thiếu chứng từ |
| Chỉ giống tên người nộp, mô tả hoặc cùng ngày | Dùng để tìm kiếm bổ sung | Không đủ để xác nhận đối chiếu |

Hai bưu cục cùng nộp 10.000.000 đồng trong ngày tạo ra hai ứng viên giống số tiền. Chọn ngẫu nhiên một giao dịch sẽ làm cả hai bên có vẻ đúng tổng nhưng sai trách nhiệm. Báo cáo phải giữ trạng thái chưa phân định cho đến khi có căn cứ.

### Ghép gộp và ghép tách cần phân bổ bằng tiền

- **Một-một:** một lô 12.000.000 đồng tương ứng một ghi Có 12.000.000 đồng.
- **Nhiều-một:** hai lô 8.000.000 và 4.000.000 đồng cùng xuất hiện trong một ghi Có 12.000.000 đồng. Chỉ chấp nhận nếu có bảng kê/chứng từ thể hiện hai lô cấu thành khoản gộp.
- **Một-nhiều:** một lô 12.000.000 đồng được ghi Có 7.000.000 và 5.000.000 đồng. Phải có căn cứ nối cả hai khoản với cùng lô; không chọn một khoản 5.000.000 đồng bất kỳ để bù cho đủ.

Mỗi dòng phân bổ phải lớn hơn không và không vượt phần tiền còn lại của cả hai phía. Tổng phân bổ đang có hiệu lực của một lô không vượt số tiền cần đối chiếu của lô; tổng phân bổ từ một giao dịch ngân hàng không vượt số tiền khả dụng của giao dịch. Không phân bổ giao dịch sai loại tiền hoặc sai tài khoản chỉ vì tổng quy đổi gần bằng nhau.

Nếu ghép nhầm, phải hủy hiệu lực phân bổ cũ bằng thao tác có lý do và lịch sử, rồi lập phân bổ đúng. Không xóa giao dịch ngân hàng hay sửa số tiền chứng từ gốc để giữ vẻ ngoài đã khớp.

### Trạng thái cần phản ánh đúng phần còn lại

Nên tách trạng thái xử lý lô khỏi trạng thái đối chiếu và trạng thái vụ việc:

| Tình trạng quan sát được | Ý nghĩa đối với đối chiếu |
|---|---|
| Lô được lập, tiền chưa xuất quỹ | Chưa có tiền đang chuyển từ lô này |
| Tiền đã bàn giao đi nộp, chưa có ghi Có được xác nhận | Đang chuyển/chờ ghi Có |
| Có ghi Có nhưng chỉ ghép được một phần | Khớp một phần; giữ số tiền còn lại và tuổi khoản chờ |
| Toàn bộ tiền gốc có phân bổ hợp lệ, không còn vấn đề thuộc lô chưa giải quyết | Khớp đủ về tiền ngân hàng |
| Ghi Có chưa tìm được lô | Tiền vào chưa xác định nguồn; chưa gán vào COD |
| Ghi Có đã ghép bị đảo | Mở lại phần bị ảnh hưởng và lập hồ sơ xử lý |
| Có chênh lệch kiểm kê tại quỹ | Theo dõi vụ việc quỹ riêng, không giả định đó là khoản ngân hàng thiếu |

Một vụ việc có thể đã được giao cho người xử lý nhưng lô vẫn chờ tiền. “Đã tiếp nhận xử lý” không đồng nghĩa “đã thu hồi đủ”. Việc khóa một kỳ báo cáo cũng không được làm mất các khoản chờ chuyển sang kỳ sau.

## 5. Sản phẩm mẫu: tách lệch quỹ khỏi lệch thời điểm ngân hàng

Dưới đây là dữ liệu giả định, sử dụng đồng Việt Nam, cùng một quỹ Q01 và một tài khoản nhận. Ngày D và D+1 là hai ngày làm việc liên tiếp trong lịch của đơn vị. Không có tiền đang chuyển đầu ngày D, không có khoản nhập/xuất quỹ khác và không có giao dịch đảo.

### Dữ liệu tại mốc chốt ngày D

| Khoản mục | Số tiền | Bằng chứng/giới hạn dữ liệu |
|---|---:|---|
| Tồn quỹ đầu ngày theo sổ và kiểm kê | 4.000.000 | Đã xác nhận khớp đầu ngày |
| Tổng tiền mặt quỹ thực nhận trong ngày | 30.000.000 | Các phiếu thu hợp lệ, đã kiểm đếm và ký nhận |
| Lô N01 xuất quỹ đi nộp ngân hàng | 18.000.000 | Có xác nhận bàn giao và chứng từ liên kết N01 |
| Lô N02 xuất quỹ đi nộp ngân hàng | 7.000.000 | Có xác nhận bàn giao; bảng phân rã nộp tiền cho phép nhận diện hai phần 5.000.000 và 2.000.000 |
| Ghi Có G01 trong ngày D | 18.000.000 | Đúng tài khoản, tham chiếu xác định N01 |
| Ghi Có G02 trong ngày D | 5.000.000 | Đúng tài khoản, đối chiếu được với phần 5.000.000 của N02 |
| Ghi Nợ phí F01 trong ngày D | 20.000 | Ngân hàng thể hiện là phí riêng, không phải giảm tiền gốc G01 |
| Tiền mặt kiểm kê tại quỹ cuối ngày | 8.800.000 | Có biên bản kiểm kê |

Chưa có ghi Có cho phần 2.000.000 đồng còn lại của N02 tại mốc chốt. Chưa có kết luận phần thiếu quỹ thuộc trách nhiệm cá nhân nào. Không được tự bổ sung một khoản thu hoặc một khoản chi để cân số.

**Yêu cầu của hồ sơ mẫu:**

1. Tồn quỹ theo sổ và chênh lệch kiểm kê là bao nhiêu?
2. Tổng tiền gốc đã vào ngân hàng và tiền đang chuyển cuối ngày là bao nhiêu?
3. Khoản phí 20.000 đồng ảnh hưởng thế nào đến kết quả đối chiếu?
4. Có đủ căn cứ gọi tổng chênh giữa 25.000.000 đồng xuất quỹ và biến động ròng ngân hàng là “thất thoát COD” không?
5. Những việc gì cần chuyển tiếp sang ngày D+1?

### Kết quả tính toán và diễn giải

**Quỹ theo sổ:**

```text
4.000.000 + 30.000.000 - 18.000.000 - 7.000.000 = 9.000.000 đồng

Chênh lệch kiểm kê = 8.800.000 - 9.000.000 = -200.000 đồng
```

Quỹ thiếu 200.000 đồng so với sổ. Cần lập hồ sơ kiểm tra chứng từ, kiểm đếm và bàn giao tại quỹ. Các phiếu thu đã được kiểm đếm, chấp nhận đủ tổng 30.000.000 đồng nên không tự quy thiếu hụt này cho nhân viên giao nhận hoặc tự giảm số đã thu COD.

**Tiền ngân hàng:**

```text
Tiền gốc ghi Có đã ghép = 18.000.000 + 5.000.000 = 23.000.000 đồng
Tiền đang chuyển = 0 + 25.000.000 - 23.000.000 = 2.000.000 đồng
Biến động ròng từ các dòng ngân hàng đã nêu = 23.000.000 - 20.000 = 22.980.000 đồng
```

N01 khớp đủ về tiền gốc. N02 khớp 5.000.000 đồng, còn 2.000.000 đồng chờ ghi Có, với căn cứ phân rã được lưu. Phí 20.000 đồng là một dòng chi phí ngân hàng được xử lý riêng; nó không làm N01 thiếu tiền gốc.

**Kiểm soát toàn chuỗi trước phí:**

```text
Nguồn tiền phải theo dõi = 4.000.000 + 30.000.000 = 34.000.000 đồng
Tiền mặt thực còn + tiền gốc đã vào ngân hàng + tiền đang chuyển
  = 8.800.000 + 23.000.000 + 2.000.000
  = 33.800.000 đồng
Chênh lệch chưa giải quyết = 200.000 đồng
```

Nếu trình bày ngân hàng theo biến động ròng 22.980.000 đồng thì phải trình bày riêng phí 20.000 đồng để giải thích giảm tiền; không dùng số ròng này thay số tiền gốc đã nộp khi đánh giá lô.

Khoảng cách giữa 25.000.000 đồng và 22.980.000 đồng là 2.020.000 đồng, gồm 2.000.000 đồng đang chuyển và 20.000 đồng phí có chứng từ. Nó không phải kết luận có thất thoát 2.020.000 đồng. Đồng thời, việc giải thích được khoảng cách này không xóa thiếu hụt 200.000 đồng tại quỹ.

Sang D+1, giả sử ngân hàng ghi Có G03 là 2.000.000 đồng và tham chiếu khớp phần còn lại của N02. Khi đó phân bổ G03 cho N02, giảm tiền đang chuyển từ 2.000.000 về không. Không ghi thêm phiếu thu COD hoặc xuất quỹ mới cho khoản đã rời quỹ ngày D. Hồ sơ thiếu quỹ 200.000 đồng vẫn mở cho đến khi có kết luận và biện pháp xử lý được phê duyệt.


### Bộ hồ sơ đầu ra để bàn giao cuối ngày D

| Thành phần | Kết quả hoàn chỉnh | Việc tiếp theo và căn cứ đóng |
|---|---|---|
| Bảng quỹ Q01 | Theo sổ 9.000.000 đồng; thực kiểm kê 8.800.000 đồng; lệch -200.000 đồng | Đầu mối kiểm soát quỹ kiểm tra biên bản, phiếu thu và xuất quỹ; chỉ đóng hồ sơ thiếu quỹ khi có kết luận được duyệt |
| Phân bổ N01 | G01 → N01: 18.000.000 đồng; còn chờ 0 đồng | Khớp đủ tiền gốc; giữ liên kết chứng từ, không suy ra chủ hàng đã được trả COD |
| Phân bổ N02 | G02 → N02: 5.000.000 đồng; còn chờ 2.000.000 đồng | Đầu mối đối soát ngân hàng theo dõi phần còn lại với hạn kỳ vọng theo lịch nộp đã thống nhất; chưa được tự gán là thất thoát |
| Phí F01 | 20.000 đồng ghi Nợ riêng | Chuyển luồng phí với chứng từ ngân hàng; không trừ vào phân bổ G01 hoặc nghĩa vụ COD của chủ hàng |
| Bàn giao sang D+1 | Mang tiếp N02 còn chờ 2.000.000 đồng và vụ việc quỹ thiếu 200.000 đồng | G03 đủ căn cứ sẽ đóng phần đang chuyển N02; không tự đóng vụ việc quỹ |

Bốn quyết định thiết kế quan trọng:

1. **Tách hai hồ sơ khác bản chất.** Thiếu quỹ 200.000 đồng được xác định bằng kiểm kê, còn N02 chờ 2.000.000 đồng được xác định bằng xuất quỹ trừ tiền đã ghép. Tách như vậy giúp giao đúng đầu mối và không đổ lỗi cho ngân hàng từ một chênh lệch tại quỹ.
2. **Lưu số tiền trên từng liên kết.** N02 có hai phần, nên trạng thái phải được suy từ tổng phân bổ có hiệu lực và số còn chờ, thay vì một ô đánh dấu đã có giao dịch ngân hàng.
3. **Giữ hai trục thời gian.** G03 đến D+1 khớp lô đã xuất ngày D; dùng thời điểm nghiệp vụ để trình bày tiền đang chuyển và thời điểm nhập để kiểm toán dữ liệu đến muộn, không tạo lần thu mới.
4. **Tách phí khỏi tiền gốc.** F01 giải thích biến động ròng tài khoản, nhưng không làm giảm số gốc đã nộp của N01. Nếu thiếu chứng từ phí, phần chênh phải chờ xác minh, không được tự đặt nhãn phí.

**Nhánh ngoại lệ để nghiệm thu:** Giả sử sau khi G03 đã được phân bổ 2.000.000 đồng cho N02, cùng giao dịch G03 được tải lại từ sao kê với cùng tài khoản và mã giao dịch gốc. Khi nhập lại, hệ thống chỉ lưu dấu vết tiếp nhận, không tăng tổng ghi Có hay tạo phân bổ thứ hai; N02 vẫn còn chờ 0 đồng và hồ sơ thiếu quỹ vẫn là 200.000 đồng. Nếu ngân hàng thông báo đảo G03 có tham chiếu hợp lệ thì đó là sự kiện mới: phản ánh lại 2.000.000 đồng bị ảnh hưởng, mở lại phần chờ và giữ lịch sử, không xóa lần đã khớp.

## 6. Xử lý lệch và sự kiện vận hành bất thường

| Hiện tượng | Cần xác minh | Cách phản ánh trong nghiệp vụ |
|---|---|---|
| Tiền rời quỹ gần giờ ngừng nhận, chưa có ghi Có | Thời điểm bàn giao, lịch xử lý, chứng từ và thời hạn kỳ vọng | Giữ đang chuyển; theo dõi tuổi khoản chờ, chưa kết luận mất tiền |
| Quỹ kiểm đếm ít hơn bảng kê người nộp | Tiền thực giao, chữ ký xác nhận, các dòng thu và sai sót phân bổ | Ghi số được chấp nhận, lập chênh lệch tại điểm bàn giao; không ký nhận đủ trái thực tế |
| Ngân hàng ghi Có ít hơn số xuất quỹ | Phần nhận chưa ghi Có, tiền bị từ chối, chứng từ phí hoặc sai số tiền nộp | Khớp phần có căn cứ; phần còn lại tiếp tục chờ/xử lý, không tự cắt giảm số gốc |
| Ngân hàng ghi Có nhiều hơn lô | Khoản gộp, nộp thừa thật, ghép nhầm hoặc nguồn tiền khác | Chỉ phân bổ phần có căn cứ; theo dõi phần thừa chưa xác định |
| Cùng một file sao kê được nhập hai lần | Mã giao dịch gốc, tài khoản, phiên bản và dấu vết nhập | Không tăng số tiền ghi Có khả dụng và không phân bổ lại lần thứ hai |
| Hai giao dịch thật cùng số tiền và ngày | Định danh ngân hàng và chứng từ liên quan | Không loại một giao dịch chỉ vì giống số tiền; phân biệt trùng dữ liệu với hai nghiệp vụ thật |
| Quét trùng kiện hoặc gửi lại kết quả lần giao | Định danh lần giao/dòng thu và sự kiện gốc | Không tạo thêm khoản COD hoặc thêm số phải nộp quỹ |
| Ứng dụng mất kết nối, kết quả thu đồng bộ sau khi quỹ đã nhận tiền | Chứng từ gốc, thời điểm thu thực tế, phân bổ tạm đang chờ bổ sung | Bổ sung liên kết có kiểm soát; không tạo phiếu thu quỹ thứ hai cho cùng lần bàn giao |
| Ngân hàng về dữ liệu trước chứng từ xuất quỹ | Giao dịch có thật không, chứng từ nào chưa được cập nhật | Giữ ghi Có chưa phân bổ; khi đủ chứng từ mới ghép, không dựng chứng từ lùi ngày |
| Giao dịch ngân hàng bị đảo sau khi đã khớp | Mã giao dịch bị đảo, số tiền và lý do từ ngân hàng | Ghi nhận đảo, mở lại đúng phần liên quan, giữ lịch sử đã khớp trước đó |
| Người nhận trả hàng hoặc hủy giao sau khi đã thu tiền | Căn cứ trả/hủy, tiền còn do ai giữ, luồng hoàn tiền được duyệt | Mở nghiệp vụ hoàn/điều chỉnh riêng; không xóa việc tiền từng được thu, nộp và ghi Có |
| Nộp nhầm tài khoản | Tài khoản thực nhận, chủ thể giữ tiền và thẩm quyền xử lý | Không đánh dấu đã vào tài khoản yêu cầu; theo dõi khoản sai đích và hồ sơ thu hồi/chuyển đúng |

Không bù thiếu của lô này bằng tiền thừa chưa rõ nguồn ở lô khác. Không gán trách nhiệm tổn thất chỉ từ thời điểm hệ thống nhận sự kiện. Trước khi kết luận cần dựng lại chuỗi chứng từ và trách nhiệm đã được xác nhận tại từng lần bàn giao.

Các hành động điều tra có thể gồm kiểm tra lại biên bản, so khớp chứng từ và đề nghị đầu mối được phân công xác nhận. Đây là công việc xử lý nội bộ theo thẩm quyền; hệ thống không tự tạo bằng chứng, thay chữ ký hoặc sửa sao kê để “làm sạch” báo cáo.

## 7. Quy tắc vận hành và tiêu chí nghiệm thu cần chốt

Khi làm rõ yêu cầu với vận hành giao nhận, quỹ và bộ phận phụ trách ngân hàng, cần chốt những quyết định ảnh hưởng trực tiếp tới dòng tiền:

- Quỹ xác nhận tiền ngay khi nhận hay sau một bước kiểm đếm? Ai giữ tiền và chịu trách nhiệm trong thời gian chờ kiểm đếm?
- Những tài khoản và loại tiền nào được phép nhận? Có dịch vụ thu gom tiền mặt trung gian không, và bằng chứng nào xác nhận từng lần chuyển trách nhiệm?
- Có cho phép lô gộp nhiều ca/quỹ hoặc ngân hàng ghi Có nhiều lần không? Ai cung cấp bảng phân rã và ai được duyệt phân bổ thủ công?
- Mốc chốt vận hành và mốc sao kê là gì? Lịch làm việc và thời hạn kỳ vọng theo phương thức nộp được tính thế nào?
- Khi thiếu/thừa tiền, ai lập biên bản, ai xác minh và ai duyệt kết luận? Người lập hoặc giữ tiền có được tự phê duyệt điều chỉnh của mình không?
- Khoản chờ quá hạn phải được chuyển tới vai trò nào? Khi chưa có kết luận, có hạn chế việc khóa ca, nộp tiếp hay chi trả COD không? Các hạn chế phải có quy tắc rõ, không suy diễn từ một nhãn trạng thái.

### Các điều kiện có thể kiểm thử bằng dữ liệu nghiệp vụ

| Dữ kiện kiểm thử | Kết quả phải quan sát được |
|---|---|
| Lô 9.000.000 đồng đã xuất quỹ; một ghi Có đúng tham chiếu, tài khoản và loại tiền là 9.000.000 đồng | Phân bổ đủ một lần; phần đang chuyển của lô bằng không; không tạo thêm thu COD |
| Cũng giao dịch đó được nhập lại trong lần tải sao kê sau | Tổng tiền ghi Có và tổng phân bổ không đổi; tra được dấu vết lần nhập lại |
| Lô 9.000.000 đồng mới có ghi Có 6.000.000 đồng | Hiển thị khớp một phần 6.000.000 đồng và còn 3.000.000 đồng; chưa cho chốt khớp đủ |
| Hai lô cùng số tiền, chỉ có một ghi Có không có tham chiếu đủ phân biệt | Không tự chọn một lô; giao dịch và các ứng viên được đưa vào diện xác minh |
| Một ghi Có 15.000.000 đồng đã phân bổ đủ cho hai lô có bảng kê hợp lệ | Không cho dùng lại 15.000.000 đồng đó để khớp lô thứ ba |
| Ghi Có gốc 9.000.000 đồng và phí ghi Nợ riêng 10.000 đồng | Lô khớp tiền gốc 9.000.000 đồng; phí hiển thị riêng, không tạo thiếu COD 10.000 đồng |
| Chỉ có ghi Có 8.990.000 đồng, chưa có căn cứ cho phần 10.000 đồng | Không tự ghi phí hoặc khớp đủ; theo dõi phần chưa giải thích được |
| Ngân hàng ghi Có ngày D+1 cho tiền xuất quỹ ngày D | Khớp cùng lô, giảm đang chuyển tại kỳ ghi Có; không nhân đôi xuất quỹ hoặc thu COD |
| Sự kiện “đã thu” của lần giao được gửi lại hoặc đến sau bản cập nhật khác | Giữ một dòng thu có hiệu lực cho cùng căn cứ; không làm thay đổi tiền đã được quỹ tiếp nhận chỉ do thứ tự nhận dữ liệu |
| Giao một phần theo phân bổ đã được phép; chỉ thu tiền mặt cho phần đã giao | Phiếu thu và lô nộp chỉ lấy phần thực thu được chấp nhận; phần chưa giao không biến thành thiếu tiền ngân hàng |
| Ghi Có đã khớp bị đảo một phần có tham chiếu hợp lệ | Phần phân bổ bị ảnh hưởng được phản ánh lại; lịch sử khớp, đảo và số còn chờ đều tra được |
| Tiền mặt cuối ca thiếu nhưng các lô nộp đã khớp đủ ngân hàng | Kết quả ngân hàng và vụ việc thiếu quỹ được thể hiện riêng; không đổi một lô đã khớp thành thiếu chỉ để cân tổng |

Các trường hợp này cần kiểm tra trên cả màn hình tác nghiệp và báo cáo chốt kỳ. Một màn hình báo “khớp” nhưng báo cáo vẫn cộng đủ lô vào tiền đang chuyển là sai, dù tổng số dòng nghiệp vụ không thay đổi.

## 8. Kết quả đối soát phải giúp xác định việc tiếp theo

Một bảng tổng hợp hữu ích nên thể hiện riêng:

- Tiền mặt quỹ đã nhận, tiền đã xuất đi nộp, tồn quỹ theo sổ, tiền kiểm kê và chênh lệch quỹ.
- Tiền đang chuyển đầu kỳ, phát sinh xuất quỹ, tiền gốc được ngân hàng ghi Có, hoàn về có chứng từ và tiền đang chuyển cuối kỳ.
- Giá trị đã khớp, khớp một phần, ghi Có chưa xác định nguồn, phí và các giao dịch đảo.
- Các khoản chờ theo tuổi, quỹ/điểm giao nhận, người đang chịu trách nhiệm theo chứng từ bàn giao, hạn kỳ vọng và vụ việc liên quan.

Từ một con số tổng phải đi xuống được lô, chứng từ, dòng phân bổ và bằng chứng gốc. Nếu dữ liệu đến muộn làm thay đổi kết quả kỳ cũ, báo cáo phải thể hiện phiên bản/mốc dữ liệu hoặc điều chỉnh sau chốt theo quy tắc đã thống nhất. Không âm thầm viết lại kết quả đã xác nhận.

Điểm kết thúc của đối chiếu không phải là hai cột tổng tình cờ bằng nhau. Đó là khi từng khoản đã có đường đi có thể giải thích, phần tiền đang chờ vẫn được bảo toàn để theo dõi, chênh lệch có hồ sơ và đầu mối xử lý, còn mọi điều chỉnh đều có căn cứ và lịch sử. Nhờ vậy, một lần giao, một phiếu thu quỹ và một ghi Có ngân hàng được nối đúng với nhau mà không đánh đồng giao hàng, giữ tiền và thanh toán COD.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy số trên bảng kê người nộp làm số quỹ đã nhận | Bỏ qua kiểm đếm nên che khuất chênh lệch tại điểm bàn giao và sai trách nhiệm giữ tiền | Sai: khai 6.000.000 là nhận 6.000.000. Đúng: ghi số quỹ chấp nhận 5.800.000, lập hồ sơ chênh 200.000 và lưu cả số khai lẫn số nhận |
| Ghép tự động vì hai dòng cùng số tiền và ngày | Hai bưu cục có thể nộp số tiền giống nhau, dẫn đến đúng tổng nhưng sai nguồn | Chỉ đề xuất ứng viên; yêu cầu tham chiếu duy nhất hoặc bảng phân rã có căn cứ, kiểm tra thêm tài khoản và loại tiền trước khi duyệt |
| Dùng số ghi Có trừ phí ghi Nợ để đánh giá đủ tiền gốc | Trộn dòng phí với dòng nộp tiền, tạo thiếu COD giả | Sai: gốc 18.000.000 trừ phí 20.000 thành nộp thiếu. Đúng: phân bổ đủ gốc 18.000.000, theo dõi phí 20.000 riêng theo chứng từ |
| Đánh dấu cả lô đã khớp khi mới có một phần ghi Có | Một trạng thái nhị phân làm mất số còn chờ và hạn theo dõi | Lô 7.000.000 mới ghép 5.000.000 phải là khớp một phần, còn 2.000.000; báo cáo kỳ sau vẫn mang phần chờ |
| Nhập lại sao kê hoặc đồng bộ kết quả thu tạo thêm tiền | Nhầm bản tin lặp với nghiệp vụ mới, làm tăng tiền khả dụng để ghép | Nhận diện theo định danh giao dịch gốc trong đúng tài khoản và định danh dòng thu/lần giao; giữ dấu vết nhập lại, không phát sinh tiền lần hai |
| Sự kiện xuất quỹ đến muộn bị ghi thành xuất quỹ mới | Dùng thời điểm nhận dữ liệu thay thời điểm có chứng từ, khiến lệch kỳ và nhân đôi tiền đang chuyển | Ghép bản cập nhật với lô gốc, lưu cả hai thời điểm; điều chỉnh phiên bản báo cáo có kiểm soát thay vì tạo chứng từ lùi ngày |
| Đóng vụ việc hoặc bù lô bằng tiền thừa không rõ nguồn để báo cáo cân | Đổi nhãn xử lý không tạo ra tiền; làm mất thiếu hụt chưa giải quyết và dấu vết kiểm toán | Chỉ phân bổ khoản có căn cứ; giữ tiền chưa xác định nguồn riêng, giữ số chờ và hồ sơ đến khi có kết luận, phê duyệt cùng bằng chứng thực tế |

## Bài thực hành

Các bài dưới đây **độc lập**, không cộng dồn với nhau hoặc với sản phẩm mẫu. Mọi số tiền đều là đồng Việt Nam; tài khoản đích và loại tiền đã khớp trừ khi đề nêu khác. Không có nhập/xuất khác, hoàn quỹ hay đảo giao dịch ngoài dữ kiện được cho. D và D+1 là các ngày làm việc liên tiếp theo lịch tình huống.

### Bài 1. Chốt một quỹ không có chênh lệch

Quỹ Q02 có tồn đầu ngày 1.500.000, thực nhận theo phiếu thu hợp lệ 8.500.000, xuất lô N21 là 6.000.000. Ngân hàng ghi Có G21 là 6.000.000, tham chiếu duy nhất N21, ghi Nợ phí F21 riêng 5.000. Cuối ngày kiểm kê 4.000.000; tiền đang chuyển đầu ngày bằng 0.

**Đầu ra:** Lập bảng gồm tồn quỹ theo sổ, chênh lệch kiểm kê, tiền gốc đã ghép, tiền đang chuyển cuối ngày, biến động ròng ngân hàng và kết luận trạng thái N21. Giải thích vì sao phí không tạo thiếu COD.

### Bài 2. Ghép gộp và tiền vào sai tài khoản

Hai lô đã xuất quỹ N31 = 6.000.000 và N32 = 4.000.000 phải vào tài khoản A. G31 ghi Có tài khoản A 8.000.000; bảng kê ngân hàng xác nhận gồm N31 6.000.000 và N32 2.000.000. Một tài khoản B khác nhận G32 2.000.000, có chứng từ xác nhận đó là phần còn lại của N32 bị nộp sai đích; chưa có chuyển đúng về A và không được coi B là tài khoản thay thế.

**Đầu ra:** Lập các dòng phân bổ được phép vào A, số còn chờ đúng đích của từng lô, cách theo dõi G32 và hai điều kiện để xử lý dứt điểm. Nêu cách tránh cộng G32 vừa là tiền đang chuyển tới A vừa là tài sản chưa xác định ở B trong một tổng nguồn tiền.

### Bài 3. Giao một phần, quét trùng và dữ liệu đến sai thứ tự

Đơn O41 có hai kiện K41A, K41B, vận đơn V41, COD tổng 5.000.000. Chính sách đã duyệt giao một phần: lần giao L41 giao K41A và thu tiền mặt 3.200.000; K41B chưa giao, không thu tiền. Cùng lần giao L41 được gửi lại hai lần do mất kết nối. Quỹ đã kiểm đếm, ký nhận 3.200.000 theo phiếu P41 rồi xuất đúng 3.200.000 trong lô N41 ngày D; chứng từ có sẵn. Đến D+1, G41 ghi Có 3.200.000 tham chiếu N41 nhưng bản cập nhật xuất quỹ chưa đồng bộ. D+2 bản cập nhật xuất quỹ đến hệ thống, ghi thời điểm nghiệp vụ ngày D; G41 cũng được nhập lại với cùng mã ngân hàng và tài khoản.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then bao phủ gửi lại kết quả giao, ngân hàng đến trước bản cập nhật, đồng bộ xuất quỹ muộn và nhập lại G41. Chốt số tiền thu, quỹ nhận, xuất quỹ, đã ghép và còn chờ khi đủ dữ liệu; phân biệt phần COD chưa phát sinh thu với thiếu tiền ngân hàng.

### Bài 4. Ghi Có bị đảo sau khi chốt

Ngày D, N51 xuất quỹ 9.000.000 và đã khớp đủ với G51 9.000.000. Ngày D+1 ngân hàng cung cấp giao dịch đảo một phần R51 = 1.500.000, tham chiếu G51 hợp lệ; chưa có ghi Có thay thế hoặc tiền hoàn quỹ. Mốc kỳ vọng nhận đủ tiền là hết D+1. Đang xét báo cáo cuối D+1, sau mốc kỳ vọng, và chưa có kết luận nguyên nhân đảo.

**Đầu ra:** Lập bảng trước/sau đảo thể hiện tiền gốc thực còn được ghi Có cho N51, phần cần mở lại và trạng thái. Nêu dấu vết cần giữ và đầu mối phải tiếp nhận khi quá hạn; không tự đưa ra kết luận cá nhân phải bồi thường.

### Bài 5. Thiết kế hồ sơ chốt kỳ có cả lệch quỹ và khoản chờ

Quỹ Q06 tồn đầu ngày D 3.000.000, thực nhận trong D 12.000.000; xuất N61 = 8.000.000 và N62 = 5.000.000. Kiểm kê cuối D là 1.800.000. Có tiền đang chuyển đầu D từ N60 là 2.000.000. Trong D, ngân hàng ghi Có đúng căn cứ G60 → N60 2.000.000, G61 → N61 8.000.000 và G62 → N62 3.000.000; phí F61 ghi Nợ riêng 15.000. N62 đã có bảng phân rã xác nhận phần 3.000.000; phần còn lại kỳ vọng về hết D+1, chưa quá hạn ở mốc cuối D.

**Đầu ra:** Tính tồn quỹ sổ, lệch quỹ, tiền gốc ghi Có trong D, biến động ròng ngân hàng, tiền đang chuyển cuối D. Lập hồ sơ bàn giao gồm từng khoản chờ/chênh, bằng chứng, vai trò xử lý, hạn và điều kiện đóng; viết ba tiêu chí nghiệm thu để số liệu trên báo cáo và chi tiết lô không mâu thuẫn.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

1. **Bài 1:** Quỹ sổ = 1.500.000 + 8.500.000 - 6.000.000 = **4.000.000**; lệch = 4.000.000 - 4.000.000 = **0**. Gốc đã ghép **6.000.000**, đang chuyển **0**, biến động ròng **5.995.000**. N21 khớp đủ vì G21 có căn cứ và đủ số gốc; F21 là dòng chi phí riêng nên không làm thiếu 5.000 tiền nộp và không tự giảm nghĩa vụ COD.

2. **Bài 2:** Cho phép G31 → N31 **6.000.000**, G31 → N32 **2.000.000**; G31 hết phần khả dụng. N31 còn chờ **0**, N32 còn thiếu đúng đích A **2.000.000**. G32 không được dùng để đánh dấu khớp A: liên kết nó với hồ sơ nộp sai tài khoản của N32, lưu tài khoản B, chứng từ và người đang chịu trách nhiệm xử lý. Hai điều kiện đóng là có bằng chứng hoàn/chuyển đúng theo phương án được duyệt và xác nhận phần tiền đến đúng A để phân bổ, đồng thời cập nhật hiệu lực liên kết ở B để không ghi nhận hai lần. Ở báo cáo tổng nguồn tiền, trình bày 2.000.000 sai đích như một khoản chờ có phân loại riêng, hoặc dùng liên kết loại trừ khi tổng hợp; không cộng hai nhãn của cùng khoản tiền như hai tài sản độc lập.

3. **Bài 3:** Có thể viết bốn tiêu chí như sau:
   - **Given** L41 đã có một dòng thực thu 3.200.000 hợp lệ, **When** nhận lại cùng sự kiện hoặc quét lại K41A, **Then** tiền thực thu vẫn 3.200.000, không phát sinh dòng thu/phiếu quỹ mới.
   - **Given** G41 có thật nhưng hệ thống chưa đủ dữ liệu xác nhận xuất N41, **When** nhận G41 ngày D+1, **Then** giữ ghi Có chưa phân bổ và yêu cầu bổ sung liên kết chứng từ, chưa tự dựng xuất quỹ.
   - **Given** chứng từ chứng minh N41 xuất ngày D, **When** bản cập nhật đến D+2, **Then** liên kết đúng N41 gốc, ghi nhận cả thời điểm nghiệp vụ D lẫn thời điểm nhập D+2 và điều chỉnh báo cáo có phiên bản; không tạo lần xuất thứ hai.
   - **Given** G41 đã được phân bổ hợp lệ, **When** nhập lại cùng mã ngân hàng trong cùng tài khoản, **Then** ghi Có khả dụng và phân bổ không tăng, vẫn truy được lần nhập lại.
   Khi đủ dữ liệu, thu = nhận quỹ = xuất N41 = đã ghép = **3.200.000**, còn chờ ngân hàng **0**. Phần **1.800.000** của COD tổng chưa được thu do K41B chưa giao, nên không thuộc tiền quỹ thiếu hay tiền xuất quỹ chưa vào ngân hàng; vẫn theo dõi theo quy tắc giao một phần đã duyệt.

4. **Bài 4:** Trước đảo: gốc còn ghi Có **9.000.000**, phần chờ **0**, khớp đủ. Sau đảo: gốc còn ghi Có **7.500.000**, phần cần mở lại **1.500.000**, lô khớp một phần và hồ sơ chờ xác minh đã quá hạn theo đề. Phải lưu G51, R51, tham chiếu đảo, phân bổ ban đầu, phần mất hiệu lực/được điều chỉnh, người thao tác và mốc dữ liệu báo cáo. Đầu mối đối soát ngân hàng tiếp nhận vụ việc và chuyển cấp theo quy định quá hạn; chưa xác định được nguyên nhân thì không tự quy trách nhiệm bồi thường. Đảo là biến động mới, không xóa lịch sử khớp ngày D.

5. **Bài 5:** Quỹ sổ = 3.000.000 + 12.000.000 - 13.000.000 = **2.000.000**; lệch = 1.800.000 - 2.000.000 = **-200.000**. Gốc ghi Có trong D = 2.000.000 + 8.000.000 + 3.000.000 = **13.000.000**; ròng ngân hàng = **12.985.000**. Đang chuyển cuối D = 2.000.000 + 13.000.000 - 13.000.000 = **2.000.000**, thuộc N62; N60 và N61 đã khớp đủ. Có thể bàn giao như sau:

   | Khoản bàn giao | Bằng chứng và vai trò | Hạn / điều kiện đóng |
   |---|---|---|
   | Quỹ Q06 thiếu 200.000 | Biên bản kiểm kê, phiếu thu, xuất quỹ; đầu mối kiểm soát quỹ xác minh | Đề chưa cho hạn vụ việc quỹ, phải chốt hạn theo quy trình và lưu vào hồ sơ; đóng khi có kết luận cùng xử lý được duyệt, không tự bù tiền |
   | N62 còn chờ 2.000.000 | Chứng từ xuất, bảng phân rã, G62; đầu mối đối soát ngân hàng | Theo dõi đến hết D+1 theo đề; chỉ tất toán khoản chờ khi có bằng chứng ghi Có/hoàn tiền hợp lệ. Duyệt phương án xử lý chưa làm mất số tiền còn thiếu |
   | F61 là phí 15.000 | Dòng ghi Nợ và chứng từ phí; vai trò phụ trách chi phí | Kiểm tra theo quy trình chi phí; không lấy phí bù 200.000 thiếu quỹ hay 2.000.000 đang chuyển |

   Ba tiêu chí nghiệm thu: (a) tổng số còn chờ chi tiết N60/N61/N62 bằng **2.000.000** trên báo cáo; (b) báo cáo quỹ giữ **-200.000** riêng dù nhập lại G62, không giảm chênh lệch bằng tiền ngân hàng; (c) gốc **13.000.000** và phí **15.000** giải thích ròng **12.985.000** nhưng trạng thái lô chỉ dùng gốc đã phân bổ. Kiểm soát nguồn tiền trước phí: 3.000.000 + 12.000.000 + 2.000.000 đang chuyển đầu kỳ = **17.000.000**; 1.800.000 thực còn + 13.000.000 vào ngân hàng + 2.000.000 đang chuyển = **16.800.000**, còn lệch **200.000**, phù hợp hồ sơ quỹ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “nhân viên giao nhận đã nộp theo bảng kê” chưa đủ để xác nhận quỹ đã nhận đúng số tiền đó?
2. Khi hai lô cùng số tiền và cùng ngày có một ghi Có không rõ tham chiếu, vì sao không nên ghép theo lô tạo trước?
3. Một khoản đã ghi Có đúng tài khoản có chứng minh chủ hàng đã được thanh toán COD không? Còn thiếu căn cứ của luồng nào?
4. Nếu sao kê ghi Có thấp hơn tiền xuất quỹ 10.000 đồng nhưng không có chứng từ phí, có thể tự ghi nhận phí để đóng lô không? Vì sao?
5. Sự kiện quét kiện bị lặp khác với một giao dịch ngân hàng thật thứ hai cùng số tiền như thế nào khi quyết định loại trùng?
6. Khi tiền nộp cuối ngày chưa ghi Có ở mốc chốt, cần kiểm tra những gì trước khi kết luận là quá hạn hay mất tiền?
7. Vì sao phải giữ số tiền chưa khớp sang kỳ sau dù vụ việc đã có người nhận xử lý và kỳ hiện tại đã khóa?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–7</summary>

1. **Bảng kê thể hiện số khai nộp, còn phiếu thu/biên bản kiểm đếm thể hiện số quỹ chấp nhận.** Chỉ chuỗi bàn giao đã được xác nhận mới chứng minh tiền và trách nhiệm thực sự chuyển sang quỹ; nếu thiếu phải giữ cả số khai, số nhận và hồ sơ lệch.
2. **Thứ tự tạo lô không chứng minh nguồn của ghi Có.** Ghép như vậy có thể sai bưu cục/người chịu trách nhiệm dù tổng tiền không đổi. Cần tham chiếu hoặc chứng từ phân rã đủ phân biệt; chưa đủ thì chỉ đề xuất ứng viên, giữ chờ xác minh.
3. **Không.** Ghi Có xác nhận tiền vào tài khoản của đơn vị vận chuyển, chưa xác nhận tiền đã trả chủ hàng. Phải có nghiệp vụ thanh toán COD và bằng chứng chuyển/nhận tiền cho đúng chủ hàng theo kỳ, số tiền và nghĩa vụ liên quan.
4. **Không được tự đặt khoản phí.** Chênh lệch có thể do nhận một phần, sai chứng từ hoặc nguyên nhân khác; chỉ ghép phần đã chứng minh, giữ 10.000 chưa giải thích. Phí chỉ được xử lý khi có căn cứ xác nhận phù hợp phương thức dịch vụ.
5. **Sự kiện lặp có cùng căn cứ nghiệp vụ nên không sinh thêm tiền; hai giao dịch thật có định danh riêng và bằng chứng riêng.** Không loại trùng chỉ bằng số tiền/ngày. Mã lần giao và dòng thu giúp kiểm soát đầu tuyến; tài khoản, mã giao dịch ngân hàng và dấu vết nhập giúp kiểm soát đầu ngân hàng.
6. **Kiểm tra chứng từ xuất/bàn giao, tài khoản đích, thời điểm nghiệp vụ, mốc chốt dữ liệu, lịch làm việc và thời hạn kỳ vọng của phương thức nộp.** Tiền đang chuyển chưa quá hạn không đồng nghĩa mất tiền; quá hạn là điều kiện chuyển cấp xác minh, không tự chứng minh thất thoát.
7. **Trạng thái xử lý hồ sơ không thay thế dòng tiền.** Chỉ nhận việc hoặc khóa kỳ không làm tiền vào ngân hàng hay hoàn quỹ. Phải mang tiếp số chờ, tuổi khoản chờ, đầu mối và liên kết chứng từ để kỳ sau xử lý mà không tạo lại lô hoặc bỏ sót thiếu hụt.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi báo cáo ghi rõ quỹ, tài khoản đích, loại tiền, múi giờ và mốc chốt; không trộn tiền mặt với chuyển khoản trực tiếp của người nhận.
- [ ] Số quỹ thực nhận lấy từ kiểm đếm và xác nhận bàn giao; chênh với số khai nộp được lưu riêng có hồ sơ.
- [ ] Tồn quỹ sổ bằng tồn đầu + nhập hợp lệ - xuất hợp lệ; chênh lệch bằng thực kiểm kê trừ tồn sổ, không có dòng cân quỹ vô căn cứ.
- [ ] Mỗi lô xuất quỹ có chứng từ, người giao/nhận, số tiền, tài khoản đích và thời điểm; lô dự kiến không làm tăng tiền đang chuyển.
- [ ] Mọi phân bổ có căn cứ nối hai phía; tổng phân bổ không vượt phần khả dụng của lô hoặc giao dịch ngân hàng và không dùng sai tài khoản/loại tiền.
- [ ] Trường hợp ghi Có một phần hiển thị đúng phần đã khớp và số còn chờ trên cả chi tiết lô lẫn báo cáo tổng.
- [ ] Nhập lại cùng giao dịch hoặc gửi lại kết quả lần giao không tăng tiền; hai giao dịch thật cùng số tiền vẫn được phân biệt bằng định danh và bằng chứng.
- [ ] Dữ liệu mất kết nối hoặc sai thứ tự được nối vào nghiệp vụ gốc, giữ hai thời điểm và lịch sử; không tạo lại thu/xuất hoặc tự dựng chứng từ lùi ngày.
- [ ] Tiền gốc, phí ghi Nợ, khoản sai đích, tiền chưa rõ nguồn và giao dịch đảo được tách riêng; không bù chéo để đóng lô.
- [ ] Giao dịch đảo mở lại đúng phần bị ảnh hưởng, giữ lịch sử khớp và số tiền chờ; báo cáo có thể truy ngược tới ghi Có và đảo gốc.
- [ ] Mỗi khoản chờ/chênh có vai trò xử lý, bằng chứng, hạn theo lịch đã chốt và điều kiện đóng; khóa kỳ không làm mất phần chuyển tiếp.
- [ ] Quyền xác nhận, phân bổ và duyệt điều chỉnh được kiểm soát theo vai trò; báo cáo không suy diễn việc thanh toán chủ hàng từ trạng thái khớp ngân hàng.

## Tài liệu tham khảo

1. [ISO 20022 — Message Definitions](https://www.iso20022.org/iso-20022-message-definitions)
   - Tra cứu nhóm Cash Management, đặc biệt BankToCustomerStatement và BankToCustomerDebitCreditNotification, để thống nhất nghĩa dữ liệu sao kê và thông báo ghi Nợ/ghi Có khi làm việc với ngân hàng.
2. [SIX — Swiss Payment Standards, Implementation Guidelines for Customer-Bank Messages (Reports), SPS 2025 v2.2](https://www.six-group.com/dam/download/banking-services/standardization/sps/ig-cash-management-sps-2025-en.pdf)
   - Tra cứu cấu trúc báo cáo camt.052, sao kê camt.053 và thông báo camt.054; dùng làm tài liệu đối chiếu ý nghĩa trường và các cấp thông tin khi phân rã giao dịch ngân hàng.
3. [Bank of America — Reference Guide: Bank to Customer Statement (CAMT.053)](https://images.em.bankofamerica.com/GTS/ISO_20022/ReferenceGuideBanktoCustomerStatement%28CAMT.053%29.pdf)
   - Tra cứu tài khoản, tham chiếu, chỉ báo ghi Nợ/ghi Có, ngày giá trị và số dư; hỗ trợ xác định dữ liệu cần giữ để đối chiếu tiền nộp với giao dịch đã hạch toán.

Các nguồn trên là tài liệu chuẩn thông điệp và hướng dẫn chính thức của tổ chức/ngân hàng phát hành, không phải quy định mọi ngân hàng tại Việt Nam phải dùng cùng định dạng. Khi áp dụng cho một mạng lưới logistics, phải chốt lại định dạng sao kê thực nhận, phiên bản, ý nghĩa tham chiếu, lịch nộp tiền và bằng chứng bàn giao với ngân hàng phục vụ; các quy tắc phân bổ và tình huống số học trong bài là thiết kế minh họa, không phải trích nguyên văn các nguồn.
