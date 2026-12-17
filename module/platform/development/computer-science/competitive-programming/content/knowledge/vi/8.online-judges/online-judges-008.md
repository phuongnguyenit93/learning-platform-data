# Đọc kết quả theo test, subtask và điểm từng phần

Một bảng kết quả có nhiều dòng màu xanh chưa chắc tương ứng với nhiều điểm. Hệ thống có thể chấm từng test độc lập, gom nhiều test thành một nhóm hoặc chỉ cho điểm nhóm khi mọi điều kiện phụ thuộc được đáp ứng. Muốn biết bản lời giải đã đạt gì, bạn cần đọc đúng cấp kết quả và đúng công thức tổng hợp của bài.

Trong lập trình thi đấu, phản hồi từng test và nhóm test còn là dữ liệu để chẩn đoán: lời giải sai vì thiếu trường hợp, vượt thời gian ở mức dữ liệu lớn hay chọn nhầm nhánh đặc biệt? Điểm số giúp nhận biết phạm vi thành công, nhưng không tự chứng minh nguyên nhân thất bại. Bài học này hướng dẫn tách những điều đã quan sát khỏi những điều còn phải kiểm tra.

Mọi bảng điểm và cấu hình chấm trong bài là ví dụ giả định đã nêu rõ luật. Không áp dụng trọng số, quan hệ phụ thuộc hoặc cách gộp ấy cho một kỳ thi khác nếu chưa đọc thể lệ của nó.

## 1. Ba cấp cần phân biệt

Có thể hình dung cấu trúc đánh giá như sau:

```text
Lần nộp
  ├─ Nhóm 1
  │    ├─ Test 1.1
  │    └─ Test 1.2
  ├─ Nhóm 2
  │    ├─ Test 2.1
  │    ├─ Test 2.2
  │    └─ Test 2.3
  └─ ...
```

Cách tổ chức thực tế có thể khác, nhưng ba câu hỏi vẫn hữu ích:

| Cấp | Điều kết quả mô tả | Chưa tự cho biết |
| --- | --- | --- |
| Test | Một lần đánh giá trên một đầu vào hoặc đơn vị kiểm tra | Điểm nhóm và toàn bài |
| Nhóm, thường gọi subtask | Kết quả tổng hợp của một tập test hoặc miền ràng buộc | Cách gộp giữa các nhóm và các lần nộp |
| Lần nộp | Kết quả hoặc điểm của một bản mã được gửi | Điểm cuối của bài nếu có nhiều lần nộp |

Một test được `Accepted` chỉ có nghĩa đơn vị kiểm tra đó đạt tiêu chí. Một nhóm có toàn bộ test đạt có thể nhận đủ điểm theo luật nhóm. Toàn lần nộp lại còn các nhóm khác và cách tổng hợp riêng.

Cần nhìn nhãn và vị trí của thông tin. Một dòng `AC` bên cạnh test không phải luôn là trạng thái AC của cả bài. Một con số `20` có thể là điểm nhóm, điểm lần nộp hoặc thời gian; đọc cả tên cột và đơn vị.

## 2. Xác nhận bài đang chấm theo mô hình nào

Các mô hình sau tạo ra cách đọc rất khác nhau:

| Mô hình | Cách nhận kết quả thường gặp |
| --- | --- |
| Đúng toàn bộ mới tính bài giải | Một test sai có thể làm cả bài chưa được chấp nhận |
| Từng test có trọng số | Test đạt đóng góp điểm theo trọng số đã định |
| Nhóm tất cả hoặc không | Phải đạt mọi test cần thiết để nhận điểm nhóm |
| Nhóm có phụ thuộc | Ngoài test của nhóm, còn phải đạt nhóm được yêu cầu |
| Chấm chất lượng | Điểm phụ thuộc chất lượng phương án theo công thức |

Bài có bảng nhóm ràng buộc chưa tự bảo đảm mọi nhóm được tính độc lập. Bài có nhiều test xanh cũng chưa tự cho điểm từng test. Hãy tìm thông tin chính thức về:

```text
Trọng số mỗi nhóm hoặc test.
Điều kiện nhận điểm nhóm.
Quan hệ phụ thuộc.
Cách xử lý test không được chạy.
Quy tắc lấy điểm giữa nhiều lần nộp.
Giai đoạn chấm hiện tại và khả năng chấm lại.
```

Nếu giao diện không hiển thị đủ, đọc thể lệ hoặc tài liệu chấm được cung cấp. Không tự đặt một công thức chỉ vì nó giải thích được con số đang thấy ở một lần nộp.

## 3. Điểm theo test: số test đạt chưa phải phần trăm điểm

Giả sử một bài có bốn test độc lập:

| Test | Trọng số | Kết quả |
| --- | --- | --- |
| 1 | 5 | Đạt |
| 2 | 5 | Đạt |
| 3 | 40 | Không đạt |
| 4 | 50 | Không đạt |

Chương trình vượt hai trong bốn test, nhưng theo luật trọng số này chỉ được `10` điểm trên `100`, không phải `50` điểm.

Nếu bốn test có trọng số bằng nhau và cách chấm thực sự cộng điểm từng test, số test đạt mới trực tiếp phản ánh tỉ lệ điểm. Cần xác nhận cả hai điều kiện đó.

Một test cũng có thể chứa nhiều truy vấn trong một lần chạy. Đúng phần lớn truy vấn bên trong không tự cho điểm tương ứng nếu bộ kiểm tra yêu cầu toàn bộ đầu ra của test đúng. Không nhầm “một test có nhiều câu trả lời” với “mỗi câu trả lời là một đơn vị điểm độc lập”.

Với bài chấm chất lượng, test có thể cho một điểm nằm giữa `0` và tối đa. Khi đó, chỉ đếm số test không bằng `0` lại càng không đủ. Phải dùng công thức chuẩn hóa và tổng hợp được quy định.

## 4. Nhóm tất cả hoặc không: một test có thể quyết định cả nhóm

Giả sử một nhóm có `30` điểm và ba test. Theo luật giả định, phải vượt cả ba mới nhận điểm:

| Test | Kết quả |
| --- | --- |
| 3.1 | AC |
| 3.2 | WA |
| 3.3 | AC |

Điểm nhóm là `0`, dù hai test đã đạt. Không được chia `30` cho ba rồi tự nhận `20` điểm.

Có thể mô tả luật bằng một biến chỉ báo:

```text
passed[g] = 1 nếu mọi test cần thiết của nhóm g đều đạt,
            0 nếu có test khiến nhóm không đạt.

Điểm lần nộp = tổng weight[g] × passed[g],
trong trường hợp các nhóm độc lập và không có luật bổ sung.
```

Công thức này không áp dụng nguyên cho một nhóm chấm theo điểm nhỏ nhất, tổng điểm các test hoặc một cách tổng hợp khác. Cần đọc đúng điều kiện nhóm của bài.

### Tính tất cả hoặc không ảnh hưởng việc sửa lỗi

Nếu nhóm chỉ còn một lỗi, sửa đúng lỗi đó có thể thêm toàn bộ điểm nhóm. Ngược lại, sửa một test nhưng còn test khác không đạt có thể chưa làm điểm tăng, dù chương trình đã tiến bộ.

Vì vậy, “điểm không đổi” không chứng minh bản sửa vô ích. Hãy xem kết quả chi tiết và ca tái hiện. Nhưng cũng không vì một test chuyển xanh mà khẳng định nhóm chắc chắn đã đạt nếu các test còn lại chưa hoàn tất.

## 5. Ví dụ đọc toàn bộ một lần nộp

Giả sử bài tối đa `100` điểm có bốn nhóm độc lập về tính điểm, mỗi nhóm nhận điểm khi vượt toàn bộ test của nhóm:

| Nhóm | Miền bổ sung minh họa | Điểm |
| --- | --- | --- |
| G1 | `n ≤ 30` | 10 |
| G2 | `n ≤ 3000` | 20 |
| G3 | Mọi giá trị thuộc `{0, 1}` | 30 |
| G4 | Không có điều kiện bổ sung | 40 |

Các điều kiện bổ sung luôn được hiểu cùng ràng buộc chung của bài. “Độc lập về tính điểm” không có nghĩa các miền đầu vào không giao nhau.

Lần nộp X có kết quả cuối như sau:

| Nhóm | Kết quả test được công bố | Điểm nhóm |
| --- | --- | --- |
| G1 | Tất cả AC | 10 |
| G2 | Tất cả AC | 20 |
| G3 | AC, WA, AC | 0 |
| G4 | Test đầu TLE; các test sau bị bỏ qua vì nhóm đã thất bại | 0 |

Điểm X là:

```text
10 + 20 + 0 + 0 = 30
```

Các kết luận có căn cứ:

- Bản X đạt các nhóm G1 và G2 trong đợt chấm đã công bố.
- G3 mất điểm vì ít nhất một test WA.
- G4 không đạt do test đã chạy gặp TLE.
- Chưa có thông tin về hành vi của X trên các test G4 bị bỏ qua.

Những điều chưa thể kết luận:

- G3 chắc chắn sai chỉ vì số `0` hoặc số `1`.
- Mọi dữ liệu lớn đều TLE.
- Các test G4 còn lại chắc chắn sẽ WA hoặc TLE.
- Thuật toán X chỉ cần đổi một kiểu số là đạt toàn bài.

Bảng chỉ hướng vào những giả thuyết cần thử. Muốn xác nhận nguyên nhân, cần đối chiếu thuật toán, tài nguyên và các ca hợp lệ tự tạo.

## 6. Pending, Skipped và Not run không phải đều là thất bại đã quan sát

Tên gọi cụ thể tùy hệ thống, nhưng có thể phân biệt ý nghĩa:

| Tình trạng | Điều đã biết | Cách đọc thận trọng |
| --- | --- | --- |
| Đang chờ hoặc đang chạy | Chưa có kết quả cuối | Không chốt điểm hoặc nguyên nhân quá sớm |
| Bỏ qua sau test lỗi | Hệ thống đã đủ căn cứ loại nhóm hoặc lần nộp | Các test bỏ qua chưa tạo bằng chứng về hành vi của mã |
| Bỏ qua do phụ thuộc | Nhóm tiền đề chưa đạt | Xem luật phụ thuộc trước khi suy lỗi riêng của nhóm sau |
| Chưa có dữ liệu công bố | Giao diện không cho biết chi tiết | Không tự gán trạng thái từ màu hoặc ô trống |

Trong ví dụ X, nhóm G4 đã chắc chắn mất điểm theo luật tất cả hoặc không khi có một test TLE. Tuy nhiên, điều đó không có nghĩa từng test chưa chạy cũng thực sự TLE.

Ở thời điểm đang chấm, một nhóm chưa thấy lỗi có thể vẫn chưa chắc nhận điểm. Một test khó còn trong hàng đợi có thể làm kết quả thay đổi. Chỉ chốt bảng cuối khi trạng thái tổng hợp đã hoàn tất theo giao diện.

Nếu hệ thống gặp lỗi nội bộ hoặc báo chấm lại, xem thông tin do hệ thống cung cấp. Không tự coi một test không chạy vì sự cố là lỗi thuật toán của bạn, nhưng cũng không tự cộng điểm chưa được xác nhận.

## 7. Nhóm phụ thuộc: vượt test riêng có thể vẫn chưa được điểm

Xét một cấu hình khác, không phải bảng độc lập ở mục 5:

```text
Nhóm C: 30 điểm.
Nhóm D: 40 điểm, chỉ được điểm nếu cả C và các test riêng của D đều đạt.
```

Nếu C có một test WA, còn mọi test riêng của D đều AC, điểm D vẫn là `0` theo luật phụ thuộc đã nêu.

Nếu hệ thống không chạy test riêng của D sau khi C thất bại, bạn lại càng chưa biết D có tự vượt được chúng hay không. Đây là hai tình huống khác nhau về bằng chứng, dù cùng có thể dẫn đến `0` điểm D.

Có thể biểu diễn:

```text
eligible[D] = passed[C]
award[D] = weight[D] nếu eligible[D] và test_riêng[D] đều đạt,
           ngược lại theo luật nhóm là 0.
```

Quan hệ phụ thuộc có thể gồm nhiều nhóm và nhiều tầng. Đọc đúng chiều: “D cần C” không đồng nghĩa “C cần D”. Một nhóm đạt không tự bảo đảm mọi nhóm đứng trước hoặc sau trong danh sách đều đạt.

Khi ưu tiên sửa lỗi, sửa nhóm tiền đề có thể mở lại khả năng nhận nhiều điểm phụ thuộc. Nhưng giá trị thực tế còn phụ thuộc các test riêng của những nhóm đó; không cộng ngay toàn bộ điểm tương lai như thể đã được chứng minh.

## 8. Điểm từng phần có thể được tổng hợp theo nhiều công thức

Ngoài nhóm tất cả hoặc không, một bài có thể dùng:

- Tổng điểm các test theo trọng số.
- Điểm nhóm dựa trên test có kết quả thấp nhất.
- Một công thức dựa trên chất lượng nhiều phương án.
- Các ngưỡng điều kiện trước khi bắt đầu nhận điểm.

Ví dụ, giả sử ba test của một nhóm đều chấm chất lượng từ `0` đến `1`, và nhóm lấy giá trị nhỏ nhất nhân `30`. Các kết quả `1.0`, `0.8`, `1.0` cho `24` điểm theo công thức giả định này.

Nếu lấy trung bình thay vì nhỏ nhất, kết quả khác. Nếu dùng luật tất cả hoặc không cho test đúng/sai, cách diễn giải cũng khác. Tên “subtask” chưa quyết định công thức.

Với bài tối ưu chính xác, một phương án hợp lệ nhưng chưa tối ưu có thể bị coi là sai, không nhận “điểm gần đúng”. Chỉ bài được định nghĩa chấm chất lượng mới cho phép suy điểm từ chất lượng theo công thức tương ứng.

Khi cần kiểm tra một con số điểm, bắt đầu từ công thức rồi thay kết quả vào. Không đoán công thức ngược từ một con số duy nhất vì nhiều cấu hình có thể cho cùng kết quả ở lần nộp đó.

## 9. Phân biệt miền ràng buộc với kết quả quan sát trên bộ test

Bảng nhóm thường cho biết những miền mà một thuật toán có thể được chứng minh đủ tốt. Ví dụ, `n ≤ 3000` có thể gợi ý một hướng bậc hai, còn miền giá trị `{0, 1}` có thể gợi ý đếm hoặc công thức riêng.

Nhưng nhận điểm nhóm và chứng minh đúng trên toàn miền là hai loại bằng chứng:

- **Chứng minh:** thuật toán giải đúng mọi đầu vào thỏa miền và đáp ứng cận tài nguyên đã phân tích.
- **Kết quả chấm:** bản mã đã đạt các dữ liệu mà hệ thống dùng trong nhóm ở đợt đó.

Kết quả chấm giúp xác nhận cài đặt trong phạm vi đã kiểm tra. Nó không thay cho chứng minh, và không mở rộng bảo đảm sang miền ngoài nhóm.

### Vì sao nhóm nhỏ đạt mà nhóm cấu trúc đặc biệt vẫn sai?

G3 ở ví dụ có thể chứa dãy rất dài toàn `0`, `1`, trong khi G2 giới hạn `n ≤ 3000`. Hai nhóm không nhất thiết lồng nhau. Một mã có thể đúng trên nhỏ nhưng chậm trên lớn, hoặc có một nhánh tối ưu riêng cho dữ liệu nhị phân bị cài sai.

### Vì sao nhóm lớn đạt mà một nhóm nhỏ vẫn sai?

Có thể chương trình chọn thuật toán theo điều kiện và nhánh dành cho dữ liệu nhỏ bị lỗi. Cũng có thể bộ test lớn không chứa đúng trường hợp biên mà test nhỏ kiểm tra. Không được suy rằng nhãn “tổng quát” tự chứng minh mọi nhánh đặc biệt trong mã đều đúng.

Phân tích toàn bộ chương trình gồm cả điều kiện chọn nhánh và những cấp phát trước khi vào nhánh. Một mảng lớn có thể được tạo quá sớm, khiến chương trình thất bại dù nhánh dự kiến không cần nó.

## 10. Từ mô hình thất bại đến giả thuyết kiểm thử

Một mẫu kết quả có thể giúp chọn phép kiểm tra tiếp theo:

| Mẫu quan sát | Giả thuyết đáng kiểm tra | Chưa được khẳng định ngay |
| --- | --- | --- |
| Nhóm nhỏ AC, nhóm lớn TLE | Độ phức tạp hoặc chi phí ẩn tăng mạnh | Chắc chắn chỉ cần tối ưu nhập xuất |
| Test một bộ AC, nhiều bộ WA | Trạng thái chưa đặt lại hoặc đọc sai ranh giới | Hệ thống chấm có dữ liệu sai |
| Nhóm có số âm WA | Khởi tạo, điều kiện thuật toán hoặc phép chia có dấu | Mọi lỗi đều do tràn số |
| Nhóm giá trị lớn WA | Tổng, tích hoặc chuyển kiểu | Thuật toán đúng với mọi dữ liệu nhỏ |
| Mọi nhóm cùng CE | Mã chưa được chạy như dự kiến | Có thể suy test nào sẽ đúng |
| Một test RE, các test sau không chạy | Truy cập, vòng đời, cấp phát hoặc đệ quy | Các test sau cũng cùng nguyên nhân |
| Từng thuật toán riêng đúng, bản gộp mất nhóm | Điều kiện chọn nhánh hoặc dữ liệu dùng chung | Chỉ lỗi ở công thức chính |

Mỗi giả thuyết cần một ca hợp lệ có khả năng phân biệt. Ví dụ, nếu nghi kiểu tổng, tạo một dãy nhỏ gồm vài giá trị lớn để tổng vượt 32 bit. Nếu nghi chi phí bậc hai, tính số lượt và đo trên những kích thước đủ để nhận xu hướng.

Nếu một ca thất bại nhưng không biết đầu vào, đọc lại miền của nhóm và tự thiết kế những biên liên quan. Không cố suy nội dung chính xác chỉ từ số thứ tự test.

## 11. Số thứ tự test không phải đặc tả dữ liệu

Một hệ thống có thể đánh số test theo thứ tự lưu, thứ tự chạy, nhóm hoặc cách khác. Tên `test 7` không tự có nghĩa `n = 7`, dữ liệu thứ bảy trong đề hay bộ kiểm thử có đúng bảy phần tử.

Cũng không mặc định test sau luôn lớn hơn test trước. Có thể một test lớn đứng đầu, một ca nhỏ đặc biệt đứng cuối hoặc nhiều test có kích thước giống nhau nhưng cấu trúc khác.

Nếu hệ thống cho biết đầu vào gây sai, dùng nó trong phạm vi thể lệ cho phép. Nếu không công bố, ghi đúng thông tin đang có: “thất bại ở đơn vị mang nhãn 7”, không thêm một mô tả dữ liệu chưa quan sát.

Việc số thứ tự lỗi thay đổi sau bản sửa có thể có nhiều lý do: bạn đã sửa một lớp lỗi, tạo lỗi mới, hoặc thứ tự đánh giá và chấm lại khác. Hãy so phiên bản, trạng thái cuối và các ca cục bộ để kết luận.

Không thiết kế lời giải dựa vào một danh sách phỏng đoán về test ẩn. Thuật toán cần đúng trên miền đầu vào mà đề cho phép.

## 12. Đọc thời gian và bộ nhớ ở cấp test, nhóm và lần nộp

Các cột tài nguyên có thể báo:

- Thời gian của một test.
- Thời gian lớn nhất trong nhóm.
- Tổng hoặc một cách tổng hợp khác theo quy định.
- Bộ nhớ đỉnh của một tiến trình hoặc đại lượng do công cụ chấm theo dõi.

Cần đọc tên cột, đơn vị và tài liệu hệ thống. Nếu một lần nộp báo `100 ms`, không tự hiểu đó là tổng của mọi test, cũng không tự hiểu đó là test chậm nhất nếu chưa biết cách báo.

### Không cộng những cực đại không cùng phạm vi

Hai test chạy trong hai tiến trình riêng và lần lượt dùng tối đa `20 MiB`, `30 MiB` không có nghĩa chương trình cần giữ `50 MiB` cùng lúc. Ngược lại, nếu một đầu vào có nhiều bộ được lưu tích lũy, bộ nhớ có thể tăng qua các bộ trong cùng tiến trình.

Tương tự, một thống kê tổng thời gian và một thống kê lớn nhất theo test không thể so trực tiếp như cùng đại lượng.

### Giá trị hiển thị có thể bị làm tròn

Một thời gian rất nhỏ có thể được làm tròn về cùng một mức hiển thị với bản khác. Bộ nhớ có thể được báo theo đơn vị hoặc mức hạt nhất định. Khác biệt rất nhỏ trong giao diện chưa đủ để xếp hạng hiệu năng một cách chắc chắn.

Với test TLE, số hiển thị có thể phản ánh ngưỡng hoặc thời điểm tiến trình bị dừng, không phải thời gian chương trình cần để hoàn tất. Không lấy nó làm số đo hoàn chỉnh của thuật toán.

Các thông tin tài nguyên vẫn hữu ích để chọn vùng cần khảo sát cục bộ. Hãy dùng cùng dữ liệu, cấu hình và cách đo khi muốn so hai bản.

## 13. Điểm của một lần nộp khác điểm cuối của bài

Quay lại bảng độc lập ở mục 5, giả sử có ba lần nộp:

| Lần nộp | Nhóm đạt | Tổng điểm riêng |
| --- | --- | --- |
| X | G1, G2 | 30 |
| Y | G1, G2, G3 | 60 |
| Z | G1, G2, G4 | 70 |

Không có lần nào đạt đồng thời G3 và G4.

### 13.1. Lấy tổng điểm tốt nhất của một lần nộp

Điểm cuối là:

```text
max(30, 60, 70) = 70
```

Không tự ghép G3 từ Y với G4 từ Z để nói đã có `100` điểm.

### 13.2. Lấy kết quả tốt nhất theo từng nhóm

Nếu thể lệ cho phép giữ điểm tốt nhất theo từng nhóm qua nhiều lần nộp, bốn nhóm đều từng đạt, nên điểm cuối có thể là:

```text
10 + 20 + 30 + 40 = 100
```

Kết luận chỉ đúng với luật gộp đó và mọi điều kiện phụ thuộc liên quan. Không được mang cách gộp từ kỳ thi này sang kỳ thi khác.

### 13.3. Tính lần cuối hoặc một lần được chọn

Nếu chỉ tính lần cuối và thứ tự là X, Y, Z, điểm cuối là `70`. Nhưng nếu sau Z bạn nộp lại X, điểm có thể về `30` theo luật giả định.

Nếu được chọn một bản để chấm, còn phải hoàn thành thao tác chọn theo quy định. Một bản tốt đang lưu cục bộ chưa tự trở thành bản được tính điểm.

Lưu đúng nguồn của mỗi mốc điểm giúp bạn khôi phục và kiểm tra. Không chỉ nhớ “đã từng có 60 điểm” mà không biết đó là mã nào, ngôn ngữ nào và đợt chấm nào.

## 14. Điểm không tăng hoặc giảm sau sửa: cần đọc độ bao phủ

### Điểm giữ nguyên dù đã sửa một lỗi

Nhóm tất cả hoặc không còn một test khác sai, nên điểm nhóm vẫn bằng `0`. Nếu phản hồi chi tiết cho thấy test cũ đã được sửa, có tiến bộ nhưng chưa đạt điều kiện nhận điểm.

### Điểm giữ nguyên vì chỉ bao phủ lại nhóm đã đạt

Bạn đã có lời giải đúng G1 và G2. Viết một thuật toán khác chỉ đúng G1 không tự thêm điểm, vì không mở rộng miền nhóm được nhận.

### Điểm giảm vì làm hỏng một nhánh cũ

Một tối ưu cho dữ liệu lớn có thể thay đổi kiểu số, quy ước chỉ số hoặc khởi tạo, làm nhóm nhỏ thất bại. Khi tích hợp, chạy lại các ca từng tạo ra điểm ổn định, không chỉ ca mới.

### Điểm cuối khác điểm lần nộp mới nhất

Nếu hệ thống giữ lần tốt nhất hoặc giữ theo từng nhóm, điểm cuối có thể không giảm dù bản mới kém hơn. Điều đó không chứng minh bản mới an toàn. Nhìn cả điểm riêng và điểm được giữ.

### Điểm thay đổi sau chấm lại

Nếu dữ liệu hoặc bộ kiểm tra được cập nhật theo quy trình của kỳ thi, cùng mã có thể nhận kết quả mới. Ghi đợt và thời điểm kết quả nếu cần so lịch sử; đừng dùng một ảnh chụp cũ như kết quả cuối hiện tại.

Mỗi trường hợp cần một hướng điều tra khác. Điểm là giá trị tổng hợp; muốn hiểu thay đổi, phải nhìn nguồn tạo ra nó.

## 15. Quyết định sửa nhóm nào khi còn thời gian

Bạn có thể đánh giá từng hướng bằng:

1. Điểm bổ sung có thể nhận, không cộng lặp nhóm đã đạt.
2. Miền dữ liệu cần xử lý và điều còn thiếu trong chứng minh.
3. Thời gian tìm ý tưởng, cài đặt, kiểm thử và nộp.
4. Khả năng giữ đúng các nhóm hiện có khi tích hợp.
5. Phụ thuộc và luật gộp nhiều lần nộp.
6. Mức độ tin cậy của nguyên nhân lỗi đã phát hiện.

Một nhóm ít điểm nhưng có ca lỗi nhỏ, nguyên nhân rõ có thể là bước hợp lý trước một nhóm nhiều điểm mà chưa có hướng giải. Ngược lại, nếu đã biết thuật toán tổng quát và còn đủ thời gian kiểm tra, hoàn thiện nó có thể đơn giản hơn duy trì nhiều nhánh riêng.

Không dùng “đã vượt 90% test” làm lý do chắc chắn rằng chỉ cần sửa rất ít. Phần còn lại có thể kiểm tra một tính chất cốt lõi mà thuật toán chưa xử lý. Cũng không bỏ qua một nhóm chỉ vì điểm hiện tại bằng `0`; nhóm tất cả hoặc không có thể đã rất gần hoàn thiện.

Sau mỗi bản sửa, so những điều được chứng minh và được kiểm tra, không chỉ màu hoặc con số tổng.

## 16. Tạo bảng theo dõi có phân biệt bằng chứng

Một mẫu ghi nhận:

| Nhóm | Điều kiện | Điểm tối đa | Kết quả cuối | Bằng chứng cục bộ | Giả thuyết còn mở | Việc tiếp theo |
| --- | --- | --- | --- | --- | --- | --- |
| G1 | Ghi theo đề | Theo luật | Đạt hoặc lỗi thực tế | Ca đã kiểm tra | Chưa rõ thì ghi rõ | Một bước cụ thể |
| G2 | Ghi theo đề | Theo luật | Đạt hoặc lỗi thực tế | Ca đã kiểm tra | Chưa rõ thì ghi rõ | Một bước cụ thể |

Điền kết quả hệ thống đúng như được báo. Không biến “thuật toán dự kiến đủ nhóm” thành “nhóm đã AC” nếu chưa nộp hoặc chưa chấm xong.

Với mỗi lần nộp, giữ thêm:

```text
Bản mã và ngôn ngữ.
Thời điểm, giai đoạn hoặc đợt chấm nếu có liên quan.
Điểm riêng lần nộp.
Điểm cuối đang được giữ theo luật nào.
Test hoặc nhóm thất bại đầu tiên được công bố.
Thay đổi so với bản ổn định trước đó.
```

Nếu hệ thống không công bố từng test, đừng tạo cột chi tiết giả. Có thể ghi “chỉ biết nhóm WA” rồi dùng ca tự tạo để phân tích. Sự rõ ràng về thông tin còn thiếu giúp tránh kết luận quá mức.

## 17. Từ một nhóm thất bại đến ca tái hiện

Giả sử một lời giải tổng đoạn tĩnh đạt nhóm nhỏ nhưng sai nhóm có giá trị lớn. Có thể thực hiện:

1. Tính cận tổng và kiểm tra kiểu của phép cộng trung gian.
2. Tạo một dãy ngắn có vài phần tử gần cận lớn.
3. Hỏi cả đoạn để tổng vượt kiểu số hẹp đang nghi ngờ.
4. So với phép tính tay hoặc bản dùng biểu diễn đủ rộng.
5. Nếu xác nhận, sửa toán hạng và biến lưu phù hợp rồi chạy lại.

Nếu ca không làm lỗi xuất hiện, giả thuyết chưa được xác nhận. Tiếp tục kiểm tra các nguyên nhân khác như chỉ số, đọc dữ liệu hoặc nhánh đặc biệt. Không coi màu của nhóm là một chứng minh rằng chắc chắn tràn số.

Với TLE, cần tính số lượt của thuật toán và xem dữ liệu gây nhiều công việc nhất. Nếu mỗi test riêng nhỏ nhưng có nhiều bộ trong một tệp, tổng chi phí và bước đặt lại dữ liệu có thể là nguyên nhân.

Với bài dựng phương án, bộ kiểm tra cục bộ cần xác nhận mọi điều kiện của phương án và giá trị mục tiêu nếu có. So với đúng một đáp án mẫu không đủ khi đề cho nhiều phương án.

Ca tái hiện nên giữ nguyên miền hợp lệ của nhóm đang xét. Một phản ví dụ dùng số âm không bác bỏ lời giải của nhóm bảo đảm không âm; nó chỉ kiểm tra giới hạn áp dụng của thuật toán ngoài nhóm.

## 18. Những thói quen đọc kết quả cần điều chỉnh

| Thói quen | Vấn đề | Điều chỉnh |
| --- | --- | --- |
| Chỉ đếm test xanh | Bỏ trọng số và luật nhóm | Tính từ công thức điểm |
| Xem ô bỏ qua là một lỗi đã chạy | Thêm bằng chứng không có | Ghi rõ lý do chưa chạy nếu được biết |
| Suy dữ liệu từ số thứ tự test | Nhãn không phải kích thước | Dùng ràng buộc và ca tự tạo |
| Nhìn điểm cuối mà bỏ điểm bản mới | Có thể hệ thống đang giữ bản cũ tốt hơn | Theo dõi cả hai cấp |
| Cộng nhóm giữa các lần nộp theo trực giác | Có thể trái luật gộp | Xác nhận cơ chế tính điểm cuối |
| Sửa chỉ để khớp mẫu điểm | Không tạo thuật toán đúng trên miền | Sửa theo nguyên nhân và chứng minh |
| Đoán mọi lỗi lớn là thời gian | Có thể sai số, kiểu, nhánh hoặc đầu ra | Đọc trạng thái test và tài nguyên riêng |
| Ghi “đã giải nhóm” khi mới có ý tưởng | Nhầm kế hoạch với kết quả | Phân biệt chứng minh, mã, kiểm thử và chấm |

## 19. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Trọng số.** Một bài có năm test, bốn test đầu mỗi test `5` điểm, test cuối `80` điểm. Bản nộp đạt bốn test đầu. Tỉ lệ test đạt và số điểm có bằng nhau không?

**Bài 2 — Nhóm tất cả hoặc không.** Nhóm `30` điểm có bốn test, ba AC và một WA. Điểm nhóm bằng bao nhiêu theo luật này? Nếu sửa một trong hai test sai của một nhóm khác mà vẫn còn một test sai, điểm nhóm đó có nhất thiết tăng không?

**Bài 3 — Bỏ qua.** Test đầu một nhóm TLE, hai test sau không chạy vì nhóm đã bị loại. Có thể ghi cả ba đều TLE không? Điều gì đã chắc chắn về điểm nhóm, điều gì chưa biết về hành vi trên hai test sau?

**Bài 4 — Phụ thuộc.** D có `40` điểm và cần C đạt cùng toàn bộ test riêng D đạt. C thất bại, test riêng D đều AC. D nhận bao nhiêu theo luật đã cho? Có thể nói test riêng D sai không?

**Bài 5 — Gộp lần nộp.** Theo bảng ở mục 13, X được `30`, Y được `60`, Z được `70`. Nếu lấy tổng tốt nhất của một lần, kết quả là bao nhiêu? Nếu cho lấy tốt nhất từng nhóm độc lập, kết quả khác thế nào?

**Bài 6 — Số test.** Hệ thống báo sai ở `test 12`. Có thể kết luận đầu vào có `n = 12` hoặc đó là test lớn thứ mười hai không? Thông tin nào mới đủ để nói về kích thước hoặc cấu trúc?

**Bài 7 — Tài nguyên.** Hai test chạy trong hai tiến trình riêng có đỉnh bộ nhớ `20 MiB`, `30 MiB`. Có tự cộng thành yêu cầu `50 MiB` cùng lúc không? Nếu một số đo là tổng thời gian, số khác là thời gian lớn nhất theo test, có so trực tiếp được không?

**Bài 8 — Chẩn đoán.** Nhóm nhỏ đạt, nhóm giá trị lớn WA. Hãy nêu một giả thuyết về kiểu số và một ca kiểm tra nhỏ để xác nhận, đồng thời giải thích vì sao trạng thái nhóm chưa đủ kết luận nguyên nhân.

**Bài 9 — Điểm không đổi.** Bạn sửa một lỗi đã có ca tái hiện, test đó chuyển AC nhưng điểm vẫn giữ nguyên. Nêu một cách tổ chức nhóm có thể giải thích điều này mà không cần giả định bản sửa vô ích.

### Gợi ý tự đối chiếu

1. Đạt `4/5 = 80%` số test nhưng chỉ được `20/100` điểm. Trọng số khác nhau làm hai tỉ lệ khác nhau.
2. Nhóm đầu được `0`. Nhóm khác vẫn có thể giữ `0` nếu luật yêu cầu mọi test đều đạt; sửa một lỗi chưa đủ hoàn thành nhóm.
3. Không. Nhóm đã mất điểm do một TLE trong luật tất cả hoặc không, nhưng chưa biết hai test không chạy sẽ có hành vi gì.
4. D được `0` do điều kiện C chưa đạt. Test riêng D đã AC theo quan sát, không được đổi thành một kết luận chúng sai.
5. Lấy lần tốt nhất cho `70`. Lấy tốt nhất từng nhóm trong cấu hình độc lập đã nêu cho `100`, vì G3 từng đạt ở Y và G4 từng đạt ở Z; chỉ dùng cách này nếu thể lệ cho phép.
6. Không. Cần dữ liệu được công bố hoặc một mô tả chính thức về test. Số thứ tự tự nó chỉ là nhãn theo giao diện.
7. Không tự cộng các đỉnh của những lần chạy không cùng tồn tại. Thời gian tổng và lớn nhất cũng khác phạm vi, cần đọc đúng quy tắc trước khi so.
8. Có thể tổng hoặc tích trung gian vượt kiểu hẹp. Một dãy ba giá trị `1000000000` cùng truy vấn cả đoạn cho tổng `3000000000`, giúp kiểm tra tổng 32 bit trong môi trường tương ứng. Nhóm lớn còn có thể thất bại do lỗi khác, nên cần ca và đối chiếu để xác nhận.
9. Nhóm tất cả hoặc không vẫn còn một test khác không đạt, hoặc bản sửa chưa mở rộng nhóm được nhận điểm. Tiến bộ ở một test và tăng điểm là hai quan sát khác nhau.

Đọc kết quả theo test và subtask là quá trình giải mã đúng luật tổng hợp trước khi tìm nguyên nhân trong mã. Hãy phân biệt phần đã chạy với phần chưa chạy, điểm lần nộp với điểm cuối, và phản hồi thực tế với giả thuyết. Khi mỗi kết luận gắn với một cấp kết quả và một bằng chứng rõ, bạn sẽ chọn bước sửa và chiến lược lấy điểm có căn cứ hơn.