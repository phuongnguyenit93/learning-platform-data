# Dùng ma trận truy vết hai chiều để tìm yêu cầu thiếu nguồn hoặc thiếu kiểm thử

## 1. Mục tiêu và câu hỏi cần trả lời

Một yêu cầu có thể được phát triển và có test nhưng chưa ai biết nó xuất phát từ nhu cầu nào. Ngược lại, một quy tắc nghiệp vụ đã được thống nhất có thể chưa xuất hiện trong yêu cầu hoặc chưa có ca kiểm tra phù hợp. Ma trận truy vết hai chiều giúp phát hiện các chỗ đứt đó và chỉ rõ việc cần làm tiếp.

Sau bài này, bạn có thể:

- lần từ nguồn tới yêu cầu, thiết kế, ca kiểm tra và bằng chứng;
- lần ngược từ một yêu cầu/ca/hành vi để tìm căn cứ và mục đích;
- phân biệt không có liên kết, liên kết hỏng, liên kết sai nghĩa và thiếu bằng chứng;
- tìm yêu cầu thiếu nguồn, nguồn chưa được chuyển thành yêu cầu và yêu cầu thiếu kiểm thử;
- kiểm tra phiên bản, phạm vi, chất lượng expected và mức bao phủ;
- dùng ma trận khi có thay đổi mà không tự kết luận phần chưa thấy liên kết là không bị ảnh hưởng.

**Quy ước:** các mã nguồn, yêu cầu, mô hình, ca, bản dựng, trạng thái và số liệu bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Không có hệ thống hoặc bộ kiểm thử thật được rà soát trong bài. Các bảng thể hiện dữ liệu để học và kết quả mong đợi, không phải báo cáo kiểm thử thực tế. Khi dùng tại tổ chức, cần thay bằng nguồn, quyền và bằng chứng được xác minh.

## 2. Hai chiều truy vết là hai nhóm câu hỏi

### 2.1. Chiều xuôi: điều cần làm đã đi tới đâu?

Một chuỗi đề xuất:

```text
Nhu cầu / nguồn / ràng buộc
→ yêu cầu
→ mô hình, thiết kế hoặc phần thực thi
→ ca và phương pháp kiểm tra
→ lần thực hiện trên phiên bản/phạm vi cụ thể
→ bằng chứng và kết luận
```

Từ một nguồn, hỏi các yêu cầu nào đáp ứng nó. Từ một yêu cầu, hỏi hành vi nào thực hiện, ca nào kiểm chứng và bằng chứng nào cho thấy kết quả. Chiều xuôi giúp tìm nguồn bị bỏ sót, yêu cầu chưa được phân bổ và kiểm tra chưa có hoặc chưa thực hiện đủ.

### 2.2. Chiều ngược: vì sao đang có điều này?

Từ một ca kiểm tra, mô hình hoặc hành vi, hỏi nó phục vụ yêu cầu nào; yêu cầu có nguồn nào; phạm vi và phiên bản có còn áp dụng không. Chiều ngược giúp phát hiện:

- tính năng hoặc yêu cầu chưa có căn cứ;
- test không gắn với yêu cầu đang xét hoặc dùng chuẩn cũ;
- thiết kế thêm hành vi mà chưa xác nhận nhu cầu/rủi ro;
- một thay đổi ở kết quả dẫn tới những yêu cầu/nguồn cần xem lại.

Hai chiều không đòi hỏi nhập hai bản danh sách thủ công đối xứng. Có thể giữ một quan hệ rồi tạo hai góc nhìn. Điều cần có là tra được cả hai hướng, với quan hệ có nghĩa và được duy trì.

NASA mô tả việc ghi nhận nguồn và duy trì truy vết hai chiều qua các mức yêu cầu, thiết kế và kiểm chứng. Bài tham khảo nguyên tắc liên kết và kiểm tra tính đầy đủ/đúng nghĩa; không áp quy trình phê duyệt của NASA như quy định cho một hệ thống nghiệp vụ nội bộ. Xem [NASA — Requirements Management](https://www.nasa.gov/reference/6-2-requirements-management/).

### 2.3. Có liên kết, có bao phủ và đã đạt là ba điều khác nhau

| Mức | Điều có thể nói | Điều chưa thể suy ra |
|---|---|---|
| Có tham chiếu | một ô chứa ID hoặc đường dẫn | đối tượng tồn tại, đúng phiên bản hoặc có quan hệ phù hợp |
| Liên kết hợp lệ | đối tượng tồn tại, quan hệ và phạm vi được xác nhận | ca kiểm tra phủ đủ yêu cầu |
| Có cách kiểm chứng phù hợp | phương pháp/ca có chuẩn và quan sát đủ các nghĩa vụ cần xét | đã thực hiện hoặc đã đạt |
| Có lần thực hiện/bằng chứng | biết bản dựng, dữ liệu, môi trường và actual | kết quả đạt nếu chưa so với expected đúng |
| Đạt trong phạm vi đã kiểm tra | actual khớp chuẩn, bằng chứng đủ theo tiêu chí | mọi miền/kênh/phiên bản đều đúng hoặc giá trị sử dụng đã đạt |

Một hàng không trống có thể che nhiều lỗ hổng. Test có expected sai vẫn có thể báo xanh. Một lần chạy trên bản cũ không tự chứng minh bản mới. Ma trận là công cụ tìm và tổ chức bằng chứng, không tự tạo bằng chứng.

## 3. Thiết kế ma trận vừa đủ để dùng

### 3.1. Nhận diện đối tượng và loại quan hệ

Mỗi đối tượng nên có mã ổn định, phiên bản và trạng thái/phạm vi. Không dùng số thứ tự dòng làm mã nếu sắp xếp bảng sẽ đổi danh tính. Mã giúp liên kết; nội dung và nguồn vẫn cần được đọc để xác nhận ý nghĩa.

Một bộ loại quan hệ **đề xuất**:

| Quan hệ | Ví dụ | Ý nghĩa cần kiểm tra |
|---|---|---|
| `DERIVED_FROM` / có căn cứ từ | R-DOC → SRC-01 | nguồn thực sự có điều kiện hoặc quyết định sinh ra yêu cầu |
| `REFINES` / làm rõ | R-WAIT-DETAIL → R-WAIT | chi tiết giữ đúng mục đích, có phần giả định cần xác nhận |
| `REALIZED_BY` / được thực hiện bởi | R-HIGH → mô hình/bộ phận định tuyến | hành vi đó có thực thi đúng phạm vi không |
| `VERIFIED_BY` / được kiểm chứng bởi | R-HIGH → TC-HIGH | ca/phương pháp có chuẩn và quan sát phù hợp |
| `EXECUTED_AS` / có lần thực hiện | TC-HIGH@1.1 → RUN-17 | phiên bản ca, dữ kiện, bản dựng và môi trường cụ thể |
| `EVIDENCED_BY` / có bằng chứng | RUN-17 → EV-17 | đầu ra/log/tác vụ đủ đối chiếu, không chỉ một nhãn PASS |

Tên quan hệ có thể khác theo công cụ. Không trộn `liên quan` với `kiểm chứng`: một dashboard có thể dùng kết quả định tuyến nhưng không kiểm chứng ngưỡng. Một ghi chú thảo luận có thể là nguồn đề xuất, chưa là nguồn xác nhận.

### 3.2. Các cột cho góc nhìn theo yêu cầu

Mẫu bảng **đề xuất**:

```text
requirementId@version, nội dung và phạm vi:
trạng thái yêu cầu / hiệu lực / baseline đang xét:
sourceId@version + vị trí cụ thể + loại căn cứ:
người sở hữu hoặc người xác nhận nguồn:
model/design/implementation reference nếu cần:
verification method + testCaseId@version:
khía cạnh/điều kiện được ca đó kiểm tra:
runId + build/environment/data/time:
result + evidence reference:
link state / khoảng trống / người nhận / hành động:
```

Không bắt mọi cột nằm trong một bảng ngang quá rộng. Có thể tách danh mục nguồn, yêu cầu, ca, lần chạy và bảng liên kết, rồi ghép góc nhìn khi cần. Với quan hệ nhiều–nhiều, giữ một liên kết trên một dòng trong bảng nền thường dễ lọc hơn một ô có chuỗi ID không rõ nghĩa.

### 3.3. Các góc nhìn ngược cần có

Ít nhất nên trả lời được:

- nguồn nào chưa có yêu cầu trong phạm vi;
- yêu cầu nào chưa có căn cứ hợp lệ;
- yêu cầu nào chưa có cách kiểm chứng hoặc chưa đủ khía cạnh;
- ca nào chưa gắn với yêu cầu hoặc đang gắn sai phiên bản;
- lần chạy nào có nhãn đạt nhưng thiếu bằng chứng/chuẩn;
- thiết kế/hành vi nào chưa truy được tới nhu cầu hoặc quyết định hợp lệ.

Một bảng chỉ liệt kê các cặp đã liên kết sẽ không hiện đối tượng đứng một mình. Cần danh mục độc lập của nguồn/yêu cầu/ca và thao tác đối chiếu để thấy cả phần chưa có liên kết.

NASA đưa ví dụ ma trận kiểm chứng với mã yêu cầu và nguồn xác định rõ. Đây là một hình thức trình bày; mức chi tiết cần phù hợp độ phức tạp và cách quản lý của nhóm. Xem [NASA — Requirements Verification Matrix](https://www.nasa.gov/reference/appendix-d-requirements-verification-matrix/).

## 4. Tình huống minh họa: luồng phiếu

### 4.1. Dữ kiện đã được giao

Nguồn tình huống nêu:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để biến tiền thành số nguyên hợp lệ. Chọn cấp khác chỉ định cá nhân, phê duyệt xong hoặc thanh toán.

`FULL` trong ví dụ nghĩa là đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp. Dữ kiện chưa rõ hoặc lỗi nguồn được **đề xuất** giữ để xác minh, chưa chọn cấp; cách xử lý cụ thể cần xác nhận khi áp dụng vì nguồn ban đầu chưa quy định đầy đủ nhánh đó.

### 4.2. Danh mục nguồn giả lập

Các mã dưới đây chỉ gói dữ kiện trong bài, không là tài liệu có thật để mở:

| Mã | Nội dung | Tình trạng trong tình huống học |
|---|---|---|
| `SRC-01@1` | dữ kiện tiền → chứng từ → cấp và yêu cầu đo chờ/sai cấp ở mục 4.1 | nguồn được giao cho bài; vị trí có thể tham chiếu từng ý 1–4 |
| `SRC-02@draft` | đề xuất định nghĩa mốc hàng đợi, bắt đầu xử lý, tập sai cấp và log thiếu | chưa phải quyết định tổ chức; cần chủ sở hữu nghiệp vụ/dữ liệu xác nhận |
| `SRC-03` | chưa có trong danh mục nguồn được cung cấp | nếu một hàng tham chiếu mã này thì cần truy tìm/xác minh, chưa coi là nguồn hợp lệ |

Một mã nguồn không tự chứng minh được phê duyệt. “Có căn cứ trong bài” khác “đã có hiệu lực ở một tổ chức thật”. Nếu chỉ có đề xuất kỹ thuật sinh yêu cầu chi tiết, ghi rõ nguồn suy ra, lý do và người cần xác nhận; không bỏ trống vì nghĩ mọi yêu cầu đều phải có văn bản nghiệp vụ cấp cao riêng.

### 4.3. Danh mục yêu cầu giả lập

Dùng tám yêu cầu để luyện tìm khoảng trống:

| Mã | Nội dung | Tình trạng/phạm vi |
|---|---|---|
| `R-MONEY@1` | tiền nguyên dương được kiểm tra trước các bước chứng từ/cấp | thuộc luồng phiếu được xét |
| `R-DOC@1` | tiền hợp lệ thiếu chứng từ trả bổ sung, chưa chọn cấp/tạo việc duyệt | thuộc luồng; việc không tạo tác vụ là hệ quả cần kiểm tra xuyên luồng |
| `R-LOW@1` | hợp lệ/đủ chứng từ dưới 20000000 chọn trưởng bộ phận | thuộc luồng |
| `R-HIGH@1` | hợp lệ/đủ chứng từ từ 20000000 chọn giám đốc | thuộc luồng |
| `R-WAIT@1` | có phép đo chờ với mốc/tập rõ và báo phần còn mở/chưa rõ phù hợp | yêu cầu đo có căn cứ SRC-01; chi tiết mốc ở SRC-02 còn đề xuất |
| `R-RATE@1` | đo sai cấp lần đầu, giữ mẫu số và log thiếu rõ | yêu cầu đo có căn cứ SRC-01; cách định nghĩa chi tiết cần xác nhận |
| `R-NOTIFY@draft` | gửi việc/thông báo cho giám đốc với mọi phiếu từ 20 triệu dù chứng từ thiếu | đề xuất cần kiểm tra, chưa được chấp nhận; có nguy cơ mâu thuẫn R-DOC |
| `R-DASH@draft` | dashboard có xuất PDF theo lịch hằng ngày | đề xuất bổ sung, chưa xác minh nguồn/nhu cầu |

Không xem R-NOTIFY là hành vi được phép chỉ vì nó có trong bảng. Danh mục có thể chứa draft, rejected hoặc superseded để truy lịch sử; tập yêu cầu được dùng cho phép tính bao phủ phải nói rõ trạng thái và phiên bản nào được tính.
## 5. Bộ dữ liệu truy vết có chủ đích để luyện phát hiện lỗi

### 5.1. Danh mục ca và lần chạy giả lập

Tất cả trạng thái PASS, bản dựng và bằng chứng trong bảng này là **dữ liệu giả lập có chủ đích**, gồm cả ghi nhận không đủ căn cứ. Chúng không là kết quả kiểm tra thật.

| Ca | Nội dung/expected đang ghi trong ca | Lần chạy/bằng chứng đang ghi |
|---|---|---|
| `TC-01@1` | `0/FULL` → sai tiền, cấp rỗng | chưa chạy |
| `TC-02@1` | `20000000/MISSING` → bổ sung, cấp rỗng, không tạo tác vụ duyệt | chưa chạy |
| `TC-03@1` | `19999999/FULL` → trưởng bộ phận | `RUN-03`, B1, nhãn PASS; `EV-03` chỉ có đầu ra hàm chọn cấp, chưa có tác vụ/kênh |
| `TC-04@1` | `20000000/FULL` → **trưởng bộ phận** | `RUN-04`, B1, actual trưởng bộ phận, người ghi nhãn PASS |
| `TC-06@1` | tập giả lập 10 phiếu đủ điều kiện, đủ log, 2 sai cấp → 20% | chưa chạy; chưa có ca mẫu số 0/log thiếu/sửa cấp |
| `TC-07@1` | `20000000/MISSING` → tạo việc cho giám đốc | chưa chạy; đây là expected có vấn đề, không phải chuẩn bài |
| `TC-08@1` | `12000000/FULL` → trưởng bộ phận | chưa gắn yêu cầu, chưa chạy |
| `TC-09@1` | `25000000/FULL` → giám đốc | gắn `R-HIGH@0.9` lưu trữ, `RUN-09` trên B0 có nhãn PASS; chưa có kết luận tái sử dụng cho @1/B1 |

Số thứ tự mã không cần liên tiếp. TC-05 chưa được dùng trong tập này, không có nghĩa bị mất test. Mã duy nhất là định danh, không là phép đếm độ bao phủ.

TC-04 cố tình ghi chuẩn sai tại biên. TC-07 cố tình thể hiện hành vi trái thứ tự chứng từ. TC-08 có thể là ca hữu ích nhưng chưa được nối. TC-09 là ví dụ về mối liên hệ/lần chạy ở phiên bản cũ. Những tình huống này giúp luyện nhìn vượt ô đã điền.

### 5.2. Góc nhìn theo yêu cầu đang có

| Yêu cầu | Nguồn đang tham chiếu | Ca đang tham chiếu | Điểm cần tự kiểm tra |
|---|---|---|---|
| R-MONEY@1 | SRC-01@1, ý 1 | TC-01@1 | một ca 0 đã phủ nghĩa nguyên dương và thứ tự chưa? |
| R-DOC@1 | SRC-01@1, ý 2 | TC-02@1 | có ca chưa đồng nghĩa đã chạy; quan sát tác vụ thế nào? |
| R-LOW@1 | SRC-01@1, ý 3 | TC-03@1 | đầu ra hàm chứng minh được phạm vi nào? |
| R-HIGH@1 | SRC-01@1, ý 3 | TC-04@1; người tổng hợp còn liệt kê TC-09@1 | expected TC-04 đúng không; TC-09 có thật sự gắn @1 và B1 không? |
| R-WAIT@1 | SRC-01@1, ý 4; SRC-02@draft | trống | chi tiết mốc đã xác nhận chưa, còn thiếu cách kiểm chứng gì? |
| R-RATE@1 | SRC-01@1, ý 4; SRC-02@draft | TC-06@1 | ca đủ log có phủ tình huống chưa biết không? |
| R-NOTIFY@draft | trống | TC-07@1 | có test có làm yêu cầu có căn cứ không? |
| R-DASH@draft | SRC-03 | trống | mã nguồn có tồn tại và chứng minh nhu cầu không? |

Một góc nhìn chỉ theo yêu cầu sẽ không tự cho thấy TC-08, vì nó chưa được nối tới yêu cầu nào. Phải đối chiếu với toàn bộ danh mục ca ở mục 5.1. Ngược lại, nếu chỉ bắt đầu từ ca, dễ bỏ qua R-WAIT chưa có ca nào.

### 5.3. Nhiệm vụ trước khi xem hướng dẫn đối chiếu

Dùng dữ liệu mục 4–5, hãy:

1. Phân biệt yêu cầu không có tham chiếu nguồn với yêu cầu có mã nguồn nhưng chưa xác minh được.
2. Tìm yêu cầu chưa có ca, có ca nhưng chưa đủ nghĩa, hoặc có ca dùng chuẩn sai.
3. Tìm ca chưa gắn yêu cầu và ca gắn phiên bản cũ; nêu vì sao không tự xóa chúng.
4. Xác định kết luận nào chưa được phép đưa ra từ các nhãn PASS.
5. Viết việc cần làm, người theo vai trò và bằng chứng cần trước khi đóng từng khoảng trống.
6. Lập góc nhìn ngược từ SRC-01 và từ TC-08/TC-09; ghi giới hạn của nguồn/phiên bản.

Phần dưới là hướng dẫn đọc ma trận; bài tập mở rộng và tự đối chiếu được tách tại mục 12–13. Đừng đổi ô trống thành một ID bất kỳ chỉ để bảng đủ màu.

## 6. Đọc ngược để tìm yêu cầu thiếu nguồn

### 6.1. Thế nào là nguồn đủ để truy?

Nguồn có thể là nhu cầu, quy tắc, hợp đồng, ràng buộc, quyết định hoặc một yêu cầu cấp trên. Điều cần biết là phát biểu nào sinh ra yêu cầu, trong phạm vi và hiệu lực nào, ai có trách nhiệm xác nhận. Chỉ ghi “nghiệp vụ yêu cầu” hoặc tên một người không có ngữ cảnh chưa đủ để kiểm tra lại nội dung.

Một tham chiếu nguồn tốt **đề xuất** gồm:

```text
sourceId + phiên bản + vị trí/phát biểu liên quan
loại nguồn và tình trạng xác nhận/hiệu lực
phạm vi và người sở hữu
quan hệ với phần cụ thể của yêu cầu
```

Yêu cầu suy ra từ thiết kế cũng cần căn cứ: rủi ro, quyết định kỹ thuật, yêu cầu cha và người có trách nhiệm xác nhận. Không kết luận mọi yêu cầu không có câu giống hệt trong tài liệu người dùng là không cần thiết.

### 6.2. Các kiểu thiếu nguồn trong dữ liệu mẫu

- **R-NOTIFY@draft:** chưa có nguồn. Hơn nữa, nội dung tạo việc duyệt cho phiếu thiếu chứng từ có nguy cơ trực tiếp trái R-DOC. Không được dùng test TC-07 làm nguồn nghiệp vụ cho chính hành vi mà nó đang kiểm tra.
- **R-DASH@draft:** có chuỗi `SRC-03`, nhưng danh mục không có nguồn đó. Đây là tham chiếu chưa giải được, không phải đã có nguồn hợp lệ.
- **R-WAIT/R-RATE:** mục tiêu đo có căn cứ từ SRC-01. Cách định nghĩa chi tiết ở SRC-02 còn draft, nên cần làm rõ/xác nhận các phần đó, không tự gọi toàn bộ nội dung chi tiết đã được phê duyệt.

Hướng xử lý không mặc định giống nhau. Với R-DASH, tìm tài liệu/quyết định thực, hỏi nhu cầu và người quyết định; có thể xác nhận, sửa phạm vi, hoãn hoặc loại theo quyền. Với R-NOTIFY, cần xử lý mâu thuẫn và chưa đưa hành vi trái điều kiện vào sử dụng. Giữ lịch sử đề xuất và lý do kết luận, không xóa để báo cáo ít lỗi hơn.

### 6.3. Nguồn có nhưng nội dung không được chuyển đủ

Bắt đầu từ từng ý của SRC-01:

| Ý nguồn | Yêu cầu đích | Câu hỏi về sự đầy đủ |
|---|---|---|
| 1. tiền nguyên dương trước | R-MONEY | hợp đồng, tiền lẻ/thiếu và thứ tự có được làm rõ/kiểm tra không? |
| 2. thiếu chứng từ bổ sung trước cấp | R-DOC | có giữ chưa chọn cấp và không tạo tác vụ trái hành vi không? |
| 3. dưới/từ 20 triệu khi đủ điều kiện | R-LOW, R-HIGH | có đúng biên và điều kiện tiền/chứng từ không? |
| 4. đo chờ và sai cấp | R-WAIT, R-RATE | có hai phép đo riêng, mốc/tập rõ và dữ liệu đủ không? |

Một nguồn có hai nghĩa vụ có thể cần hai yêu cầu; nối nguồn tới một yêu cầu chung không bảo đảm cả hai đã được phân tích. Một yêu cầu cũng có thể có nhiều nguồn. Quan hệ nhiều–nhiều là bình thường; cần giữ nghĩa thay vì ép mỗi hàng chỉ một nguồn/một test.

Nếu một ý nguồn không có yêu cầu tương ứng, đó là khoảng trống chiều xuôi. Nếu có yêu cầu nhưng nó bỏ điều kiện, đó là liên kết không đầy đủ về nghĩa, ngay cả khi mã hợp lệ.

## 7. Đọc xuôi để tìm thiếu kiểm thử và thiếu bằng chứng

### 7.1. Không có ca và ca chưa đủ là hai loại vấn đề

- **R-WAIT:** chưa có ca hoặc phương pháp kiểm chứng trong ma trận; cần xác nhận định nghĩa rồi thiết kế cách kiểm tra mốc, phép tính và trạng thái mở/chưa rõ.
- **R-MONEY:** TC-01 kiểm tra 0. Nó chưa tự chứng minh số âm, phần lẻ, thiếu giá trị, kiểu hợp đồng hoặc ưu tiên tiền trước chứng từ. Cần ca có chủ đích cho các nghĩa vụ chưa được chứng minh.
- **R-RATE:** TC-06 là ví dụ có đủ log và mẫu số khác 0. Cần xem log thiếu, mẫu số 0, sửa cấp, trạng thái chưa rõ và phân biệt lỗi tiếp nhận nếu nằm trong định nghĩa được xác nhận.
- **R-DOC:** có ca phù hợp để bắt đầu nhưng chưa chạy. Cần quan sát cả cấp và tác vụ, gồm thời điểm/điều kiện đủ để kết luận trong cơ chế thực thi.

Không cần vét mọi giá trị của số tiền mới gọi là có kiểm chứng. Cần chọn phân lớp, biên, tổ hợp, trạng thái và tầng thực thi theo nghĩa vụ/rủi ro/hợp đồng. Ghi phần đã phủ và phần chưa rõ, tránh một ô “covered” gom mọi điều.

### 7.2. Ca có expected sai không chứng minh yêu cầu đúng

TC-04 ở đúng 20000000/FULL phải kỳ vọng giám đốc theo SRC-01/R-HIGH. Nó đang ghi trưởng bộ phận nên nhãn PASS chỉ cho biết actual khớp một expected sai. Cần:

1. Giữ bản ghi lần chạy cũ và ghi nhận vấn đề chuẩn.
2. Sửa ca theo nguồn có căn cứ, tăng phiên bản nếu quy trình dùng phiên bản ca.
3. Xác minh phần thực thi và phạm vi có thể sai, không chỉ sửa màu trong ma trận.
4. Chạy lại đúng ca trên bản phù hợp, giữ actual/bằng chứng mới.
5. Xem các ca/điều kiện biên liên quan và ảnh hưởng của kết quả sai đã tạo.

Không gọi nhãn xanh cũ là bằng chứng đạt của R-HIGH@1. TC-07 cũng không hợp thức hóa R-NOTIFY: hành vi tạo việc duyệt khi thiếu chứng từ trái điều kiện bắt buộc.

### 7.3. Ca đúng nhưng bằng chứng chỉ ở một tầng

EV-03 là đầu ra hàm chọn cấp nên có thể hỗ trợ kết luận về hàm với đúng dữ kiện/phạm vi đã ghi. Chưa tự chứng minh biểu mẫu/API, nguồn `FULL`, ánh xạ người nhận, tác vụ hoặc log toàn luồng.

Ma trận cần thể hiện phương pháp và phạm vi: ca đơn vị, tích hợp, xuyên luồng, kiểm tra dữ liệu hay quan sát vận hành. Một yêu cầu có thể cần nhiều tầng bằng chứng; không phải mọi tầng đều lặp lại toàn bộ cùng ca, nhưng kết luận phải tương xứng với điều đã quan sát.

Nếu có tác vụ bất đồng bộ, “không thấy ngay” chưa chứng minh không tạo tác vụ. Cần khóa hồ sơ/lần tiếp nhận, nơi quan sát và điều kiện/thời hạn đối soát theo hợp đồng. Bài không đặt một số giây chung. Lỗi công cụ/lần chạy bị chặn không tự thành nghiệp vụ chặn đúng.

### 7.4. Kiểm tra từ ca ngược về yêu cầu

TC-08 có expected phù hợp một ví dụ của R-LOW, nhưng chưa có liên kết. Hỏi nó có thuộc phạm vi/phiên bản đang xét không, có trùng mục tiêu hay bổ sung giá trị không; nếu hợp lệ thì nối và mô tả khía cạnh. Không xóa tự động một test không có liên kết vì nó có thể chỉ đang thiếu dữ liệu truy vết hoặc đang kiểm tra yêu cầu bị bỏ sót.

TC-09 đang gắn R-HIGH@0.9 và chạy B0. Muốn sử dụng cho @1/B1, cần đối chiếu thay đổi yêu cầu/ca/thực thi/dữ liệu và kết luận khả năng tái sử dụng theo quy trình. Có thể cần cập nhật/chạy lại; không tự đổi nhãn phiên bản trên bằng chứng cũ. Thậm chí khi expected giống nhau, bằng chứng vẫn cần phạm vi và căn cứ sử dụng rõ.

Một test không gắn yêu cầu nghiệp vụ có thể là test chất lượng/kỹ thuật. Nếu cần, nối tới yêu cầu chất lượng hoặc quyết định/rủi ro thích hợp thay vì gắn bừa R-MONEY. Cần có lý do và mức truy vết phù hợp, không ép mọi test đơn vị phải có một nguồn người dùng riêng.

## 8. Từ phát hiện tới hành động có người nhận

Một danh sách khoảng trống **đề xuất**:

| Phát hiện | Người/góc nhìn cần tham gia | Hành động và bằng chứng đóng việc |
|---|---|---|
| thiếu/không giải được nguồn | BA, người sở hữu nhu cầu/quy tắc và người quyết định phạm vi | xác minh nguồn/hiệu lực; chấp nhận/sửa/hoãn/loại có lý do; cập nhật liên kết |
| nguồn draft cho chi tiết | nghiệp vụ, dữ liệu/vận hành và người xây/kiểm tra | xác nhận nghĩa/mốc/hợp đồng; ca và log thể hiện đúng định nghĩa |
| yêu cầu thiếu ca | QA, BA, người xây và chủ sở hữu | phương pháp/ca có chuẩn, khía cạnh và quan sát phù hợp; sau đó thực hiện theo kế hoạch |
| ca expected sai | BA/nghiệp vụ, QA, người xây | chuẩn sửa có nguồn, giữ lịch sử, kiểm tra thực thi/phần ảnh hưởng và chạy lại |
| ca/runs sai phiên bản | người quản lý phiên bản, QA, người xây | đối chiếu thay đổi và kết luận dùng lại/cập nhật/chạy lại có căn cứ |
| liên kết tồn tại nhưng không đủ nghĩa | các bên hiểu nguồn/yêu cầu/ca | sửa quan hệ/phạm vi, thêm yêu cầu hoặc ca còn thiếu |
| thiếu bằng chứng | người thực hiện, vận hành/dữ liệu nếu cần | bổ sung nguồn đối soát hoặc chạy lại; không tự điền kết quả |

BA giúp giữ mạch nguồn–yêu cầu–quyết định và ảnh hưởng. QA không tự tạo nguồn nghiệp vụ; người xây không tự xác nhận chính sách bằng code hiện tại. Quyền quyết định áp dụng/phát hành phải có căn cứ riêng. Không phải mọi ô trống đòi một buổi phê duyệt lớn; xử lý trong quyền đã được giao, với bằng chứng đủ cho mức thay đổi.

Trạng thái đóng việc nên nói rõ “đã sửa liên kết”, “đã thiết kế ca”, “đã thực hiện đạt trong phạm vi X” hoặc “đã loại khỏi phạm vi có quyết định”. Không gộp thành một từ Done khiến người sau tưởng mọi yêu cầu đã được kiểm chứng.
## 9. Báo cáo bao phủ mà không gọi ô đã điền là đạt

### 9.1. Chốt tập đo trước khi tính

Trong ví dụ, tập mục tiêu là sáu yêu cầu R-MONEY, R-DOC, R-LOW, R-HIGH, R-WAIT, R-RATE ở phiên bản @1. Hai draft R-NOTIFY/R-DASH được theo dõi riêng, không tự đưa vào tập yêu cầu được chấp nhận rồi làm mẫu số biến động.

Cần ghi phạm vi kênh, phiên bản và mức kiểm chứng đang xét. Không dùng cùng một từ “coverage” cho tỷ lệ có ID, tỷ lệ ca đủ nghĩa và tỷ lệ đã đạt bằng chứng.

Các phép tính cấu trúc **trên dữ liệu giả lập**:

- Sáu trong sáu yêu cầu có ít nhất một tham chiếu SRC-01 đúng mục tiêu cấp cao: `6/6 = 100%`. Điều này chưa chứng minh mọi chi tiết từ SRC-02@draft đã được xác nhận.
- Năm trong sáu yêu cầu có ít nhất một ID ca đang ghi: `5/6 ≈ 83.33%`; R-WAIT trống. Đây chỉ là tỷ lệ ô có tham chiếu, chưa lọc TC-04 sai expected hoặc TC-09 sai phiên bản.
- Không đủ dữ liệu để báo tỷ lệ sáu yêu cầu đã được kiểm chứng toàn luồng. Nhãn PASS của RUN-03 chỉ có đầu ra hàm; RUN-04 dùng chuẩn sai; RUN-09 thuộc B0/phiên bản cũ.

Nếu một tổ chức dùng phép đo khác như “có ca đã được rà soát về nghĩa”, cần tiêu chí và dữ liệu riêng. Không đổi tên `83.33%` thành “đã test đạt 83.33%”. Khi mẫu số bằng 0, ghi không có đối tượng phù hợp để đo, không tự báo đạt 100%.

### 9.2. Tỷ lệ cao không xóa lỗi bắt buộc

Một ca đúng 20 triệu bị định tuyến sai không được bù bởi nhiều ca khác đạt. Bao phủ là cách nhìn khoảng trống, chưa là quyết định chấp nhận vi phạm. Những điều kiện tiền/chứng từ/cấp áp dụng cho phần dùng thật phải được giữ.

Tương tự, một nguồn hợp lệ không làm yêu cầu đúng mọi chi tiết. Một test liên kết đúng yêu cầu nhưng không quan sát tác vụ chưa chứng minh toàn luồng. Báo cáo nên giữ số chưa rõ, các rủi ro trọng yếu và hành động, thay vì chỉ một phần trăm màu xanh.

### 9.3. Dữ liệu đo nghiệp vụ cũng cần truy vết

Với R-WAIT, SRC-02 đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi cấp duyệt ở sau tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Nếu cần đo chờ tiếp nhận/bổ sung, đặt chỉ số riêng có mốc rõ. Chi tiết này cần chủ sở hữu xác nhận và liên kết tới hợp đồng/sự kiện/ca.

Bộ ca đo **đề xuất** có thể dùng ví dụ độc lập, cùng ngày/múi giờ:

| Ca | Dữ kiện | Expected đề xuất |
|---|---|---|
| W1 | vào hàng đợi 08:00, bắt đầu 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, được xác nhận còn chờ tại 11:00 | tuổi mở 170 phút, chờ đã kết thúc chưa có |
| W3 | thiếu mốc bắt đầu và trạng thái chưa rõ | chưa kết luận, cần xác minh |

Không lấy W2 bằng 0 hoặc trộn 170 với 30 như cùng loại chỉ số. Cần truy từ định nghĩa mốc tới sự kiện/log thật và dữ liệu báo cáo. Có bảng tính đúng trên dữ liệu giả không chứng minh hệ thống giữ đúng mốc.

Với R-RATE, định nghĩa **đề xuất** là số phiếu hợp lệ/đủ chứng từ chọn sai cấp lần đầu chia cho số phiếu hợp lệ/đủ chứng từ đã định tuyến lần đầu. Sửa sau không xóa lần đầu; vi phạm tiếp nhận của phiếu sai tiền/thiếu chứng từ báo riêng.

Ví dụ độc lập **hoàn toàn giả lập** có 40 phiếu đủ điều kiện: 38 có log cấp lần đầu, trong đó 1 sai và 37 đúng; 2 thiếu log. Expected của ca tính báo cáo cần phân biệt:

```text
Sai cấp quan sát được: 1/38 × 100% ≈ 2.63%
Bao phủ log: 38/40 × 100% = 95%
Tỷ lệ sai cấp toàn 40: chưa xác định từ dữ liệu này
```

95% ở đây là kết quả phép tính, không phải ngưỡng chấp nhận. Không dùng `1/40` như hai phiếu thiếu log đều đúng. Liên kết đúng R-RATE với một ca có log thiếu giúp phát hiện giả định sai về mẫu số mà TC-06 chưa kiểm tra.

Các phép đo này kiểm chứng cách diễn giải dữ liệu; muốn kết luận giảm chờ/sai cấp sau thay đổi còn cần đường cơ sở/đối chứng phù hợp, định nghĩa nhất quán và xem lưu lượng, nhân sự, cơ cấu phiếu, hỗ trợ cùng yếu tố khác.

## 10. Duy trì truy vết khi yêu cầu hoặc bằng chứng thay đổi

### 10.1. Truy ảnh hưởng theo quan hệ, rồi xác nhận bằng hiểu biết nghiệp vụ

Ví dụ giả lập phát hiện nguồn trường `hasAttachment` chỉ có nghĩa có tệp, trong khi mô hình đang dùng như FULL. Đây không phải đề nghị đổi ngưỡng 20 triệu; nó ảnh hưởng điều kiện chứng từ và mọi kết quả dựa trên giả định đủ.

Bắt đầu từ nguồn/hợp đồng đó, lần theo:

1. Yêu cầu nào dùng nghĩa đủ/thiếu/chưa rõ: R-DOC và điều kiện của R-LOW/R-HIGH.
2. Mô hình/BPMN/DMN hoặc adapter nào ánh xạ trạng thái.
3. Ca nào cần dữ liệu có tệp nhưng chưa xác minh, thiếu tài liệu hoặc lỗi nguồn.
4. Tác vụ, thông báo, người nhận và log nào có thể phát sinh sai.
5. R-WAIT/R-RATE có dùng tập đủ điều kiện từ nguồn này không.
6. Phiên bản, kênh, thời kỳ và hồ sơ nào cần đối soát.

Ma trận là điểm bắt đầu. Nếu nó đang thiếu liên kết, phần không hiện ra vẫn có thể bị ảnh hưởng. Cần trao đổi với nghiệp vụ/kỹ thuật/QA/vận hành và đối chiếu thực thi để tìm liên quan bị bỏ sót, rồi cập nhật.

### 10.2. Phiên bản hóa và hiệu lực

Một liên kết nên biết đang nói tới yêu cầu nào ở phiên bản nào. Baseline là tập tham chiếu dùng cho một quyết định/phạm vi cụ thể, không tự có nghĩa các yêu cầu đã thực hiện đạt.

Khi thay đổi được cho phép:

- giữ phiên bản/hiệu lực cũ và lý do, không viết đè bằng chứng lịch sử;
- cập nhật yêu cầu, mô hình, ca, dữ liệu và liên kết bị ảnh hưởng;
- xác định bằng chứng nào dùng lại được, bằng chứng nào cần bổ sung/chạy lại;
- ghi phiên bản/bản dựng/môi trường của lần thực hiện mới;
- xác nhận cách áp dụng cho hồ sơ đang mở và trách nhiệm chuyển tiếp khi cần.

Không đổi nhãn RUN-09 từ B0 thành B1 chỉ để lấp ô. Không tự áp phiên bản mới nhất cho mọi hồ sơ; thời điểm nghiệp vụ và quy tắc chuyển tiếp cần quyết định có căn cứ. Trong bài, ngưỡng 20 triệu không đổi; nếu có chính sách mới thì là thay đổi riêng, không tự phát sinh từ việc cập nhật ma trận.

### 10.3. Làm mới trạng thái bằng chứng, không xóa lịch sử

Một lần chạy cũ có thể là dữ liệu hữu ích ngay cả khi chưa chứng minh bản mới. Giữ nó cùng trạng thái “cần đánh giá lại”, “chỉ áp dụng bản cũ” hoặc quyết định dùng lại có căn cứ. Nếu phát hiện expected sai, giữ sự kiện và sửa ca; không làm như nhãn PASS đó chưa từng tồn tại.

Nếu lỗi đã tạo tác vụ, sửa yêu cầu/ca/mã chưa tự thu hồi tác động. Cần đối soát hồ sơ và xử lý theo người có trách nhiệm/quyền. Quay lại cấu hình cũng không tự khôi phục dữ liệu hoặc thông báo đã gửi.

### 10.4. Nhịp cập nhật và trách nhiệm

Có thể cập nhật truy vết ngay khi thêm/sửa nguồn, yêu cầu, ca, lần chạy hoặc kết luận. Chọn điểm rà soát phù hợp trước quyết định quan trọng và sau thay đổi liên quan; không đợi gần nghiệm thu mới nối một lượng lớn ID theo trí nhớ.

Phân công **đề xuất**:

| Phần | Người/góc nhìn thường cần |
|---|---|
| nguồn, nghĩa yêu cầu và quyết định phạm vi | BA, chủ sở hữu nghiệp vụ/sản phẩm |
| mô hình, thiết kế, thực thi và phiên bản | người xây/kiến trúc/tích hợp theo phạm vi |
| ca, khía cạnh phủ, actual và bằng chứng | QA/người thực hiện kiểm chứng |
| dữ liệu, mốc, tác vụ, hồ sơ đang mở | vận hành/dữ liệu/bên nguồn |
| lựa chọn áp dụng/phát hành | người được giao quyền tương ứng |

Một người có thể giữ nhiều vai trò. Công cụ có thể hỗ trợ kiểm tra mã tồn tại, trạng thái và phiên bản nhưng chưa thay người đánh giá quan hệ có nghĩa. Một liên kết được tự động tạo từ từ khóa vẫn cần xác minh trước dùng làm căn cứ.

## 11. Áp dụng nguyên tắc vào các ca độc lập

Các ca sau độc lập với nhau và với ma trận phiếu. Các mã yêu cầu/ca bổ sung là giả lập. Chỉ thu phần dữ kiện liên quan đến truy vết; không ghép hai phương án CRM với ba hồ sơ nhà cung cấp.

### 11.1. Hoàn tiền: truy từ quy tắc gửi lại tới tác động tiền

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`; yêu cầu thứ hai gửi trùng. Kết quả mong đợi là đã hoàn `500000`, còn `400000`, không tạo lần hoàn thứ ba.

Một chuỗi liên kết đề xuất:

```text
Nguồn: cùng ý định gửi lại không ghi tiền lần hai
→ yêu cầu nhận diện cùng yêu cầu/kết quả
→ cơ chế lưu/tra kết quả theo khóa được xác nhận
→ ca gửi lại lần hoàn 200000
→ bằng chứng cùng giao dịch, chỉ một lần ghi tiền cho yêu cầu đó
```

Có ca kiểm tra số dư hiển thị 400000 chưa tự chứng minh tiền không ghi trùng ở nguồn khác. Cần liên kết tới nguồn đối soát thực. Cùng số tiền chưa đủ nhận diện trùng; khóa/ý nghĩa/trạng thái chưa rõ là câu hỏi cần giải trước sử dụng. Ví dụ không thực hiện hoàn tiền thật.

### 11.2. Fit-Gap: hai CRM và bằng chứng cho từng nhận định

So sánh **hai phương án CRM**, đặt tên giả lập CRM-A và CRM-B. Với cùng tập nhu cầu, mỗi nhận định fit/gap nên truy được tới nhu cầu/tiêu chí, phương án/phiên bản, phương pháp và bằng chứng.

Nếu bảng ghi “đáp ứng” nhưng chỉ trỏ tới trang giới thiệu chung, chưa đủ chứng minh hành trình/điều kiện cụ thể. Từ một demo, lần ngược xem nó chứng minh nhu cầu nào và phần nào chưa có. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một hành trình chưa chứng minh toàn bộ CRM.

### 11.3. Nhà cung cấp: lọc điều kiện trước điểm

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Ma trận nên nối điều kiện → hồ sơ/bằng chứng → kết luận đủ/chưa đủ tại lần xét → tập được chấm → điểm nếu đủ. NCC-2 không được đưa vào tập chấm để giá hoặc điểm khác bù. Có mã tài liệu không có nghĩa tài liệu đã được xác minh phù hợp/hiệu lực.

Bài chưa cung cấp điểm/trọng số nên chưa xếp NCC-1/NCC-3. Nếu cho phép bổ sung/xét lại, giữ lịch sử và nguồn quyết định; không tự coi chưa chứng minh một lần là mãi mãi không thể đáp ứng.

### 11.4. API giao hàng: truy từ hợp đồng tới tập sự kiện và trạng thái

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Bổ sung giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`; đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Truy vết cần nối hợp đồng/ngữ nghĩa/thứ tự nguồn → yêu cầu nhận diện/áp dụng/đối soát → ca chuỗi → lịch sử nhận và tác động trạng thái.

Không suy thứ tự nghiệp vụ từ tên mã hoặc thứ tự mạng. Không tự cập nhật lùi vì E2 nhận sau E3. Cùng khóa khác nội dung là xung đột theo hợp đồng. Chưa thấy E2 ngay sau E3 chưa đủ gọi mất: cần tập kỳ vọng từ nguồn và thời hạn đối soát đã thỏa thuận. Sau chuỗi, E2 đã đến; mã sự kiện rỗng trong một bản nhận là lỗi dữ liệu khác với sự kiện không đến.

Ma trận đầy liên kết nhưng thiếu hợp đồng kỳ vọng/thứ tự hoặc bằng chứng tác động không lặp vẫn chưa đủ. Thử một vận đơn không chứng minh mọi nguồn/kênh.
## 12. Bài tập thực hành

Làm các bài này trước khi xem mục 13. Dùng đúng danh mục nguồn, tám yêu cầu và ca ở mục 4–5; các mã chỉ là dữ liệu học tập. Không cần mở thêm tài liệu giả lập hoặc tự tạo kết quả chạy.

### Bài 1 — Tìm yêu cầu thiếu nguồn và nguồn chưa đủ nghĩa

Lập danh sách cho R-NOTIFY, R-DASH, R-WAIT và R-RATE gồm:

- loại khoảng trống hoặc mâu thuẫn;
- điều đã biết, điều chưa rõ và giới hạn của nguồn đang tham chiếu;
- người theo vai trò cần làm rõ;
- hành động có thể đóng khoảng trống và bằng chứng cần;
- trạng thái phù hợp trong lúc chưa giải quyết.

Giải thích vì sao không tự xóa mọi yêu cầu thiếu nguồn và không dùng TC-07 làm nguồn chứng minh R-NOTIFY hợp lệ. Nêu cách xử lý một yêu cầu chi tiết được suy ra từ thiết kế nhưng chưa có câu tương ứng trong tài liệu người dùng.

### Bài 2 — Đọc cả hai chiều

Từ SRC-01, lập các nhánh tới sáu yêu cầu thuộc mục tiêu, rồi tới ca đang có. Đánh dấu nơi thiếu, chưa đủ nghĩa hoặc chưa có bằng chứng.

Sau đó bắt đầu từ TC-08 và TC-09:

1. Truy ngược xem đang có/thiếu liên kết nào.
2. Nêu bằng chứng cần để nối hoặc dùng lại phù hợp.
3. Giải thích vì sao góc nhìn chỉ theo yêu cầu không tự phát hiện được TC-08.
4. Nêu một loại test kỹ thuật có thể không cần nguồn người dùng riêng và cách giữ căn cứ phù hợp thay vì gắn bừa.

### Bài 3 — Thiết kế ca để lấp đúng nghĩa vụ

Với R-MONEY, R-DOC, R-HIGH, R-WAIT và R-RATE, viết ca hoặc phương pháp kiểm chứng cho khoảng trống quan trọng. Mỗi mục cần:

```text
requirementId@version
khía cạnh cần kiểm chứng
bối cảnh/dữ liệu
expected và nguồn chuẩn
hành động/trạng thái không được có nếu liên quan
bằng chứng/lớp kiểm tra
phần chưa rõ cần xác nhận
```

Phải có ca tiền lẻ, tiền âm kèm thiếu chứng từ, đúng 20 triệu, chứng từ thiếu và phép đo có log thiếu. Nêu vì sao một test hàm chọn cấp không tự chứng minh mọi kênh/tác vụ.

### Bài 4 — Xử lý nhãn PASS có vấn đề

Dữ liệu giả lập giữ nguyên:

- TC-03/RUN-03 PASS trên B1 nhưng EV-03 chỉ có đầu ra hàm.
- TC-04/RUN-04 PASS trên B1 vì expected và actual đều là trưởng bộ phận cho 20000000/FULL.
- TC-09/RUN-09 PASS trên B0, gắn R-HIGH@0.9.

Với từng trường hợp, viết kết luận có thể đưa ra, kết luận chưa được phép và bước tiếp theo. Giải thích cách giữ lịch sử khi sửa ca và vì sao không đổi nhãn B0 thành B1 hoặc chép actual làm expected.

### Bài 5 — Tính và diễn giải độ bao phủ

Tập mục tiêu gồm sáu yêu cầu @1; hai draft theo dõi riêng. Cả sáu có tham chiếu SRC-01 phù hợp mục tiêu cấp cao. Năm yêu cầu có ít nhất một ID ca, chỉ R-WAIT trống. Không có dữ liệu bổ sung ngoài bảng mục 5.

Hãy:

1. Tính tỷ lệ có tham chiếu nguồn và tỷ lệ có tham chiếu ca.
2. Viết tên và mẫu số chính xác cho từng tỷ lệ.
3. Giải thích vì sao không gọi chúng là tỷ lệ yêu cầu đã kiểm chứng đạt hoặc đã đủ chi tiết xác nhận.
4. Nêu điều kiện để báo một tỷ lệ “đạt trong phạm vi X” và cách xử lý mẫu số 0.

Một phép đo nghiệp vụ độc lập giả lập có 40 phiếu đủ điều kiện, 38 đủ log cấp lần đầu, 1 sai/37 đúng, 2 thiếu log. Tính sai cấp quan sát được và bao phủ log; nêu tỷ lệ toàn 40 đã biết hay chưa. Không dùng 95% từ phép tính làm ngưỡng chấp nhận mặc định.

### Bài 6 — Truy ảnh hưởng và giao việc

Giả lập nguồn `hasAttachment` chỉ nghĩa có tệp, nhưng adapter đã dùng như FULL. Chưa có tên người giữ vai trò hoặc mốc triển khai thật.

Hãy đề xuất đường truy từ hợp đồng/nguồn tới yêu cầu, mô hình, ca, tác vụ, mốc chờ và tập sai cấp. Viết danh sách hành động có vai trò nhận, bằng chứng và điều kiện xem lại. Nêu cách kiểm tra những phần có thể bị ảnh hưởng nhưng đang thiếu liên kết.

Nếu đã có tác vụ tạo sai, giải thích vì sao cập nhật ma trận hoặc quay lại mã chưa đủ. Không tự chỉ thị xóa dữ liệu/giao dịch hay đưa vào sử dụng phần chưa rõ nghĩa.

### Bài 7 — Chuyển nguyên tắc sang các ca độc lập

| Ca | Dữ kiện | Nhiệm vụ truy vết |
|---|---|---|
| Hoàn tiền | đơn 900000; hoàn 300000, 200000; yêu cầu thứ hai gửi trùng | nối quy tắc không hoàn thêm với ca replay và bằng chứng giao dịch/số dư |
| Fit-Gap | hai CRM, chưa có kết quả đáp ứng/chi phí | nối nhu cầu–tiêu chí–nhận định fit/gap–bằng chứng, nêu phần chưa thể kết luận |
| Nhà cung cấp | ba hồ sơ riêng, giả lập hai đã chứng minh đủ và một chưa chứng minh | nối điều kiện–bằng chứng–kết luận đủ–tập chấm; tìm điểm không thể bù |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | nối hợp đồng/ngữ nghĩa–yêu cầu–ca chuỗi–lịch sử nhận/tác động; phân biệt muộn/trùng/thiếu |

Với mỗi ca, nêu một liên kết có thể tồn tại nhưng chưa đủ chứng minh và việc cần làm tiếp. Không gộp hai phương án CRM vào ba hồ sơ nhà cung cấp.

## 13. Tự đối chiếu

### Bài 1

| Yêu cầu | Tự đối chiếu |
|---|---|
| R-NOTIFY@draft | chưa có nguồn và có nguy cơ mâu thuẫn R-DOC vì tạo việc duyệt cho phiếu thiếu chứng từ. Cần nghiệp vụ/BA/người quyết định phạm vi làm rõ; chưa đưa hành vi trái điều kiện vào sử dụng. TC-07 đang kiểm tra chính hành vi đề xuất nên không tự là nguồn hợp lệ. |
| R-DASH@draft | SRC-03 chưa giải được từ danh mục, khác với một nguồn đã có và hợp lệ. Cần tìm nguồn/nhu cầu, người sở hữu và phạm vi; xác nhận/sửa/hoãn/loại có lý do. Không tự điền SRC-01 vì nó yêu cầu đo chứ chưa yêu cầu PDF hằng ngày. |
| R-WAIT@1 | có nguồn cho mục tiêu đo chờ; chi tiết mốc/tập ở SRC-02 còn draft và chưa có ca. Cần nghiệp vụ/dữ liệu/vận hành xác nhận nghĩa rồi QA/người xây thiết kế/kiểm tra log, phép tính và trạng thái. |
| R-RATE@1 | có nguồn cho mục tiêu đo sai cấp; định nghĩa lần đầu/mẫu số/log thiếu cần xác nhận. TC-06 mới là trường hợp đủ log, chưa tự phủ thiếu dữ liệu hoặc sửa cấp. |

Không tự xóa mọi yêu cầu thiếu nguồn: có thể thiếu liên kết, nguồn chưa nhập, yêu cầu suy ra cần xác nhận hoặc nhu cầu ngoài phạm vi cần quyết định. Giữ lịch sử và trạng thái, phân loại trước. Yêu cầu suy ra từ thiết kế cần lý do, nguồn cha/rủi ro/quyết định và người xác nhận tương ứng; không giả mạo một câu nguồn nghiệp vụ.

### Bài 2

SRC-01 ý 1 → R-MONEY → TC-01; ý 2 → R-DOC → TC-02; ý 3 → R-LOW/R-HIGH → TC-03/TC-04; ý 4 → R-WAIT/R-RATE → chưa có ca/TC-06. TC-09 không tự thêm bằng chứng @1 vì đang gắn @0.9/B0. Các nhánh cần được đọc về nghĩa, không chỉ tồn tại.

TC-08 chưa có liên kết, có thể phục vụ ví dụ 12000000/FULL của R-LOW nếu đúng phạm vi/phiên bản. Cần xác nhận và nối, xem có bổ sung giá trị hay trùng mục tiêu; chưa có lý do xóa. Góc nhìn chỉ theo yêu cầu sẽ chỉ hiện các ca đã gắn, nên phải đối chiếu danh mục ca để thấy ca đứng riêng.

TC-09 có liên kết ở phiên bản lưu trữ. Cần so khác biệt yêu cầu/ca/thực thi/dữ liệu và quyết định dùng lại/cập nhật/chạy lại; không sửa nhãn lịch sử. Test kỹ thuật có thể nối tới yêu cầu chất lượng, thiết kế hoặc rủi ro phù hợp thay vì buộc có một nhu cầu người dùng riêng hoặc nối bừa R-MONEY.

### Bài 3

Các ví dụ lấp khoảng trống có thể gồm:

| Yêu cầu/khía cạnh | Ca/expected có căn cứ hoặc đề xuất |
|---|---|
| R-MONEY: nguyên dương | 12500000.50/FULL → tiền không nguyên đồng, chưa cấp, không làm tròn; 0/âm/thiếu theo hợp đồng bổ sung phần tương ứng |
| R-MONEY: trước chứng từ | -100/MISSING → sai tiền trước, chưa cấp; quan sát mã kết quả/dấu vết/tác động đủ phân biệt trình tự theo đặc tả |
| R-DOC | 20000000/MISSING → bổ sung, cấp rỗng, không tạo việc duyệt; quan sát tác vụ theo khóa và điều kiện hoàn tất phù hợp |
| R-HIGH: đúng biên | 20000000/FULL → giám đốc; 20000001/FULL → giám đốc, đối chiếu ca ngay dưới biên của R-LOW |
| R-WAIT | mốc 08:00→08:30 cho chờ 30 phút; vào 08:10 còn mở đã xác nhận tại 11:00 cho tuổi mở 170, chưa có chờ kết thúc; cần xác nhận định nghĩa và nguồn mốc |
| R-RATE | 38 đủ log trong 40 đủ điều kiện, 1 sai → quan sát 1/38, bao phủ 38/40; toàn 40 chưa rõ; thêm mẫu số 0/sửa cấp/vi phạm tiếp nhận theo định nghĩa được xác nhận |

Nguồn chuẩn tiền/chứng từ/ngưỡng là SRC-01. Chi tiết đo, hợp đồng và trạng thái chưa rõ từ SRC-02 phải được xác nhận trước coi là chuẩn tổ chức. Khi có lỗi nguồn hoặc UNKNOWN, không tự chọn cấp; cách giữ/xác minh cần nguồn quyết định.

Bằng chứng có thể gồm phản hồi, log nguồn/dữ kiện, tác vụ và mốc đối soát. Test hàm chọn cấp chỉ chứng minh phần logic trong điều kiện kiểm tra; chưa chứng minh dữ kiện tới đúng, adapter không đổi nghĩa, mọi kênh gọi đúng thứ tự hoặc tác vụ/nhân sự được giao đúng.

### Bài 4

- RUN-03 hỗ trợ kết luận đầu ra hàm cho ca đã ghi nếu dữ kiện/bằng chứng hợp lệ. Chưa được gọi là toàn luồng đạt; cần các bằng chứng tích hợp/tác vụ/kênh theo phạm vi kết luận.
- RUN-04 có nhãn PASS dựa trên expected sai tại biên. Nó không chứng minh R-HIGH@1 đạt. Giữ bản cũ, sửa ca theo chuẩn giám đốc, đánh giá thực thi/phần ảnh hưởng và chạy lại đúng ca cùng ca liên quan.
- RUN-09 thuộc B0/R-HIGH@0.9, chưa tự chứng minh B1/@1. Cần đánh giá thay đổi và căn cứ tái sử dụng hoặc chạy lại; không đổi nhãn bằng chứng cũ.

Actual mô tả thực tế quan sát, không trở thành chuẩn vì chương trình làm vậy. Khi sửa expected, ghi nguồn/quyết định/phiên bản và giữ lịch sử. Chỉ đổi màu trong ma trận chưa xử lý kết quả sai/tác vụ đã tạo.

### Bài 5

Tỷ lệ có tham chiếu nguồn mục tiêu cấp cao là `6/6 = 100%`. Tỷ lệ có ít nhất một ID ca là `5/6 ≈ 83.33%`. Mẫu số là sáu yêu cầu @1 thuộc tập mục tiêu, không gồm hai draft. Những tên gọi này giữ đúng điều đã đếm.

Các tỷ lệ chưa loại expected sai, liên kết phiên bản cũ, phần chi tiết draft, ca chưa đủ nghĩa hoặc chưa chạy. Không đủ dữ liệu báo tỷ lệ đạt toàn luồng. Muốn báo “đạt trong phạm vi X”, cần chốt tập nghĩa vụ/phạm vi, chuẩn, lớp bằng chứng, phiên bản và dữ liệu kết quả đủ để đối chiếu, cùng phần chưa rõ/ngoại lệ được nêu chính xác. Mẫu số 0 là không có đối tượng đo phù hợp, không tự 0% lỗi hoặc 100% đạt.

Với tập đo nghiệp vụ độc lập: sai cấp quan sát được `1/38×100%≈2.63%`; bao phủ log `38/40×100%=95%`. Hai phiếu chưa rõ nên chưa biết tỷ lệ toàn 40, không báo 1/40 như hai phiếu đó đúng. Đây không là tỷ lệ bao phủ yêu cầu; cần giữ tên/mẫu số khác nhau. Kết quả 95% không tự là ngưỡng được chấp nhận.

### Bài 6

Đường truy bắt đầu từ hợp đồng/nghĩa hasAttachment tới R-DOC, điều kiện của R-LOW/R-HIGH, adapter/mô hình, ca có tệp nhưng thiếu/chưa kiểm tra/lỗi nguồn, tác vụ/ánh xạ, mốc hàng đợi/tập đủ điều kiện của R-WAIT/R-RATE. Cần xem các phiên bản/kênh/thời kỳ và hồ sơ có thể bị ảnh hưởng.

Nghiệp vụ/bên nguồn xác nhận nghĩa và trách nhiệm, BA nối tác động/yêu cầu/quyết định, người xây kiểm tra ánh xạ/thực thi, QA bổ sung ca/expected/bằng chứng, dữ liệu/vận hành đối soát tác vụ/mốc/hồ sơ. Quyền áp dụng/phát hành cần người được giao tương ứng; không tự điền tên hoặc thời hạn thiếu nguồn.

Dùng ma trận cùng trao đổi và đọc thực thi/hợp đồng để tìm liên kết thiếu. Không thấy một nhánh chưa chứng minh nhánh đó không ảnh hưởng. Khi có tác vụ sai, cần đối soát và quyết định xử lý có trách nhiệm; cập nhật ma trận/quay lại mã không tự thu hồi tác vụ, thông báo hay khôi phục dữ liệu. Giữ lịch sử.

### Bài 7

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | tổng hai lần hợp lệ 500000, còn 400000; replay lần thứ hai không cộng lần ba. Nối quy tắc/khóa ý định tới ca và bằng chứng cùng giao dịch, chỉ một lần ghi tiền. Màn hình số dư đúng hoặc mã test tồn tại chưa chứng minh tác động nguồn tiền. |
| Fit-Gap | hai CRM cùng nhu cầu/tiêu chí; nhận định đáp ứng cần bằng chứng đúng phương án/phiên bản/hành trình. Link trang giới thiệu không đủ chứng minh điều kiện cụ thể; chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng. |
| Nhà cung cấp | ba hồ sơ độc lập; hai đã chứng minh đủ mới vào tập chấm, bên chưa chứng minh bị loại trước. Có mã tài liệu không chứng minh nội dung/hiệu lực đã phù hợp. Chưa có điểm/trọng số thì chưa xếp hai bên còn lại; không để điểm bù điều kiện. |
| API giao hàng | 4 lần nhận, 3 khóa duy nhất theo vận đơn + sự kiện, E3 trùng, E2 muộn theo giả định nguồn. Liên kết ca không thay hợp đồng thứ tự/kỳ vọng/thời hạn hoặc log tác động. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Cùng khóa khác nội dung cần xử lý xung đột; chưa chứng minh mọi nguồn/vận đơn. |

## 14. Các lỗi làm ma trận trông đầy nhưng khó dùng

| Lỗi | Cách điều chỉnh |
|---|---|
| Chỉ giữ các cặp đã liên kết | giữ danh mục nguồn/yêu cầu/ca độc lập và đối chiếu để thấy phần đứng riêng |
| Dùng từ “liên quan” thay mọi loại quan hệ | phân biệt căn cứ, thực hiện, kiểm chứng và bằng chứng |
| Một ô có ID được gọi là covered/đạt | kiểm tra tồn tại, nghĩa, phiên bản, khía cạnh, lần chạy và evidence |
| Có nguồn cấp cao thì coi mọi chi tiết đã xác nhận | truy phần suy ra/giả định và người xác nhận tương ứng |
| Test expected sai vẫn làm xanh yêu cầu | đối chiếu chuẩn độc lập, sửa ca, giữ lịch sử và kiểm tra lại |
| PASS ở bản cũ được đổi nhãn cho bản mới | đánh giá khác biệt và dùng lại/chạy lại có căn cứ |
| Chỉ xem một tầng kiểm tra | giữ phạm vi kết luận và bằng chứng cho tích hợp/tác vụ/dữ liệu cần thiết |
| Nguồn/test không có link bị xóa ngay | phân loại thiếu dữ liệu, ngoài phạm vi, trùng hay thiếu nhu cầu trước quyết định |
| Phần trăm không ghi tập đo | chốt trạng thái, phiên bản, phạm vi và tên chỉ số |
| Log thiếu được gọi đúng hoặc ca mở bằng 0 | giữ số chưa biết, độ bao phủ và tuổi mở riêng |
| Không có đường trong ma trận được hiểu là không ảnh hưởng | kiểm tra cùng người hiểu nghiệp vụ/thực thi và cập nhật liên kết thiếu |
| Đến cuối mới dựng truy vết theo trí nhớ | cập nhật cùng nguồn, yêu cầu, ca, lần chạy và thay đổi |

Ma trận truy vết có giá trị khi giúp người đọc trả lời được một yêu cầu đến từ đâu, được làm rõ/thực hiện ở đâu và được kiểm chứng bằng gì trong phạm vi nào. Ô trống là một dấu hiệu; ô đã điền vẫn cần đọc về nghĩa. BA dùng hai chiều để biến các dấu hiệu đó thành câu hỏi, quyết định và hành động có bằng chứng.
