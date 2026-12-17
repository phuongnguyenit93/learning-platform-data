# Chuyển hoàn quốc tế khi người nhận từ chối hoặc không hoàn tất thủ tục

> **Trọng tâm bài học:** Phân tích chuyển hoàn quốc tế theo đúng kiện, căn cứ quyết định, điều kiện di chuyển và trách nhiệm qua từng bàn giao. **Nguyên tắc cốt lõi:** Từ chối nhận hoặc thiếu hồ sơ chỉ mở ngoại lệ; không tự cho phép hoàn, không chứng minh hàng đã di chuyển và không xóa nghĩa vụ tiền thu hộ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và lệnh hoàn để xác định đúng phạm vi chuyển hoàn.
- Thiết kế cổng kiểm soát tách quyết định hoàn khỏi điều kiện di chuyển và xác nhận bàn giao thực tế.
- Kiểm chứng trạng thái kiện bằng nhật ký quét, bằng chứng từ chối/POD và bảng kê giao-nhận khi trùng, sai thứ tự hoặc mất kết nối.
- Tính riêng COD đã thu, đã nộp, chênh lệch và phí hoàn cho đơn giao một phần.
- Viết tiêu chí nghiệm thu cho nhận hoàn thiếu hàng, thiếu hồ sơ và đóng hồ sơ còn nghĩa vụ liên kết.

Trong luồng xuyên biên giới, người nhận từ chối hàng hoặc không hoàn tất hồ sơ không đồng nghĩa với việc kiện hàng có thể quay về ngay. Kiện có thể vẫn ở kho của đối tác đích, đang chờ quyết định của chủ hàng, chưa đủ chứng từ cho chặng hoàn hoặc chưa được bên có thẩm quyền cho phép di chuyển. Nếu hệ thống chỉ có một nút “Hoàn”, nhân viên dễ tạo chuyến hoàn khi hàng còn bị giữ, dừng theo dõi kiện quá sớm hoặc đối soát nhầm tiền thu hộ (COD).

Bài này tập trung vào cách phân tích nghiệp vụ chuyển hoàn: xác định đúng đối tượng, điều kiện ra quyết định, trách nhiệm giữ hàng, bằng chứng bàn giao và các điều kiện nghiệm thu. Các quốc gia, thời hạn, mã và quy tắc trong ví dụ đều là giả định của một mạng lưới đào tạo, không phải quy định pháp luật thực tế. Chỉ xét hàng hóa thông thường, trơ, không nguy hiểm. Với một tuyến thật, doanh nghiệp phải có quy trình và xác nhận phù hợp của các bên có thẩm quyền; thiếu căn cứ thì giữ hàng ở địa điểm được phép và chuyển xử lý ngoại lệ, không tự cho thông quan, đổi khai báo hoặc tìm đường bỏ qua kiểm soát.

## 1. Xác định đúng đối tượng và điểm bắt đầu chuyển hoàn

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không phải một đối tượng

| Đối tượng | Ý nghĩa trong nghiệp vụ hoàn | Ví dụ |
|---|---|---|
| Đơn hàng | Cam kết thương mại, gồm mặt hàng, số lượng, giá trị và phần nghĩa vụ đã thực hiện | `O-720` có 8 bộ sổ tay |
| Kiện hàng | Đơn vị vật lý được đóng gói, kiểm đếm, lưu giữ và bàn giao | `P-A`, `P-B`, mỗi kiện 4 bộ |
| Vận đơn | Hồ sơ vận chuyển theo phạm vi dịch vụ; có thể bao phủ một hoặc nhiều kiện tùy mô hình | `AW-F720` là vận đơn chiều đi; `AW-R720-B` là vận đơn hoàn cho `P-B` |
| Lần giao | Một lần thử giao xác định cho đối tượng, nhân viên, thời điểm và kết quả cụ thể | `AT-B1` là lần giao bị từ chối của `P-B` |
| Yêu cầu xử lý ngoại lệ | Hồ sơ nhận vấn đề và chờ quyết định, chưa phải lệnh cho di chuyển hàng | `EX-B17` ghi nhận người nhận từ chối |
| Lệnh hoàn | Quyết định hoàn đã được phê duyệt trong phạm vi hàng cụ thể | `RMA-B17` cho phép chuẩn bị hoàn `P-B` |
| Chặng hoàn | Một đoạn vận chuyển hoặc bàn giao trong hành trình ngược | Kho đích → cửa ngõ hoàn → kho đầu gửi |

Một kiện có thể gắn nhiều mã vận chuyển qua các đối tác nhưng vẫn cần một định danh vật lý xuyên suốt hoặc quan hệ thay thế có kiểm soát. Mã vận đơn hoàn không được dùng để xóa lịch sử vận đơn đi. Một vận đơn tổng có hai kiện không cho phép suy ra cả hai đều bị từ chối chỉ từ kết quả của một lần giao.

Trường hợp nhận một phần phải mô tả đến mặt hàng và số lượng nếu quy trình cho phép mở kiện giao một phần. Nếu mạng lưới chỉ cho phép giao nguyên kiện, nhân viên không được tự tách hàng tại điểm giao. Phần đã giao, phần còn nguyên kiện và phần trả lại phải cộng khớp với số lượng ban đầu; mọi lần tách hoặc đóng lại kiện phải có quan hệ cha-con, kiểm đếm và bằng chứng.

### 1.2. Hai nguyên nhân tạo nhánh khác nhau

**Người nhận từ chối:** hàng đã được đưa đến bước có thể giao theo quy trình, nhưng người nhận từ chối toàn bộ hoặc phần được phép từ chối. Cần có kết quả lần giao, lý do và bằng chứng phù hợp. Việc “không nghe điện thoại” hoặc nhân viên chọn nhầm lý do không tự trở thành từ chối của người nhận.

**Không hoàn tất thủ tục:** thiếu dữ liệu, thiếu hồ sơ, chưa thực hiện nghĩa vụ hoặc chưa có xác nhận cần thiết trước hạn xử lý. Kiện có thể chưa ra khỏi cửa ngõ đích, nên không có lần giao và không có bằng chứng giao hàng. Không được tạo một lần giao thất bại giả để hợp thức hóa nhánh hoàn.

Các mốc nghiệp vụ cần tách biệt:

- Phát hiện vấn đề và mở ngoại lệ.
- Xác minh nguyên nhân, bên cần bổ sung thông tin và thời hạn phản hồi.
- Nhận quyết định xử lý trong phạm vi thẩm quyền.
- Xác nhận đủ điều kiện thực hiện chặng hoàn.
- Bàn giao vật lý cho bên vận chuyển hoàn.
- Chủ hàng hoặc điểm được chỉ định nhận lại và hoàn tất đối soát.

Hết hạn phản hồi chỉ kích hoạt bước rà soát hoặc xin quyết định theo quy trình đã duyệt. Nó không tự tạo quyền di chuyển, tiêu hủy, bỏ hàng hoặc xử lý theo một phương án khác.

## 2. Tổ chức hồ sơ và các cổng kiểm soát

### 2.1. Bộ dữ liệu tối thiểu cần theo dõi

| Nhóm dữ liệu | Nội dung phải làm rõ | Nếu thiếu hoặc không khớp |
|---|---|---|
| Nhận dạng và phạm vi | Mã đơn, kiện, vận đơn đi, mặt hàng/số lượng thuộc nhánh hoàn, mã đối tác tương ứng | Chặn phát lệnh hoàn cho đối tượng chưa xác định |
| Ngoại lệ | Mã lý do, nơi giữ hàng, thời điểm phát hiện, người ghi nhận, tài liệu chứng minh | Chờ xác minh; không tự đổi thành từ chối |
| Hồ sơ thủ tục | Danh mục phải bổ sung theo tuyến giả định, phiên bản, bên phụ trách, hạn và kết quả kiểm tra | Giữ trạng thái chờ hồ sơ; theo dõi hành động tiếp theo |
| Quyết định hoàn | Người/đơn vị phê duyệt, phạm vi được phép, thời hạn hiệu lực, nơi nhận hoàn | Chưa đủ căn cứ thì chưa phát lệnh di chuyển |
| Điều kiện chặng hoàn | Tham chiếu xác nhận cần thiết, hành trình được duyệt, hồ sơ của chiều hoàn, bên xác nhận | Giữ tại điểm phù hợp; chuyển đầu mối xử lý |
| Vật lý | Vị trí, bên giữ, số lượng, tình trạng bao bì, khối lượng nếu cần, niêm phong và mã kiện | Khoanh vùng chênh lệch và kiểm đếm trước bàn giao |
| Vận chuyển | Vận đơn hoàn, bảng kê, điểm đi/đến, đối tác và mốc bàn giao | Chưa có đối tác nhận thì chưa kết luận đã rời kho |
| Tài chính | COD đã thu/chưa thu, biên nhận, bảng kê nộp, phí hoàn và bên chịu phí đã xác nhận | Tách ngoại lệ tài chính; không tự bù trừ |

Hồ sơ chỉ thu thập dữ liệu cần cho xử lý và chứng minh nghiệp vụ. Bằng chứng có thông tin cá nhân phải giới hạn người xem, thời gian lưu và phạm vi chia sẻ theo chính sách được áp dụng. Mã tham chiếu bằng chứng đủ cho nhiều màn hình; không cần sao chép ảnh và thông tin người nhận sang mọi bảng kê.

### 2.2. Cổng từ ngoại lệ đến quyết định

Trước khi cho phép “Phê duyệt hoàn”, người phân tích cần xác định được:

1. Ngoại lệ đã được xác minh và thuộc đúng kiện/số lượng nào?
2. Có thể khắc phục việc thiếu hồ sơ trong phạm vi thời hạn và quy trình đã duyệt không?
3. Ai có quyền quyết định hoàn theo thỏa thuận của tuyến và quyền đối với hàng?
4. Điểm nhận hoàn có chấp nhận loại hàng, số lượng và điều kiện nhận không?
5. Phí dự kiến, bên chịu phí và trường hợp phải xin duyệt lại đã được xác nhận chưa?
6. Hàng còn nguyên trạng hay có bất thường cần kiểm tra, đóng gói lại theo quy trình?

Không được xem email bất kỳ của một bên ngoài là chỉ thị đủ thẩm quyền. Cần đối chiếu người gửi, phạm vi ủy quyền và kênh xác nhận đã được doanh nghiệp quy định. Hệ thống phải lưu được căn cứ của quyết định, không chỉ tên tài khoản bấm nút.

### 2.3. Cổng từ quyết định đến bàn giao vận chuyển

Phê duyệt của chủ hàng là quyết định thương mại, không thay thế các xác nhận cần thiết cho việc di chuyển qua biên giới. Ngược lại, một xác nhận thủ tục cũng không tự thay cho quyết định của bên có quyền yêu cầu hoàn.

Trước khi bàn giao chặng hoàn cần kiểm tra đồng thời:

- Lệnh hoàn còn hiệu lực, đúng kiện và đúng điểm nhận.
- Các điều kiện cần thiết cho chặng đang thực hiện đã được xác nhận qua đầu mối có thẩm quyền.
- Không có lệnh giữ hàng hoặc ngoại lệ khác đang chặn di chuyển.
- Hồ sơ đi kèm và dữ liệu điện tử cùng phiên bản, đúng số lượng thực tế.
- Bên giao và bên nhận thống nhất bảng kê, mã kiện, tình trạng và trách nhiệm sau bàn giao.

Nếu thiếu một điều kiện, có thể chuẩn bị hồ sơ và kế hoạch nội bộ nhưng không được ghi nhận kiện đã xuất kho hoặc đã vượt biên giới. Khi một quyết định hết hiệu lực trong lúc hàng vẫn chờ, hệ thống cần chặn bước sử dụng quyết định đó và yêu cầu xác nhận lại.

## 3. Mô hình trạng thái phục vụ vận hành

### 3.1. Không ép mọi tình trạng vào một cột

Cần phân biệt ít nhất bốn chiều:

- **Xử lý hoàn:** đang chờ quyết định, đã duyệt, đang hoàn hay đã nhận lại.
- **Vật lý:** kiện ở đâu và đơn vị nào đang chịu trách nhiệm giữ.
- **Điều kiện di chuyển:** đủ điều kiện, chờ hồ sơ, đang bị giữ hoặc chưa xác minh.
- **Tài chính:** COD đã phát sinh chưa, đã nộp/đối soát chưa, phí hoàn đang ở bước nào.

Ví dụ: `P-B` có thể đồng thời là “Đã duyệt hoàn”, “Đang ở kho đích”, “Chưa đủ hồ sơ chặng hoàn” và “Không phát sinh COD”. Chỉ hiển thị “Đang hoàn” sẽ làm người vận hành tưởng rằng kiện đã rời kho.

### 3.2. Các bước của hồ sơ hoàn

Tên dưới đây là mô hình đào tạo, không phải bộ mã bắt buộc của mọi doanh nghiệp.

| Trạng thái | Điều kiện vào | Kết quả hoặc trách nhiệm tiếp theo |
|---|---|---|
| Chờ xác minh ngoại lệ | Có sự kiện từ chối hoặc thiếu thủ tục gắn đúng kiện | Đầu mối ngoại lệ kiểm tra dữ kiện và bằng chứng |
| Chờ bổ sung/xin quyết định | Vấn đề đã rõ nhưng chưa đủ căn cứ xử lý tiếp | Theo dõi bên trả lời, hạn và vị trí giữ hàng |
| Đã duyệt hoàn | Có quyết định hợp lệ, đúng phạm vi | Chuẩn bị hồ sơ; chưa suy ra đã đủ điều kiện di chuyển |
| Sẵn sàng bàn giao chặng hoàn | Cổng kiểm soát của chặng đã đạt và hàng sẵn sàng | Kho bàn giao theo bảng kê được chấp nhận |
| Đang vận chuyển hoàn | Có xác nhận giao-nhận vật lý hợp lệ ở đầu chặng | Đối tác vận chuyển theo dõi và bàn giao điểm tiếp |
| Đã đến điểm nhận hoàn | Có quét nhận tại điểm đích nhưng chưa kiểm đếm xong | Điểm nhận xác nhận số lượng và tình trạng |
| Đã nhận hoàn xác nhận | Điểm nhận có thẩm quyền chấp nhận kết quả kiểm đếm | Xử lý ngoại lệ còn lại và đối soát riêng |
| Đã đóng hồ sơ hoàn | Đủ bằng chứng, các chênh lệch đã được giải quyết hoặc chuyển hồ sơ liên kết có người chịu trách nhiệm | Kết thúc việc theo dõi hồ sơ theo tiêu chí đóng đã định |

“Giữ xử lý” là điều kiện chặn có lý do, người chịu trách nhiệm và hành động tiếp theo; có thể xuất hiện ở nhiều bước. Không nên tạo quy tắc để bất kỳ lần quét nào cũng tự gỡ giữ.

Sau xác minh, nếu hàng được phép tiếp tục chiều đi thì đóng ngoại lệ bằng kết quả “Khắc phục, tiếp tục giao”, giữ lịch sử đã mở yêu cầu xử lý và hủy kế hoạch hoàn chưa sử dụng. Không gán kết quả “Đã hoàn” cho trường hợp này. Nếu đã bàn giao cho đối tác hoàn, việc đổi ý phải mở một quy trình thay đổi hành trình được phê duyệt; không đơn giản bấm hủy để xóa chuyển động đã xảy ra.

### 3.3. Quy tắc chuyển trạng thái cần nghiệm thu được

**Phạm vi kiện:** từ chối của `P-B` chỉ mở nhánh hoàn cho `P-B`. Trạng thái tổng của `O-720` phải diễn đạt phần đã giao và phần đang hoàn, không chuyển cả đơn về “Giao thất bại”.

**Bằng chứng vật lý:** tạo vận đơn hoàn hoặc đặt chỗ không phải bằng chứng đã nhận hàng. Chỉ được chuyển “Đang vận chuyển hoàn” khi có giao-nhận được đối chiếu đúng kiện và bên nhận.

**Theo từng chặng:** nhận ở kho trung gian không phải nhận hoàn cuối cùng. Hệ thống phải phân biệt điểm nhận của chặng hiện tại với điểm nhận hoàn đã duyệt.

**Điểm nhận cuối:** quét đến kho chưa thay cho kiểm đếm. Nếu bảng kê nói 4 bộ nhưng thực nhận 3, hồ sơ vào ngoại lệ thiếu hàng; không ghi đủ 4 để đóng nhanh.

**Không sửa ngược lịch sử:** một kiện đã giao thành công chỉ đi vào một quy trình trả hàng sau giao riêng nếu có yêu cầu hợp lệ. Không sửa lần giao thành “Từ chối” để biến một trả hàng sau giao thành giao thất bại.

**Đóng hồ sơ có điều kiện:** nếu COD hoặc thiếu hàng còn tranh chấp, hoặc giữ hồ sơ mở, hoặc chuyển ngoại lệ sang hồ sơ liên kết được chấp nhận theo chính sách và vẫn hiển thị nghĩa vụ chưa xong. Không dùng “Đã nhận hoàn” để xóa công nợ hoặc kết luận mọi bên đã hoàn tất trách nhiệm.

### 3.4. Sơ đồ kiểm soát từ ngoại lệ đến đóng hồ sơ

```mermaid
flowchart TD
    A["Xác minh ngoại lệ theo kiện và số lượng"] --> B{"Khắc phục để tiếp tục chiều đi?"}
    B -->|Có đủ căn cứ| C["Đóng ngoại lệ và hủy kế hoạch hoàn chưa thực hiện"]
    B -->|Chọn phương án hoàn| D{"Có quyết định hoàn hợp lệ?"}
    D -->|Chưa| E["Giữ tại điểm phù hợp và chờ đầu mối quyết định"]
    E --> D
    D -->|Có| F{"Đủ điều kiện chặng và không còn lệnh giữ?"}
    F -->|Chưa| G["Theo dõi hồ sơ thiếu và chuyển cấp khi đến hạn"]
    G --> F
    F -->|Đủ| H["Sẵn sàng bàn giao theo bảng kê"]
    H --> I["Hai bên xác nhận bàn giao vật lý"]
    I --> J["Vận chuyển hoàn và theo dõi từng chặng"]
    J --> K["Kho đầu gửi nhận và kiểm đếm"]
    K --> L{"Đủ số lượng và đúng tình trạng?"}
    L -->|Không| M["Ghi thực nhận và mở ngoại lệ chênh lệch"]
    L -->|Có| N["Rà soát xác nhận thực nhận và nghĩa vụ còn lại"]
    M --> N
    N --> O{"Đã xử lý hoặc chuyển nghĩa vụ có người nhận trách nhiệm?"}
    O -->|Chưa| P["Giữ hồ sơ mở và theo dõi xử lý"]
    P --> O
    O -->|Đạt chính sách đóng| Q["Đóng hồ sơ hoàn và giữ liên kết nghĩa vụ chưa xong"]
```

Nhánh kiểm đếm thiếu chỉ đi tiếp đến rà soát khi đã ghi đúng thực nhận và mở hồ sơ chênh lệch; không biến thành xác nhận nhận đủ. Nhánh khắc phục chiều đi chỉ dùng trước khi có bàn giao hoàn; sau bàn giao phải qua quy trình thay đổi hành trình như mục 3.2.

## 4. Nhật ký quét mã và bằng chứng bàn giao

### 4.1. Một sự kiện phải trả lời được điều gì?

Một dòng nhật ký hữu ích cần trả lời: sự kiện gì, cho kiện nào, ở đâu, lúc nào thực hiện, khi nào hệ thống nhận, ai/đơn vị nào ghi nhận, liên quan lần giao hoặc chặng nào, có bằng chứng và tham chiếu quyết định nào.

```text
Mã sự kiện: EV-B-02
Đối tượng: P-B
Lần giao: AT-B1
Loại sự kiện: NGUOI_NHAN_TU_CHOI
Thời điểm thực hiện: ngày D, 13:10, múi giờ của điểm giao
Thời điểm máy chủ nhận: ngày D, 14:00
Thiết bị/đơn vị: TB-07 / Đối tác đích
Lý do chuẩn: Từ chối nhận toàn bộ kiện
Bằng chứng: REF-B02
Chế độ ghi nhận: Ngoại tuyến, chờ xác minh theo chính sách
```

Dữ liệu thiết bị gửi lên không tự được coi là đúng. Thời gian thiết bị có thể sai, mã kiện có thể bị nhập nhầm, sự kiện có thể nằm ngoài phân công. Nếu không xác lập được trật tự đáng tin cậy, hệ thống phải đưa vào hàng chờ kiểm tra thay vì ép chuyển trạng thái bằng cách chọn giờ mới nhất.

### 4.2. Quét trùng, sai thứ tự và mất kết nối

| Tình huống | Quy tắc nghiệp vụ | Kết quả cần quan sát |
|---|---|---|
| Gửi lại cùng mã sự kiện sau mất mạng | Nhận biết đã xử lý; không nhân đôi tác động | Một kết quả lần giao, một yêu cầu ngoại lệ, không tăng phí hoặc tiền |
| Hai mã sự kiện khác nhau nhưng cùng nội dung gần nhau | Không mặc định là hai lần giao; đối chiếu lần giao, thiết bị, bằng chứng | Chờ xác minh nếu chưa phân biệt được; giữ cả bản ghi gốc |
| Sự kiện “Đến điểm giao” gửi sau “Từ chối” nhưng xảy ra trước | Lưu lịch sử đến muộn; không kéo trạng thái hiện tại về đang giao | `AT-B1` vẫn giữ kết quả từ chối hợp lệ |
| Kết quả từ chối ngoại tuyến chưa có bằng chứng xác nhận | Không phát lệnh hoàn chỉ vì điện thoại hiện từ chối | Hồ sơ chờ xác minh; kiện và người giữ vẫn được theo dõi |
| Sự kiện xuất kho đến trước xác nhận nhận lại giữa hai đối tác | Kiểm tra các chứng từ của chặng và điều kiện bàn giao | Không tạo một lần bàn giao giả để lấp khoảng trống |
| Quét “Đã nhận hoàn” trong khi hàng còn ở cửa ngõ đích | Kiểm tra điểm quét và vai trò người quét | Từ chối chuyển bước cuối; mở ngoại lệ sai địa điểm |
| Sau đồng bộ xuất hiện cả “Từ chối” và “Đã giao” của cùng lần giao | Không ưu tiên mù quáng sự kiện đến sau | Khoanh vùng xung đột, kiểm tra POD và tiền, sửa bằng sự kiện điều chỉnh có lý do |

Mất kết nối không được làm mất quyền giữ hàng của kho hoặc tự phát sinh quyền di chuyển. Nhân viên có thể ghi nhận kiểm đếm và bằng chứng ngoại tuyến theo quy trình dự phòng đã duyệt; các bước đòi hỏi xác nhận thẩm quyền chưa có thì phải chờ. Giao diện cần thể hiện “Đã ghi trên thiết bị” khác với “Đã tiếp nhận và xác minh”.

### 4.3. Sửa sai có dấu vết

Nếu nhân viên chọn sai lý do hoặc sai kiện, việc sửa phải ghi người đề nghị, lý do, dữ kiện gốc, bằng chứng bổ sung, người duyệt và các tác động cần thu hồi. Không xóa sự kiện gốc hoặc thay thời gian để làm cho dòng thời gian trông hợp lý.

Ví dụ, sự kiện từ chối bị xác định là nhầm kiện sau khi đã tạo lệnh hoàn: tạm chặn bước bàn giao còn lại, kiểm tra hàng thực tế, hủy hoặc điều chỉnh lệnh trong phạm vi chưa thực hiện. Nếu hàng đã rời kho, chuyển xử lý điều hướng được phê duyệt và bảo toàn lịch sử trách nhiệm. Sửa một nhãn trạng thái không làm hàng quay lại kho.

## 5. Tiền thu hộ, phí hoàn và trách nhiệm không được gộp chung

### 5.1. Phân biệt ba sổ theo dõi

1. **Phạm vi thương mại:** hàng đã giao, chưa giao, đang hoàn, đã nhận lại, số tiền khách còn phải trả theo kết quả được chấp nhận.
2. **Thu hộ thực tế:** biên nhận thu, người giữ tiền, lần nộp và số tiền được xác nhận nhận vào.
3. **Phí dịch vụ:** phí chiều đi, lưu kho, xử lý hồ sơ, hoàn và các khoản khác được áp dụng theo thỏa thuận đã xác nhận.

Tổng COD dự kiến của đơn không phải số tiền đã thu. Một phần hàng bị từ chối không làm phát sinh khoản thu âm. Nếu khách đã trả tiền cho phần chưa giao, việc hoàn tiền cần quy trình tài chính riêng với căn cứ và phê duyệt phù hợp; quét nhập kho hoàn không tự chứng minh khách đã được hoàn tiền.

Trước khi thiết kế COD xuyên biên giới, phải xác nhận tuyến và đối tác thực sự hỗ trợ dịch vụ đó, đồng tiền, cách báo cáo, kỳ đối soát và quy tắc làm tròn. Không mặc định COD nội địa có thể dùng nguyên vẹn cho tuyến quốc tế. Khi có nhiều đồng tiền, lưu nguyên tệ và căn cứ chuyển đổi được duyệt; không cộng trực tiếp các số thuộc hai đồng tiền khác nhau.

### 5.2. Đối soát theo biên nhận, không theo số lần gửi sự kiện

Một khoản thu cần gắn với biên nhận hoặc giao dịch có định danh, phạm vi hàng và người thu. Thiết bị gửi lại sự kiện thu tiền chỉ xác nhận lại giao dịch, không tạo giao dịch thứ hai. Nếu hai biên nhận khác nhau có dấu hiệu thu cho cùng một nghĩa vụ, cần kiểm tra trước khi kết luận khách đã trả hai lần.

Phải đối chiếu tối thiểu:

- COD được phép thu của phần giao theo phiên bản nghĩa vụ đang có hiệu lực.
- Tiền ghi nhận đã thu trên biên nhận/POD liên quan.
- Tiền đơn vị hoặc nhân viên thực nộp theo bảng kê và chứng từ nhận.
- Các điều chỉnh đã được phê duyệt riêng, không suy ra từ phí hoàn.

Nếu thu 400 đt nhưng mới xác nhận nộp 380 đt thì còn chênh lệch 20 đt cần xử lý. Không tự ghi “phí hoàn 20 đt” để xóa lệch. Bên chịu phí hoàn và bên đang giữ tiền COD có thể là hai chủ thể khác nhau.

### 5.3. Xác định trách nhiệm qua bàn giao

Bảng kê bàn giao phải ghi rõ phạm vi kiện, người giao/nhận, thời điểm, vị trí, tình trạng và chênh lệch được hai bên chấp nhận. Một bên báo “Đã giao đối tác” nhưng đối tác chưa xác nhận phải được biểu diễn là bàn giao đang đối chiếu, không tự xóa trách nhiệm của bên giao. Đây là cách phân định vận hành và xử lý khiếu nại, không phải kết luận trách nhiệm pháp lý.

Khi kiểm đếm khác bảng kê, cần ghi số thực nhận và mở ngoại lệ liên kết. Mỗi lần đóng lại kiện hoặc thay bao bì phải giữ quan hệ với mã cũ và nội dung kiểm đếm, không đổi nhãn để che mất lịch sử thiếu hàng.

## 6. Sản phẩm mẫu: một đơn giao một phần, một kiện chuyển hoàn

### 6.1. Dữ kiện của tuyến giả định

Hai địa bàn giả định Mây và Sông dùng mạng lưới có dịch vụ COD đã được các bên thỏa thuận. Mọi số tiền dưới đây cùng một đơn vị tiền đào tạo là **đt**; không có chuyển đổi tiền tệ. Hàng là các bộ sổ tay thông thường.

- `O-720`: 8 bộ, giá 100 đt/bộ; tổng COD 800 đt.
- `P-A`: 4 bộ, COD 400 đt. `P-B`: 4 bộ, COD 400 đt. Cả hai thuộc vận đơn chiều đi `AW-F720`.
- Tuyến chỉ cho phép giao nguyên kiện; không mở kiện chia hàng tại điểm giao.
- `P-A` đã giao thành công, có POD `POD-A1`, biên nhận `RC-A1` thu 400 đt. Bảng kê nộp tiền mới xác nhận 380 đt.
- `P-B` bị người nhận từ chối toàn bộ tại lần giao `AT-B1`; chưa thu tiền. Sau đó kiện được đưa về kho đích theo quy trình của tuyến.
- Kho đích phải giữ hàng nếu thiếu quyết định hoàn hợp lệ hoặc chưa đủ điều kiện của chặng hoàn. Mốc nhắc xử lý là 24 giờ từ khi ngoại lệ được xác minh; hết mốc chỉ chuyển cấp xử lý, không tự xuất hàng.
- Phí hoàn dự kiến 70 đt, chỉ trở thành khoản phải thu khi có căn cứ phát sinh theo thỏa thuận. Phí này theo dõi riêng, không trừ vào COD nếu chưa có phê duyệt bù trừ.
- Điểm nhận hoàn của `P-B` là kho đầu gửi Mây. Vận đơn hoàn khi đủ căn cứ là `AW-R720-B`.

Các thời điểm trong bảng dưới thuộc ngày D hoặc ngày D+1 khi được ghi rõ, cùng một múi giờ giả định thống nhất của kịch bản để so sánh. Đây là dữ kiện bài tập, không phải yêu cầu thực hiện vận chuyển thực tế.

| Thứ tự hệ thống nhận | Dữ kiện | Ghi chú |
|---|---|---|
| 1 | 14:00 nhận `EV-B-02`: từ chối lúc 13:10 | Thiết bị mất mạng, đã đồng bộ bằng chứng `REF-B02` |
| 2 | 14:01 nhận lại `EV-B-02` | Cùng mã sự kiện, cùng nội dung |
| 3 | 14:04 nhận `EV-B-01`: đến điểm giao lúc 13:05 | Gửi chậm hơn kết quả từ chối |
| 4 | 14:10 đầu mối xác minh từ chối và mở `EX-B17` | Xác nhận đúng `P-B`, không có tiền thu |
| 5 | 14:40 kho đích nhận lại `P-B` từ nhân viên giao | Kiểm đếm đủ 4 bộ, có xác nhận giao-nhận |
| 6 | 15:00 bên có quyền quyết định duyệt `RMA-B17` | Phạm vi đúng 4 bộ của `P-B`, điểm nhận kho Mây |
| 7 | 15:20 đối tác báo còn thiếu hồ sơ của chặng hoàn | Chưa có xác nhận đủ điều kiện di chuyển |
| 8 | 16:00 bộ phận kế hoạch đề xuất chuyến hoàn | Mới là kế hoạch nội bộ |
| 9 | Ngày D+1, 09:00 hồ sơ và các xác nhận cần thiết đã được kiểm tra đạt | Không còn điều kiện chặn, lệnh hoàn còn hiệu lực |
| 10 | Ngày D+1, 11:00 kho đích và đối tác vận chuyển hoàn xác nhận bàn giao | Đúng `P-B`, 4 bộ, đúng bảng kê và vận đơn hoàn |

**Phần kết thúc kịch bản mẫu:** ngày D+2 lúc 09:00, kho Mây quét nhận `P-B`; lúc 09:20 kiểm đếm đủ 4 bộ, đúng tình trạng và ký xác nhận `RCV-B17`. Trong kịch bản này, chính sách cho phép đóng hồ sơ hoàn khi ngoại lệ tiền của phần đã giao được bàn giao sang hồ sơ tài chính có người nhận trách nhiệm. Lúc 10:00, bộ phận đối soát chấp nhận `FIN-720-20` xử lý thiếu 20 đt của `P-A`, có hạn xử lý nội bộ và liên kết ngược về `O-720`. Hồ sơ hoàn `RMA-B17` được đóng, nhưng đơn không được hiển thị là đã đối soát sạch. Phí hoàn 70 đt vẫn chỉ là dự kiến vì dữ kiện chưa xác nhận căn cứ phát sinh khoản phải thu; đầu mối dịch vụ tiếp tục theo dõi xác minh phí với hạn nội bộ, hiển thị riêng sau khi đóng hồ sơ hoàn.

**Bảng kết quả đầu ra để bàn giao cho đội phát triển:**

| Mốc | Trạng thái hoàn của P-B | Vị trí/người giữ theo bằng chứng | Điều kiện hoặc nghĩa vụ còn lại |
|---|---|---|---|
| D, sau 15:20 | Đã duyệt hoàn | Kho đích; đã nhận đủ 4 bộ | Chờ hồ sơ chặng; chưa được xuất |
| D+1, sau 09:00 | Sẵn sàng bàn giao chặng hoàn | Kho đích | Đủ điều kiện nhưng chưa có giao-nhận vật lý |
| D+1, sau 11:00 | Đang vận chuyển hoàn | Đối tác hoàn đã nhận theo bảng kê | Theo dõi đúng chặng của AW-R720-B |
| D+2, 09:00 | Đã đến điểm nhận hoàn | Kho Mây đã quét nhận | Chưa thay cho kiểm đếm và chấp nhận |
| D+2, 09:20 | Đã nhận hoàn xác nhận | Kho Mây; RCV-B17 ghi đủ 4 bộ | Rà soát điều kiện đóng, không xóa chênh lệch COD |
| D+2, 10:00 | Đã đóng hồ sơ hoàn | Kho Mây giữ hàng nhận lại | FIN-720-20 còn mở; phí hoàn chờ xác nhận phát sinh |

Kết quả tổng hợp cuối: `O-720` đã giao 4 bộ thuộc `P-A`, đã nhận hoàn 4 bộ thuộc `P-B`; `AW-F720` giữ nguyên lịch sử, `AW-R720-B` chỉ bao phủ `P-B`. COD của phần đã giao: được phép thu 400 đt, đã thu 400 đt theo `RC-A1`, xác nhận nộp 380 đt, còn thiếu 20 đt. Phần hoàn không phát sinh thu 400 đt; không ghi một khoản thu âm để cân tổng đơn.

**Bộ quy tắc và tiêu chí nghiệm thu của sản phẩm mẫu:**

| Mã | Given — dữ kiện trước bước xử lý | When — hành động/sự kiện | Then — kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | EV-B-02 đã được tiếp nhận một lần cho AT-B1 | Thiết bị gửi lại nguyên sự kiện | Chỉ một tác động lên AT-B1 và EX-B17; không thêm khoản thu, phí hay lệnh hoàn |
| AC-02 | P-B được duyệt RMA-B17 nhưng thiếu hồ sơ chặng | Kế hoạch đề xuất chuyến lúc D, 16:00 | Chặn ghi xuất/bàn giao; vẫn hiển thị kho đích giữ hàng và đầu mối bổ sung hồ sơ |
| AC-03 | Điều kiện chặng đạt, đúng kiện 4 bộ và lệnh còn hiệu lực | Hai bên xác nhận bàn giao D+1, 11:00 | Chuyển sang đang vận chuyển hoàn; ghi bên nhận trách nhiệm và bảng kê tương ứng |
| AC-04 | Kho Mây mới quét đến lúc D+2, 09:00 | Người dùng yêu cầu xác nhận nhận đủ | Chưa cho xác nhận nhận đủ khi thiếu kết quả kiểm đếm; sau RCV-B17 mới ghi đã nhận hoàn xác nhận |
| AC-05 | Đã nhận đủ P-B, COD P-A còn thiếu 20 đt | Đóng hồ sơ theo chính sách chuyển nghĩa vụ liên kết | Chỉ đóng khi FIN-720-20 có người nhận trách nhiệm và căn cứ chuyển; giữ cờ chưa đối soát sạch ở đơn |

Ba lựa chọn thiết kế cần bảo vệ khi trao đổi nghiệp vụ:

1. **Giữ phạm vi theo kiện:** không lan kết quả từ chối của `P-B` sang `P-A`, vì POD và nghĩa vụ tiền của phần giao đã phát sinh độc lập.
2. **Tách chuẩn bị, được phép và đã di chuyển:** quyết định lúc 15:00 không vượt được cổng hồ sơ lúc 15:20; chỉ giao-nhận thực tế mới đổi bên giữ và bước vận chuyển. Nhờ đó có thể lập kế hoạch mà không báo hàng đã đi sai thực tế.
3. **Tách đóng hoàn khỏi tất toán tiền:** `RCV-B17` chứng minh nhận lại hàng, còn `FIN-720-20` bảo toàn trách nhiệm xử lý tiền; không dùng phí dự kiến 70 đt để che chênh lệch.

Nhánh biên: nếu kho Mây đếm được 3 thay vì 4 bộ, `RCV-B17` phải ghi thực nhận 3, thiếu 1 và mở ngoại lệ kiểm đếm, không được dùng hàng “Đã nhận hoàn xác nhận đủ 4” của bảng trên. Chỉ đóng theo tiêu chí đã giải quyết hoặc chuyển ngoại lệ hợp lệ có người nhận trách nhiệm; nếu chưa đạt thì giữ hồ sơ mở. Đây là nhánh thay thế, không cộng thêm vào kết quả đủ 4 bộ.

### 6.2. Đọc kết quả theo nhật ký mẫu

1. Khi đã xác minh ở dòng 4, kết quả `AT-B1` là gì? Các lần gửi ở dòng 1–3 có tự tạo thêm lệnh hoàn không?
2. Sau dòng 7, hãy mô tả đồng thời tình trạng hoàn, vị trí vật lý và điều kiện di chuyển của `P-B`.
3. Dòng 8 có cho phép ghi “Đang vận chuyển hoàn” không? Điều kiện nào còn thiếu?
4. Tổng hợp kết quả đơn `O-720`, số COD đã thu, số chưa thu do phần từ chối, số đã nộp và chênh lệch tiền cần xử lý.
5. Nếu kho Mây nhận lại 3 bộ thay vì 4, hồ sơ cần đi vào nhánh nào? Có được ghi “Đã nhận đủ” vì bảng kê có 4 bộ không?
6. Nếu đến mốc nhắc 24 giờ mà hồ sơ chặng hoàn vẫn thiếu, hệ thống nên làm gì và không được làm gì?

### 6.3. Phần tự đối chiếu

<details>
<summary>Mở diễn giải cho sáu điểm đọc nhật ký mẫu</summary>

1. Dòng 2 không tạo kết quả lần giao hoặc nghĩa vụ mới. Dòng 3 bổ sung lịch sử trước đó, không tự đảo kết quả từ chối đang chờ xác minh; đến dòng 4 kết quả từ chối mới được xác minh. Từ các sự kiện này chỉ có một ngoại lệ hợp lệ `EX-B17`; lệnh `RMA-B17` chỉ có sau phê duyệt, không tự sinh thêm do quét trùng.
2. Sau dòng 7: `P-B` đã được duyệt hoàn, đang do kho đích giữ và chưa đủ hồ sơ chặng hoàn. Không được gắn nhãn đã rời kho.
3. Dòng 8 là kế hoạch, chưa chứng minh đủ điều kiện chặng và chưa có giao-nhận vật lý. Sau dòng 9 có thể sẵn sàng bàn giao; đến dòng 10 mới đủ căn cứ ghi đang vận chuyển hoàn ở chặng tương ứng.
4. Kết quả thương mại là giao 4/8 bộ và chuyển hoàn 4/8 bộ, chưa phải hoàn toàn bộ đơn. COD đã thu 400 đt; COD 400 đt của `P-B` chưa thu. Đã nộp được xác nhận 380 đt, lệch thiếu 20 đt so với khoản đã thu. Phí hoàn dự kiến 70 đt vẫn ở sổ riêng, không làm số lệch biến thành 90 đt hoặc làm giảm số đã thu còn 330 đt.
5. Khi kho Mây thực nhận 3 bộ, ghi thực nhận 3, chênh lệch thiếu 1 và mở ngoại lệ kiểm đếm. Đối chiếu các lần bàn giao để tìm điểm cần xử lý; không tự quy trách nhiệm chỉ từ bảng kê cuối. Chưa đủ điều kiện xác nhận nhận đủ và đóng sạch nghĩa vụ.
6. Hết 24 giờ thì nhắc/chuyển cấp đến người phụ trách, ghi thời gian đã chờ và bước xử lý kế tiếp. Kiện tiếp tục được giữ tại điểm phù hợp khi thiếu căn cứ di chuyển; không tự xuất hàng hoặc đổi lý do thành đã hoàn.

</details>

### 6.4. Biến thể: chưa hoàn tất thủ tục trước khi giao

Xét riêng `P-C`, không cộng với `O-720`. Kiện có 2 bộ sổ tay, đang tại cửa ngõ Sông. Hồ sơ thiếu một tài liệu trong danh mục đã thống nhất; chưa có lần giao, chưa có thu COD và chưa có quyết định hoàn. Hệ thống cần mở ngoại lệ thiếu hồ sơ, gán bên bổ sung và hạn phản hồi. Không tạo POD từ chối, không tạo lần giao giả, không tự sinh vận đơn hoàn cho một chuyến đã xuất.

Nếu người có quyền xác nhận muốn hoàn nhưng điều kiện chặng hoàn chưa đạt, hồ sơ có thể ở “Đã duyệt hoàn” và đồng thời bị giữ vì thiếu hồ sơ. Nếu tài liệu được bổ sung và kiện được phép tiếp tục chiều đi trước khi bàn giao hoàn, đóng ngoại lệ theo nhánh khắc phục, hủy kế hoạch hoàn chưa thực hiện và tiếp tục hành trình đúng căn cứ. Không giữ cả hai hành trình hoạt động để cùng có thể điều xe nhận một kiện.

## 7. Tiêu chí nghiệm thu gắn với bằng chứng vận hành

| Ca kiểm tra | Khi xảy ra | Kết quả chấp nhận |
|---|---|---|
| Từ chối đúng một kiện | `P-B` bị từ chối, `P-A` có POD giao thành công | Chỉ `P-B` vào nhánh ngoại lệ/hoàn; kết quả đã giao của `P-A` giữ nguyên |
| Giao một phần hợp lệ | Hai kiện của cùng đơn có kết quả khác nhau | Tổng hợp đúng số kiện, số lượng và COD theo phần; không dùng một nhãn chung làm mất chi tiết |
| Tuyến cấm mở kiện chia giao | Người nhận đề nghị nhận 2 trong 4 bộ của `P-B` | Không cho nhân viên xác nhận giao một phần ngoài quy trình; ghi yêu cầu và chuyển xử lý phù hợp |
| Chưa có quyết định có thẩm quyền | Ngoại lệ đã xác minh nhưng mới có đề xuất hoàn | Chặn phát lệnh di chuyển; giữ hàng, chỉ rõ người cần xác nhận |
| Có quyết định nhưng thiếu điều kiện chặng | `RMA-B17` hợp lệ, hồ sơ chặng chưa đạt | Chặn xuất/bàn giao; không tự gỡ giữ khi tạo vận đơn |
| Quét trùng | Nhận hai lần `EV-B-02` | Một tác động nghiệp vụ; không thêm lần giao, phí hay yêu cầu hoàn |
| Cập nhật sai thứ tự | Sự kiện đến điểm giao đến muộn hơn kết quả từ chối | Lưu đủ thời điểm; không đưa kiện trở về đang giao chỉ vì nhận tin muộn |
| Đồng bộ ngoại tuyến | Thiết bị báo kết quả nhưng bằng chứng chưa kiểm tra được | Phân biệt ghi nhận tạm và xác minh; chưa kích hoạt chuyển động bị chặn |
| Mâu thuẫn POD | Cùng lần giao có cả đã giao và từ chối | Đưa vào ngoại lệ, bảo toàn bản gốc, kiểm tra hàng và tiền trước khi sửa có phê duyệt |
| Bàn giao không đủ số lượng | Bảng kê 4 bộ nhưng bên nhận đếm 3 | Ghi thực nhận 3, chênh 1; không xác nhận đủ hoặc tự sửa bảng kê gốc |
| Quét nhầm điểm nhận | Quét kho trung gian bằng mã nhận hoàn cuối | Không đóng hồ sơ nhận hoàn; hiển thị sai điểm và yêu cầu xác minh |
| Lệch tiền thu hộ | Biên nhận thu 400 đt, chứng từ nộp 380 đt | Hiện chênh 20 đt và người phụ trách; không bù bằng phí hoàn |
| Quyết định hết hiệu lực | Hàng chưa bàn giao khi căn cứ không còn hiệu lực | Chặn sử dụng căn cứ cũ, yêu cầu xác nhận lại; giữ lịch sử phê duyệt |
| Nhận hoàn xong nhưng tiền chưa xong | Kho xác nhận đủ hàng, còn ngoại lệ COD | Phân biệt hoàn vật lý và tài chính; không xóa nghĩa vụ chưa giải quyết |

Khi bàn giao yêu cầu cho đội phát triển hoặc đối tác, nên kèm một bộ chứng cứ mẫu cho mỗi ca: nhật ký quét có cả hai mốc thời gian, POD hoặc bằng chứng từ chối, lệnh hoàn và xác nhận thẩm quyền, bảng kê giao-nhận, chứng từ thu/nộp tiền. Những tài liệu này giúp kiểm tra xem quy tắc thực sự giải thích được hàng đang ở đâu, ai đang giữ, đã được phép làm gì và còn khoản nào chưa đối soát.

Điểm cốt lõi của chuyển hoàn quốc tế không nằm ở việc có thêm một mã trạng thái “Hoàn”. Đó là giữ được quan hệ giữa phạm vi hàng bị hoàn, quyết định hợp lệ, điều kiện di chuyển, từng lần bàn giao và dòng tiền. Khi một trong các yếu tố chưa rõ, hệ thống phải biểu diễn được trạng thái chờ có người chịu trách nhiệm, thay vì làm hồ sơ trông như đã hoàn tất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Sai: một kiện từ chối nên chuyển cả đơn sang hoàn | Gộp kết quả lần giao với kết quả đơn; mất phần đã giao và COD đã thu | Đúng: gắn từ chối với kiện/lần giao, tổng hợp số lượng theo phần; giữ POD của phần giao thành công |
| Sai: có lệnh hoàn là cho xuất kho ngay | Nhầm quyết định thương mại với điều kiện chặng; hàng có thể còn bị giữ | Đúng: kiểm tra hiệu lực lệnh, điều kiện chặng và lệnh giữ trước bàn giao; hiển thị rõ lý do chặn và bên xử lý |
| Sai: chọn sự kiện máy chủ nhận sau cùng làm trạng thái đúng | Mất mạng làm đảo thứ tự; quét đến điểm giao có thể đè kết quả từ chối | Đúng: lưu thời điểm xảy ra và tiếp nhận, quan hệ lần giao, bằng chứng; sự kiện đến muộn bổ sung lịch sử, xung đột chuyển xác minh |
| Sai: thiết bị gửi lại là tính thêm một lần giao hoặc một khoản thu | Không đối chiếu định danh sự kiện, lần giao và biên nhận; nhân đôi tác động | Đúng: cùng mã và nội dung không phát sinh tác động mới; cùng mã khác nội dung phải báo xung đột, không âm thầm thay bản gốc |
| Sai: quét đến kho Mây là xác nhận đủ hàng | Bỏ bước kiểm đếm; thiếu hàng chỉ lộ sau khi hồ sơ đã đóng | Đúng: tách “Đã đến” khỏi “Đã nhận hoàn xác nhận”; bảng kê 4 nhưng thực đếm 3 phải lưu 3 và ngoại lệ thiếu 1 |
| Sai: lấy phí hoàn bù COD thiếu hoặc tạo thu âm cho phần từ chối | Nhầm tiền của người nhận với phí dịch vụ; mất dấu người đang giữ tiền | Đúng: đối chiếu biên nhận thu với chứng từ nộp cùng đồng tiền, giữ chênh lệch có người xử lý; phí và hoàn tiền đi quy trình riêng |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, đều dùng hàng sổ tay thông thường. Không cộng số liệu giữa các bài; mọi quy tắc thời hạn và đóng hồ sơ chỉ phục vụ mô hình đào tạo.

### Bài 1 — Phân định phạm vi hoàn

**Đầu vào:** đơn `O-810` có `P-81` và `P-82`, mỗi kiện 3 bộ, giá 50 đt/bộ, cùng vận đơn đi `F-810`. COD bằng toàn bộ giá hàng, không phí khác; chỉ giao nguyên kiện. `P-81` có POD giao đủ, biên nhận thu và chứng từ nộp đều 150 đt. `P-82` bị từ chối toàn bộ tại `AT-82`, chưa thu tiền, đã về kho đích và mới mở ngoại lệ; chưa có quyết định hoàn.

**Yêu cầu đầu ra:** lập một dòng kết quả cho từng kiện và một dòng tổng hợp đơn, gồm số lượng đã giao, số lượng chờ quyết định hoàn, COD đã thu/đã nộp và phần chưa thu. Nêu có được tạo kết quả “đã hoàn” cho `F-810` không, kèm căn cứ.

### Bài 2 — Đọc nhật ký đến muộn và xung đột

**Đầu vào:** với `P-92`, lần giao `AT-92`, hệ thống nhận: (1) 14:00, `E92-B` từ chối xảy ra 13:10, bằng chứng đã đủ và đầu mối xác minh; (2) 14:01, gửi lại `E92-B` giống hệt; (3) 14:05, `E92-A` đến điểm giao xảy ra 13:00; (4) 14:06, lại mã `E92-B` nhưng nội dung đổi thành “đã giao, thu 200 đt”, không có biên nhận. Kiện theo xác nhận gần nhất vẫn do kho đích giữ. Chưa có quyết định hoàn.

**Yêu cầu đầu ra:** ghi cách xử lý từng bản tin và tác động được phép, trạng thái cần hiển thị sau bản tin 4, những bằng chứng phải kiểm tra trước sửa kết quả. Phân biệt bản tin lặp hợp lệ với cùng mã khác nội dung.

### Bài 3 — Chặn bàn giao khi mất kết nối

**Đầu vào:** `P-103` gồm 5 bộ, có lệnh hoàn còn hiệu lực đến 18:00 ngày D; hồ sơ chặng còn thiếu xác nhận cần thiết. Kho nhận đề xuất lấy hàng lúc 16:00. Thiết bị mất mạng lúc 16:10, ghi quét “xuất hoàn” lúc 16:15 nhưng hàng thực tế chưa rời kho, chưa bên nhận nào ký. Lúc 18:05 hệ thống nhận lại kết nối; lúc 18:20 mới có xác nhận hồ sơ chặng đạt. Không có lệnh gia hạn.

**Yêu cầu đầu ra:** lập bảng đánh giá ở 16:00, 16:15 và 18:20: hàng do ai giữ, có được ghi đang vận chuyển hoàn không, điều kiện chặn và bước xử lý tiếp theo. Chỉ rõ cách xử lý quét ngoại tuyến không phản ánh chuyển động thực tế.

### Bài 4 — Thiết kế nghiệm thu nhận thiếu và lệch tiền

**Đầu vào:** `O-114` có `P-114A` đã giao 2 bộ, biên nhận thu 240 đt và chứng từ nộp 230 đt. `P-114B` gồm 3 bộ bị từ chối, chưa thu, đã bàn giao hoàn theo lệnh còn hiệu lực và đủ điều kiện chặng. Kho đầu gửi nhận thực tế 2 bộ trong khi bảng kê ghi 3. Phí hoàn 45 đt mới là dự kiến; chưa có phê duyệt bù trừ. Chính sách chỉ cho đóng khi mọi ngoại lệ đã giải quyết hoặc được hồ sơ liên kết có người nhận trách nhiệm chấp nhận; hiện chưa có hồ sơ liên kết được chấp nhận.

**Yêu cầu đầu ra:** viết bốn tiêu chí Given–When–Then cho: ghi thực nhận, tổng hợp đơn, đối soát COD và đóng hồ sơ. Ghi rõ số thiếu hàng, số lệch tiền, trạng thái phí hoàn và điều kiện còn thiếu để đóng. Không tự kết luận bên phải bồi thường khi chưa đối chiếu bằng chứng bàn giao.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** `P-81`: đã giao 3 bộ, thu 150, nộp 150 đt, lệch 0; `P-82`: 3 bộ ở kho đích chờ quyết định, chưa thu 150 đt và chưa có vận chuyển hoàn. Toàn đơn: giao 3/6 bộ, 3/6 bộ chờ xử lý, thu/nộp 150/150 đt; 150 đt của phần từ chối chưa thu, không phải khoản thu âm. Không ghi `F-810` đã hoàn vì vận đơn đi vẫn có phần giao thành công, còn phần kia chưa được duyệt hay nhận hoàn.

**Bài 2.** (1) Ghi kết quả từ chối đã xác minh cho `AT-92` và ngoại lệ tương ứng. (2) Nhận biết gửi lại, không tạo tác động thứ hai. (3) Bổ sung bước đến điểm giao vào lịch sử trước kết quả từ chối, không kéo trạng thái về đang giao. (4) Lưu dấu xung đột cùng mã khác nội dung, không thay bản gốc hoặc ghi thu 200 đt. Hiển thị xung đột cần xác minh và vị trí gần nhất ở kho đích; chặn chuyển bước dựa trên kết quả đang tranh chấp. Kiểm tra phân công thiết bị, bản gốc, bằng chứng từ chối, POD được cho là đã giao, biên nhận tiền và xác nhận kho; sửa bằng điều chỉnh có duyệt, vì chỉ thời gian nhận tin không chứng minh hàng đã giao.

**Bài 3.** 16:00: kho giữ, chưa được vận chuyển vì thiếu xác nhận chặng và giao-nhận. 16:15: hàng vẫn ở kho; quét ngoại tuyến chỉ là dữ liệu cần đối chiếu, không đủ đổi bên giữ hoặc ghi xuất thực tế. 18:20: hồ sơ chặng đã đạt nhưng lệnh hết hiệu lực lúc 18:00, chưa có giao-nhận nên vẫn chặn và xin xác nhận lại lệnh. Khi nối mạng, giữ quét gốc, ghi điều chỉnh có lý do và xác minh kho, không sửa giờ thành trước hạn. Chỉ sau khi đủ căn cứ còn hiệu lực và bàn giao thực tế mới chuyển đang vận chuyển; một điều kiện được bổ sung muộn không hợp thức hóa bước trước đó.

**Bài 4.** Một bộ tiêu chí chấp nhận được:

1. **Given** bảng kê `P-114B` ghi 3 bộ, **When** kho đầu gửi kiểm đếm được 2, **Then** ghi thực nhận 2, thiếu 1, bằng chứng tình trạng và hồ sơ chênh lệch; không xác nhận nhận đủ 3.
2. **Given** `P-114A` đã giao 2 bộ, **When** tổng hợp `O-114`, **Then** hiển thị 2 bộ đã giao, 2 bộ hoàn thực nhận và 1 bộ chênh lệch chưa xác định; giữ lịch sử 3 bộ thuộc nhánh hoàn, không đánh cả đơn giao thất bại.
3. **Given** thu 240 đt, nộp 230 đt cùng đồng tiền, **When** đối soát, **Then** hiện lệch thiếu 10 đt có người xử lý; phí hoàn dự kiến 45 đt nằm riêng, không đổi lệch thành 55 hoặc xóa lệch bằng bù trừ chưa duyệt.
4. **Given** còn thiếu 1 bộ và lệch 10 đt chưa được giải quyết/chuyển hồ sơ có chấp nhận, **When** yêu cầu đóng, **Then** chặn đóng và hiển thị cả hai điều kiện thiếu. Muốn đóng phải giải quyết hoặc có hồ sơ liên kết nhận trách nhiệm theo chính sách; chỉ bảng kê không đủ kết luận bên gây thiếu hay trách nhiệm bồi thường.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người nhận chưa bổ sung hồ sơ không phải là bằng chứng một lần giao bị từ chối?
2. “Đã duyệt hoàn” khác “Đang vận chuyển hoàn” ở hai loại căn cứ nào?
3. Khi hết mốc nhắc xử lý 24 giờ mà thiếu xác nhận chặng, điều gì thay đổi và điều gì không thay đổi?
4. Có thể ưu tiên bản tin máy chủ nhận cuối cùng khi hai sự kiện của cùng lần giao mâu thuẫn không? Vì sao?
5. Tại sao tạo vận đơn hoàn mới không được xóa quan hệ với vận đơn đi?
6. Kho đầu gửi đã nhận đủ hàng có đồng nghĩa đơn hàng đã tất toán tiền không? Khi nào hồ sơ hoàn có thể đóng mà vẫn còn khoản theo dõi khác?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Thiếu hồ sơ có thể xảy ra trước khi hàng được phép đưa đi giao, nên chưa có lần giao hoặc ý chí từ chối được xác minh. Phải mở ngoại lệ thủ tục đúng lý do, không tạo lần giao/POD giả.
2. Đã duyệt cần quyết định có thẩm quyền đúng phạm vi và hiệu lực. Đang vận chuyển cần thêm điều kiện chặng đã đạt và giao-nhận vật lý hợp lệ; bản duyệt không chứng minh vị trí hay bên giữ đã thay đổi.
3. Thay đổi việc nhắc/chuyển cấp và trách nhiệm theo dõi thời gian chờ. Không tự thay điều kiện di chuyển, không tự gỡ giữ hoặc tạo quyền xuất hàng; 24 giờ là mốc của kịch bản, không phải hạn luật chung.
4. Không. Tin đến sau có thể là đồng bộ muộn, sai đồng hồ hoặc sai kết quả. Phải giữ các bản gốc, đối chiếu lần giao, POD, hàng và tiền; chỉ điều chỉnh bằng căn cứ có kiểm soát.
5. Cần truy được cùng kiện qua hai chiều, xác định phần hàng, từng bàn giao và nghĩa vụ gốc. Xóa vận đơn đi làm mất bằng chứng phần đã giao và khiến khó đối chiếu trách nhiệm.
6. Không, vì bằng chứng nhận hàng không phải chứng từ nộp COD hoặc hoàn tiền. Hồ sơ hoàn chỉ có thể đóng theo chính sách nếu nghĩa vụ đã xong hoặc đã được chuyển hợp lệ sang hồ sơ liên kết có người nhận trách nhiệm; đơn vẫn hiển thị khoản chưa tất toán.

</details>

## Checklist nghiệm thu

- [ ] Xác định mã đơn, kiện, vận đơn đi/hoàn, lần giao và số lượng trong phạm vi hoàn; không lan từ một kiện sang cả đơn.
- [ ] Tách từ chối có bằng chứng khỏi thiếu thủ tục trước giao; không tạo lần giao hoặc POD giả cho kiện chưa được giao.
- [ ] Kiểm tra thẩm quyền, phạm vi và hiệu lực quyết định; chặn bàn giao khi căn cứ hết hiệu lực.
- [ ] Chứng minh điều kiện từng chặng đã đạt và không còn lệnh giữ trước bàn giao, kể cả khi đã có kế hoạch hoặc vận đơn hoàn.
- [ ] Ghi được người giữ/vị trí gần nhất, bảng kê và xác nhận của hai bên; chưa đủ giao-nhận thì hiển thị đang đối chiếu.
- [ ] Chạy ca cùng mã cùng nội dung hai lần: chỉ một tác động; cùng mã khác nội dung phải vào xung đột, không ghi đè.
- [ ] Chạy ca tin đến muộn và mất mạng: giữ cả thời điểm xảy ra/tiếp nhận, không lùi trạng thái hoặc hợp thức hóa chuyển động chưa xảy ra.
- [ ] Tách quét đến kho, kiểm đếm và xác nhận nhận hoàn; số thực nhận khác bảng kê phải mở ngoại lệ và giữ số gốc.
- [ ] Đối chiếu COD được phép thu, biên nhận thu và chứng từ nộp cùng đồng tiền; phí hoàn/hoàn tiền nằm riêng, không tự bù chênh.
- [ ] Chặn đóng khi ngoại lệ chưa xong và chưa có hồ sơ liên kết nhận trách nhiệm; nếu cho đóng phải còn đường dẫn theo dõi nghĩa vụ chưa tất toán.
- [ ] Giới hạn quyền xem bằng chứng người nhận và dữ liệu tiền; người không có nhiệm vụ không xem được ảnh/chứng từ chi tiết.
- [ ] Kiểm tra mẫu bằng hàng thông thường, không có bước tự vượt kiểm soát, đổi khai báo hoặc di chuyển khi thiếu căn cứ được xác nhận.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ chuẩn hóa dữ liệu và truy vết, không thay thế hướng dẫn thủ tục đang áp dụng cho một tuyến cụ thể. Bộ trạng thái, mốc 24 giờ và chính sách đóng hồ sơ trong bài là thiết kế đào tạo, không phải yêu cầu bắt buộc do các nguồn này quy định.

- [World Customs Organization — WCO Data Model](https://www.wcoomd.org/DataModel): tra cứu cách tổ chức các định nghĩa dữ liệu và thông điệp chuẩn hóa phục vụ trao đổi thông tin xuyên biên giới; dùng để rà soát trường dữ liệu hồ sơ đi/hoàn.
- [UNECE / UN/CEFACT — Streamlined presentation of standards](https://unece.org/trade/uncefact/mainstandards): tra cứu mô hình dữ liệu tham chiếu vận tải đa phương thức và các cấu trúc chứng từ vận tải để làm rõ lô hàng, bên tham gia và chặng bàn giao.
- [GS1 — EPCIS and CBV Linked Data Model](https://ref.gs1.org/epcis/): tra cứu cấu trúc sự kiện truy vết và bối cảnh nghiệp vụ để thiết kế nhật ký kiện, vị trí, thời điểm và quan hệ bàn giao; không dùng chuẩn sự kiện để suy ra quyền di chuyển hàng.
