# Điều chỉnh bảng kê đã chốt với dấu vết và quyền phê duyệt

> **Trọng tâm bài học:** Đặc tả cách điều chỉnh bảng kê COD đã chốt, từ xác minh kiện và lần giao đến phê duyệt, áp dụng và theo dõi dòng tiền. **Nguyên tắc cốt lõi:** Giữ nguyên bản chốt gốc, chỉ thay đổi số hiện hành bằng chứng từ có căn cứ, đúng quyền và có hiệu lực đúng một lần.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt số chốt gốc, số hiện hành sau điều chỉnh và số tiền thực tế đã nộp hoặc chuyển.
- Xác định đúng đơn hàng, kiện hàng, vận đơn, lần giao và khoản thu khi lập hồ sơ sửa COD.
- Thiết kế quy tắc phê duyệt theo danh tính, phạm vi, hạn mức, phiên bản đề nghị và tình trạng dòng tiền.
- Tính chênh lệch có dấu theo từng trường tiền mà không ghi đè lịch sử hoặc tính trùng tác động.
- Viết tiêu chí nghiệm thu cho giao một phần, quét trùng, sự kiện đến muộn, mất kết nối và điều chỉnh sau chuyển tiền.

Một bảng kê COD đã chốt là ảnh chụp nghĩa vụ và số liệu tại một thời điểm, không phải nơi để sửa lại lịch sử cho khớp số dư. Sau khi chốt, doanh nghiệp vẫn có thể phát hiện giao một phần bị ghi thành giao đủ, tiền thu bị nhập sai, chứng từ đến muộn hoặc một dòng bị ghi nhận hai lần. Nghiệp vụ cần cho phép sửa sai có kiểm soát mà vẫn trả lời được: số ban đầu là gì, vì sao đổi, ai đề nghị, ai duyệt, đổi có hiệu lực lúc nào và tiền thực tế đã đi đến đâu.

Bài học tập trung vào phân tích nghiệp vụ logistics của quá trình đó. Các trạng thái, ngưỡng tiền và tên vai trò dưới đây là mô hình minh họa để BA làm rõ với từng doanh nghiệp, không phải quy định pháp lý hoặc chính sách áp dụng sẵn cho mọi đơn vị.

## Bảng kê đã chốt bảo vệ điều gì?

Bảng kê thường tổng hợp tiền thu hộ theo kỳ, đối tác, tuyến, điểm nộp hoặc nhân sự chịu trách nhiệm. Tùy quy trình, một bảng kê có thể phục vụ đối soát nhân viên giao hàng với quỹ, đối soát đơn vị vận chuyển với shop, hoặc chuẩn bị chuyển tiền cho shop. BA phải xác định rõ loại bảng kê đang xét; không dùng một trạng thái “đã chốt” để suy ra tất cả các bên đã nhận tiền.

Ít nhất cần tách ba mốc:

- **Chốt số liệu:** tập dữ liệu được khóa để đối chiếu và phê duyệt.
- **Ghi nhận điều chỉnh có hiệu lực:** một chứng từ điều chỉnh đã được duyệt và được áp dụng đúng một lần vào sổ theo dõi nghiệp vụ.
- **Hoàn tất dòng tiền:** tiền đã nộp, chuyển, hoàn hoặc thu hồi thực tế và có xác nhận tương ứng.

Một điều chỉnh có hiệu lực không chứng minh rằng ngân hàng đã chuyển tiền. Một lệnh chuyển tiền được tạo cũng không đồng nghĩa bên hưởng đã nhận tiền. Những phân biệt này quyết định cả màn hình trạng thái lẫn tiêu chí nghiệm thu.

Khi chốt, cần giữ được tối thiểu:

| Thành phần được giữ | Ý nghĩa vận hành |
|---|---|
| Mã bảng kê và phiên bản chốt | Xác định đúng bộ số liệu mà các bên đã đối soát |
| Phạm vi và kỳ đối soát | Tránh đưa giao dịch ngoài kỳ, ngoài đối tác vào để bù lệch |
| Các dòng chi tiết và tổng tiền | Có thể truy từ tổng đến vận đơn, lần giao và khoản thu |
| Mốc cắt dữ liệu, thời điểm chốt | Giải thích sự kiện đến sau khi đóng kỳ |
| Nguồn chứng từ, người chốt và xác nhận liên quan | Biết căn cứ và trách nhiệm khi phát sinh tranh chấp |

Nếu cần thể hiện số hiện tại sau điều chỉnh, hệ thống có thể dựng một bản xem hợp nhất. Bản xem đó phải được ghi rõ là “số sau điều chỉnh”, kèm các chứng từ đã áp dụng; không thay thế âm thầm bản chốt gốc.

## Xác định đúng đối tượng trước khi sửa tiền

Sai sót COD dễ bắt đầu từ việc dùng các khái niệm logistics thay cho nhau:

- **Đơn hàng:** yêu cầu mua bán, có thể chứa nhiều mặt hàng và tổng số tiền khách cần thanh toán theo thỏa thuận.
- **Kiện hàng:** đơn vị vật lý được đóng, quét và bàn giao. Một đơn có thể có nhiều kiện.
- **Vận đơn:** hồ sơ vận chuyển gắn trách nhiệm giao nhận. Quan hệ giữa đơn, vận đơn và kiện phải theo mô hình của doanh nghiệp, không mặc định một-một.
- **Lần giao:** một lần thực hiện việc giao cho người nhận, có kết quả, bằng chứng và khoản thu riêng nếu chính sách cho phép.
- **Khoản thu:** sự kiện tiền được nhận từ khách, có danh tính giao dịch và người chịu trách nhiệm. Không tạo thêm khoản thu chỉ vì có thêm một lần quét.
- **Dòng bảng kê:** biểu diễn tài chính phục vụ đối soát, phải truy được về các khoản thu hoặc nghĩa vụ mà dòng đó tổng hợp.

Một vận đơn được quét hai lần “giao thành công” chưa chứng minh đã thu tiền hai lần. Một kiện có bằng chứng giao thành công chưa đủ để kết luận mọi kiện của đơn đã giao. Trước khi đề nghị giảm hoặc tăng tiền trên bảng kê, người xử lý phải xác định sai ở sự kiện giao nhận, phân bổ COD, bản ghi thu tiền, bản ghi nộp tiền hay bước tổng hợp.

Nếu dòng bảng kê tổng hợp nhiều kiện hoặc nhiều lần giao, hồ sơ điều chỉnh phải chỉ ra phần nào thay đổi. Ghi lý do chung chung “sửa COD vận đơn” không đủ để người phê duyệt kiểm tra.

## Nguyên tắc điều chỉnh: thêm chứng từ, không viết lại lịch sử

Mô hình phù hợp là giữ nguyên bảng kê gốc và lập chứng từ điều chỉnh liên kết đến dòng gốc. Chứng từ thể hiện số trước, số đề nghị sau và chênh lệch có dấu.

Với từng đại lượng được phép điều chỉnh:

```text
Chênh lệch = Số được xác nhận đúng − Số hiện hành trước điều chỉnh

Số hiện hành = Số chốt gốc
            + Tổng chênh lệch của các điều chỉnh đã có hiệu lực
```

“Số hiện hành trước điều chỉnh” không nhất thiết là số chốt gốc nếu đã có lần điều chỉnh trước. Các đề nghị còn nháp, chờ duyệt, bị từ chối hoặc đã hủy không tham gia phép cộng. Một điều chỉnh đã có hiệu lực mà cần sửa tiếp phải có chứng từ đảo hoặc điều chỉnh kế tiếp được duyệt; không xóa chứng từ cũ.

BA cần định nghĩa rõ dấu tiền theo từng trường. Ví dụ, với trường “nghĩa vụ chuyển shop”, số dương làm tăng số đơn vị vận chuyển còn phải chuyển, số âm làm giảm nghĩa vụ đó. Không dùng cùng một cột chênh lệch để người đọc tự đoán đang tăng nghĩa vụ chuyển shop hay tăng khoản nhân viên phải nộp.

### Không trộn các lớp tiền

| Lớp số liệu | Câu hỏi cần trả lời | Căn cứ điển hình |
|---|---|---|
| COD dự kiến của phần giao | Phần hàng nào phải thu bao nhiêu ở lần giao này? | Phân bổ COD và chính sách giao một phần đã được chấp thuận |
| Tiền đã thu được xác nhận | Khách thực tế đã trả bao nhiêu? | Chứng từ thu, bằng chứng giao và xác nhận phù hợp |
| Tiền đã nộp quỹ | Người giữ tiền đã bàn giao bao nhiêu? | Phiếu nộp và xác nhận nhận quỹ |
| Nghĩa vụ chuyển shop | Đơn vị vận chuyển phải chuyển bao nhiêu theo thỏa thuận? | Khoản thu đủ điều kiện, đối soát và các khoản được thỏa thuận riêng |
| Tiền đã chuyển shop | Tiền nào đã thực sự chi và được xác nhận? | Chứng từ thanh toán, xác nhận giao dịch |

Phí vận chuyển, phí COD, hoàn tiền khách và khoản thiếu quỹ cần được thể hiện riêng nếu có. Không trừ một khoản phí chưa thống nhất để làm giảm chênh lệch thu hộ. Cũng không giảm “tiền đã thu” chỉ vì nhân viên nộp quỹ thiếu: nếu có bằng chứng đã thu đủ thì phần thiếu vẫn là nghĩa vụ cần xử lý của người đang giữ tiền.

## Khi nào đủ căn cứ mở điều chỉnh?

Hồ sơ cần giải thích được lỗi nguồn, số đúng và tác động đến các bên. Có thể tiếp nhận yêu cầu khi chưa đủ chứng từ, nhưng phải giữ ở trạng thái chờ bổ sung, chưa được làm thay đổi số tiền hiện hành.

Các nhóm lý do nên được chuẩn hóa:

1. **Sai tổng hợp:** cùng một khoản thu bị đưa vào hai lần hoặc thiếu một khoản thu hợp lệ.
2. **Sai phân bổ:** tiền được gắn nhầm vận đơn, nhầm đối tác hoặc nhầm phần giao.
3. **Sai giá trị được xác nhận:** nhập nhầm số tiền so với bằng chứng thu thực tế.
4. **Sai kết quả giao nhận làm sai điều kiện thu:** giao một phần bị ghi thành giao đủ, hoặc lần giao thất bại bị nhận là thành công.
5. **Chứng từ hợp lệ đến muộn:** thiết bị mất kết nối, giao nhận đã xảy ra trước mốc cắt nhưng dữ liệu đến sau.
6. **Đảo một điều chỉnh trước:** chứng từ trước đã áp dụng nhưng sau đó có kết luận được phê duyệt rằng nó không đúng.

Lý do chỉ giúp phân loại, không thay thế bằng chứng. Không coi ghi chú của một người là đủ để thay đổi mọi khoản tiền, nhất là khi người đó cũng là bên đang chịu chênh lệch.

### Đối chiếu chéo ba nguồn

- **Nhật ký quét mã:** xác định kiện nào ở đâu, bàn giao cho ai, sự kiện nào trùng và thứ tự sự kiện có hợp lệ không. Nhật ký quét chỉ là một nguồn của kết quả vận hành, không tự chứng minh số tiền khách trả.
- **Bằng chứng giao hàng và thu tiền:** xác định phần hàng khách nhận, người xác nhận, số tiền và lần giao tương ứng. Chất lượng, tính đầy đủ và phạm vi xác nhận phải theo quy định đã thống nhất.
- **Bảng kê thu hộ, phiếu nộp và chứng từ chuyển tiền:** xác định tiền đã được ghi nhận, nộp, phân bổ và chuyển thế nào.

Nếu các nguồn mâu thuẫn, chuyển vụ việc sang xác minh và giữ nguyên số hiện hành. Không chọn nguồn có lợi nhất cho việc xóa chênh lệch. Hồ sơ có thể ghi nhận khoản đang tranh chấp, người phụ trách và hạn xử lý, thay vì ép trạng thái thành “đã khớp”.

## Luồng nghiệp vụ từ đề nghị đến có hiệu lực

```mermaid
flowchart TD
    A["Phát hiện sai lệch sau chốt"] --> B["Lập đề nghị gắn dòng gốc"]
    B --> C["Kiểm tra phạm vi, chứng từ và số hiện hành"]
    C -->|Thiếu hoặc mâu thuẫn| D["Chờ bổ sung hoặc xác minh"]
    D --> C
    C -->|Đủ căn cứ| E["Trình người có quyền phê duyệt"]
    E -->|Không chấp thuận| F["Từ chối và giữ nguyên số hiện hành"]
    E -->|Chấp thuận| G["Kiểm tra lại điều kiện áp dụng"]
    G -->|Dữ liệu nền đã đổi| H["Yêu cầu đối chiếu lại và duyệt lại"]
    H --> C
    G -->|Còn hợp lệ| I["Ghi nhận điều chỉnh đúng một lần"]
    I --> J["Cập nhật số hiện hành và theo dõi dòng tiền"]
```

### Lập đề nghị

Người đề nghị chọn đúng bảng kê và dòng gốc, khai báo giá trị hiện hành, giá trị đề nghị, lý do, bằng chứng và phần tiền bị ảnh hưởng. Hệ thống nên thể hiện tác động dự kiến trước khi trình: thay đổi nghĩa vụ của ai, có khoản nào đã chuyển, có làm đổi kỳ hoặc đối tác nhận tiền không.

Không cho phép sửa trực tiếp dòng đã chốt từ màn hình nhập liệu thông thường. Với nhầm đối tác, yêu cầu thể hiện cả vế giảm ở đối tác sai và vế tăng ở đối tác đúng; tổng và dòng tiền cần được kiểm tra, không chỉ đổi tên shop trên dòng gốc.

### Xác minh và phê duyệt

Người xác minh kiểm tra sự kiện vận hành và chứng từ tiền. Người phê duyệt quyết định có chấp thuận tác động tài chính trong phạm vi quyền được giao hay không. Có thể yêu cầu cả xác nhận vận hành lẫn duyệt tài chính đối với tình huống ảnh hưởng tiền đã chuyển hoặc đổi bên hưởng.

Kết quả phê duyệt phải gắn với đúng phiên bản đề nghị và bộ bằng chứng đã xem. Nếu người đề nghị đổi số tiền, lý do thực chất hoặc bằng chứng quyết định sau khi trình, phiên bản cũ không còn đủ căn cứ để áp dụng; yêu cầu được đưa về bước xem xét thích hợp.

### Ghi nhận có hiệu lực

Được duyệt chưa có nghĩa đã áp dụng. Trước khi áp dụng, phải kiểm tra đề nghị chưa bị hủy, còn hiệu lực, chưa được áp dụng và số nền vẫn đúng với bản đã duyệt. Cần xác định rõ người hoặc bước xử lý được phép thực hiện ghi nhận.

Nếu hai đề nghị cùng sửa một dòng, không được cho cả hai tự động tính trên cùng một số cũ. Một đề nghị áp dụng trước sẽ làm thay đổi số nền; đề nghị còn lại phải được đối chiếu lại, tính lại tác động và duyệt lại nếu nội dung thay đổi.

Khi ghi nhận thành công, việc đánh dấu có hiệu lực và cập nhật số tổng phải nhất quán. Nếu mất kết nối sau khi người dùng bấm xác nhận, lần gửi lại cần trả về kết quả của cùng yêu cầu, không sinh thêm một chứng từ tiền.

### Xử lý sau áp dụng

Bản xem hiện hành thể hiện rõ bảng kê gốc, từng chứng từ đã có hiệu lực và tổng mới. Những bảng kê hoặc lệnh chi liên quan cần được đánh dấu để kiểm tra theo quy trình; không tự coi mọi tài liệu đã xuất hoặc đã gửi đều được thay bằng bản mới.

Nếu phát hiện điều chỉnh đã áp dụng sai, lập hồ sơ đảo có liên kết đến chứng từ đó. Quyền phê duyệt đảo phải tương xứng với tác động, không biến chức năng “hủy” thành cách bỏ qua bước phê duyệt.

## Phân quyền theo trách nhiệm, phạm vi và tác động

Phân quyền không chỉ là có nút “duyệt”. Cần xét cả ai, đơn vị nào, đối tác nào, số tiền nào và trạng thái tiền nào. Người có quyền ở một chi nhánh không mặc nhiên được sửa bảng kê của chi nhánh khác.

Ma trận sau là một phương án cần thẩm định với doanh nghiệp:

| Vai trò | Có thể làm | Giới hạn cần kiểm soát |
|---|---|---|
| Nhân viên giao nhận hoặc điều phối | Báo sai lệch, bổ sung chứng từ thuộc phạm vi được giao | Không tự xác nhận đã nộp tiền thay thủ quỹ; không tự duyệt đề nghị của mình |
| Kiểm soát vận hành | Xác minh kiện, lần giao, nhật ký bàn giao và kết quả giao | Không lấy xác minh vận hành thay cho xác nhận tiền thực nhận |
| Nhân sự đối soát | Lập và kiểm tra đề nghị tài chính, đối chiếu các dòng liên quan | Không tự duyệt đề nghị do mình tạo |
| Người phê duyệt tài chính | Chấp thuận hoặc từ chối trong hạn mức và phạm vi được cấp | Không vượt hạn mức; vụ việc vượt quyền phải chuyển cấp |
| Người thực hiện ghi nhận hoặc bước xử lý được ủy quyền | Áp dụng đúng nội dung đã được duyệt | Không đổi số tiền hoặc bên hưởng trong lúc áp dụng |
| Kiểm tra nội bộ | Đọc bản gốc, điều chỉnh và dấu vết trong phạm vi được giao | Không sửa chứng từ qua chức năng kiểm tra |

Các quyết định BA cần chốt thành quy tắc cụ thể:

- Ngưỡng phê duyệt được tính theo trị tuyệt đối chênh lệch, theo vụ việc hay theo tổng các đề nghị liên quan. Không chỉ xét số tiền dương; giảm nghĩa vụ cũng có thể gây thất thoát.
- Các đề nghị tách nhỏ cho cùng nguyên nhân, cùng dòng hoặc cùng vụ việc phải được nhận diện và xét theo tổng tác động thích hợp, tránh chia nhỏ để né hạn mức.
- Điều chỉnh đổi bên nhận, liên quan tiền đã chuyển, đổi kỳ hoặc đảo chứng từ có thể cần cấp duyệt cao hơn, ngay cả khi chênh lệch tiền nhỏ.
- Nếu vai trò được kiêm nhiệm, vẫn cần kiểm tra danh tính người thực hiện để ngăn tự duyệt. Tên vai trò khác nhau không đủ bảo đảm hai người độc lập.
- Quyền được kiểm tra lại tại lúc duyệt và lúc áp dụng. Nhân sự đã bị thu hồi quyền không tiếp tục tác nghiệp chỉ vì còn mở màn hình cũ.
- Ủy quyền có người ủy quyền, phạm vi và thời hạn. Không dùng tài khoản chung để thay người duyệt.

Quy trình khẩn cấp, nếu doanh nghiệp cho phép, vẫn cần danh tính, lý do, phạm vi, người duyệt độc lập và bước kiểm tra sau đó. Không cho phép xóa dấu vết hoặc ghi lùi thời điểm để hợp thức hóa.

## Dấu vết cần đủ để dựng lại vụ việc

Dấu vết tốt không phải chỉ có dòng “đã cập nhật thành công”. Người kiểm tra phải dựng lại được chuỗi quyết định mà không hỏi lại trí nhớ từng nhân sự.

| Nhóm thông tin | Nội dung tối thiểu |
|---|---|
| Định danh | Mã đề nghị, phiên bản, bảng kê gốc, dòng gốc, vận đơn, kiện, lần giao và khoản thu liên quan |
| Nội dung thay đổi | Tên từng trường, số trước, số sau, chênh lệch, đơn vị tiền và quy ước dấu |
| Căn cứ | Mã chứng từ, phiên bản bằng chứng đã xem, kết luận xác minh và lý do điều chỉnh |
| Trách nhiệm | Người tạo, người xác minh, người duyệt, người áp dụng và tư cách ủy quyền nếu có |
| Mốc thời gian | Thời điểm sự kiện giao nhận, thời điểm hệ thống nhận dữ liệu, lúc đề nghị, duyệt và có hiệu lực |
| Liên kết tài chính | Khoản nộp quỹ, lệnh chuyển, chứng từ thu hồi hoặc bù trừ liên quan |
| Diễn biến | Mỗi lần trình, yêu cầu bổ sung, thay đổi phiên bản, từ chối, hủy, áp dụng và đảo |

Bằng chứng không được thay file ở cùng địa chỉ rồi coi như chưa từng đổi. Nếu bổ sung hoặc thay thế, phải biết bản nào đã được dùng để ra quyết định. Chỉ lưu và cho xem dữ liệu người nhận cần thiết cho việc xác minh; không phát tán ảnh, số điện thoại hoặc chứng từ tiền cho người không có nhiệm vụ.

Các thao tác không thành công có ý nghĩa kiểm soát, như tự duyệt hoặc áp dụng lại chứng từ, cũng cần có dấu vết theo chính sách kiểm tra. Người dùng nghiệp vụ không được sửa hoặc xóa dấu vết để làm báo cáo đẹp hơn.

## Sản phẩm mẫu: giao một phần bị chốt thành giao đủ

Dữ liệu sau hoàn toàn giả định, dùng để học cách phân tích. Đơn vị tiền là VND. Các thời điểm đều theo UTC+7.

### Dữ kiện

- Đơn hàng `DH-91` có hai kiện `K91-A` và `K91-B`, được theo dõi dưới vận đơn `VD-91` trong mô hình minh họa này.
- COD danh nghĩa của đơn là 500.000: kiện A được phân bổ 300.000, kiện B được phân bổ 200.000. Shop và đơn vị vận chuyển đã có quy tắc cho phép khách nhận từng kiện và chỉ thu phần tương ứng.
- Lần giao `LG-91-1` ngày 12/08, khách nhận A và từ chối B. Bằng chứng giao và chứng từ thu xác nhận 300.000. Kiện B đang theo luồng hoàn về kho, chưa được thu 200.000 và không có khoản thu thứ hai.
- Thiết bị có giai đoạn mất kết nối. Do lỗi ánh xạ kết quả tổng hợp, dòng COD của `VD-91` trên bảng kê `BK-1208`, chốt lúc 18:00, bị ghi thành đã thu 500.000. Bản chốt này đã được giữ nguyên để kiểm tra.
- Phiếu nộp quỹ đã được thủ quỹ xác nhận cho khoản thu của `VD-91` là 300.000. Nhật ký quét thể hiện đường đi của B nhưng không được dùng thay chứng từ thu.
- Bảng kê còn dòng `VD-92` đã thu và đã nộp 700.000, không có tranh chấp.
- Tình huống này không có phí khấu trừ hoặc tiền ứng trước. Nghĩa vụ chuyển shop của kỳ chỉ gồm các khoản thu hợp lệ đã xác nhận. Chưa chuyển tiền cho shop.
- Sau 18:00, bộ chứng từ đầy đủ của `LG-91-1` mới được nhận để xác minh. Người xử lý không được ghi lùi thời điểm phê duyệt về trước khi chốt.

### Phân tích đề nghị

Đây là sửa lỗi ghi nhận giao đủ và thu đủ, không phải miễn 200.000 cho người giữ tiền. Cần đối chiếu cả quy tắc giao một phần, bằng chứng chỉ giao A, số tiền thực thu, phiếu nộp và tình trạng B. Nếu thiếu căn cứ xác nhận 300.000 thì đề nghị chưa đủ điều kiện được duyệt.

| Đại lượng trên dòng `VD-91` | Số hiện hành trước đề nghị | Số được xác minh đúng | Chênh lệch đề nghị |
|---|---:|---:|---:|
| Tiền đã thu được ghi nhận | 500.000 | 300.000 | −200.000 |
| Nghĩa vụ chuyển shop trong kỳ | 500.000 | 300.000 | −200.000 |
| Tiền đã nộp quỹ thực tế | 300.000 | 300.000 | 0 |

Hai chênh lệch −200.000 thuộc hai trường khác nhau, không được cộng thành một khoản giảm tiền 400.000. Bản ghi nộp quỹ không đổi. COD danh nghĩa 500.000 của đơn cũng không bị sửa âm thầm thành 300.000; phần 200.000 của kiện B tiếp tục được theo dõi theo kết quả hoàn hoặc một lần giao tiếp theo được phép, không trở thành khoản thu của kỳ này.

Sau khi chứng từ `DC-01` được xác minh, duyệt và áp dụng:

```text
Tổng tiền đã thu theo bản chốt gốc = 500.000 + 700.000 = 1.200.000
Điều chỉnh tiền đã thu có hiệu lực = −200.000
Tổng tiền đã thu hiện hành         = 1.000.000
Tiền đã nộp quỹ được xác nhận      = 300.000 + 700.000 = 1.000.000
Chênh lệch thu − nộp hiện hành     = 0
Nghĩa vụ chuyển shop hiện hành     = 1.000.000
```

Bản chốt 1.200.000 vẫn truy xuất được. Bản xem hiện hành phải chỉ rõ vì sao còn 1.000.000. Mỗi dòng tiền thật và mỗi trường tiền đều chỉ tính một lần; không vừa thay dòng gốc thành 300.000 vừa cộng thêm điều chỉnh −200.000 vào cùng phép tổng hợp.

### Bộ quy tắc đầu ra của hồ sơ `DC-01`

Đây là sản phẩm đặc tả dùng để đối soát và nghiệm thu từ lúc tiếp nhận sai lệch đến khi số mới được dùng cho kỳ chi. Các mã vai trò dưới đây chỉ mô tả trách nhiệm, không gán cho nhân sự thực tế.

| Mục đặc tả | Nội dung hoàn chỉnh cho tình huống mẫu |
|---|---|
| Đối tượng và số nền | `BK-1208`, dòng `VD-91`, gắn `DH-91`, `K91-A`, `K91-B`, `LG-91-1`; tiền thu và nghĩa vụ chuyển shop hiện hành cùng là 500.000 |
| Căn cứ bắt buộc | Quy tắc cho phép thu từng kiện; phân bổ 300.000/200.000; bằng chứng khách chỉ nhận A; chứng từ thu và nộp 300.000; nhật ký hoàn B; bản chốt gốc |
| Tác động được xin duyệt | Giảm tiền thu ghi nhận 200.000 và giảm nghĩa vụ chuyển shop 200.000; tiền nộp quỹ giữ 300.000; không thay COD danh nghĩa của đơn |
| Trách nhiệm | Đối soát lập đề nghị; kiểm soát vận hành xác minh phần giao; thủ quỹ xác nhận tiền nộp; tài chính độc lập phê duyệt trong quyền được giao; bước áp dụng kiểm tra lại quyền và số nền |
| Điều kiện có hiệu lực | Đúng phiên bản được duyệt; người duyệt khác người lập; quyền còn hiệu lực; số nền chưa đổi; chưa áp dụng; bằng chứng không mâu thuẫn |
| Kết quả và bàn giao tiếp | Bản chốt vẫn 1.200.000; bản hiện hành và nghĩa vụ chuyển shop cùng 1.000.000; chuyển hồ sơ đủ điều kiện sang bước chuẩn bị chi, chưa đánh dấu đã chuyển tiền |
| Dấu vết kết thúc | Giữ bản trước/sau, chênh lệch từng trường, phiên bản bằng chứng, người lập/xác minh/duyệt/áp dụng, thời điểm thực hiện và liên kết chứng từ |

**Bốn lựa chọn thiết kế và lý do:**

1. Liên kết đến kiện và lần giao, không chỉ vận đơn, vì A đã giao còn B đang hoàn; nếu chỉ giữ trạng thái vận đơn thì không giải thích được 200.000 chưa thu.
2. Điều chỉnh riêng tiền thu và nghĩa vụ chuyển shop, vì đây là hai đại lượng báo cáo khác nhau; giữ nguyên phiếu nộp để không biến sửa lỗi nguồn thành xóa thiếu quỹ.
3. Gắn phê duyệt với phiên bản và số nền, vì một đề nghị khác có thể đã đổi dòng tiền trước khi `DC-01` được áp dụng.
4. Tách có hiệu lực khỏi hoàn tất dòng tiền, vì giảm nghĩa vụ không chứng minh rằng tiền đã được thu hồi hoặc đã chuyển đến shop.

**Tiêu chí Given–When–Then cho hồ sơ mẫu:**

| Mã | Given (điều kiện trước) | When (thao tác/sự kiện) | Then (kết quả nghiệm thu) |
|---|---|---|---|
| AC-01 | Bản chốt 1.200.000 và bằng chứng `LG-91-1` đầy đủ | Lập `DC-01` nhưng chưa áp dụng | Bản hiện hành vẫn 1.200.000; đề nghị hiển thị hai trường giảm 200.000 riêng biệt |
| AC-02 | Đề nghị đúng phiên bản, đủ chứng từ, được duyệt hợp lệ, nền `VD-91` còn 500.000 | Áp dụng lần đầu | Có một chứng từ hiệu lực; tiền thu và nghĩa vụ chuyển shop tổng kỳ cùng 1.000.000; tổng nộp quỹ giữ 1.000.000 |
| AC-03 | `DC-01` đã hiệu lực nhưng màn hình mất kết nối | Gửi lại cùng yêu cầu | Trả kết quả đã xử lý; không tạo tác động tiền thứ hai; tổng không giảm về 800.000 |
| AC-04 | Chứng từ thu mâu thuẫn, chưa biết đã thu 300.000 hay 500.000 | Người dùng yêu cầu áp dụng | Chuyển xác minh, giữ số hiện hành; không kết luận đã khớp bằng cách chọn số thuận lợi |
| AC-05 | `DC-01` đã hiệu lực, bản chốt vẫn lưu nguyên | Tra báo cáo rồi chuyển hồ sơ sang chuẩn bị chi | Truy được từ tổng 1.000.000 về bản chốt và `DC-01`; chưa có xác nhận thanh toán thì chưa báo shop đã nhận tiền |

### Những biến thể không được đánh đồng

- **Nếu chứng từ cho thấy đã thu 500.000 nhưng chỉ nộp 300.000:** giữ khoản thu 500.000 và ghi nhận chênh lệch nộp thiếu 200.000 để xử lý trách nhiệm. Không sử dụng đề nghị giảm tiền thu nhằm xóa thiếu quỹ.
- **Nếu không có quy tắc thu từng kiện:** không suy ra phần A luôn tương đương khoản phải thu 300.000. Cần làm rõ nghĩa vụ thu, thỏa thuận với shop và căn cứ xử lý trước khi duyệt số tiền.
- **Nếu đã chuyển shop 1.200.000:** điều chỉnh nghĩa vụ xuống 1.000.000 không làm tiền 200.000 tự quay về. Phải mở theo dõi khoản cần thu hồi hoặc bù trừ theo thỏa thuận và quyền duyệt. Không trừ vào kỳ sau khi chưa có căn cứ được chấp thuận, và chưa được báo là đã thu hồi.
- **Nếu kiện B được giao ở lần sau và thu 200.000:** đó là một khoản thu của lần giao mới, đi vào kỳ phù hợp. Không tự khôi phục dòng cũ hoặc xóa `DC-01` để phản ánh sự kiện mới.

## Quét trùng, cập nhật sai thứ tự và mất kết nối

### Quét trùng

Hai bản tin cùng mã sự kiện, cùng lần giao và cùng nội dung thường là việc gửi lại, không phải hai giao dịch. Cần quy tắc nhận diện và trả kết quả xử lý cũ. Tuy nhiên, hai mã khác nhau cũng có thể biểu diễn cùng khoản thu; khi nghi ngờ, phải đối chiếu thời điểm, lần giao, chứng từ và người thu, không chỉ dựa vào mã bản tin.

Nếu trùng lặp chỉ nằm ở nhật ký quét mà chưa ảnh hưởng bảng kê, không sinh điều chỉnh tiền. Nếu cùng khoản thu đã được tổng hợp hai lần vào bản chốt, chứng từ điều chỉnh phải trỏ rõ hai dòng và giữ lại bằng chứng để chỉ tính một khoản thu hợp lệ.

### Cập nhật sai thứ tự

Bản tin “đang giao” đến sau bằng chứng giao thành công không tự đưa vận đơn quay về trạng thái cũ. Ngược lại, bằng chứng hoàn đến muộn không tự hủy khoản thu đã xác nhận ở một lần giao khác. BA cần quy tắc xét theo danh tính kiện, lần giao, thời điểm sự kiện và thẩm quyền nguồn cập nhật, không chỉ theo thứ tự hệ thống nhận tin.

Khi một sự kiện muộn có thể làm thay đổi kết luận tài chính của bảng kê đã chốt, hệ thống nên tạo ngoại lệ cần đối soát hoặc gắn vào hồ sơ đang mở. Không tự chạy lại toàn bộ kỳ và ghi đè kết quả đã chốt.

### Mất kết nối

Phải tách thời điểm nghiệp vụ xảy ra với thời điểm đồng bộ. Bằng chứng đến muộn được tiếp nhận để xác minh, không bị sửa thời điểm cho vừa kỳ. Quy tắc quyết định ghi nhận ở kỳ gốc qua điều chỉnh hay đưa vào kỳ sau phải được thống nhất với bộ phận đối soát; báo cáo phải cho thấy liên hệ giữa các kỳ.

Nếu mạng ngắt lúc áp dụng điều chỉnh, người dùng cần tra cứu được yêu cầu đã có hiệu lực hay chưa. Hệ thống phải ngăn bấm lại gây tăng hoặc giảm tiền lần hai, kể cả khi giao diện chưa nhận thông báo thành công.

## Tiêu chí nghiệm thu gắn với rủi ro vận hành

BA nên viết tiêu chí với dữ kiện trước chốt, bằng chứng mới, quyền người dùng và kết quả tiền, thay vì chỉ kiểm tra có tạo được một yêu cầu hay không.

| Trường hợp kiểm tra | Kết quả cần quan sát |
|---|---|
| Sửa dòng đã chốt bằng màn hình nhập thông thường | Bị từ chối; bản chốt gốc không đổi; người dùng được hướng sang luồng đề nghị |
| Đề nghị không có đủ bằng chứng thu và phân bổ khi giao một phần | Được ghi nhận là chờ bổ sung nếu quy trình cho phép; chưa được áp dụng vào tiền hiện hành |
| Người lập tự duyệt bằng vai trò kiêm nhiệm | Không được duyệt; việc kiểm tra dựa trên danh tính thực hiện |
| Người duyệt vượt phạm vi chi nhánh hoặc hạn mức | Không được duyệt; chuyển đúng cấp, không tự hạ giá trị để qua quyền |
| Chia một vụ việc thành nhiều đề nghị nhỏ | Các đề nghị được nhận diện liên quan và được xét tổng tác động theo chính sách đã chốt |
| Đổi số tiền hoặc bằng chứng quyết định sau khi đã duyệt | Bản duyệt cũ không được dùng áp dụng cho nội dung mới |
| Hai đề nghị cùng dựa trên số 500.000, một đề nghị đã có hiệu lực | Đề nghị còn lại bị yêu cầu đối chiếu lại số nền trước khi tiếp tục |
| Gửi lặp cùng yêu cầu áp dụng do mất kết nối | Có đúng một lần hiệu lực, một tác động tiền; lần gửi lại tra được kết quả cũ |
| Nhận bản tin giao hàng đến muộn sau chốt | Bản chốt không đổi; phát sinh ngoại lệ hoặc hồ sơ xác minh có liên kết |
| Có quét trùng nhưng chỉ một khoản thu | Không sinh thêm khoản thu hoặc nghĩa vụ chuyển shop |
| Áp dụng `DC-01` của tình huống mẫu | Tiền thu hiện hành và nghĩa vụ chuyển shop là 1.000.000; tiền nộp vẫn 1.000.000; bản chốt vẫn 1.200.000 |
| Đã thu đủ nhưng nộp thiếu | Chênh lệch thiếu quỹ vẫn tồn tại; không tự giảm khoản thu |
| Điều chỉnh giảm sau khi đã chuyển tiền shop | Số nghĩa vụ mới và số đã chuyển được tách rõ; còn hồ sơ thu hồi hoặc bù trừ chưa tất toán |
| Đảo điều chỉnh đã có hiệu lực | Có chứng từ đảo và phê duyệt riêng; chứng từ cũ và dấu vết vẫn đọc được |

Ngoài số trên màn hình, kiểm tra cả bản xuất, tổng theo đối tác và khả năng truy từ số tổng về từng chứng từ. Một báo cáo chỉ đúng khi xem chi tiết nhưng vẫn dùng tổng gốc để chi tiền là lỗi nghiệp vụ chưa được giải quyết.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Sửa dòng gốc 500.000 thành 300.000 rồi còn cộng điều chỉnh −200.000 | Trộn bản gốc với bản hiện hành, khiến số cùng dòng còn 100.000 và mất căn cứ đã chốt | Giữ gốc 500.000, thêm chứng từ −200.000; bản hiện hành là 300.000 và truy được hai thành phần |
| Giảm tiền thu từ 500.000 xuống 300.000 chỉ vì nộp quỹ 300.000 | Dùng thiếu quỹ làm lý do sửa khoản thu, làm biến mất trách nhiệm với 200.000 | Nếu bằng chứng xác nhận đã thu 500.000, giữ khoản thu và mở xử lý nộp thiếu 200.000; chỉ sửa tiền thu khi có căn cứ nguồn |
| Cộng hai trường giảm 200.000 thành tổng giảm 400.000 | Không định nghĩa trường và quy ước dấu, làm báo cáo sai nghĩa vụ | Đối chiếu từng trường: tiền thu giảm 200.000; nghĩa vụ chuyển shop giảm 200.000; không cộng chéo hai đại lượng |
| Cho người lập đổi sang vai trò tài chính để tự duyệt | Chỉ kiểm tra tên vai trò, không kiểm tra cùng danh tính và quyền hiện tại | So sánh người lập với người duyệt; yêu cầu người độc lập có đúng phạm vi, hạn mức và ủy quyền còn hiệu lực |
| Áp dụng bản đã duyệt sau khi đổi tiền hoặc thay bằng chứng quyết định | Phê duyệt không còn bao phủ nội dung mới, dễ chi sai hoặc giảm sai nghĩa vụ | Tạo phiên bản mới và đưa lại bước xác minh/duyệt; bản cũ giữ để đọc, không dùng cho lần áp dụng mới |
| Gửi lại khi mất mạng tạo thêm chứng từ giảm tiền | Người dùng không biết lần trước đã hiệu lực; xử lý không nhận diện cùng yêu cầu | Cho tra cứu kết quả theo cùng mã yêu cầu; lần gửi lại trả kết quả cũ, không ghi thêm tác động; kiểm tra cả tổng và lịch sử |
| Dùng sự kiện “đang giao” đến muộn để tự đảo kết quả giao và sửa kỳ đã chốt | Lấy thứ tự nhận bản tin thay thứ tự nghiệp vụ, gây lùi trạng thái hoặc tạo tiền sai | Xét kiện, lần giao, thời điểm sự kiện và bằng chứng; nếu ảnh hưởng kỳ đã chốt thì mở ngoại lệ xác minh, không ghi đè |
| Đánh dấu thu hồi xong ngay khi giảm nghĩa vụ sau chuyển tiền | Nhầm thay số phải trả với tiền thực thu hồi, che khuất khoản còn phải xử lý | Giữ riêng nghĩa vụ mới, số đã chuyển và khoản cần thu hồi/bù trừ; chỉ tất toán khi có xác nhận dòng tiền hợp lệ |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dữ liệu giữa các bài. Mọi số tiền là VND; ngưỡng và vai trò là chính sách giả định của từng bài.

### Bài 1. Tính số nền sau một lần điều chỉnh

**Đầu vào:** Bảng kê `BK-A` có đúng một dòng: tiền thu và nghĩa vụ chuyển shop chốt gốc đều 900.000. `DC-A1` đã có hiệu lực, giảm mỗi trường 100.000. Bằng chứng mới xác nhận số đúng của mỗi trường là 750.000. Phiếu nộp hợp lệ là 750.000, chưa chuyển shop, không có phí hoặc khoản khác. Đề nghị `DC-A2` chưa được duyệt.

**Yêu cầu đầu ra:** Tính số hiện hành trước `DC-A2`, chênh lệch đề nghị trên từng trường, số sau khi áp dụng hợp lệ và chênh lệch thu–nộp trước/sau. Nêu bản ghi nào phải giữ nguyên và vì sao không tính lại từ 900.000.

### Bài 2. Nhận diện quét trùng và sự kiện đến muộn

**Đầu vào:** `BK-B` có tiền thu ghi nhận và nghĩa vụ chuyển shop cùng chốt ở 600.000 trên hai dòng `L-B1` và `L-B2`, mỗi dòng góp 300.000 vào từng trường. Kỳ này không có phí hoặc khoản khấu trừ. Hai dòng cùng trỏ tới khoản thu `TH-B` của `LG-B-1`, một kiện `K-B`; chứng từ khách trả và phiếu nộp đều chỉ có 300.000. Hai bản tin giao thành công là gửi lại cùng mã sự kiện. Sau chốt còn nhận bản tin “đang giao” có thời điểm sự kiện sớm hơn bằng chứng giao thành công. Chưa chuyển shop, không có khoản thu khác.

**Yêu cầu đầu ra:** Lập kết luận cho hai bản tin và hai dòng bảng kê; xác định điều chỉnh cần đề nghị, số hiện hành trước/sau khi có hiệu lực, cách xử lý bản tin muộn. Liệt kê ít nhất bốn liên kết chứng cứ phải giữ để giải thích vì sao chỉ có một khoản thu.

### Bài 3. Kiểm tra quyền và phiên bản phê duyệt

**Đầu vào:** `DC-C` xin giảm 120.000 cho một dòng đã chốt tại chi nhánh Nam. Chính sách giả định: người lập không tự duyệt; tối đa 100.000 do trưởng đối soát đúng chi nhánh duyệt; vượt 100.000 do giám đốc tài chính đúng phạm vi duyệt; ngưỡng tính theo trị tuyệt đối chênh lệch của một vụ việc. Mai lập; Mai đồng thời giữ vai trò trưởng đối soát Nam. An là giám đốc tài chính có quyền Nam và đã duyệt phiên bản 1. Sau đó Mai đổi đề nghị thành giảm 80.000 và thay bằng chứng quyết định, tạo phiên bản 2. Trước lúc áp dụng, quyền Nam của An bị thu hồi. Chưa phiên bản nào có hiệu lực.

**Yêu cầu đầu ra:** Kết luận Mai có thể tự duyệt không, cấp nào có quyền với phiên bản 1, bản duyệt cũ có bao phủ phiên bản 2 không và có được áp dụng lúc này không. Nêu bước tiếp theo và các dấu vết cần giữ; không tự giả định thêm người đã được cấp quyền.

### Bài 4. Thiết kế điều chỉnh khi tiền đã chuyển

**Đầu vào:** `BK-D` có hai dòng cho cùng shop: `VD-D1` ghi thu/chuyển phải trả 800.000 và `VD-D2` ghi 400.000; đã chuyển thực tế 1.200.000 có xác nhận. `VD-D1` thuộc đơn `DH-D1` có kiện A phân bổ 500.000, B phân bổ 300.000; thỏa thuận cho phép giao một phần. `LG-D1-1` chỉ giao A, thu và nộp 500.000; B hoàn kho, chưa có lần thu khác. Dòng 800.000 do ánh xạ sai giao đủ. Dòng `VD-D2` đúng, thu và nộp 400.000. Không có phí; chưa thu hồi hay bù trừ khoản nào. Doanh nghiệp yêu cầu người lập và người duyệt độc lập; mọi giảm sau chuyển tiền phải được cấp tài chính có thẩm quyền duyệt. Chưa có chấp thuận thu hồi hoặc bù trừ cụ thể từ shop.

**Yêu cầu đầu ra:** Soạn bộ đặc tả ngắn gồm bảng số gốc/điều chỉnh/số hiện hành theo từng trường, tối thiểu ba quy tắc điều kiện–kết quả và bốn tiêu chí Given–When–Then. Tiêu chí phải phủ bằng chứng giao một phần, đúng quyền, gửi lại sau mất kết nối và khoản đã chuyển chưa thu hồi. Chỉ rõ việc nào cần xác minh hoặc chấp thuận thêm trước khi thực hiện; không tự coi tiền đã quay về.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

- Trước `DC-A2`, tiền thu và nghĩa vụ chuyển shop đều là 900.000 − 100.000 = **800.000**. Chưa duyệt và chưa áp dụng thì số này chưa đổi.
- Mỗi trường cần chênh lệch **750.000 − 800.000 = −50.000**. Không cộng hai trường thành giảm 100.000 cho cùng một đại lượng.
- Sau áp dụng hợp lệ, mỗi trường là **750.000**; chênh lệch thu–nộp từ **50.000** về **0**. Phiếu nộp không đổi.
- Bản chốt 900.000 và `DC-A1` phải giữ nguyên, vì số nền đã gồm điều chỉnh trước. Tính `DC-A2` từ gốc sẽ đề nghị −150.000 và làm giảm lặp 100.000.

### Đáp án Bài 2

Hai bản tin cùng sự kiện là gửi lại; hai dòng là tổng hợp trùng cùng `TH-B`, không phải hai lần khách trả tiền. Số hiện hành trước điều chỉnh vẫn **600.000** vì đã chốt. Đề nghị giảm **300.000** trên trường tiền thu và giảm **300.000** trên trường nghĩa vụ chuyển shop; giữ nguyên phiếu nộp 300.000. Sau khi hồ sơ được xác minh, duyệt và áp dụng, số thu và nghĩa vụ chuyển shop hiện hành cùng là **300.000**, chênh lệch thu–nộp bằng 0; bản chốt 600.000 còn truy được.

Cần giữ `BK-B` và hai dòng, mã `TH-B`, mã sự kiện gửi lặp, `LG-B-1`, `K-B`, chứng từ khách trả, phiếu nộp và chứng từ điều chỉnh liên kết. Bản tin “đang giao” có thời điểm nghiệp vụ sớm hơn không làm lùi kết quả đã xác nhận; lưu cả thời điểm sự kiện và nhận dữ liệu để giải thích. Chỉ giảm vì đã tổng hợp trùng có chứng cứ, không giảm chỉ vì nhìn thấy hai lần quét.

### Đáp án Bài 3

Mai không được tự duyệt dù giữ hai vai trò, vì chính sách kiểm tra cùng danh tính. Phiên bản 1 giảm 120.000 vượt hạn mức trưởng đối soát nên cần giám đốc tài chính đúng phạm vi; An đáp ứng tại thời điểm duyệt phiên bản 1 theo dữ kiện.

Phiên bản 2 thay số và bằng chứng quyết định nên không dùng được bản duyệt phiên bản 1. Mức 80.000 có thể thuộc cấp trưởng đối soát Nam theo chính sách, nhưng phải là người độc lập có quyền, không phải Mai. Hiện chưa có bản duyệt hợp lệ cho phiên bản 2 nên không được áp dụng; quyền Nam của An cũng đã bị thu hồi, không được dùng phiên đăng nhập cũ để tác nghiệp tiếp. Cần xác minh phiên bản 2, tìm đúng người có quyền để duyệt lại và kiểm tra số nền trước áp dụng. Giữ hai phiên bản, thay đổi bằng chứng, danh tính/thời điểm duyệt, thu hồi quyền, lý do chặn và số nền chưa đổi để dựng lại quyết định.

### Đáp án Bài 4

| Trường của toàn bảng kê | Gốc | Điều chỉnh đề nghị | Sau khi có hiệu lực |
|---|---:|---:|---:|
| Tiền thu ghi nhận | 1.200.000 | −300.000 tại `VD-D1` | 900.000 |
| Nghĩa vụ chuyển shop | 1.200.000 | −300.000 tại `VD-D1` | 900.000 |
| Tiền nộp quỹ thực tế | 900.000 | 0 | 900.000 |
| Tiền đã chuyển có xác nhận | 1.200.000 | 0 | 1.200.000 |

Số đã chuyển vượt nghĩa vụ sau điều chỉnh **300.000** cần được theo dõi; chưa có thu hồi hoặc bù trừ thì chưa tất toán. COD danh nghĩa `DH-D1` vẫn 800.000; phần B 300.000 là phần chưa thu theo luồng hoàn, không phải tiền mặt bị nhân viên giữ thiếu.

Ba quy tắc tối thiểu: (1) thiếu thỏa thuận giao một phần, bằng chứng nhận A, thu/nộp 500.000 hoặc xác nhận hoàn B thì giữ hồ sơ xác minh, không giảm số; (2) đủ căn cứ nhưng thiếu duyệt độc lập đúng cấp tài chính thì chưa áp dụng; (3) hồ sơ hợp lệ và số nền còn đúng thì chỉ ghi hiệu lực một lần, giữ bản gốc và mở theo dõi 300.000 đã chuyển vượt; phương án thu hồi/bù trừ cần căn cứ và chấp thuận theo thỏa thuận, không tự trừ kỳ sau.

Bốn tiêu chí mẫu:

1. **Given** chỉ có quét nhận A nhưng thiếu chứng từ thu, **When** trình giảm 300.000, **Then** chờ bổ sung và số hiện hành chưa giảm; quét không thay bằng chứng tiền.
2. **Given** đủ chứng cứ nhưng người lập tự duyệt hoặc người duyệt không đúng cấp tài chính, **When** duyệt/áp dụng, **Then** bị từ chối, lưu dấu vết và số không đổi; đúng vai trò chung chưa đủ quyền.
3. **Given** điều chỉnh hợp lệ đã hiệu lực, **When** gửi lại cùng yêu cầu sau mất kết nối, **Then** tổng tiền thu/nghĩa vụ vẫn 900.000, chỉ một tác động −300.000 ở mỗi trường; không tạo thêm khoản giảm.
4. **Given** đã chuyển 1.200.000 nhưng nghĩa vụ còn 900.000, **When** xem trạng thái sau điều chỉnh, **Then** số đã chuyển vẫn 1.200.000 và 300.000 chưa thu hồi/bù trừ được theo dõi riêng; chưa có xác nhận tiền về thì không báo hoàn tất thu hồi.

</details>

## Câu hỏi tự kiểm tra

Dùng dữ kiện `BK-1208` trong sản phẩm mẫu cho câu 1–5, không giả định thêm khoản thu, phí hoặc lần chuyển tiền.

1. Trước khi `DC-01` được áp dụng, số tiền hiện hành là bao nhiêu? Vì sao chỉ phê duyệt chưa đủ để thay số này?
2. Sau khi `DC-01` có hiệu lực, người xử lý gửi lại cùng yêu cầu do không nhận được thông báo. Tổng hiện hành phải là bao nhiêu và vì sao?
3. Một đề nghị thứ hai cũng muốn giảm 200.000 từ dòng `VD-91`, vẫn viện dẫn lỗi giao một phần cũ. Cần kiểm tra và xử lý gì?
4. Nếu bằng chứng mới xác nhận thực thu 500.000, trong khi phiếu nộp vẫn chỉ 300.000, có được dùng `DC-01` như đang đề nghị không? Tại sao?
5. Những liên kết nào chứng minh khoản 200.000 của kiện B chưa phải khoản đã thu rồi biến mất?
6. Vì sao phải kiểm tra danh tính thực hiện ngoài tên vai trò khi phê duyệt điều chỉnh?
7. Thời điểm sự kiện giao nhận và thời điểm nhận dữ liệu khác nhau có ý nghĩa gì khi bảng kê đã chốt?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Số hiện hành vẫn là **1.200.000** cho đến khi điều chỉnh thực sự có hiệu lực. Phê duyệt là cho phép áp dụng đúng nội dung, còn áp dụng là mốc phát sinh tác động tiền; hai mốc phải tách biệt để không tính đề nghị mới chờ thực hiện.
2. Tổng hiện hành là **1.000.000**. Gửi lại phải nhận kết quả cùng chứng từ, không giảm tiếp còn 800.000, vì cùng một yêu cầu chỉ có một lần hiệu lực.
3. Đối chiếu số nền, nguyên nhân và chứng từ đã áp dụng. Không giảm lại cùng lỗi; yêu cầu trùng phải bị chặn hoặc đóng theo quy trình, vẫn giữ dấu vết. Nếu có căn cứ mới thì phải tính trên số hiện hành, không dùng lại số nền 500.000.
4. Không. Đó là chênh lệch nộp thiếu cần xác minh và xử lý trách nhiệm, không phải căn cứ giảm tiền đã thu. Nếu `DC-01` đã hiệu lực trước khi có bằng chứng mới, phải xem xét đảo hoặc điều chỉnh tiếp qua phê duyệt, không xóa nó, vì lịch sử quyết định vẫn cần kiểm tra được.
5. Cần liên kết đơn hàng, hai kiện, phân bổ COD, vận đơn, `LG-91-1`, bằng chứng chỉ nhận A và thu 300.000, quá trình hoàn B, phiếu nộp, dòng bảng kê gốc và chứng từ điều chỉnh. Các liên kết này chỉ ra B chưa tạo khoản thu, thay vì suy diễn từ việc thiếu 200.000 so với COD toàn đơn.
6. Một người có thể giữ nhiều vai trò nhưng vẫn là cùng người lập và duyệt. Kiểm tra danh tính, phạm vi, hạn mức và ủy quyền còn hiệu lực mới bảo đảm người duyệt độc lập và đủ quyền, thay vì chỉ đổi vai trò để qua bước kiểm soát.
7. Thời điểm sự kiện phản ánh lúc việc giao nhận xảy ra; thời điểm nhận phản ánh lúc hệ thống biết việc đó. Lưu cả hai giúp xác minh chứng từ đến muộn đúng kỳ và tránh lùi trạng thái theo thứ tự nhận; không được ghi lùi duyệt hoặc tự sửa bản chốt để che độ trễ.

</details>

## Checklist nghiệm thu

- [ ] Bản chốt gốc, mã phiên bản, kỳ và từng dòng vẫn truy xuất được sau mọi lần điều chỉnh.
- [ ] Mỗi đề nghị chỉ rõ trường tiền, số nền hiện hành, số đúng, chênh lệch có dấu và đơn vị tiền; không cộng chéo các lớp tiền.
- [ ] Từ dòng tổng hợp truy được đến đơn, kiện, vận đơn, lần giao và khoản thu đúng phạm vi thay đổi.
- [ ] Giao một phần có thỏa thuận phân bổ COD cùng bằng chứng phần hàng đã nhận, số đã thu và phần còn lại đang giao/hoàn.
- [ ] Quét trùng không tạo khoản thu mới; nếu tổng hợp trùng đã chốt thì chứng từ sửa trỏ rõ các dòng và khoản thu duy nhất.
- [ ] Sự kiện sai thứ tự hoặc đồng bộ muộn giữ cả thời điểm nghiệp vụ và thời điểm nhận; không tự ghi đè kỳ đã chốt hay lùi trạng thái.
- [ ] Thiếu hoặc mâu thuẫn bằng chứng đưa hồ sơ về xác minh và giữ nguyên số hiện hành, không ép thành đã khớp.
- [ ] Người lập không tự duyệt; đúng danh tính, chi nhánh, hạn mức, ủy quyền và quyền còn hiệu lực được kiểm tra ở bước liên quan.
- [ ] Thay số tiền, lý do thực chất, bằng chứng quyết định hoặc số nền khiến hồ sơ được đối chiếu và duyệt lại đúng phiên bản trước áp dụng.
- [ ] Hai đề nghị cùng số nền và gửi lại sau mất kết nối không làm cùng sai lệch được điều chỉnh hai lần; kết quả chỉ có một tác động hợp lệ.
- [ ] Số thu, nộp, nghĩa vụ chuyển và số đã chuyển được tách riêng; khoản thiếu quỹ, thu hồi hoặc bù trừ chưa xong không bị báo tất toán.
- [ ] Bản xuất và tổng dùng chuẩn bị chi khớp bản hiện hành; kiểm tra truy ngược được người, chứng từ, phiên bản, thời điểm và cả các lần bị chặn có ý nghĩa kiểm soát.

## Điểm chốt cho BA logistics

Một thiết kế tốt cho phép sửa kết quả sai nhưng không cho sửa quá khứ theo cách không ai kiểm tra được. Trước khi hoàn tất đặc tả, BA cần chỉ ra được đối tượng giao nhận nào gây sai, khoản tiền nào thực sự đổi, ai độc lập xác nhận, ai có quyền chấp thuận và khi nào số mới được phép dùng để nộp, chi hoặc thu hồi.

Luôn giữ riêng ba lớp: bằng chứng hàng đã đi đâu, bằng chứng tiền đã được thu và bàn giao ra sao, cùng quyết định được phép điều chỉnh điều gì. Khi ba lớp này được nối bằng chứng từ có dấu vết, doanh nghiệp mới sửa được bảng kê đã chốt mà vẫn giữ nguyên trách nhiệm của từng bên.

## Tài liệu tham khảo

1. [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)  
   Tra cứu nhóm Access Control và Audit and Accountability để rà soát phân tách nhiệm vụ, quyền theo phạm vi, nội dung dấu vết và bảo vệ hồ sơ phê duyệt; chỉ áp dụng ở mức tác động đến thao tác đối soát và trách nhiệm vận hành.
2. [U.S. GAO: Standards for Internal Control in the Federal Government, Green Book](https://www.gao.gov/greenbook)  
   Tham khảo cách lập tài liệu kiểm soát nội bộ và xử lý thay đổi khi xây dựng bước xác minh, duyệt độc lập và theo dõi sửa sai; đây là khung tham khảo, không phải quy định COD bắt buộc cho doanh nghiệp logistics Việt Nam.
3. [GS1: EPCIS and CBV Linked Data Model – ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent)  
   Tra cứu nhận diện đối tượng và thời điểm ghi nhận sự kiện khi nối nhật ký quét với kiện, lần giao và bằng chứng đến muộn; chuẩn sự kiện hàng hóa không thay chứng từ thu tiền hoặc quyền duyệt điều chỉnh COD.
