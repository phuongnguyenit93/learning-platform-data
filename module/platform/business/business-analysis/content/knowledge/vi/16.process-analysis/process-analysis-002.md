# Phân tích điểm nghẽn, hàng đợi và giới hạn năng lực

Một quy trình chậm không nhất thiết vì người thực hiện thao tác chậm. Phiếu có thể chỉ cần vài phút xử lý nhưng chờ nhiều giờ trước khi có người bắt đầu. Một bộ phận có thể luôn bận mà chưa phải điểm giới hạn đầu ra toàn quy trình; ngược lại, một vai trò chỉ tham gia một nhánh nhỏ vẫn có thể làm nhánh đó ùn lại vì không đủ thời gian phục vụ.

BA cần phân biệt lượng việc đi vào, năng lực xử lý, thông lượng thực tế và lượng việc chưa hoàn tất. Sau đó mới tìm nguyên nhân, xác định giới hạn và đánh giá phương án thay đổi. Nếu chỉ nhìn số phiếu hoàn thành hoặc thời gian trung bình, rất dễ đề xuất tăng nguồn lực sai chỗ, bỏ qua phiếu còn chờ hoặc chuyển việc tới người không có thẩm quyền.

Bài học sử dụng dữ liệu giả lập về kiểm tra và phân luồng phiếu. Các thời lượng, khối lượng và giả định năng lực bổ sung chỉ dùng để luyện phân tích, không phải SLA, định biên hoặc chính sách của một tổ chức.

## 1. Phân biệt năm đại lượng trước khi tính

| Đại lượng | Ý nghĩa | Ví dụ đơn vị |
|---|---|---|
| Tốc độ đến | Lượng việc đi vào một phạm vi trong một khoảng thời gian | Lượt/giờ |
| Thời gian phục vụ | Thời gian nguồn lực thực sự làm một công việc theo định nghĩa đo | Phút/lượt |
| Năng lực xử lý | Lượng việc tối đa có thể xử lý trong điều kiện và cơ cấu công việc đã nêu | Lượt/giờ |
| Thông lượng | Lượng việc thực tế hoàn tất qua một ranh giới trong kỳ | Lượt/giờ |
| Lượng việc chưa hoàn tất | Các trường hợp đã vào nhưng chưa ra khỏi phạm vi | Lượt tại một thời điểm hoặc trung bình theo thời gian |

**Hàng đợi** là phần việc đang chờ được phục vụ. **Việc đang xử lý** là phần đã bắt đầu nhưng chưa kết thúc công việc. Nếu cùng phạm vi, tổng việc chưa hoàn tất có thể gồm cả hai. Không dùng số đang chờ thay cho tổng việc chưa hoàn tất trong một công thức mà không kiểm tra định nghĩa.

Năng lực không đồng nghĩa thông lượng. Một chặng có thể xử lý được 15 lượt/giờ nhưng chỉ nhận 8 lượt/giờ, nên thông lượng 8 không chứng minh nó thiếu năng lực. Một chặng nhận 8 lượt/giờ nhưng chỉ có năng lực 6 lượt/giờ có thể hoàn tất 6 trong lúc tồn đọng tiếp tục tăng.

Cũng cần phân biệt giới hạn số chỗ chờ với năng lực phục vụ. Một hệ thống chỉ nhận tối đa 100 phiếu đang mở không vì thế xử lý nhanh hơn. Giới hạn ấy có thể làm một phần nhu cầu bị chặn hoặc chuyển sang nơi khác; phải ghi nhận tác động đó.

## 2. Chốt phạm vi và đơn vị công việc

Trước khi lấy số liệu, hãy trả lời:

- Một trường hợp là một phiếu xuyên suốt, một lượt gửi hay một lần phân công?
- Khoảng đo bắt đầu và kết thúc ở sự kiện nào?
- Thời gian tính theo giờ liên tục hay lịch làm việc đã xác nhận?
- Phiếu trả bổ sung, hủy, gửi trùng hoặc chuyển lại được đếm thế nào?
- Nguồn lực phục vụ riêng từng chặng hay chia sẻ cho nhiều loại việc?
- Các con số là nhu cầu được đưa vào, năng lực lý thuyết hay kết quả quan sát?

Ví dụ một phiếu được gửi thiếu chứng từ rồi bổ sung có thể tạo hai lượt kiểm tra. Nếu đo số phiếu độc nhất, đó vẫn là một phiếu. Nếu tính tải kiểm tra, phải tính phần công việc thực hiện ở cả hai lượt. Không lấy số phiếu độc nhất nhân một thời lượng duy nhất rồi bỏ qua việc làm lại.

Ngược lại, một thông điệp gửi trùng không tự trở thành một nhu cầu nghiệp vụ mới. Nếu hệ thống đã xử lý trùng, cần tách tải tiếp nhận kỹ thuật, công việc xử lý lại và số yêu cầu nghiệp vụ duy nhất.

Một mô hình As-Is hoặc BPMN giúp xác định chặng, trách nhiệm và điểm bàn giao. Nhưng các mốc trên hình chưa cung cấp thời gian thực tế. BA cần liên kết mã trường hợp với nhật ký, quan sát hoặc dữ liệu đo phù hợp.

## 3. Giữ đúng thứ tự kiểm tra khi phân tích tải

Quy tắc của tình huống giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Vì vậy tải tại mỗi chặng khác nhau:

```text
Tất cả lượt gửi
  → Kiểm tra số tiền
      Không hợp lệ: không đi tới chọn cấp
      Hợp lệ: Kiểm tra chứng từ
          Thiếu: trả bổ sung, chưa chọn cấp
          Đủ: phân luồng theo ngưỡng
              Dưới 20 triệu: trưởng bộ phận
              Từ 20 triệu: giám đốc
```

Đây là mô tả logic để xác định tải, không phải sơ đồ BPMN hoàn chỉnh. Chưa có dữ kiện về danh mục chứng từ, cách xử lý cụ thể cho tiền sai, quyền duyệt thay hoặc thời hạn.

Không tính mọi lượt đến là nhu cầu duyệt của giám đốc. Phiếu 25 triệu thiếu chứng từ vẫn phải trả bổ sung trước khi chọn cấp. Không khắc phục hàng đợi giám đốc bằng cách chuyển phiếu từ 20 triệu cho trưởng bộ phận nếu quy tắc chưa thay đổi có căn cứ.

## 4. Đo thời gian chờ mà không trộn các khoảng khác nhau

Một định nghĩa làm việc cho chặng sau phân công là:

> Chờ sau phân công = lúc người được phân công bắt đầu xử lý − lúc phân công.

Thời gian người đó thực hiện tác vụ được đo riêng. Thời gian từ tiếp nhận lần đầu đến kết thúc phạm vi có thể bao gồm nhiều lần chờ, làm việc và bổ sung. Các đại lượng không thay thế nhau.

### Ví dụ một phiếu qua hai lượt

Dữ liệu sau là giả lập, cùng ngày và múi giờ. Phiếu có số tiền 25.000.000 đồng, hợp lệ ở cả hai lượt. Lượt đầu thiếu chứng từ; lượt sau đủ. Các khoảng “làm việc” được giả định là thời gian thao tác thực sự, không có gián đoạn ẩn trong khoảng đó.

| Mốc hoặc khoảng | Thời gian | Điều có thể ghi nhận |
|---|---|---|
| Tiếp nhận lượt đầu, bắt đầu kiểm tra tiền | 08:30 | Bắt đầu phạm vi xuyên hai lượt |
| Kiểm tra tiền lượt đầu | 08:30–08:32 | 2 phút làm việc |
| Kiểm tra chứng từ lượt đầu | 08:35–08:40 | 5 phút làm việc; kết quả thiếu |
| Trả yêu cầu bổ sung | 08:45 | Chưa chọn cấp duyệt |
| Nhận lượt bổ sung | 09:05 | Kết thúc khoảng chờ phía bổ sung theo mốc trao đổi |
| Kiểm tra tiền lượt sau | 09:05–09:06 | 1 phút làm việc |
| Kiểm tra chứng từ lượt sau | 09:06–09:10 | 4 phút làm việc; kết quả đủ |
| Phân công giám đốc | 09:12 | Bắt đầu khoảng chờ sau phân công |
| Giám đốc thực hiện tác vụ | 09:42–09:52 | 10 phút làm việc; kết thúc phạm vi đo của ví dụ |

Từ dữ liệu này:

- Thời gian xuyên phạm vi là 82 phút, từ 08:30 tới 09:52.
- Tổng thời gian làm việc được ghi nhận là 2 + 5 + 1 + 4 + 10 = 22 phút.
- Chờ sau phân công là 30 phút, từ 09:12 tới 09:42.
- Khoảng từ trả bổ sung tới nhận lại là 20 phút. Chưa biết người gửi làm việc bao lâu trong khoảng đó.
- Các khoảng 08:32–08:35, 08:40–08:45 và 09:10–09:12 cộng lại 10 phút, chưa có đủ dữ liệu phân loại toàn bộ hoạt động bên trong.

Không gọi 82 − 22 = 60 phút là toàn bộ “lãng phí nội bộ”. Trong đó có thời gian bổ sung ngoài bên xử lý và các khoảng chưa được phân loại. Kết luận về nguyên nhân cần dữ liệu bổ sung, không chỉ phép trừ.

Thời điểm 09:52 chỉ là kết thúc tác vụ được quan sát trong ví dụ. Dữ kiện chưa quy định kết quả duyệt, thanh toán hoặc hạch toán, nên không suy ra các kết quả đó.

## 5. Ước lượng năng lực trong điều kiện được nêu rõ

Một cách ước lượng đơn giản cho một loại công việc là:

> Năng lực trong kỳ ≈ tổng phút nguồn lực thực sự sẵn có cho loại việc đó / phút phục vụ trung bình mỗi lượt.

Nếu có nhiều nguồn lực tương đương, độc lập và cùng làm được loại việc, có thể cộng phút sẵn có. Tuy nhiên, phải kiểm tra kỹ năng, quyền hạn, thời gian họ dành cho công việc khác và khả năng thực sự song song.

Ví dụ hư cấu: một nguồn lực có 60 phút phục vụ trong một giờ, mỗi lượt cần trung bình 10 phút, cho năng lực danh nghĩa 6 lượt/giờ. Nếu chỉ có 30 phút thực sự dành cho loại việc đó, con số tương ứng là 3 lượt/giờ. Không lấy cả 60 phút trên lịch nếu thực tế nguồn lực không sẵn có trong toàn bộ giờ.

Các ước lượng này chưa phản ánh đầy đủ dao động thời lượng, đổi việc, gián đoạn, lỗi, phụ thuộc hoặc tác động của làm lại. Chúng là cơ sở kiểm tra tải và giả thuyết, không phải cam kết chắc chắn về thông lượng.

### Tỷ lệ tải so với năng lực

Có thể tính:

> Tỷ lệ tải danh nghĩa = nhu cầu công việc đưa tới chặng / năng lực ước lượng của chặng.

Cần giữ cùng đơn vị và cùng kỳ. Nếu tỷ lệ vượt 100%, nhu cầu vượt năng lực theo giả định. Nó không phải quan sát rằng một người đã làm việc hơn 100% thời gian. Nếu dùng dữ liệu thời gian thực tế để đo mức bận, đó là một chỉ số khác và không nên trộn tên gọi.

Tỷ lệ dưới 100% cũng không bảo đảm chờ bằng 0. Nhu cầu đến dồn cục, thời gian phục vụ biến động và nguồn lực tạm vắng có thể tạo hàng đợi dù trung bình cả kỳ còn dư năng lực.

## 6. Bài toán năng lực theo từng nhánh

### 6.1. Dữ kiện giả lập

Trong một giờ có 30 lượt đi vào quy trình. Đây là tổng mọi lượt cần kiểm tra trong giờ, bao gồm lượt bổ sung nếu có; không phải chỉ số phiếu độc nhất.

Phân loại dữ liệu giả lập cho thấy:

- 3 lượt không đạt điều kiện số nguyên dương.
- 27 lượt có tiền hợp lệ; trong đó 7 lượt thiếu chứng từ.
- 20 lượt hợp lệ, đủ chứng từ; 12 lượt dưới 20 triệu và 8 lượt từ 20 triệu.

Các con số là **nhu cầu công việc theo phân loại**, không phải tuyên bố mọi lượt đã hoàn tất trong giờ. Để phân tích đơn giản, giả định mỗi chặng có một nguồn lực riêng dành trọn 60 phút/giờ cho loại việc tương ứng, các thời lượng là trung bình đại diện và chưa có việc khác tranh chấp.

| Chặng | Nhu cầu tới chặng | Phút phục vụ/lượt | Năng lực danh nghĩa | Tỷ lệ tải danh nghĩa |
|---|---:|---:|---:|---:|
| Kiểm tra tiền | 30 lượt/giờ | 1 | 60 lượt/giờ | 50% |
| Kiểm tra chứng từ | 27 lượt/giờ | 2 | 30 lượt/giờ | 90% |
| Tác vụ của trưởng bộ phận | 12 lượt/giờ | 4 | 15 lượt/giờ | 80% |
| Tác vụ của giám đốc | 8 lượt/giờ | 10 | 6 lượt/giờ | Xấp xỉ 133,33% |

### 6.2. Diễn giải

Theo giả định, nhánh giám đốc có nhu cầu vượt năng lực. Đây là điểm giới hạn rõ của nhánh đó. Kiểm tra chứng từ đang có tải 90%, có thể nhạy với biến động dù chưa vượt mức danh nghĩa.

Nếu nhu cầu đủ điều kiện của nhánh giám đốc duy trì 8 lượt/giờ, chặng thực sự hoàn tất được 6 lượt/giờ và không có hủy/chuyển ra, lượng chưa hoàn tất của nhánh tăng 2 lượt mỗi giờ. Với chặng phục vụ liên tục và số đang xử lý không thay đổi đáng kể, hàng đợi cũng tăng xấp xỉ mức đó. Không kết luận thời gian chờ cố định bao nhiêu phút chỉ từ chênh lệch 2 lượt/giờ.

Nhánh trưởng bộ phận có thể vẫn vận hành ở 12 lượt/giờ nếu không có phụ thuộc khác. Không nói toàn hệ thống chỉ ra được 6 lượt/giờ vì có hai nhánh khác nhau. Trong điều kiện đủ việc, các giả định trên gợi ý tổng đầu ra của hai nhánh có thể là 12 + 6 = 18 lượt/giờ, trong khi nhu cầu hợp lệ, đủ chứng từ là 20 lượt/giờ. Đây là ước lượng theo cơ cấu nhu cầu đã nêu, không phải số đo thực tế.

Nếu tăng tốc kiểm tra tiền từ 1 phút xuống 30 giây mà không thay đổi điều kiện khác, năng lực chặng đầu tăng nhưng giới hạn 6 lượt/giờ của nhánh giám đốc vẫn còn. Tối ưu chặng không giới hạn có thể chỉ đẩy công việc tới hàng đợi sớm hơn.

### 6.3. Kiểm tra nguồn lực chia sẻ

Bảng trên chỉ hợp lệ dưới giả định các nguồn lực riêng. Nếu cùng một người vừa kiểm tra tiền vừa kiểm tra chứng từ, phải cộng tải phút:

> 30 × 1 + 27 × 2 = 84 phút công việc trong một giờ.

Một nguồn lực chỉ có 60 phút sẵn có sẽ không đáp ứng đủ 84 phút, dù từng dòng đứng riêng có tỷ lệ 50% và 90%. Khi đó giới hạn của nguồn lực chia sẻ cần được phân tích lại, không dùng hai dòng như thể có hai người độc lập.

Tương tự, nếu giám đốc chỉ có một phần thời gian dành cho loại việc, năng lực 6 lượt/giờ trong bảng không còn đúng. BA phải xác nhận lịch và thời gian sẵn có trước khi kết luận.

## 7. Đọc hàng đợi theo thời gian

Một ảnh chụp “có 20 phiếu đang chờ” chưa cho biết hàng đợi đang tăng, giảm hay chỉ vừa nhận một đợt lớn. Cần theo dõi theo thời gian và đối chiếu tốc độ đến, bắt đầu phục vụ, hoàn tất cùng những thay đổi trạng thái khác.

Với phạm vi hàng đợi trước một chặng, một phương trình kiểm đếm có thể là:

> Cuối kỳ = đầu kỳ + số vào hàng đợi − số bắt đầu phục vụ − số rời hàng đợi theo lý do khác.

Nếu đang theo dõi toàn bộ việc chưa hoàn tất của chặng, ranh giới ra là hoàn tất hoặc rời phạm vi, không phải bắt đầu phục vụ. Không dùng lẫn hai phương trình.

Những lát cắt nên xem gồm:

- Theo cấp duyệt đúng, không chỉ theo người đang giữ phiếu.
- Theo thời điểm trong ngày hoặc đợt nhận, nếu dữ liệu hỗ trợ.
- Theo tuổi chờ, số lần bổ sung hoặc chuyển lại.
- Theo loại công việc có thời gian phục vụ khác nhau.
- Theo nguồn lực thực sự sẵn có và thời gian gián đoạn.

Phiếu lớn tuổi nhất có thể chỉ ra một trường hợp bị bỏ quên; hàng đợi nhiều phiếu mới có thể phản ánh đợt nhu cầu vừa tới. Trung bình đơn lẻ có thể che cả hai. Khi đủ dữ liệu, có thể xem trung vị hoặc phân vị cùng cách tính được công bố, nhưng không dùng một phân vị từ tập rất nhỏ như một kết luận chắc chắn về toàn bộ hoạt động.

### Phiếu còn chờ không có thời gian chờ bằng 0

Nếu phân công lúc 09:45 và đến mốc chốt 10:00 vẫn chưa bắt đầu, tuổi chờ mở là 15 phút. Chưa có thời gian chờ hoàn tất. Nếu chỉ lấy các phiếu đã bắt đầu hoặc hoàn tất để tính trung bình, cần nói rõ và báo riêng các phiếu còn chờ; nếu không, báo cáo có thể làm tình trạng trông tốt hơn khi những phiếu chờ lâu nhất chưa ra khỏi hàng đợi.

## 8. Dùng quan hệ Little với đúng điều kiện

Trong một phạm vi có dòng việc ổn định và các đại lượng được đo nhất quán, quan hệ Little nối lượng việc trung bình, tốc độ đi qua và thời gian trung bình:

> L = λ × W

Trong đó L là lượng việc trung bình trong phạm vi, λ là tốc độ dòng việc tương ứng, W là thời gian trung bình của công việc trong cùng phạm vi. Nếu chỉ xét hàng đợi, dùng Lq và Wq tương ứng. Đơn vị thời gian phải đồng nhất.

Ví dụ độc lập giả lập một nhánh đang ổn định: thông lượng dài hạn 4 lượt/giờ, thời gian trung bình từ vào chặng tới ra chặng 30 phút = 0,5 giờ. Khi các điều kiện đo phù hợp, lượng việc chưa hoàn tất trung bình là 4 × 0,5 = 2 lượt.

Nếu thời gian chờ trung bình trước phục vụ của cùng dòng là 20 phút = 1/3 giờ, lượng chờ trung bình tương ứng là 4 × 1/3, xấp xỉ 1,33 lượt. Con số trung bình không cần là số nguyên; nó không phải ảnh chụp số phiếu tại một thời điểm.

Không lấy λ = 8 lượt/giờ của nhánh đang quá tải tại phần 6 và áp một W của nhóm đã hoàn tất để kết luận hàng đợi ổn định. Khi tồn tăng liên tục, điều kiện quan sát và ý nghĩa trung bình phải được xem xét. Cũng không lấy số phiếu độc nhất, thời gian theo lượt và tốc độ theo lần phân công ghép vào cùng công thức.

Quan hệ này giúp kiểm tra tính hợp lý và sự nhất quán của số liệu. Nó không xác định nguyên nhân hàng đợi và không nói phải tăng nguồn lực nào.

## 9. Phân biệt dấu hiệu điểm nghẽn với bằng chứng nguyên nhân

| Dấu hiệu | Giả thuyết có thể có | Dữ liệu cần kiểm tra |
|---|---|---|
| Hàng đợi giám đốc tăng đều | Nhu cầu vượt thời gian sẵn có | Tải đủ điều kiện, thời gian phục vụ, lịch sẵn có, tốc độ ra |
| Một số giờ ùn, cả ngày vẫn đủ năng lực | Nhu cầu đến dồn và lịch phục vụ lệch | Phân bố đến theo thời gian và lịch xử lý |
| Chờ lâu nhưng thời gian thao tác ngắn | Đợi bàn giao, phân công, lịch hoặc thông tin | Dấu thời gian theo bước, người giữ, điều kiện chờ |
| Nhiều lượt kiểm tra trên một phiếu | Bổ sung hoặc làm lại tạo tải | Mã phiếu/lượt, lý do trả, nội dung thay đổi |
| Hàng đợi chuyển từ chặng này sang chặng khác | Giới hạn thay đổi sau can thiệp | Đo đồng thời các chặng và đầu ra toàn phạm vi |
| Phiếu phân sai cấp nhiều | Điều kiện phân luồng hoặc cách thao tác có vấn đề | Số tiền, chứng từ, cấp đúng/thực tế, phiên bản quy tắc và bằng chứng |

Một người “luôn bận” có thể làm nhiều loại việc ngoài phạm vi. Một hàng đợi dài có thể do đợt đến gần đây. Một tương quan giữa ngày đông việc và sai cấp chưa chứng minh nguyên nhân trực tiếp. BA nên ghi giả thuyết và cách kiểm chứng, tránh đi từ một biểu đồ tới kết luận về năng lực cá nhân.

Sai cấp còn tạo tải làm lại: người sai cấp mở phiếu, trả lại, người khác phân công lại, rồi đúng cấp mới xử lý. Cần giữ các sự kiện thực tế để đo. Không vẽ As-Is như thể phiếu luôn đi đúng rồi bỏ qua tải phát sinh.

## 10. Đánh giá phương án cải tiến trong giới hạn nghiệp vụ

Có thể xem xét cải tiến theo vấn đề đã có bằng chứng:

| Vấn đề | Hướng thảo luận | Điều cần giữ/kiểm chứng |
|---|---|---|
| Tải vượt năng lực tại đúng cấp | Tăng thời gian phục vụ có căn cứ hoặc giảm phần thao tác không cần thiết | Đúng người/cấp có thẩm quyền; không tự tạo quyền duyệt thay |
| Hồ sơ thường thiếu | Làm rõ thông tin đầu vào, hỗ trợ kiểm tra trước khi gửi | Danh mục và quy tắc phải được xác nhận; không bỏ bước kiểm tra |
| Mất thời gian tìm dữ liệu | Chuẩn bị thông tin hoặc cải thiện tra cứu | Chất lượng dữ liệu, trách nhiệm và khả năng thực tế |
| Nhu cầu đến dồn | Thảo luận cách điều phối lịch hoặc thời điểm nhận nếu phù hợp | Không che nhu cầu bị dời, từ chối hoặc chờ ngoài hệ thống |
| Phân sai cấp | Làm rõ điều kiện, giao diện và kiểm soát phân luồng | Tiền nguyên dương trước; thiếu chứng từ trả trước; ngưỡng 20 triệu đúng |
| Tồn việc không được nhìn thấy | Hiển thị trạng thái, tuổi chờ và người chịu trách nhiệm đã xác nhận | Không thay tuổi chờ mở bằng thời gian hoàn tất |

Ví dụ hư cấu theo bảng năng lực: nếu tác vụ giám đốc giảm từ 10 xuống 8 phút trong khi giữ nguyên yêu cầu kiểm soát, năng lực danh nghĩa là 60/8 = 7,5 lượt/giờ. Vẫn nhỏ hơn nhu cầu 8 lượt/giờ, nên chưa giải quyết đầy đủ quá tải theo giả định.

Nếu một phương án thử nghiệm hợp lệ giảm được xuống 6 phút, năng lực danh nghĩa là 10 lượt/giờ và tải là 80%. Đây là kết quả tính theo giả định, chưa phải lợi ích đã đạt. Cần kiểm chứng tính khả thi, chất lượng xử lý, dao động và thời gian thực sự sẵn có.

Ưu tiên hàng đợi có thể thay đổi ai chờ trước, ai chờ sau, nhưng không tự tăng tổng năng lực. Giới hạn việc đang làm có thể hỗ trợ tập trung hoặc minh bạch luồng, nhưng không tạo thêm phút phục vụ. Mọi đánh giá cần nhìn cả đầu ra, thời gian chờ, sai cấp và lượng việc bị chuyển ra ngoài phạm vi.

## 11. Bài thực hành

### Đề bài

Sử dụng bảng nhu cầu và năng lực tại phần 6. Giữ nguyên quy tắc tiền, chứng từ và cấp duyệt. Trả lời:

1. Vì sao kiểm tra chứng từ có nhu cầu 27 lượt/giờ, còn tổng nhu cầu hai cấp là 20 lượt/giờ?
2. Chặng nào có nhu cầu vượt năng lực theo giả định nguồn lực riêng? Vì sao không gọi 133,33% là thời gian bận đo được?
3. Nếu nhánh giám đốc nhận đủ điều kiện 8 lượt/giờ và hoàn tất 6 lượt/giờ trong ba giờ liên tiếp, không có hủy/chuyển ra, số chưa hoàn tất tăng bao nhiêu? Vì sao chưa suy ra được thời gian chờ cố định?
4. Nếu cùng một người kiểm tra tiền và chứng từ, tính tải phút và chỉ ra giả định nào của bảng phải thay đổi.
5. Đánh giá đề xuất giảm tác vụ giám đốc xuống 8 phút và đề xuất chuyển mọi phiếu 20–25 triệu cho trưởng bộ phận.
6. Chọn ba dữ liệu cần thu thêm trước khi kết luận nguyên nhân quá tải.

Tập quan sát độc lập dưới đây dùng để thực hành đo chờ và sai cấp. Mỗi dòng là một lượt khác nhau; thời điểm cùng ngày và múi giờ; mốc chốt là 11:00. Dữ liệu lần phân công đầu tiên được giả định đầy đủ. Số tiền có đơn vị đồng; dấu “—” không phải 0.

| Lượt | Số tiền | Hồ sơ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| N01 | 19.000.000 | Đủ chứng từ | Trưởng bộ phận | 10:00 | 10:10 |
| N02 | 20.000.000 | Đủ chứng từ | Giám đốc | 10:05 | 10:35 |
| N03 | 0 | Dừng trước chọn cấp | — | — | — |
| N04 | 25.000.000 | Thiếu; trả bổ sung trước chọn cấp | — | — | — |
| N05 | 25.000.000 | Đủ; thực tế sai cấp rồi được chuyển lại | Trưởng bộ phận | 10:10 | 10:30 |
| N06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 11:00 | Trưởng bộ phận | 10:40 | — |

Không có mốc bắt đầu ở đúng cấp sau chuyển lại của N05. Sử dụng tỷ lệ sai cấp lần đầu với mẫu số là lượt hợp lệ, đủ chứng từ, đã có lần phân công đầu tiên trong tập này.

Tính tỷ lệ sai cấp, thời gian chờ trung bình của các lần đã bắt đầu và tuổi chờ mở của N06. Nêu vì sao không thể dùng ngay các số này để khẳng định một phương án cải tiến đã thành công.

### Gợi ý tự đối chiếu

**Phân loại tải.** Cả 30 lượt cần kiểm tra tiền; 3 không hợp lệ không đi tiếp. Còn 27 lượt kiểm tra chứng từ; 7 thiếu được trả bổ sung trước chọn cấp. Chỉ 20 lượt đủ điều kiện đi tới hai cấp theo ngưỡng. Nếu bổ sung tạo lượt mới trong kỳ, lượt đó phải được tính nhất quán trong 30 hoặc kỳ sau, không tự cộng thêm lần nữa.

**Giới hạn năng lực.** Nhánh giám đốc có nhu cầu 8 nhưng năng lực danh nghĩa 6 lượt/giờ. Tỷ lệ 8/6 xấp xỉ 133,33% là tỷ lệ tải so với năng lực ước lượng, không phải số phút bận quan sát được vượt quá thời gian lịch.

**Tồn tăng.** Trong ba giờ, số chưa hoàn tất tăng (8 − 6) × 3 = 6 lượt theo giả định đã nêu. Đây là biến động số lượng trong phạm vi, không phải thời gian chờ của từng lượt. Còn cần tồn đầu kỳ, thứ tự phục vụ, thời điểm đến và lịch hoạt động để hiểu thời gian chờ.

**Nguồn lực chia sẻ.** Tải kiểm tra tiền và chứng từ là 30 × 1 + 27 × 2 = 84 phút/giờ. Không còn đúng giả định hai nguồn lực riêng dành 60 phút cho từng chặng. Với một người 60 phút, cần phân tích lại giới hạn chia sẻ.

**Phương án.** Giảm xuống 8 phút cho năng lực 7,5 lượt/giờ, vẫn thấp hơn 8. Chuyển phiếu từ 20 triệu tới trưởng bộ phận trái quy tắc được cung cấp; không được coi đó là cải tiến hợp lệ chỉ vì giảm hàng đợi giám đốc. Có thể thảo luận chuẩn bị thông tin hoặc giảm thao tác có căn cứ, nhưng phải kiểm chứng chất lượng và thẩm quyền.

**Dữ liệu bổ sung.** Có thể thu thời gian phục vụ thực tế theo loại việc, lịch sẵn có, phân bố đến theo giờ, lý do bổ sung và phân công lại, cùng tồn đầu/cuối kỳ. Chọn dữ liệu gắn với giả thuyết, không thu hàng loạt trường không dùng.

**Sai cấp lần đầu.** N01, N02, N05, N06 hợp lệ, đủ chứng từ và có phân công đầu tiên. N05 sai, nên tỷ lệ 1/4 = 25%. N03, N04 không thuộc mẫu số. Chuyển lại sau đó không xóa sự kiện sai ở lần đầu.

**Chờ.** N01 là 10 phút, N02 là 30 phút, N05 là 20 phút ở người nhận lần đầu. Trung bình ba lần đã bắt đầu là (10 + 30 + 20)/3 = 20 phút. N06 còn chờ, có tuổi chờ mở 20 phút từ 10:40 tới 11:00, báo riêng. Không đưa N06 vào trung bình hoàn tất bằng 0 hoặc 20. Không tính được chờ tới khi đúng cấp bắt đầu của N05 vì thiếu mốc đó.

**Giới hạn kết luận.** Tập giả lập nhỏ chưa có so sánh trước/sau cùng cơ cấu nhu cầu, lịch sẵn có và chất lượng dữ liệu. Trung bình của nhóm đã bắt đầu còn bỏ ngoài các phiếu đang chờ. Chưa thể kết luận nguyên nhân, mức đại diện hoặc lợi ích thực tế của một phương án chỉ từ các phép tính này.

## 12. Cách trình bày một kết luận phân tích có thể kiểm chứng

Một kết luận tốt nối dữ liệu với giả định và bước kiểm chứng tiếp theo. Ví dụ:

> Với giả định mỗi chặng có nguồn lực riêng 60 phút/giờ, thời lượng tác vụ giám đốc trung bình 10 phút và nhu cầu đủ điều kiện 8 lượt/giờ, nhánh này có năng lực danh nghĩa 6 lượt/giờ và nhu cầu vượt 2 lượt/giờ. Cần xác nhận thời gian sẵn có, thời lượng thực tế và cơ cấu đến để kiểm chứng mức thiếu năng lực. Mọi phương án phải giữ điều kiện tiền, chứng từ và thẩm quyền theo ngưỡng.

Cách viết này cho biết phạm vi, đơn vị, phép tính và điều chưa chắc chắn. Khi đề xuất thử nghiệm, cần xác định chỉ số theo dõi gồm thông lượng, chờ đã hoàn tất, tuổi chờ mở, sai cấp và tải làm lại; so sánh trên các kỳ có điều kiện được mô tả rõ.

Phân tích điểm nghẽn có giá trị khi giúp chọn đúng nơi cần thay đổi và làm rõ giới hạn của thay đổi đó. Đo đúng đơn vị, tách thời gian chờ khỏi làm việc, kiểm tra nguồn lực chia sẻ và giữ nguyên điều kiện nghiệp vụ là nền tảng để BA đưa ra đề xuất có căn cứ.