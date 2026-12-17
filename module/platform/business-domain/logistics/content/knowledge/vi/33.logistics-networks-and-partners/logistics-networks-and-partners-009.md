# Đối chiếu xác nhận bàn giao khi hai đối tác dùng mã và trạng thái khác nhau

> **Trọng tâm bài học:** Đối chiếu cùng kiện hàng, cùng chặng và cùng lần bàn giao giữa hai bộ mã, bằng nhật ký quét và bằng chứng có phạm vi xác định. **Nguyên tắc cốt lõi:** Chỉ xác nhận điều bằng chứng thực sự bao phủ; không dùng tên trạng thái, tổng số kiện hay tiền COD để thay thế xác nhận nhận hàng của đúng kiện.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và lần bàn giao khi lập liên kết mã giữa hai đối tác.
- Thiết kế bảng ánh xạ trạng thái theo đối tượng, chặng, phiên bản hiệu lực và điều kiện bằng chứng.
- Tính tập kiện đã nhận, chưa xác nhận và ngoài danh sách mà không đếm đôi bản quét lặp.
- Xử lý kết quả đối chiếu khi mất kết nối, cập nhật sai thứ tự hoặc cùng mã sự kiện nhưng khác nội dung.
- Viết tiêu chí nghiệm thu cho nhận một phần, POD theo kiện và chênh lệch COD mà không gộp dòng hàng với dòng tiền.

## Bài toán nghiệp vụ

Trong một mạng lưới logistics, một kiện có thể đi qua doanh nghiệp tiếp nhận đơn, kho gom, đơn vị trung chuyển và đối tác giao chặng cuối. Mỗi bên có thể tự tạo mã vận đơn, tên trạng thái và thời điểm cập nhật. Vì vậy, việc hai hệ thống cùng hiển thị “thành công” chưa đủ để kết luận cùng một kiện đã được bàn giao đúng cho cùng một bên.

Ví dụ, bên A dùng `TRANSFERRED` để chỉ hàng đã được đưa lên xe xuất kho; bên B dùng `RECEIVED` để chỉ kiện đã được quét nhập tại điểm nhận. Hai trạng thái này liên quan đến cùng một chặng nhưng không đồng nghĩa. Khoảng giữa chúng có thể là thời gian vận chuyển hợp lệ, một lần mất kết nối, một kiện chưa được nhận hoặc một sai lệch cần xác minh. Nếu ghép chúng chỉ vì tên gần nghĩa, hệ thống có thể làm mất dấu kiện hoặc chuyển trách nhiệm quá sớm.

Bài học tập trung vào cách BA logistics mô tả được:

- Kiện nào của bên gửi tương ứng với kiện nào của bên nhận.
- Bằng chứng nào xác nhận việc giao và nhận thực tế.
- Trạng thái nào chỉ là thông báo, trạng thái nào đủ điều kiện xác nhận bàn giao.
- Cách xử lý khi nhận thiếu, quét trùng, cập nhật sai thứ tự, mất kết nối hoặc lệch COD.
- Điều kiện để nhân viên vận hành và hai đối tác cùng chấp nhận một kết quả đối chiếu.

Các mã, trạng thái và dữ kiện dưới đây đều là ví dụ giả lập cho hàng hóa thông thường. Chúng không phải quy định mặc định của một hãng vận chuyển. Quy tắc chuyển trách nhiệm, giao một phần và thu hộ phải được xác lập cho đúng quan hệ hợp tác đang phân tích.

## 1. Chốt đúng đối tượng trước khi ghép mã

### 1.1. Không đồng nhất đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong đối chiếu | Sai lầm nếu dùng thay đối tượng khác |
|---|---|---|
| Đơn hàng | Nhu cầu giao hàng của khách, có thể gồm nhiều kiện | Một kiện được nhận hoặc giao xong làm cả đơn bị đánh dấu hoàn tất |
| Kiện hàng | Đơn vị vật lý được quét, đếm và bàn giao | Không chỉ ra được kiện nào thiếu hoặc bị nhận nhầm |
| Vận đơn | Hồ sơ vận chuyển do một bên quản lý; tùy mô hình có thể bao phủ một hoặc nhiều kiện | Một mã vận đơn bị hiểu là luôn tương đương một kiện |
| Lần giao | Một lần thực hiện giao tới người nhận, có kết quả và bằng chứng riêng | Thất bại ở lần đầu ghi đè kết quả thành công của lần sau |
| Phiếu/lần bàn giao | Một lần chuyển hàng giữa hai bên tại một điểm, có danh sách kiện và kết quả nhận | Cả phiếu được coi là hoàn tất dù bên nhận mới xác nhận một phần |
| Chuyến/túi/lồng chứa | Nhóm vận hành để vận chuyển, gom hoặc kiểm đếm | Quét một vật chứa bị hiểu là đã xác nhận từng kiện bên trong |

Một đơn có hai kiện có thể có một vận đơn bên A nhưng hai mã nhãn bên B. Ngược lại, bên B có thể gom nhiều vận đơn vào một chuyến. BA phải ghi rõ quan hệ một-một, một-nhiều hoặc nhiều-một tại đúng cấp, không ép mọi đối tác về quan hệ một-một.

Đặc biệt, không ghép một lần giao tới khách với một lần giao nhận giữa hai đối tác. Chúng là hai nghiệp vụ có người nhận, bằng chứng và điều kiện hoàn tất khác nhau.

### 1.2. Mã chuẩn là khóa liên kết, không phải nhãn thay thế mọi mã nguồn

Trong phạm vi đối chiếu, nên có một định danh kiện ổn định và danh sách mã mà từng bên dùng để chỉ kiện đó. Mã nguồn vẫn phải được giữ lại để nhân viên hai bên tra cứu được bản ghi gốc.

Ví dụ mô hình liên kết:

```text
Đơn O-510
└── Vận đơn A: A-091
    ├── Kiện chuẩn K-01 ↔ nhãn A: A-091-1 ↔ nhãn B: B-550-1
    └── Kiện chuẩn K-02 ↔ nhãn A: A-091-2 ↔ nhãn B: B-550-2

Vận đơn B: B-550 bao phủ K-01 và K-02.
Lần bàn giao H-01 có thể nhận K-01 nhưng chưa nhận K-02.
```

Trong ví dụ này, chỉ có `B-550` thì chưa đủ xác định kiện nào. Cần mã nhãn con hoặc một danh sách chi tiết đã xác nhận. Trạng thái của vận đơn cha không được tự động phân bổ thành xác nhận nhận đủ cho hai kiện.

Bảng liên kết tối thiểu cần làm rõ:

| Thông tin | Mục đích |
|---|---|
| Bên phát hành mã và loại mã | Phân biệt mã kiện với mã vận đơn, chuyến hoặc đơn hàng |
| Mã gốc đầy đủ | Giữ số 0 đầu, ký tự và định dạng có ý nghĩa |
| Định danh kiện được liên kết | Làm điểm nối giữa các hệ thống |
| Chặng, chiều vận chuyển, phạm vi hợp tác | Tránh lấy mã của chặng đi gán sang chặng hoàn |
| Thời điểm hiệu lực | Xử lý trường hợp đổi nhãn hoặc đối tác tái sử dụng mã |
| Nguồn xác lập liên kết | Biết liên kết đến từ yêu cầu tạo vận đơn, quét đổi nhãn hay xác minh thủ công |
| Người/bộ phận xác nhận và lịch sử sửa | Truy được lý do khi liên kết bị điều chỉnh |

Không nên tự xóa số 0, bỏ tiền tố hoặc dùng so khớp gần đúng để xác nhận bàn giao. Tên người nhận, số điện thoại, địa chỉ hoặc khối lượng có thể hỗ trợ tìm ứng viên, nhưng không thay thế bằng chứng định danh kiện. Chỉ sử dụng dữ liệu cần thiết, đúng quyền truy cập và mục đích theo dõi hàng hóa đã được cho phép.

### 1.3. Thứ tự xử lý khi chưa ghép được mã

1. Tra liên kết chính xác trong đúng đối tác, loại mã, chặng và khoảng hiệu lực.
2. Nếu mã mới xuất hiện do đổi nhãn, đối chiếu bằng chứng đổi nhãn gắn mã cũ với mã mới.
3. Nếu chỉ có mã vận đơn cha, yêu cầu danh sách kiện con hoặc bằng chứng phạm vi quét tương ứng.
4. Nếu có nhiều ứng viên, giữ ở trạng thái chờ xác minh, không chọn ngẫu nhiên.
5. Nếu không có ứng viên, lập ngoại lệ “chưa nhận diện được kiện” và giao đầu mối xử lý.

Một bản ghi chưa ghép được mã không đồng nghĩa với kiện thất lạc. Ngược lại, tìm được mã tương ứng cũng chưa chứng minh hàng đã được nhận thực tế.

## 2. Thống nhất ý nghĩa trạng thái theo sự kiện nghiệp vụ

### 2.1. Không lập bảng dịch tên trạng thái đơn thuần

Một bảng ánh xạ có ích phải trả lời: bên nào phát sinh, nói về đối tượng nào, tại công đoạn nào, theo chiều nào và kèm bằng chứng gì. Cùng một từ `DONE` có thể là hoàn tất đóng chuyến, hoàn tất xử lý một yêu cầu hoặc giao thành công tới khách.

Ví dụ dưới đây chỉ áp dụng cho thỏa thuận giả lập A–B:

| Trạng thái nguồn | Ngữ cảnh bắt buộc | Diễn giải dùng để đối chiếu | Không được suy ra |
|---|---|---|---|
| A: `MANIFESTED` | Phiếu đã lập, có danh sách dự kiến | Có kế hoạch bàn giao | Hàng đã rời kho hoặc B đã nhận |
| A: `TRANSFERRED` | Quét xuất kho cho chặng A → B | A ghi nhận đã xuất/gửi kiện | B đã nhận và chấp nhận toàn bộ |
| B: `RECEIVED` | Quét kiện tại điểm nhận, có tham chiếu phiếu | B ghi nhận nhận kiện; còn kiểm tra điều kiện bằng chứng chung | Toàn đơn hoặc toàn chuyến đã được nhận đủ |
| B: `DONE` | Đối tượng là chuyến trung chuyển | B kết thúc xử lý chuyến | Giao thành công tới khách |
| B: `OUT_FOR_DELIVERY` | Có mã lần giao và kiện tương ứng | Kiện được đưa đi giao ở lần này | Người nhận đã nhận hàng hoặc đã nộp COD |
| B: `DELIVERED` | Có chi tiết kiện và POD phù hợp | Ứng viên kết quả giao thành công; xác nhận khi đủ điều kiện | Các kiện còn lại đã giao hoặc COD đã chuyển về |
| B: `RETURN_RECEIVED` | Chặng hoàn, có điểm nhận hoàn | Nhận hàng ở chiều hoàn | Hoàn thành đơn chiều đi hoặc thu đủ tiền |

Nếu đối tác chỉ gửi một trạng thái “đã nhận” mà không phân biệt nhập trung tâm, nhận từ tài xế hay nhận tại kho hoàn, BA cần ghi nhận khoảng trống dữ liệu. Không che khoảng trống bằng một phép ánh xạ trông có vẻ đầy đủ.

### 2.2. Tách các chiều trạng thái

Để tránh một từ “hoàn tất” mang quá nhiều nghĩa, cần tách ít nhất các chiều nghiệp vụ sau:

- **Vị trí/công đoạn hàng:** tại kho gửi, đang trung chuyển, tại điểm nhận, đang giao, đang hoàn.
- **Xác nhận bàn giao:** chưa có, mới một bên xác nhận, đã đối chiếu khớp, nhận một phần, đang có tranh chấp.
- **Bên đang giữ hàng theo bằng chứng:** A, B hoặc chưa xác định được tại ranh giới bàn giao.
- **Kết quả giao tới khách:** chưa giao, đang thực hiện lần giao, giao một phần, giao đủ, giao thất bại hoặc hoàn theo quy tắc đã thống nhất.
- **Tài chính COD:** số phải thu, số có bằng chứng đã thu, số phải nộp, số đã nhận và phần đang lệch.

Việc B nhận kiện không tự động có nghĩa B đã thu COD. Việc tiền về đủ cũng không chứng minh mọi kiện trong phiếu đã được bàn giao đúng.

“Bên đang giữ hàng” là kết luận vận hành dựa trên bằng chứng. Việc xác định trách nhiệm tài chính, bồi hoàn hoặc xử phạt phải theo thỏa thuận được phê duyệt; không suy diễn trực tiếp từ một nhãn trạng thái.

### 2.3. Quản lý thay đổi bảng ánh xạ

Mỗi quy tắc ánh xạ cần có phiên bản, ngày hiệu lực, phạm vi đối tác/chặng và người phê duyệt. Sự kiện nguồn phải giữ nguyên mã trạng thái gốc và phiên bản quy tắc đã dùng để diễn giải.

Ví dụ, từ một ngày được thống nhất, `RECEIVED` của B chuyển từ “đã tải danh sách vào thiết bị” sang “đã quét nhận vật lý”. Nếu âm thầm dùng nghĩa mới để đọc dữ liệu cũ, kết quả đối chiếu lịch sử sẽ thay đổi mà không có thêm bằng chứng. Những bản ghi bị tác động phải được đánh giá, diễn giải lại có kiểm soát và lưu lý do, thay vì ghi đè mất dấu.

## 3. Một xác nhận bàn giao cần những dữ liệu và bằng chứng nào?

### 3.1. Phân biệt ba lớp bằng chứng

**Kế hoạch:** phiếu xuất, danh sách kiện dự kiến, yêu cầu trung chuyển. Lớp này cho biết hai bên dự định làm gì, chưa chứng minh đã làm xong.

**Ghi nhận thực hiện:** nhật ký quét tại điểm gửi/nhận, số kiện thực nhận, thời điểm thực hiện, người hoặc thiết bị thực hiện, ghi chú bất thường. Lớp này phản ánh từng thao tác nhưng có thể chỉ do một bên ghi nhận.

**Xác nhận chung/đủ điều kiện đối chiếu:** bảng kê có chi tiết kiện được hai bên chấp nhận, biên bản nhận thiếu, hoặc hình thức xác nhận điện tử đã thống nhất với dấu vết kiểm chứng. Đây là căn cứ xét sự kiện có đủ điều kiện xác nhận bàn giao hay chưa.

Một ảnh chụp thùng hàng, chữ ký ở đầu phiếu hay tổng số kiện chỉ hữu ích trong phạm vi nó thực sự chứng minh. Nếu phiếu ba kiện chỉ xác nhận tổng số hai kiện mà không chỉ ra mã nào, không được tùy chọn hai kiện để đánh dấu đã nhận.

### 3.2. Bộ dữ liệu cần thống nhất

| Nhóm | Dữ liệu cần xem xét | Câu hỏi kiểm tra |
|---|---|---|
| Định danh | Mã sự kiện nguồn, bên phát sinh, mã kiện/mã vận đơn gốc, định danh liên kết | Sự kiện nói về đúng kiện và có thể chống xử lý lặp không? |
| Phạm vi bàn giao | Mã phiếu, chặng, bên giao/nhận, điểm giao nhận, chiều đi/hoàn | Có đang đối chiếu cùng một lần chuyển hàng không? |
| Thời gian | Lúc xảy ra thao tác, lúc nguồn ghi nhận, lúc hệ thống nhận tin, múi giờ/độ tin cậy nếu cần | Tin đến muộn hay hành động thật sự xảy ra muộn? |
| Nội dung thực nhận | Danh sách kiện được nhận, từ chối, thiếu/thừa, tình trạng bất thường | Nhận đúng gì, chưa nhận gì? |
| Bằng chứng | Tham chiếu nhật ký quét, phiếu/bảng kê, bên xác nhận, thời điểm xác nhận | Bằng chứng có bao phủ đúng danh sách kiện không? |
| Quan hệ điều chỉnh | Bản ghi bị sửa/hủy, lý do, người có quyền xác nhận | Đây là sự kiện mới hay sửa một ghi nhận cũ? |
| COD nếu có | Đồng tiền, số phải thu, số đã thu, số phải nộp, kỳ đối soát, chứng từ liên quan | Đang xác nhận cầm hàng, thu tiền hay chuyển tiền? |

Không phải sự kiện nào cũng cần mang toàn bộ dữ liệu trong một bản tin. Tuy nhiên, thông tin phải truy được bằng liên kết đáng tin cậy trước khi đưa ra kết luận cần đến nó. Nếu không có mã sự kiện duy nhất từ nguồn, hai bên cần thỏa thuận cơ chế nhận diện bản ghi lặp; chỉ ghép theo mã kiện và trạng thái là không đủ vì một kiện có thể được quét hợp lệ nhiều lần.

## 4. Luồng đối chiếu từ lúc lập phiếu đến khi chốt kết quả

```mermaid
flowchart TD
    A["Lập danh sách dự kiến cho lần bàn giao"] --> B["Nhận ghi nhận xuất của A và nhận của B"]
    B --> C["Ghép đúng kiện, chặng và lần bàn giao"]
    C --> D{"Định danh duy nhất và còn hiệu lực?"}
    D -->|Không| X["Mở ngoại lệ mã, chờ xác minh"]
    X -->|Có liên kết được phê duyệt| C
    D -->|Có| E["Diễn giải trạng thái theo quy tắc có hiệu lực"]
    E --> F{"Bằng chứng bao phủ đúng kiện và không mâu thuẫn?"}
    F -->|Không| Y["Giữ chờ hoặc tranh chấp, giao đầu mối xử lý"]
    Y -->|Có bằng chứng bổ sung| F
    F -->|Có| G["Xác nhận nhận ở cấp kiện"]
    G --> H["Tổng hợp phiếu đủ, một phần hoặc còn ngoại lệ"]
    Y --> H
    X --> H
    H --> I["Đối chiếu COD riêng theo POD và chứng từ tiền"]
```

Nhánh chờ vẫn xuất hiện trên kết quả tổng hợp, không bị loại khỏi mẫu số kiện dự kiến. Bước COD chỉ đối chiếu khoản đã phát sinh nghĩa vụ theo thỏa thuận; xác nhận B nhận tại kho chưa tự phát sinh khoản đã thu từ khách.

### 4.1. Điều kiện xác nhận ở cấp kiện

Một bộ quy tắc minh họa có thể yêu cầu đồng thời:

1. Định danh kiện đã ghép duy nhất, còn hiệu lực.
2. Phiếu, chặng và chiều vận chuyển phù hợp.
3. Bên gửi có ghi nhận giao; bên nhận có ghi nhận nhận hoặc có bằng chứng chung đủ thay thế theo thỏa thuận.
4. Bằng chứng bao phủ đúng kiện và hai đầu mối có thẩm quyền xác nhận.
5. Không có bản sửa/hủy hợp lệ phủ định việc nhận; nếu có mâu thuẫn chưa giải quyết thì không tự chốt.
6. Điều kiện về tình trạng hàng, niêm phong hoặc chấp nhận ngoại lệ được đáp ứng nếu thỏa thuận yêu cầu.

Không nhất thiết luôn cần hai bản quét độc lập. Có mô hình dùng một biên bản điện tử được cả hai bên xác nhận. BA phải mô tả rõ loại bằng chứng nào được chấp nhận và trường hợp nào cần đủ hai phía, tránh biến một ví dụ thành quy định áp dụng cho mọi mạng lưới.

### 4.2. Nhận một phần và cách tổng hợp phiếu

Với tập kiện dự kiến `E` và tập kiện đã xác nhận nhận hợp lệ `R`:

```text
Đã nhận đúng = E ∩ R
Chưa xác nhận = E \ R
Nhận ngoài danh sách = R \ E
```

Việc dùng tập ở đây giúp không đếm đôi một kiện bị quét lặp. Ngoài số lượng, phải kiểm tra thành phần của tập: phiếu dự kiến K-01, K-02 mà thực nhận K-01, K-03 thì tổng số vẫn là hai nhưng chưa thể coi là nhận đủ.

| Kết quả cấp kiện | Kết quả tổng hợp phù hợp |
|---|---|
| Mọi kiện dự kiến đều được xác nhận, không còn sai lệch bắt buộc giải quyết | Phiếu được đối chiếu đủ |
| Một số kiện được xác nhận, phần còn lại thiếu/chờ/từ chối | Phiếu nhận một phần hoặc chưa khớp theo quy tắc đóng phiếu |
| Có kiện ngoài danh sách | Ngoại lệ nhận thừa/nhận sai, không bù trừ với kiện thiếu |
| Có mâu thuẫn định danh hoặc bằng chứng | Giữ ngoại lệ tương ứng, không làm sạch bằng cách sửa tổng số |

Nếu kiện thiếu được nhận trong một lần bàn giao khác, lần mới phải có tham chiếu riêng. Phiếu cũ giữ lịch sử “đã nhận hai trong ba kiện” và liên kết tới kết quả xử lý phần thiếu. Không sửa ngược thành “đã nhận đủ ngay lần đầu”. Việc cho phép đóng hồ sơ ngoại lệ sau đó là một quyết định khác với việc sửa sự thật lịch sử của lần bàn giao.

### 4.3. Ai xử lý ngoại lệ?

Mỗi ngoại lệ cần có mã, đối tượng bị ảnh hưởng, bằng chứng đang có, điều kiện đóng, đầu mối và thời hạn xử lý theo thỏa thuận. Ví dụ:

| Ngoại lệ | Đầu mối xử lý chính cần xác định | Điều kiện đóng mẫu |
|---|---|---|
| Không ghép được nhãn B với kiện A | Bộ phận quản lý nhãn/đổi nhãn của hai bên | Có liên kết được xác minh và không còn nhiều ứng viên |
| A báo giao, B chưa báo nhận | Điểm giao của A và điểm nhận của B | Có bằng chứng nhận hoặc kết luận thiếu được phê duyệt |
| B báo nhận kiện ngoài phiếu | Nhận hàng B cùng điều phối A | Xác định đúng nguồn/chặng, lập hoặc điều chỉnh hồ sơ được phép |
| Hai bên ghi số lượng/tình trạng khác nhau | Người phụ trách bàn giao hai bên | Có biên bản thống nhất kết quả và phần còn tranh chấp |
| POD và bảng kê COD lệch | Vận hành giao nhận và đối soát tài chính | Giải thích, điều chỉnh và xác nhận số tiền theo chứng từ |

Hết thời hạn chờ chỉ làm phát sinh cảnh báo hoặc chuyển cấp xử lý. Nó không tự biến “chưa thấy xác nhận” thành “đã mất hàng” hay “đã nhận đủ”.

## 5. Các tình huống làm sai kết quả nếu chỉ đọc trạng thái cuối

### 5.1. Quét trùng và gửi lại sau lỗi kết nối

Cùng một sự kiện nhận được gửi hai lần không được tạo hai lần nhận hàng, hai lần chuyển trách nhiệm hay hai khoản phải nộp COD.

Cần phân biệt:

- **Bản tin lặp:** cùng bên nguồn và mã sự kiện, cùng nội dung nghiệp vụ. Lưu dấu vết nhận tin nhưng chỉ tính một tác động.
- **Mã sự kiện trùng nhưng nội dung khác:** ví dụ cùng mã sự kiện nhưng đổi mã kiện hoặc số tiền. Đây là xung đột cần xác minh, không phải bản lặp để bỏ qua âm thầm.
- **Hai thao tác quét thật:** một kiện được quét nhập rồi quét kiểm kê. Chúng có thể là hai sự kiện hợp lệ nhưng không phải hai lần bàn giao.

Quy tắc nhận diện trùng phải bao phủ cả việc gửi lại sau mất kết nối và việc nhập thủ công bổ sung, đồng thời không xóa nhầm những sự kiện thực sự khác nhau.

### 5.2. Cập nhật sai thứ tự

Hệ thống có thể nhận tin “đang giao” trước tin “đã nhập điểm nhận”, dù thao tác nhập thực tế diễn ra trước. Phải đọc ít nhất hai loại thời gian:

- Thời điểm thao tác được ghi là đã xảy ra.
- Thời điểm tin đến nơi đối chiếu.

Không dùng quy tắc “tin đến sau luôn thắng”. Khi tin cũ đến muộn, lịch sử cần được bổ sung nhưng không làm kiện từ “đang giao” quay về “mới nhận” nếu đó chỉ là ghi nhận công đoạn trước. Ngược lại, không tự xác nhận bàn giao chỉ vì đã có trạng thái công đoạn sau; bằng chứng công đoạn sau giúp điều tra nhưng không thay thế điều kiện đã thống nhất.

Nếu thời gian thiết bị có dấu hiệu sai, ví dụ nhận trước khi xuất một khoảng bất hợp lý, cần xem thêm thứ tự nguồn, chứng từ và xác nhận vận hành. Không tự sửa giờ để làm chuỗi trạng thái trông hợp lý. Khoảng sai lệch được chấp nhận phải được hai bên thống nhất cho luồng thực tế, không chọn một con số chung cho mọi đối tác.

### 5.3. Mất kết nối

Nhân viên B có thể quét nhận tại bãi nhưng thiết bị chưa đồng bộ. Trong khoảng chờ, hệ thống trung tâm nên phân biệt “chưa nhận được bằng chứng” với “đối tác phủ nhận đã nhận”.

Quy trình cần nói rõ:

- Nhân viên giữ bằng chứng bàn giao tại chỗ như thế nào theo cách được phép.
- Khi nào được tiếp tục luân chuyển hàng và ai cho phép nếu xác nhận trung tâm đang chờ.
- Sau khi có mạng, cách gửi lại để không nhân đôi giao nhận.
- Sau bao lâu mở ngoại lệ và ai liên hệ xác minh.
- Cách ghi nhận riêng thời điểm xảy ra và thời điểm đồng bộ.

Việc chọn có cho hàng đi tiếp trong lúc chờ là quyết định vận hành có rủi ro, không phải hệ quả tự động của việc hệ thống hỗ trợ làm việc ngoại tuyến.

### 5.4. Sửa nhãn, hủy xác nhận và xác nhận nhầm

Nếu một lần nhận gán nhầm K-01 sang K-02, không chỉ sửa mã trong bản ghi cũ rồi để cả chuỗi phía sau mất căn cứ. Cần chỉ ra bản ghi bị ảnh hưởng, lý do điều chỉnh, quyền phê duyệt và những kết quả phải xem xét lại: bên giữ hàng, tổng phiếu, trạng thái giao và các khoản COD liên quan.

Lịch sử phải thể hiện được trước và sau điều chỉnh. Trong lúc bằng chứng đang mâu thuẫn, có thể khóa kết luận đối chiếu của đối tượng bị ảnh hưởng thay vì chặn toàn bộ các kiện không liên quan.

## 6. Đối chiếu giao một phần và COD: giữ hàng khác giữ tiền

### 6.1. Giao một phần phải được cho phép rõ ràng

Đơn hai kiện có thể bàn giao sang đối tác nhận đủ nhưng chỉ giao tới khách một kiện. Đây là hai kết quả khác nhau. Muốn cho phép giao một phần, cần có quy tắc về:

- Kiện hoặc dòng hàng nào được tách giao, người nào được chấp thuận.
- Bằng chứng giao hàng (POD) xác nhận đúng kiện nào và đúng lần giao nào.
- Cách xác định tiền phải thu cho phần được giao; không mặc định chia đều COD theo số kiện.
- Phần còn lại tiếp tục giao, giữ chờ hay hoàn trong điều kiện nào.
- Cách hiển thị cấp đơn để không che phần chưa giao.

POD chỉ bao phủ K-01 thì không được dùng để xác nhận K-02. Nếu POD chỉ ghi mã vận đơn cha cho hai kiện mà không có căn cứ xác định phạm vi nhận, cần xác minh thay vì tự chuyển cả đơn thành giao đủ.

### 6.2. Tách các mốc tiền

| Mốc | Căn cứ mẫu | Kết luận được phép |
|---|---|---|
| Phải thu | Thỏa thuận đơn hàng và phần giao được chấp nhận | Xác định nghĩa vụ thu ở lần giao/phần giao |
| Đã thu | POD hoặc chứng từ thu tiền được chấp nhận | Có bằng chứng đã thu số tiền cụ thể |
| Phải nộp/chuyển về | Bảng kê theo kỳ, quy tắc cấn trừ được phê duyệt | Xác định nghĩa vụ chuyển tiền của kỳ |
| Đã nhận tiền | Giao dịch/chứng từ tiền về đã được phân bổ | Xác định số thực nhận cho nghĩa vụ tương ứng |

Trong ví dụ không có phí, hoàn tiền hay khoản cấn trừ, có thể đối chiếu:

```text
Chênh thu tại giao = Số có bằng chứng đã thu − Số phải thu cho phần đã giao
Chênh nộp về = Số đã nhận và phân bổ − Số phải nộp đến hạn
```

Khi có phí, hoàn tiền, tiền đang chuyển hoặc nhiều kỳ, phải tách từng khoản và thời điểm chốt trước khi dùng công thức. Không gộp chúng thành “thiếu COD”. Cũng không cộng lại cùng một khoản tiền mỗi khi nhận bản tin trạng thái lặp.

Mã giao dịch tiền có thể khác mã vận đơn. Một khoản chuyển tiền có thể thanh toán cho nhiều kiện; một nghĩa vụ có thể được thanh toán nhiều lần. Bảng phân bổ phải cho biết số tiền nào được gán cho nghĩa vụ nào, tránh vừa tính toàn bộ giao dịch ở cấp lô vừa cộng lại ở cấp kiện.

Chênh lệch cần mở ngoại lệ tài chính nhưng không tự phủ định bằng chứng khách đã nhận hàng. Ngược lại, trạng thái “đã giao” không tự động đóng công nợ với đối tác.

## 7. Sản phẩm mẫu: một phiếu có ba kiện, hai bộ mã

### 7.1. Dữ kiện và quy tắc đã thống nhất

Trong tình huống giả lập này, A bàn giao hàng thông thường cho B tại điểm X. Thời gian dưới đây đều thuộc cùng một ngày và cùng múi giờ; không có sai lệch đồng hồ đã biết.

| Đơn | Kiện chuẩn | Nhãn A | Vận đơn B | Nhãn kiện B | COD của phần giao được phép |
|---|---|---|---|---|---:|
| O-510 | K-01 | A-091-1 | B-550 | B-550-1 | 300.000 đồng |
| O-510 | K-02 | A-091-2 | B-550 | B-550-2 | 200.000 đồng |
| O-511 | K-03 | A-092-1 | B-551 | B-551-1 | 0 đồng, đã trả trước |

Các liên kết mã trong bảng đã được xác minh. Phiếu H-01 dự kiến cả ba kiện. Hai bên chỉ xác nhận bàn giao ở cấp kiện khi có ghi nhận xuất của A cùng bảng kê nhận chi tiết được hai bên chấp nhận. Đơn O-510 được phép giao riêng từng kiện và thu đúng số tiền đã phân bổ trong bảng; không được thay đổi cách phân bổ trong ngày. Không có phí, cấn trừ hay hoàn tiền trong ví dụ.

### 7.2. Nhật ký phát sinh

| Thời điểm xảy ra | Thời điểm nhận tin | Nội dung |
|---|---|---|
| 09:08 | 09:08 | A gửi `TRANSFERRED` cho cả K-01, K-02, K-03 trên H-01 |
| 09:10 | 09:40 | B ghi nhận `RECEIVED`, mã sự kiện R-101 cho B-550-1 và R-103 cho B-551-1 |
| 09:12 | 09:40 | Bảng kê chi tiết hai bên chấp nhận chỉ xác nhận K-01 và K-03; K-02 ghi chưa nhận |
| 09:20 | 09:25 | B gửi `OUT_FOR_DELIVERY` cho B-550-1, lần giao D-01 |
| 09:10 | 09:41 | B gửi lại nguyên vẹn R-101 sau khi thiết bị đồng bộ lại |
| 09:30 | 09:31 | B gửi `DONE` cho chuyến chứa H-01, nghĩa là kết thúc xử lý chuyến |
| 13:00 | 13:05 | POD P-01 xác nhận giao riêng K-01 ở D-01 và đã thu 300.000 đồng |

Đến mốc chốt cuối ngày được thỏa thuận, K-02 vẫn chưa có bằng chứng B nhận và chưa được giao cho khách. Bảng kê COD của B ghi phải nộp 290.000 đồng cho K-01; giao dịch tiền về đã được phân bổ cho khoản này cũng là 290.000 đồng. Không có tiền đang chuyển được xác nhận cho phần còn lại. Chưa có kết quả giao tới khách của K-03.

### 7.3. Cách đọc đúng

**Lúc 09:25:** tin đang giao của K-01 đã đến, còn bản ghi nhận và bảng kê chưa đồng bộ. Có căn cứ cho thấy B đang xử lý kiện, nhưng kết quả đối chiếu bàn giao vẫn chờ đủ bằng chứng theo quy tắc. Cần ghi nhận tin đến không đúng thứ tự, không kết luận kiện chưa từng được nhận và cũng không bỏ qua điều kiện đối chiếu.

**Sau 09:40:** K-01 và K-03 đủ điều kiện xác nhận B nhận trên H-01. Thời điểm thực nhận được ghi theo bằng chứng là 09:10, không phải 09:40. K-02 vẫn ở ngoại lệ A báo đã giao nhưng B chưa xác nhận nhận. Bằng chứng hiện có chưa đủ để khẳng định vị trí vật lý của K-02 sau lần xuất kho; không tự gán B đang giữ kiện đó.

**Lúc 09:41:** R-101 lặp không làm số kiện nhận tăng từ hai lên ba, không tạo thêm một lần chuyển trách nhiệm. K-01 vẫn có một kết quả nhận trên H-01.

**Với `DONE`:** chuyến đã kết thúc xử lý nhưng H-01 vẫn có kết quả nhận một phần. Không đổi K-02 thành đã nhận; không đổi O-510 thành giao thành công.

**Sau POD P-01:** K-01 giao thành công và có bằng chứng thu 300.000 đồng. O-510 mới giao một trong hai kiện. Phần 200.000 đồng gắn K-02 chưa phải là tiền B đã thu hoặc đến hạn phải nộp trong tình huống này. K-03 đã bàn giao cho B nhưng chưa có căn cứ kết luận đã giao tới khách.

**Cuối ngày:** nghĩa vụ nộp theo bằng chứng thu của K-01 là 300.000 đồng. Bảng kê ghi 290.000 đồng lệch −10.000 đồng so với nghĩa vụ đó. Tiền thực nhận phân bổ là 290.000 đồng, cũng còn thiếu 10.000 đồng so với số phải nộp. Đây là cùng một phần chênh 10.000 đồng được nhìn ở bảng kê và thanh toán, không cộng thành thiếu 20.000 đồng. Không kết luận khách trả thiếu vì POD đang xác nhận khách đã trả đủ.

### 7.4. Bảng kết quả cần hiển thị

| Đối tượng | Kết quả vận hành | Việc còn mở |
|---|---|---|
| K-01 | B nhận được đối chiếu; giao thành công ở D-01 | COD còn chênh 10.000 đồng tại mốc chốt |
| K-02 | A ghi xuất; B chưa xác nhận nhận | Xác minh phần thiếu H-01, chưa kết luận vị trí hoặc bên chịu bồi hoàn |
| K-03 | B nhận được đối chiếu | Chưa có kết quả giao tới khách |
| H-01 | Nhận đúng hai trong ba kiện dự kiến | Hồ sơ ngoại lệ cho K-02 |
| O-510 | Giao một phần | Một kiện chưa giao; không đánh dấu hoàn tất cả đơn |

Nếu ngày sau tìm thấy K-02 và B nhận trong H-02, cần liên kết H-02 với ngoại lệ của H-01. Kết quả lịch sử H-01 vẫn là nhận hai kiện; hành trình K-02 có thêm lần bàn giao hợp lệ mới.

### 7.5. Các lựa chọn thiết kế và lý do

1. **Đối chiếu theo kiện và lần bàn giao:** H-01 ghi riêng K-01, K-02, K-03 thay vì chỉ giữ tổng ba kiện. Nhờ vậy, R-101 lặp hoặc `DONE` của chuyến không lấp được phần thiếu K-02; H-02 bổ sung hành trình mà không sửa sai lịch sử H-01.
2. **Tách sự kiện thực tế khỏi thời điểm nhận tin:** Giữ mốc 09:10 và 09:40 cho ghi nhận nhận hàng. Vận hành giải thích được vì sao lúc 09:25 chưa đủ căn cứ chốt bàn giao, trong khi sau đồng bộ lịch sử vẫn đúng thứ tự thực hiện.
3. **Tách trạng thái bàn giao, giao khách và COD:** K-01 đã giao nhưng còn chênh tiền; K-03 đã bàn giao nhưng chưa có kết quả giao khách. Hai hàng này không thể dùng chung một cờ “hoàn tất” mà vẫn chỉ đúng việc tồn đọng.
4. **Giữ căn cứ gốc cùng đầu việc xử lý:** Kết quả H-01 tham chiếu bảng kê hai kiện và nhật ký quét; ngoại lệ K-02 giao điểm giao A/điểm nhận B xác minh, còn chênh COD K-01 giao đầu mối đối soát. Chỉ đóng từng ngoại lệ khi có bằng chứng đáp ứng điều kiện tương ứng, không lấy hết ca hoặc hết hạn chờ làm bằng chứng kết thúc.

Bộ đầu ra hoàn chỉnh của ví dụ gồm bảng liên kết mã ở 7.1, lịch sử và bảng kết quả 7.2–7.4, cùng bộ quy tắc và tiêu chí nghiệm thu ở mục 8. Ngoại lệ nhận thiếu, bản tin lặp, cập nhật trễ và chênh COD đều có kết quả riêng, không bị che bởi trạng thái cấp chuyến.

## 8. Chuyển thành quy tắc nghiệp vụ và tiêu chí nghiệm thu

BA không nên chỉ ghi yêu cầu “đồng bộ trạng thái hai đối tác”. Bản đặc tả cần cho vận hành, đối soát và đội phát triển cùng nhìn thấy điều kiện, kết quả và cách xử lý khi thiếu căn cứ.

### 8.1. Danh mục quy tắc mẫu

| Mã | Quy tắc | Tác động vận hành |
|---|---|---|
| BG-01 | Chỉ ghép mã trong đúng đối tác, loại mã, chặng và khoảng hiệu lực | Giảm xác nhận nhầm kiện hoặc nhầm chiều hoàn |
| BG-02 | Xác nhận cấp kiện trước, tổng hợp phiếu sau | Không che nhận thiếu bằng trạng thái cấp chuyến |
| BG-03 | Không xác nhận bàn giao chỉ bằng trạng thái xuất của bên gửi | Tránh chuyển trách nhiệm khi bên nhận chưa chấp nhận |
| BG-04 | Bằng chứng phải bao phủ đúng danh sách kiện; tổng số bằng nhau chưa đủ | Phát hiện đổi nhầm hoặc nhận sai kiện |
| BG-05 | Bản tin lặp không tạo thêm tác động; cùng mã sự kiện khác nội dung phải mở xung đột | Giữ đúng số kiện và nghĩa vụ tiền |
| BG-06 | Tin công đoạn trước đến muộn bổ sung lịch sử, không tự làm lùi trạng thái hiện tại | Nhân viên không nhận chỉ dẫn xử lý lùi sai |
| BG-07 | `DONE` của chuyến không thay POD của lần giao | Không đóng nhầm đơn và công việc giao còn lại |
| BG-08 | Giao một phần và COD phần giao phải dựa trên quy tắc đã cho phép | Không tự chia tiền hoặc bỏ phần chưa giao |
| BG-09 | Chênh COD được theo dõi riêng với kết quả giữ/giao hàng | Đóng giao hàng không làm mất khoản chờ đối soát |
| BG-10 | Mọi điều chỉnh kết quả có lý do, quyền phê duyệt và dấu vết ảnh hưởng | Hai bên giải thích được vì sao số liệu thay đổi |

### 8.2. Tiêu chí nghiệm thu trên dữ liệu cụ thể

Các tiêu chí dưới đây dùng quy tắc của ví dụ, không mặc định áp dụng cho mọi đối tác.

**Ghép đúng mã:** Cho liên kết K-01 ↔ B-550-1 và K-02 ↔ B-550-2, khi nhận sự kiện chỉ có `B-550`, hệ thống không được tự xác nhận cả hai kiện. Bản ghi phải chờ bổ sung phạm vi hoặc xác minh; người vận hành nhìn được nguyên nhân.

**Nhận thiếu:** Cho H-01 dự kiến K-01, K-02, K-03, khi bảng kê hợp lệ chỉ xác nhận K-01 và K-03, kết quả là nhận đúng hai kiện, thiếu xác nhận K-02. `TRANSFERRED` của A và `DONE` của chuyến không làm kết quả thành nhận đủ.

**Quét trùng:** Cho R-101 đã xử lý cho K-01, khi nhận lại cùng nội dung R-101, số kiện nhận trên H-01 vẫn là hai. Không phát sinh bản xác nhận bàn giao hay nghĩa vụ COD thứ hai. Có thể truy được dấu vết bản tin gửi lại.

**Trùng mã nhưng khác dữ liệu:** Cho R-101 đang gắn K-01, khi nguồn gửi R-101 với mã K-02, hệ thống mở xung đột dữ liệu và không âm thầm chuyển xác nhận sang K-02. Kết quả đã bị ảnh hưởng được hiển thị để người có quyền xác minh.

**Sai thứ tự do mất kết nối:** Cho `OUT_FOR_DELIVERY` của K-01 đến lúc 09:25 và bằng chứng nhận xảy ra 09:10 đến lúc 09:40, sau khi bổ sung bằng chứng, lịch sử thể hiện nhận trước rồi đi giao. Trạng thái vận hành hiện tại không quay về “mới nhận”; thời điểm đồng bộ không ghi đè thời điểm thực nhận.

**Giao một phần:** Cho O-510 gồm K-01 và K-02, khi P-01 chỉ xác nhận K-01, cấp đơn thể hiện giao một phần; K-02 vẫn chưa giao. Chỉ 300.000 đồng được ghi có bằng chứng đã thu, không ghi toàn bộ 500.000 đồng.

**Lệch COD:** Cho bằng chứng thu là 300.000 đồng, không có cấn trừ, bảng kê và tiền thực nhận đều 290.000 đồng tại mốc chốt, hệ thống hiển thị còn 10.000 đồng cần xử lý. Không cộng thành 20.000 đồng, không giảm số có bằng chứng đã thu và không hủy kết quả giao K-01 chỉ để cân tiền.

**Nhận trong lần sau:** Cho K-02 thiếu ở H-01, khi có đủ bằng chứng B nhận K-02 trong H-02, hành trình ghi nhận lần mới và liên kết hồ sơ xử lý thiếu. H-01 không bị sửa thành đã nhận ba kiện ở 09:10.

**Điều chỉnh có kiểm soát:** Khi người không có quyền cố hủy xác nhận nhận kiện, yêu cầu không có hiệu lực. Khi người có quyền thực hiện một điều chỉnh hợp lệ, bản ghi gốc, lý do, người duyệt và ảnh hưởng tới tổng phiếu vẫn truy được; dữ liệu không liên quan không bị thay đổi.

### 8.3. Những quyết định phải chốt trước khi triển khai

- Mức nhận diện nhỏ nhất là kiện, túi niêm phong hay đơn vị nào; điều kiện nào cho phép xác nhận theo vật chứa và danh sách bên trong.
- Có chấp nhận nhận một phần hay không; ai được xác nhận nhận thiếu và khi nào được đóng phiếu còn ngoại lệ.
- Bằng chứng nào đủ để thay hai xác nhận riêng; ai có quyền ký/chấp nhận và xử lý thế nào khi một bên phản đối.
- Khoảng chờ đồng bộ, mốc chốt và tuyến chuyển cấp cho từng chặng.
- Quy tắc giao một phần, COD phân bổ, phí/cấn trừ và thời điểm đến hạn nộp.
- Cách thay nhãn, sửa dữ liệu, hủy nhầm, thay phiên bản ánh xạ và xem xét lại dữ liệu bị ảnh hưởng.
- Ai được xem mã, chứng từ và thông tin giao hàng; chỉ chia sẻ đúng phạm vi cần cho đối chiếu.

Không có các quyết định này, màn hình đối chiếu có thể hiển thị nhiều màu trạng thái nhưng vẫn không giúp người trực ca biết kiện nào được nhận và phải làm gì tiếp theo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Bỏ số 0 đầu, bỏ tiền tố hoặc ghép nhãn gần giống để đủ số | Mã thuộc đối tác/chặng khác bị gán nhầm, làm sai bên nhận hàng | Giữ nguyên mã nguồn; ghép theo đối tác, loại mã, chặng và hiệu lực. Nhãn chưa có liên kết được xác minh → ngoại lệ mã, không tự chọn kiện còn thiếu |
| Dịch mọi `DONE` thành “đã giao” | Không kiểm tra đối tượng của trạng thái; đóng chuyến bị hiểu thành khách đã nhận | Ghi cả đối tượng và bằng chứng trong bảng ánh xạ. `DONE` của chuyến → kết thúc xử lý chuyến, chỉ POD đúng kiện/lần giao mới xét kết quả giao khách |
| Hai bên đều quét hai kiện nên coi nhận đủ | So tổng số thay vì thành phần, che một kiện sai và một kiện thiếu | So tập mã đã liên kết: dự kiến K-01/K-02, nhận K-01/K-03 → thiếu K-02 và ngoài danh sách K-03, không bù trừ |
| Mỗi bản gửi lại tạo thêm lượt nhận hoặc thêm tiền COD | Đồng nhất bản tin với nghiệp vụ, làm sai kiểm đếm và nghĩa vụ tiền | Cùng nguồn, mã sự kiện và nội dung → chỉ một tác động; khác nội dung → xung đột cần xác minh, không bỏ qua như bản lặp |
| Tin `RECEIVED` đến muộn ghi đè “đang giao” | Dùng thời điểm nhận tin làm thứ tự nghiệp vụ; phát lệnh xử lý lùi sai | Lưu cả lúc xảy ra và lúc đồng bộ; bổ sung nhận hàng vào lịch sử, không lùi công đoạn hiện tại nếu chỉ là tin cũ; vẫn kiểm đủ bằng chứng bàn giao |
| Cho rằng B không nhận hàng chỉ vì thiết bị đang ngoại tuyến | Không phân biệt thiếu dữ liệu với phủ nhận nhận; mở kết luận mất hàng quá sớm | Hiển thị “chờ bằng chứng đồng bộ”, giữ chứng từ tại chỗ theo quyền cho phép và chuyển đầu mối xác minh khi hết khoảng chờ đã thỏa thuận |
| Cộng chênh bảng kê 10.000 đồng với chênh tiền về 10.000 đồng thành thiếu 20.000 đồng | Hai phép so sánh cùng một nghĩa vụ bị tính thành hai khoản thiếu; dễ đòi tiền sai | Liên kết bảng kê, giao dịch phân bổ và nghĩa vụ. Với POD 300.000 đồng, bảng kê/tiền về cùng 290.000 đồng và không cấn trừ → còn một khoản 10.000 đồng |
| Sửa H-01 thành nhận đủ sau khi kiện thiếu được nhận ở H-02 | Ghi đè sự thật của lần cũ làm mất dấu ngoại lệ và cơ sở giải thích tranh chấp | Giữ H-01 nhận một phần; ghi nhận H-02 bằng chứng mới, liên kết tới hồ sơ xử lý thiếu và lưu người duyệt/lý do khi điều chỉnh |

## Bài thực hành

Các bài là tình huống giả lập độc lập, không cộng dồn mã hay số tiền giữa các bài. Chỉ sử dụng hàng hóa thương mại thông thường và bằng chứng theo dõi trong phạm vi được hai bên cho phép.

### Bài 1. Ghép mã và phân loại bằng chứng

Đơn O-100 có hai kiện T-01, T-02. Vận đơn A-100 và vận đơn B-900 đều bao phủ cả hai kiện. Bảng liên kết đã xác minh: T-01 ↔ A-100-1 ↔ B-900-1; T-02 ↔ A-100-2 ↔ B-900-2. Phiếu H-10 dự kiến cả hai kiện. Quy tắc yêu cầu có xuất của A và bảng kê nhận chi tiết được hai bên chấp nhận để chốt B nhận từng kiện.

A đã lập `MANIFESTED` cho H-10, nhưng chỉ gửi `TRANSFERRED` cho A-100-1. B gửi `RECEIVED` cho B-900-1 và bảng kê được hai bên chấp nhận cũng chỉ xác nhận B-900-1. B gửi thêm `DONE` cho chuyến chứa H-10. Không có bằng chứng khác và không có COD.

**Đầu ra:** Lập bảng T-01/T-02 gồm mã hai bên, bằng chứng đã có và kết quả bàn giao; kết luận H-10. Giải thích vì sao một bản tin chỉ có B-900 hoặc `DONE` của chuyến không đủ thay đổi kết quả từng kiện.

### Bài 2. Bằng tổng số nhưng khác thành phần

Một tình huống độc lập có phiếu H-20 dự kiến hai kiện M-01 và M-02. Liên kết đã xác nhận là M-01 ↔ nhãn đối tác N-701, M-02 ↔ N-702. Không có đổi nhãn hợp lệ nào khác. Quy tắc yêu cầu ghi nhận xuất của bên gửi và bảng kê nhận chi tiết được hai bên chấp nhận. Bên gửi đã ghi xuất cả hai kiện.

Bên nhận gửi hai quét: N-701 và N-703. Bảng kê được hai bên chấp nhận cũng chỉ ghi N-701 và N-703, nhưng N-703 chưa ghép được với kiện nào trong H-20. Cả hai bên đều hiển thị tổng số là hai. Một bản tin quét N-701 được gửi lại với cùng mã sự kiện và cùng nội dung. Trạng thái chuyến là `DONE`.

Hãy xác định:

1. Có thể coi H-20 nhận đủ hay chưa? Kiện nào đã có căn cứ nhận?
2. Cần mở những ngoại lệ nào, và có được tự ghép N-703 thành M-02 không?
3. Bản tin lặp và trạng thái `DONE` có làm thay đổi kết quả không?
4. Viết một tiêu chí nghiệm thu để chặn lỗi “bằng tổng số là nhận đủ”.

### Bài 3. Mất kết nối, tin đến trễ và xung đột mã sự kiện

Phiếu H-30 chỉ có Z-01, liên kết đã xác minh với nhãn B-Z901. Nhãn B-Z902 chưa có liên kết được phê duyệt. Hai bên yêu cầu xuất của A và bảng kê nhận chi tiết được cùng chấp nhận. Tất cả mốc sau thuộc một ngày, cùng múi giờ, đồng hồ đáng tin cậy:

| Xảy ra | Hệ thống nhận tin | Sự kiện |
|---|---|---|
| 08:00 | 08:00 | A xuất Z-01 trên H-30 |
| 08:10 | 09:05 | B quét nhận B-Z901, mã sự kiện R-301; thiết bị trước đó mất mạng |
| 08:12 | 09:05 | Bảng kê nhận chung xác nhận Z-01 trên H-30 |
| 08:30 | 08:31 | B đưa Z-01 đi giao, lần D-30; chưa có POD |
| 08:10 | 09:06 | B gửi lại nguyên vẹn R-301 |
| 08:10 | 09:07 | B gửi R-301 nhưng đổi nhãn thành B-Z902, không có bản điều chỉnh hợp lệ |

**Đầu ra:** Viết kết quả sau từng mốc nhận tin 08:31, 09:05, 09:06, 09:07; phân biệt công đoạn hàng với độ tin cậy kết quả đối chiếu. Viết hai tiêu chí Cho–Khi–Thì cho tin cũ đến trễ và cùng mã sự kiện khác nội dung; xác định đầu mối và bằng chứng cần có để đóng xung đột.

### Bài 4. Thiết kế kết quả giao một phần và đối soát COD

Đơn O-400 gồm W-01 và W-02 đã được bàn giao hợp lệ cho B trên H-40, mã liên kết đã xác minh. Đơn được phép giao riêng từng kiện, COD phân bổ cố định: W-01 là 450.000 đồng, W-02 là 150.000 đồng. POD P-401 xác nhận W-01 giao ở D-401, thu đủ 450.000 đồng; W-02 thất bại ở D-402, không giao hàng và không thu tiền. Không có phí, hoàn tiền hay cấn trừ. Tại mốc chốt, khoản đã thu của W-01 đến hạn nộp đủ; bảng kê C-40 ghi 440.000 đồng, giao dịch đã phân bổ vào nghĩa vụ W-01 là 440.000 đồng, không còn tiền đang chuyển. P-401 được gửi lại cùng mã và nội dung.

**Đầu ra:** Lập bảng theo kiện/đơn gồm kết quả giao, phải thu theo phần đã giao, có bằng chứng đã thu, phải nộp đến hạn và thực nhận. Tính chênh lệch ở bảng kê và tiền về, xác định khoản còn mở mà không đếm đôi. Viết ba quy tắc cho giao một phần, gửi lại POD và xử lý chênh COD; thêm hai tiêu chí nghiệm thu có số liệu cụ thể và đầu mối xử lý.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

| Kiện | Mã A / B | Bằng chứng | Kết quả |
|---|---|---|---|
| T-01 | A-100-1 / B-900-1 | Xuất của A, nhận của B và bảng kê chung đúng kiện | Đủ điều kiện xác nhận B nhận |
| T-02 | A-100-2 / B-900-2 | Chỉ có kế hoạch trên H-10 | Chưa có căn cứ xác nhận đã xuất hoặc B đã nhận |

H-10 chỉ đối chiếu nhận một trong hai kiện. B-900 là mã cha, không chỉ rõ kiện và cũng không chứng minh có thêm thao tác; `DONE` chỉ nói về chuyến. Vì vậy không được dùng chúng để bổ sung bằng chứng cho T-02 hay kết luận giao xong tới khách.

### Đáp án Bài 2

1. Chưa thể coi nhận đủ. M-01 có căn cứ nhận theo dữ kiện; M-02 chưa có xác nhận nhận tương ứng. Kết quả đúng theo thành phần quan trọng hơn việc hai tổng số đều bằng hai.
2. Mở ngoại lệ thiếu xác nhận M-02 và nhận ngoài danh sách/chưa nhận diện N-703. Không tự ghép N-703 thành M-02 chỉ để khớp số lượng. Hai ngoại lệ có thể liên quan nhưng phải được xác minh.
3. Bản tin lặp không tăng số kiện nhận. `DONE` chỉ đóng xử lý chuyến trong ngữ cảnh đã cho, không thay kết quả đối chiếu từng kiện.
4. Một tiêu chí phù hợp: “Cho H-20 dự kiến M-01, M-02; khi bằng chứng chỉ bao phủ M-01 và nhãn chưa ghép N-703, kết quả phải thể hiện M-01 đã nhận, M-02 chờ xác nhận và N-703 là ngoại lệ; không được hiển thị nhận đủ dù số quét duy nhất bằng số kiện dự kiến.”

### Đáp án Bài 3

| Mốc nhận tin | Kết quả cần thể hiện | Vì sao |
|---|---|---|
| 08:31 | Công đoạn Z-01 đang giao ở D-30; đối chiếu bàn giao chờ bằng chứng | Tin công đoạn sau chưa thay được bảng kê và nhận hàng theo thỏa thuận |
| 09:05 | Đủ căn cứ nhận một kiện trên H-30, thực nhận 08:10; công đoạn vẫn đang giao | Bổ sung nhận/bảng kê vào lịch sử thay vì lấy giờ đồng bộ làm giờ nhận |
| 09:06 | Vẫn một kiện nhận, một lần bàn giao, chưa có kết quả giao khách | R-301 giống nguyên bản chỉ là gửi lại; không có POD |
| 09:07 | Mở xung đột R-301, gắn cờ kết quả đối chiếu Z-01 cần xác minh; không chuyển nhận sang B-Z902 | Nội dung khác không phải bản lặp, cũng không phải điều chỉnh đã phê duyệt; không tự lùi công đoạn hay xóa bằng chứng cũ |

- **Cho–Khi–Thì 1:** Cho Z-01 đang giao theo tin 08:31, khi nhận bằng chứng nhận 08:10 và bảng kê lúc 09:05, thì lịch sử ghi nhận 08:10 trước đi giao 08:30, công đoạn vẫn đang giao và không có thêm lần bàn giao.
- **Cho–Khi–Thì 2:** Cho R-301 đã gắn B-Z901, khi nhận R-301 gắn B-Z902 không có điều chỉnh hợp lệ, thì mở xung đột, giữ hai phiên bản để tra cứu, không tự gán B-Z902 cho Z-01 và không tiếp tục hiển thị kết quả đối chiếu là không có tranh chấp.

Đầu mối nhận hàng B phối hợp điểm giao A xác minh nhật ký thiết bị và bảng kê gốc. Chỉ đóng xung đột khi có xác nhận được phê duyệt về mã đúng hoặc bản điều chỉnh hợp lệ, đồng thời rà các kết quả bị ảnh hưởng. Điều này tránh biến lỗi thông điệp thành một lần chuyển hàng mới.

### Đáp án Bài 4

Các số tiền trong bảng tính bằng đồng. “Phải thu” ở đây chỉ là nghĩa vụ thu phát sinh cho phần đã giao, không phải tổng COD dự kiến của toàn đơn.

| Đối tượng | Kết quả giao | Phải thu phần đã giao | Đã thu theo POD | Phải nộp đến hạn | Thực nhận phân bổ |
|---|---|---:|---:|---:|---:|
| W-01 | Giao thành công D-401 | 450.000 | 450.000 | 450.000 | 440.000 |
| W-02 | Thất bại D-402, chưa giao | 0 | 0 | 0 | 0 |
| O-400, tổng hợp hai dòng | Giao một phần | 450.000 | 450.000 | 450.000 | 440.000 |

Chênh thu tại giao là 0; chênh bảng kê so nghĩa vụ là 440.000 − 450.000 = −10.000; chênh tiền về so nghĩa vụ cũng là −10.000 đồng. Chỉ có một phần còn thiếu 10.000 đồng của nghĩa vụ W-01, không phải 20.000 đồng. 150.000 đồng của W-02 là COD dự kiến chưa thu, không là tiền B đã thu nhưng chưa nộp; dòng tổng hợp không được cộng thêm lần nữa vào các dòng kiện.

Ba quy tắc: (1) Chỉ giao thành công kiện được POD bao phủ, đơn còn kiện chưa giao phải thể hiện giao một phần; (2) P-401 gửi lại giống nguyên bản không tạo thêm lần giao/thu tiền; (3) giữ nguyên kết quả giao W-01 và số đã thu 450.000 đồng, mở chênh tài chính theo nghĩa vụ và khoản phân bổ. Đầu mối đối soát COD của A/B kiểm tra bảng kê, POD và giao dịch tiền; đầu mối giao nhận xử lý lần giao tiếp hoặc hoàn W-02 theo quy tắc được duyệt, không tự chọn thay người có quyền.

- **Nghiệm thu 1:** Cho O-400 gồm hai kiện và chỉ W-01 có POD hợp lệ, khi xử lý P-401 hai lần cùng nội dung, thì W-01 giao thành công một lần, O-400 giao một phần và đã thu tổng 450.000 đồng, không phải 600.000 hay 900.000 đồng.
- **Nghiệm thu 2:** Cho nghĩa vụ đến hạn W-01 là 450.000 đồng và bảng kê/tiền về cùng 440.000 đồng, không cấn trừ hoặc tiền đang chuyển, khi chốt C-40 thì mở một khoản còn thiếu 10.000 đồng, giữ lịch sử giao W-01 và không gán khoản này cho W-02.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một mã vận đơn cha có thể chưa đủ xác định kiện đang được nhận?
2. `TRANSFERRED` của A và `RECEIVED` của B có thể được coi là hai tên của cùng một trạng thái không? Cần kiểm tra gì trước khi ánh xạ?
3. Hai thao tác quét nhập và kiểm kê cùng một kiện khác bản tin quét nhận gửi lại ở điểm nào?
4. Nếu thời gian trên thiết bị không đáng tin, vì sao không nên chỉ sắp xếp sự kiện theo giờ ghi trên thiết bị?
5. POD đã xác nhận giao và thu đủ nhưng đối tác chuyển thiếu tiền thì có phải hủy kết quả giao để mở lại đơn không?
6. Khi đổi nghĩa trạng thái `RECEIVED`, vì sao phải giữ phiên bản quy tắc cũ và lịch sử diễn giải?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Vận đơn cha có thể bao phủ nhiều kiện. Cần mã con hoặc danh sách phạm vi được xác nhận; nếu tự áp trạng thái cha cho mọi kiện, một xác nhận có thể che cả kiện chưa nhận.
2. Không mặc định đồng nhất: A có thể chỉ xác nhận xuất còn B xác nhận nhận vật lý. Phải kiểm tra đối tượng, chặng/chiều, điểm và hành động thực tế, phiên bản hiệu lực cùng bằng chứng để biết mỗi sự kiện cho phép kết luận gì.
3. Hai thao tác thật có mục đích và mã sự kiện riêng, cần giữ trong lịch sử nhưng không mặc định là hai lần bàn giao. Gửi lại cùng sự kiện/nội dung chỉ thêm dấu vết truyền tin, không thêm tác động nhận hàng hay tiền.
4. Giờ sai có thể tạo thứ tự nghiệp vụ không xảy ra thật. Cần đối chiếu thứ tự nguồn, chứng từ, thời điểm nhận tin và xác minh vận hành; không tự sửa giờ hay chọn tin đến sau để ép chuỗi trông đúng.
5. Không. POD và tiền về chứng minh hai việc khác nhau; giữ giao hàng nếu POD hợp lệ, mở khoản chênh theo nghĩa vụ/đến hạn và kiểm tra phân bổ, phí hoặc tiền đang chuyển theo dữ kiện thực tế. Hủy giao chỉ để cân tiền sẽ làm sai cả hành trình lẫn công nợ.
6. Cùng nhãn cũ có thể mang nghĩa khác nghĩa mới. Phiên bản và lịch sử giúp giải thích kết luận tại thời điểm xử lý; nếu phải diễn giải lại, cần kiểm soát phạm vi, phê duyệt và lưu lý do thay vì thay toàn bộ kết quả cũ âm thầm.

</details>

## Checklist nghiệm thu

- [ ] Mỗi liên kết mã chỉ đúng kiện trong phạm vi đối tác, loại mã, chặng và thời gian hiệu lực; giữ nguyên mã nguồn.
- [ ] Mã đơn, vận đơn cha, vật chứa, kiện, lần giao và lần bàn giao không được dùng thay nhau khi xác nhận nhận hàng.
- [ ] Mỗi trạng thái nguồn có đối tượng, nghĩa nghiệp vụ, phiên bản và điều kiện bằng chứng; `DONE` của chuyến không đóng kết quả giao khách.
- [ ] Bộ dữ liệu kiểm thử có cả tổng số bằng nhau nhưng khác mã kiện; đầu ra chỉ rõ phần thiếu và phần ngoài danh sách, không bù trừ.
- [ ] Bằng chứng bàn giao bao phủ đúng kiện và được chấp nhận theo thỏa thuận; thiếu bằng chứng không bị tự đổi thành đã nhận đủ hoặc mất hàng.
- [ ] Gửi lại cùng sự kiện/nội dung không thêm lần nhận, lần giao hay khoản COD; cùng mã khác nội dung tạo xung đột có người xử lý.
- [ ] Tin nhận hàng đến sau tin đang giao bổ sung đúng lịch sử, giữ hai loại thời gian và không tự lùi công đoạn hiện tại.
- [ ] Mất mạng có nhãn chờ đồng bộ, cách giữ chứng từ được phép và đầu mối/chuyển cấp theo khoảng chờ đã thống nhất.
- [ ] POD từng lần giao chỉ cập nhật kiện được bao phủ; giao một phần dùng đúng COD phân bổ đã duyệt và không đóng cả đơn.
- [ ] COD có các mốc phải thu, đã thu, phải nộp đến hạn và thực nhận phân bổ; cùng chênh ở bảng kê/tiền về không bị đếm hai lần.
- [ ] Nhận bổ sung ở H-02 không sửa H-01 thành nhận đủ từ lần đầu; mọi sửa/hủy có quyền phê duyệt, lý do và dấu vết ảnh hưởng.
- [ ] Mỗi ngoại lệ có đối tượng, căn cứ đóng, đầu mối và thời hạn; quyền xem mã/POD/chứng từ chỉ cấp trong phạm vi theo dõi được cho phép.

## Kết luận

Đối chiếu bàn giao là đối chiếu cùng một hàng hóa, trong cùng một lần chuyển giao, bằng bằng chứng có phạm vi rõ ràng. Mã và tên trạng thái chỉ là điểm bắt đầu. Một kết quả đáng tin cậy phải giữ được mã nguồn, phân biệt cấp kiện với cấp đơn/chuyến, xử lý được sự kiện đến trễ hoặc trùng, đồng thời tách dòng hàng khỏi dòng COD. Khi chưa đủ căn cứ, giá trị của hệ thống không nằm ở việc ép hai màn hình về cùng một màu, mà ở việc chỉ đúng phần chưa khớp, người cần xử lý và điều kiện để khép lại.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis) — Tra mô hình chia sẻ sự kiện truy xuất giữa các bên, bối cảnh nghiệp vụ và các trường thời gian để đối chiếu nhật ký nhận/giao thay vì chỉ dịch tên trạng thái.
2. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc) — Tra định danh đơn vị logistics và cách tham chiếu đơn vị được quét; không mặc định SSCC, vận đơn và đơn hàng là cùng một cấp đối tượng.
3. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact) — Từ cổng chính thức tra UN/EDIFACT, thông điệp DESADV và RECADV để tham khảo phân biệt thông báo gửi hàng với thông báo nhận hàng và dữ liệu sai lệch khi hai đối tác trao đổi chứng từ.

Các nguồn là cơ sở tham khảo về định danh, sự kiện và trao đổi thông tin. Chúng không tự quy định nghĩa trạng thái riêng, thời hạn chờ, trách nhiệm bồi hoàn hay COD cho quan hệ A–B; các điểm đó phải được hai bên phê duyệt theo quy trình áp dụng.
