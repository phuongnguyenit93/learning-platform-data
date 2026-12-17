# Cân bằng sức mạnh, chi phí, tốc độ và thời gian hồi

> **Trọng tâm bài học:** So sánh các kỹ năng trong trò chơi bằng lợi ích hữu ích, phí đã trả và thời điểm có kết quả trong cùng một cửa sổ, thay vì chỉ nhìn lượng danh nghĩa hoặc một tỉ lệ dài hạn. **Nguyên tắc cốt lõi:** Khóa đơn vị, thứ tự sự kiện và hợp đồng hồi trước khi đổi một tham số; kết quả mô phỏng chỉ kiểm chứng mô hình đã khai báo, không thay bằng chứng về người chơi.

## Mục tiêu học tập

1. Lập bảng thông số có đơn vị, phân biệt lợi ích mỗi lần dùng với lợi ích thực nhận.
2. Viết hợp đồng thời gian: lúc trả phí, lúc có kết quả, lúc hết khóa và lúc hồi lượt.
3. Tính cận năng suất khi bị giới hạn bởi hành động, bộ hồi hoặc nguồn năng lượng.
4. Giải thích vì sao cùng cấu hình có thể mạnh ở cửa sổ một giây nhưng yếu khi nguồn lực hữu hạn.
5. Lọc lựa chọn bị trội theo các chỉ tiêu đã khai báo mà không kết luận toàn cục.
6. Dùng mô phỏng có kiểm thử để đề xuất một thay đổi rồi nêu phần vẫn phải thử trong bản chơi thật.

## 1. Bối cảnh và kiến thức đầu vào

Một kỹ năng tưới được 54 đơn vị nước không tự động tốt hơn kỹ năng tưới 12 đơn vị. Nó có thể tiêu hết năng lượng dự trữ, ra kết quả chậm hơn nhu cầu hiện tại, hoặc đổ phần lớn nước vào một chậu chỉ còn thiếu 12 đơn vị. Ngược lại, kỹ năng nhỏ có thể rất tiết kiệm nhưng không xử lý kịp một đợt nhu cầu lớn.

Cân bằng không phải ép mọi lựa chọn có cùng một thương số. Đó là tạo ra những đánh đổi có ý nghĩa rồi kiểm tra chúng trong những điều kiện đã nêu rõ. Bài này dùng các kỹ năng hoàn toàn hư cấu của robot làm vườn để phân tích lượng hiệu quả, năng lượng, tốc độ ra kết quả, thời gian khóa hành động, thời gian hồi và số lượt tích trữ.

Mọi số liệu, cây trồng, mô hình và kết quả chạy dưới đây là ví dụ học tập tự xây dựng. Chúng không mô tả hệ thống tưới ngoài đời, không phải dữ liệu người chơi thật và không chứng minh một trò chơi đã cân bằng hoặc dễ tiếp cận.

Bạn cần biết biến, mảng, hàm, điều kiện, vòng lặp và phép chia có đơn vị. Phần thực hành dùng JavaScript trên Node.js, không cần engine, thư viện ngoài hay tài khoản dịch vụ.

“Sức mạnh” là tên ngắn cho khả năng tạo kết quả trong trò chơi. Tưới nước, mở thêm lựa chọn, tiết kiệm thao tác và rút ngắn thời gian hoàn thành có thể là các lợi ích khác nhau. Chỉ cộng hoặc so trực tiếp khi đã xác định ý nghĩa và điều kiện quy đổi.

## 2. Đổi câu hỏi từ “cái nào mạnh nhất?” sang “mạnh theo cách nào?”

### 2.1. Lợi ích là một vector

| Thành phần | Ví dụ đơn vị | Câu hỏi |
|---|---|---|
| Lượng danh nghĩa mỗi lần | Nước/lần commit | Một lần hoàn tất tạo bao nhiêu? |
| Lượng hữu ích | Nước thực nhận | Có bị vượt nhu cầu hoặc vô hiệu không? |
| Thời gian đến kết quả đầu | Tick hoặc giây | Có kịp cơ hội đang mở không? |
| Thời gian chiếm kênh hành động | Tick hoặc giây | Khi nào được bắt đầu việc khác? |
| Phí dùng | Năng lượng/lần bắt đầu | Một lần thử chiếm bao nhiêu nguồn lực? |
| Khoảng hồi một lượt | Tick hoặc giây | Bộ hồi trả lượt nhanh đến đâu? |
| Dung lượng lượt | Lượt | Giữ được bao nhiêu cơ hội để dồn lúc cần? |
| Điều kiện sử dụng | Tập điều kiện | Cần đứng yên, ở gần hay có đối tượng phù hợp? |

Hai lựa chọn cùng đạt 15 nước/giây trên giấy vẫn có thể khác đáng kể: một lựa chọn ra nước sớm với khoản phí nhỏ; lựa chọn kia chứa hai lượt để dồn sau quãng di chuyển. Trước khi làm chúng giống nhau, hãy hỏi sự khác biệt có tạo ra lựa chọn thật và truyền đạt được cho người chơi không.

### 2.2. Phí không chỉ là năng lượng

Trong quan hệ chi phí–lợi ích, thời gian và cơ hội cũng là ràng buộc. Ian Schreiber trình bày cách tư duy theo đường chi phí thay vì định giá từng lựa chọn hoàn toàn riêng lẻ. Bài này dùng đó làm khung so sánh; các công thức nhà kính là mô hình riêng, không phải thông số được nguồn ấy xác nhận. [Bài gốc về cost curves](https://gamebalanceconcepts.wordpress.com/2010/07/21/level-3-transitive-mechanics-and-cost-curves/).

Trong ví dụ:

- Trả 18 năng lượng có thể khiến robot chưa dùng được công cụ khác.
- Chờ 0,6 giây mới có nước có thể bỏ lỡ cửa sổ 0,3 giây.
- Giữ hai lượt hữu ích trước đợt nhu cầu, nhưng bộ hồi đang đầy không tích thêm vô hạn.
- Khóa kênh hành động một giây có thể chậm tương tác tiếp theo, dù nước đã xuất hiện ở giây 0,6.

Không tính một khoản phí hai lần. Nếu thời gian niệm đã nằm trong thời gian khóa toàn bộ, không cộng nguyên thời gian khóa đó thêm lần nữa vào chu kỳ.

### 2.3. Tỉ lệ bằng nhau chưa phải vai trò bằng nhau

A tưới 10 nước, tốn 2 năng lượng; B tưới 50 nước, tốn 10 năng lượng. Cả hai cùng đạt 5 nước/năng lượng. Nhưng:

- Chậu thiếu 10: A đủ, B dư 40 nếu lượng dư không giữ được.
- Chỉ có một cơ hội dùng: B tạo nhiều nước hơn.
- Dung lượng năng lượng chỉ 8: B không dùng được dù tổng hồi trong cả phút rất lớn.
- B có kết quả sau khi cơ hội khép lại: lượng hữu ích trong cửa sổ bằng không.
- Nếu A bắt buộc thao tác lặp quá nhanh, cách sửa đầu tiên có thể là giữ để lặp, không phải tăng lượng.

So lợi ích trong cùng điều kiện. Cấu hình “thắng” do được cấp nguồn lực ban đầu khác không phải bằng chứng riêng về năng suất bền vững.

## 3. Khóa hợp đồng thông số trước khi sửa con số

### 3.1. Đơn vị và cấu hình nền

Mô hình chạy tick cố định, **một tick bằng 100 ms thời gian mô phỏng**. Năng lượng và lượng nước là số nguyên trong miền giới hạn. Mỗi lần thử trang bị một kỹ năng, không đổi trong cửa sổ đo.

| ID | Tên gợi nhớ | Nước/lần commit | Phí/lần bắt đầu | Niệm | Hồi phục sau commit | Hồi một lượt | Lượt tối đa |
|---|---|---:|---:|---:|---:|---:|---:|
| giot | Giọt nhỏ | 12 | 3 | 1 tick | 1 tick | 8 tick | 1 |
| phun | Phun gọn | 30 | 9 | 3 tick | 2 tick | 20 tick | 2 |
| song | Sóng tưới | 54 | 18 | 6 tick | 4 tick | 35 tick | 1 |

Tên “phun” không có nghĩa đã mô phỏng một vùng phủ hình học. Mọi kết quả đi vào một bể nhu cầu trừu tượng. Việc bao phủ nhiều chậu, đi bộ, chọn mục tiêu, địa hình và hiệu ứng thị giác chưa được đưa vào.

Các trường:

- `amount`: lượng danh nghĩa tạo ra khi commit.
- `cost`: phí trả một lần khi bắt đầu hợp lệ.
- `cast`: số tick từ bắt đầu đến commit.
- `recovery`: số tick khóa tiếp sau commit.
- `recharge`: số tick để bộ hồi nối tiếp trả một lượt.
- `capacity`: số lượt chứa được, ban đầu đầy.

Bắt đầu ở tick `s` nghĩa là kết quả ở `s + cast`, hết khóa ở `s + cast + recovery`. Nếu bộ hồi đang rảnh, nó bắt đầu hồi để trả lượt ở `s + recharge`.

Các mốc thuộc **đồng hồ mô phỏng**, không phải thời gian hệ điều hành hay số khung hình đã vẽ.

### 3.2. Thứ tự một tick là một phần của luật

1. Nếu không phải tick 0, hồi năng lượng rồi chặn ở dung lượng tối đa.
2. Trả lượt đến hạn.
3. Commit hành động chờ đến hạn, tính nước hữu ích và dư.
4. Nếu còn nhu cầu, hết khóa, không còn commit chờ, đủ lượt và năng lượng, bắt đầu ngay lần mới.

“Bắt đầu ngay” là chính sách tham lam lý tưởng để khảo sát công suất, không mô hình hóa người chơi thật. Nó không đổi công cụ, không chờ cơ hội tốt hơn và không biết trước mẻ niệm sẽ vượt cửa sổ.

Thứ tự cho phép dùng lượt vừa hồi ở chính tick trả. Nếu `recovery = 0`, có thể bắt đầu lần tiếp theo ở tick commit. Vì `cast >= 1`, không có chuỗi commit vô hạn trong một tick.

Nếu sản phẩm trả phí ở commit, hoàn phí khi hủy hoặc bắt đầu hồi sau hồi phục, phải đổi hợp đồng và fixtures. Không giữ bảng kết quả cũ rồi gắn nhãn mới cho timer.

### 3.3. Cửa sổ nửa kín

Với `horizon = H`, xử lý các tick \(0,1,\ldots,H-1\). Sự kiện ở tick `H` không thuộc cửa sổ \([0,H)\).

Sóng tưới commit ở tick 6: cửa sổ 6 tick chưa nhận nước, cửa sổ 7 tick đã nhận. Hành động đã bắt đầu nhưng chưa commit khi hết cửa sổ được ghi `pending`. Phí vẫn thuộc `spent`; không tự hoàn lại.

Đây là hạch toán cuối kỳ, không phải tuyên bố hành động đã bị hủy. Cũng không được gọi toàn bộ phí đang chờ là lãng phí vĩnh viễn: cửa sổ có thể chỉ kết thúc sớm hơn kết quả.

### 3.4. Hồi nối tiếp khác hồi song song

Phun gọn có hai lượt và một bộ hồi nối tiếp:

- Tick 0: dùng lượt thứ nhất, hẹn một lượt ở tick 20.
- Tick 5: hết khóa, dùng lượt thứ hai; không dời mốc 20.
- Tick 20: trả một lượt; vẫn thiếu lượt nên hẹn tiếp ở tick 40.
- Dùng lượt vừa trả ở tick 20.
- Tiếp tục bị giới hạn bởi bộ hồi nối tiếp.

Nếu mỗi lượt tiêu có timer riêng, lượt dùng ở tick 5 có thể trả ở tick 25. Đó là thiết kế hồi song song. Cùng `capacity = 2` và `recharge = 20` không làm hai hệ tương đương.

Bộ hồi ngừng khi đầy. Thời gian chờ khi đầy không trở thành tín dụng để hoàn lại nhiều lượt ngay sau lần dùng tiếp theo.

## 4. Tính nhanh để biết mô phỏng nên cho kết quả nào

### 4.1. Chu kỳ khi không thiếu năng lượng

Với một lượt, hồi bắt đầu lúc dùng:

\[
P=\max(T_{\text{cast}}+T_{\text{recovery}},T_{\text{recharge}}).
\]

Giả định không gián đoạn, luôn còn nhu cầu và đủ năng lượng đúng lúc. Hai khoảng chờ diễn ra đồng thời, không cộng cả hai.

Giọt nhỏ có \(P=\max(0{,}1+0{,}1;0{,}8)=0{,}8\) giây, tương ứng \(12/0{,}8=15\) nước/giây. Sóng tưới tương ứng \(54/3{,}5\approx15{,}43\) nước/giây.

Phun gọn dồn được hai lượt đầu, nhưng bộ hồi nối tiếp về dài hạn chỉ trả một lượt mỗi 2 giây. Khóa 0,5 giây ngắn hơn 2 giây nên mức dài hạn danh nghĩa bị chặn ở \(30/2=15\) nước/giây. Lượt tích ban đầu làm lệch kết quả hữu hạn, không nhân đôi năng suất vô hạn.

Nếu niệm 3 tick, hồi phục 2 tick, hồi lượt 1 tick, tiếp tục giảm hồi lượt không rút ngắn khóa 5 tick. Cải thiện thứ không còn là nút thắt có thể không đổi đầu ra.

### 4.2. Giới hạn năng lượng

Với nguồn hồi trung bình \(R\) năng lượng/giây và phí \(C\):

\[
f_E\leq R/C.
\]

Cận tần suất bền vững cho bộ hồi nối tiếp:

\[
f\leq\min\left(
\frac{1}{T_{\text{cast}}+T_{\text{recovery}}},
\frac{1}{T_{\text{recharge}}},
\frac{R}{C}
\right).
\]

Nhân với lượng mỗi lần cho cận năng suất danh nghĩa dài hạn. Không áp trực tiếp cho đầu trận có bình đầy và nhiều lượt. Không gọi đây là kết quả chính xác khi hồi rời rạc, dung lượng bão hòa hoặc nhu cầu thay đổi.

Nếu \(R=3\) năng lượng/giây, các cận do năng lượng của Giọt nhỏ, Phun gọn, Sóng tưới lần lượt là 12, 10, 9 nước/giây. Giọt nhỏ có ưu thế nhờ 4 nước/năng lượng, dù lượng mỗi lần thấp nhất.

### 4.3. Cận số commit hữu hạn

Đặt \(L=H-1-\text{cast}\): tick bắt đầu muộn nhất để commit kịp cửa sổ. Nếu \(L<0\), không có commit.

Các cận riêng:

\[
N_{\text{lock}}=1+\left\lfloor
\frac{L}{\text{cast}+\text{recovery}}\right\rfloor,
\qquad
N_{\text{charge}}=\text{capacity}+
\left\lfloor\frac{L}{\text{recharge}}\right\rfloor,
\]

\[
N_{\text{energy}}=
\left\lfloor\frac{E_0+\text{regen}\cdot L}{\text{cost}}\right\rfloor.
\]

Cận năng lượng bỏ qua hồi bị mất khi đầy nên có thể rộng. Cận lượt chưa ép các lượt ban đầu giãn nhau bởi khóa, nên cũng chỉ là cận.

\[
W_{\text{useful}}\leq
\min\left(D,\text{amount}\cdot
\min(N_{\text{lock}},N_{\text{charge}},N_{\text{energy}})\right).
\]

Nếu phí lớn hơn dung lượng bình, không thể bắt đầu dù tổng hồi rất lớn. Mã xử lý riêng. Những cận này phát hiện mâu thuẫn số học, không chứng minh mô hình khớp sản phẩm.

### 4.4. Độ nhạy ở biên cửa sổ

Giảm hồi Sóng tưới từ 35 xuống 34 tick là giảm khoảng 2,86%. Trong 600 tick, số commit tăng 17 lên 18, lượng tăng 918 lên 972, khoảng 5,88%.

Đây là hiệu ứng một sự kiện đi qua biên, không phải lỗi phần trăm. Kéo cửa sổ cấu hình gốc từ 601 lên 602 tick cũng nhận thêm commit ở tick 601.

Vì thế cần nhiều độ dài cửa sổ, báo cáo starts/commits/pending và kiểm tra cách làm tròn khi đổi phân giải tick. Không chọn một mốc đo chỉ vì nó ủng hộ phương án muốn chứng minh.

## 5. Từ đầu ra danh nghĩa đến giá trị thực tế

### 5.1. Phần dư không có cùng giá trị với phần cần

Ở mỗi commit:

\[
W_{\text{useful}}=\min(\text{amount},\text{remainingDemand}),
\quad
W_{\text{overflow}}=\text{amount}-W_{\text{useful}}.
\]

Nhu cầu chỉ giảm, không tăng trở lại. Khi đã đủ, không bắt đầu thêm lần mới.

| Kỹ năng | Nước danh nghĩa | Hữu ích khi thiếu 12 | Dư | Phí |
|---|---:|---:|---:|---:|
| Giọt nhỏ | 12 | 12 | 0 | 3 |
| Phun gọn | 30 | 12 | 18 | 9 |
| Sóng tưới | 54 | 12 | 42 | 18 |

Chỉ ghi `raw = 54` sẽ phóng đại giá trị trong cảnh này. Nhưng trò chơi cho phép chuyển dư sang chậu khác có hợp đồng khác; bảng không chứng minh mọi công cụ lớn đều lãng phí.

### 5.2. “Tốc độ” có nhiều nghĩa

“Tăng tốc 20%” phải chỉ ra:

1. Giảm niệm để có kết quả sớm.
2. Giảm tổng niệm+hồi phục để được bắt đầu tiếp sớm.
3. Giảm hồi lượt để nguồn cung lượt nhanh hơn.

Giảm thời gian 20% làm tốc độ nghịch đảo tăng 25%: \(1/(0{,}8T)=1{,}25/T\). Tăng tốc độ 20% tương ứng thời gian \(T/1{,}2\), giảm khoảng 16,67%. Mô tả, tooltip và dữ liệu phải thống nhất.

Không lấy số frame hoạt ảnh chia FPS hiện tại để suy ra luật niệm. Blend, tốc độ phát và phần trình bày không nên âm thầm trở thành nguồn thời gian của cân bằng.

### 5.3. Hạch toán năng lượng

- `spent`: phí mọi lần đã bắt đầu.
- `regenAccepted`: hồi thực vào bình.
- `regenLost`: hồi bị chặn do đầy.
- `energy`: còn lại.
- `pending`: đã trả phí, chưa nhận nước trong cửa sổ.

\[
E_{\text{final}}=E_0+\text{regenAccepted}-\text{spent},
\]
\[
\text{regenAccepted}+\text{regenLost}
=\text{regen}\cdot(H-1).
\]

Không xóa phí đang chờ để làm tỉ lệ đẹp hơn. Không suy chi phí bằng cách chỉ đếm log commit.

### 5.4. Những trục mô hình chưa biết

Bể nhu cầu không mô tả tưới trúng/trượt, vùng phủ, đường đi, báo hiệu, thao tác tay cầm/cảm ứng, sự hài lòng hay công bằng cảm nhận.

Nếu mở rộng nhiều chậu, phải quy định chia lượng và chặn dư từng chậu. Nếu thêm xác suất thành công, ghi cách đo hoặc đánh dấu giả định. Tỉ lệ giả định 80% không phải số liệu người chơi.

Giữ các trục chưa mô hình hóa trong bảng giả định. Đừng bù bằng một hệ số “cảm giác” bí mật rồi gọi kết quả cuối là khách quan.

## 6. Sản phẩm mẫu: ba kỹ năng trong năm cảnh độc lập

### 6.1. Đầu vào và tiêu chí

Mỗi dòng là một lần chạy mới, đầy lượt ban đầu; không nối số dư từ dòng trước.

**Sản phẩm đầu-cuối:** chương trình Node.js ở mục 7 nhận ba cấu hình kỹ năng và năm cấu hình cảnh dưới đây, xuất đối tượng `report` chứa `results` và `pareto` cho từng cảnh, đồng thời chạy các bất biến. Mỗi kết quả phải có lượng hữu ích, phí đã trả, tick commit đầu, số starts/commits/pending và lượng dư để đối chiếu các bảng ở mục 6.2 và 7.1; đọc xong báo cáo mới xét ứng viên sửa một tham số ở mục 6.5. Cửa sổ ngắn hơn niệm, bình nhỏ hơn phí và nhu cầu bằng 0 là các nhánh biên phải được xử lý bằng kết quả nhất quán, còn cấu hình sai miền số phải bị từ chối rõ ràng.

| Cảnh | Cửa sổ | Bình tối đa/ban đầu | Hồi mỗi tick sau tick 0 | Nhu cầu |
|---|---:|---:|---:|---:|
| quick | 3 tick = 0,3 giây | 18/18 | 1 | 1.000.000 |
| short | 10 tick = 1 giây | 18/18 | 1 | 1.000.000 |
| scarce | 50 tick = 5 giây | 18/18 | 0 | 1.000.000 |
| tiny | 10 tick = 1 giây | 18/18 | 1 | 12 |
| long | 600 tick = 60 giây | 18/18 | 1 | 1.000.000 |

Một triệu chỉ giúp không bão hòa trong ví dụ. Một năng lượng/tick tương ứng 10 năng lượng/giây, không phải 1.

So sánh ba trục: tăng nước hữu ích; giảm phí đã trả; giảm tick commit đầu, với chưa commit là \(+\infty\). Đây là tập chỉ tiêu công khai, không phổ quát.

### 6.2. Kết quả cần tái hiện

Mỗi ô là **nước hữu ích / năng lượng đã trả**:

| Cảnh | Giọt nhỏ | Phun gọn | Sóng tưới |
|---|---:|---:|---:|
| quick | 12 / 3 | 0 / 9 | 0 / 18 |
| short | 24 / 6 | 60 / 18 | 54 / 18 |
| scarce | 72 / 18 | 60 / 18 | 54 / 18 |
| tiny | 12 / 3 | 12 / 9 | 12 / 18 |
| long | 900 / 225 | 930 / 279 | 918 / 324 |

Commit đầu lần lượt ở tick 1, 3 và 6 nếu kịp cửa sổ. Hai lựa chọn chưa commit ở `quick` vẫn có một lần bắt đầu đang chờ.

Phun gọn commit ở tick 3 và 8 trong `short`. Hai lượt tích sẵn tạo 60 nước dù nguồn hồi dài hạn không hơn Giọt nhỏ.

Trong `long`, Sóng tưới bắt đầu 18 lần, commit 17 lần. Lần cuối bắt đầu tick 595, hẹn commit tick 601, chưa thuộc cửa sổ. Vì thế phí là \(18×18=324\), không phải \(17×18=306\).

### 6.3. Pareto chỉ nói về trục đã chọn

A trội B nếu không tệ hơn trên mọi trục, tốt hơn ít nhất một trục. Hai kết quả bằng hoàn toàn không trội nhau theo định nghĩa này.

Trong `short`, Phun gọn có nhiều nước hơn Sóng tưới, cùng phí và kết quả sớm hơn, nên Sóng tưới bị trội. Giọt nhỏ vẫn trên đường Pareto vì rẻ và sớm dù lượng thấp.

Trong `scarce`, Giọt nhỏ trội cả hai. Trong `tiny`, nó cho cùng lượng hữu ích nhưng ít phí, sớm hơn. Trong `long`, Phun gọn trội Sóng tưới theo bộ ba 930 so với 918 nước, phí 279 so với 324, tick đầu 3 so với 6.

Đó là tín hiệu điều tra vai trò Sóng tưới. Chưa chứng minh mọi chính sách dùng nó đều kém vì chỉ khảo sát một chính sách và tập cảnh hữu hạn.

### 6.4. Phản ví dụ về ngữ cảnh

Một nhiệm vụ khác cho đúng một lệnh ở tick 0, đòi ít nhất 50 nước trước tick 8; không lệnh thứ hai, đủ 18 năng lượng, không bão hòa:

- Giọt nhỏ: 12 ở tick 1.
- Phun gọn: 30 ở tick 3.
- Sóng tưới: 54 ở tick 6.

Chỉ Sóng tưới đáp ứng. Đây là nhiệm vụ một-lệnh mới, không phải kết quả chính sách lặp `simulate`. Nó cho thấy kết luận trội phụ thuộc ngữ cảnh.

Không nên tạo màn kỳ quặc để bào chữa mọi kỹ năng yếu. Phải xét hoàn cảnh ấy có thuộc trải nghiệm cốt lõi và đọc được không. Không tước tùy chọn giữ để lặp hay hỗ trợ thao tác khỏi công cụ khác để tạo lợi thế giả cho công cụ lớn.

### 6.5. Ứng viên sửa có thể kiểm tra

Tăng duy nhất `amount` của Sóng tưới từ 54 lên 63:

- Lượng mỗi commit tăng khoảng 16,67%.
- `short`: 63 nước, phí 18, tick đầu 6.
- `long`: \(17×63=1.071\) nước, phí 324, còn một lần chờ.
- `scarce`: 63, vẫn dưới 72 của Giọt nhỏ.
- `tiny`: 12 hữu ích, dư 51.

Đường Pareto `short` mới chứa cả ba: Giọt nhỏ rẻ/sớm; Phun gọn sớm hơn Sóng tưới; Sóng tưới nhiều nước hơn Phun gọn. Đây là ứng viên để thử, không phải cân bằng cuối.

Sửa một trục giúp giải thích nguyên nhân. Đồng thời tăng lượng, giảm phí, rút niệm và tăng lượt sẽ làm khó xác định yếu tố cải thiện hay vượt mức.

### 6.6. Lý do chọn mô hình và giới hạn

1. Tick nguyên làm rõ biên; chưa biểu diễn hoạt ảnh hay thời điểm liên tục.
2. Một kỹ năng mỗi lần tách được công suất; chưa thấy combo, đổi công cụ.
3. Hồi nối tiếp phân biệt lượng tích sẵn và tốc độ cung cấp; không áp sang hồi song song.
4. Phí ở bắt đầu buộc nhận diện kết quả chờ; không che khoản chi chưa tạo hiệu quả.
5. Nhu cầu hữu hạn thể hiện bão hòa; chưa mô phỏng vùng phủ.
6. Ba trục Pareto tránh trọng số bí mật; không tự quyết định người chơi nên chọn gì.

Nếu yêu cầu thêm đối tượng di chuyển, gián đoạn hoặc nhiều kỹ năng, mở rộng hợp đồng và fixtures trước khi kết luận.

## 7. Thực hành: hai lịch chạy và các bất biến

Lưu đoạn sau thành `balance-garden.cjs` trên máy học tập, chạy `node balance-garden.cjs`. Chương trình chỉ dùng bộ nhớ, không ghi file, mạng, engine hay tài khoản.

- `simulate` đi từng tick, kiểm tra bất biến sau mỗi tick.
- `byEvents` nhảy tới sự kiện hoặc mốc có thể bắt đầu tiếp, cộng hồi năng lượng cho đoạn trống.

Hai cách dùng chung hợp đồng và cấu hình nên không phải chứng minh độc lập tuyệt đối. Khác cách tiến đồng hồ giúp bắt lỗi mất mốc hồi, commit cuối kỳ và hồi trong đoạn trống. Kỳ vọng số cụ thể, cận lý thuyết và lỗi đầu vào là các lớp bổ sung.

Giới hạn miền số/cửa sổ là chủ ý để phép toán ở trong số nguyên an toàn. Miền lớn hơn phải phân tích lại. Chuẩn ECMAScript định nghĩa giới hạn số nguyên an toàn; `Number.isSafeInteger` cho đầu vào không tự bảo đảm mọi phép tính về sau an toàn. [Đặc tả Number](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.max_safe_integer).

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const check = (v) => { checks++; assert.ok(v); };
const eq = (a, b) => { checks++; assert.deepEqual(a, b); };
const fails = (f) => { checks++; assert.throws(f); };

function integer(v, lo, hi, label) {
  if (!Number.isSafeInteger(v) || v < lo || v > hi) {
    throw new RangeError(label);
  }
}
function ability(raw) {
  if (!raw || typeof raw.id !== "string" ||
      !/^[a-z][a-z0-9-]{0,31}$/.test(raw.id)) throw new TypeError("id");
  const rules = {
    amount: [1, 10000], cost: [1, 1000], cast: [1, 1000],
    recovery: [0, 1000], recharge: [1, 1000], capacity: [1, 8]
  };
  const a = { id: raw.id };
  for (const [k, [lo, hi]] of Object.entries(rules)) {
    integer(raw[k], lo, hi, k);
    a[k] = raw[k];
  }
  return Object.freeze(a);
}
function scenario(raw) {
  if (!raw) throw new TypeError("scenario");
  const rules = {
    horizon: [1, 5000], energyCap: [0, 10000], initial: [0, 10000],
    regen: [0, 100], demand: [0, 1000000]
  };
  const s = {};
  for (const [k, [lo, hi]] of Object.entries(rules)) {
    integer(raw[k], lo, hi, k);
    s[k] = raw[k];
  }
  if (s.initial > s.energyCap) throw new RangeError("initial > cap");
  return Object.freeze(s);
}
function finish(a, s, r) {
  return {
    starts: r.starts, commits: r.commits, pending: r.starts - r.commits,
    raw: r.raw, effective: s.demand - r.remaining, overflow: r.overflow,
    spent: r.spent, energy: r.energy, regenAccepted: r.regenAccepted,
    regenLost: r.regenLost, charges: r.charges,
    firstCommit: r.firstCommit,
    commitsAt: r.commitsAt
  };
}
function fresh(a, s) {
  return {
    energy: s.initial, charges: a.capacity, nextCharge: null,
    pendingAt: null, busyUntil: 0, remaining: s.demand,
    starts: 0, commits: 0, restored: 0, raw: 0, overflow: 0,
    spent: 0, regenAccepted: 0, regenLost: 0,
    firstCommit: null, commitsAt: []
  };
}
function simulate(a0, s0) {
  const a = ability(a0), s = scenario(s0), r = fresh(a, s);
  for (let t = 0; t < s.horizon; t++) {
    if (t > 0) {
      const accepted = Math.min(s.regen, s.energyCap - r.energy);
      r.energy += accepted;
      r.regenAccepted += accepted;
      r.regenLost += s.regen - accepted;
    }
    // Mot bo nap NOI TIEP: moi lan chi hoan lai mot charge.
    if (r.nextCharge !== null && r.nextCharge === t) {
      r.charges++;
      r.restored++;
      r.nextCharge = r.charges < a.capacity ? t + a.recharge : null;
    }
    // Commit o tick horizon khong thuoc cua so [0, horizon).
    if (r.pendingAt === t) {
      const used = Math.min(a.amount, r.remaining);
      r.remaining -= used;
      r.raw += a.amount;
      r.overflow += a.amount - used;
      r.commits++;
      r.commitsAt.push(t);
      if (r.firstCommit === null) r.firstCommit = t;
      r.pendingAt = null;
    }
    if (r.remaining > 0 && r.pendingAt === null && t >= r.busyUntil &&
        r.charges > 0 && r.energy >= a.cost) {
      r.energy -= a.cost;
      r.spent += a.cost;
      r.starts++;
      r.charges--;
      if (r.nextCharge === null) r.nextCharge = t + a.recharge;
      r.pendingAt = t + a.cast;
      r.busyUntil = t + a.cast + a.recovery;
    }
    check(r.energy >= 0 && r.energy <= s.energyCap);
    check(r.charges >= 0 && r.charges <= a.capacity);
    eq(r.charges, a.capacity + r.restored - r.starts);
    eq(r.energy, s.initial + r.regenAccepted - r.spent);
    eq(r.raw, s.demand - r.remaining + r.overflow);
    check(r.starts - r.commits >= 0 && r.starts - r.commits <= 1);
  }
  return finish(a, s, r);
}

// Oracle su kien: nhay den moc co the thay doi ket qua,
// khong duyet tung tick nhu simulate.
function byEvents(a0, s0) {
  const a = ability(a0), s = scenario(s0), r = fresh(a, s);
  let t = 0, last = 0, guard = 0;
  for (;;) {
    if (++guard > s.horizon * 4 + 8) throw new Error("event budget");
    const offered = (t - last) * s.regen;
    const accepted = Math.min(offered, s.energyCap - r.energy);
    r.energy += accepted;
    r.regenAccepted += accepted;
    r.regenLost += offered - accepted;
    last = t;
    if (r.nextCharge === t) {
      r.charges++;
      r.restored++;
      r.nextCharge = r.charges < a.capacity ? t + a.recharge : null;
    }
    if (r.pendingAt === t) {
      const used = Math.min(a.amount, r.remaining);
      r.remaining -= used;
      r.raw += a.amount;
      r.overflow += a.amount - used;
      r.commits++;
      r.commitsAt.push(t);
      if (r.firstCommit === null) r.firstCommit = t;
      r.pendingAt = null;
    }
    if (r.remaining > 0 && r.pendingAt === null && t >= r.busyUntil &&
        r.charges > 0 && r.energy >= a.cost) {
      r.starts++;
      r.charges--;
      r.energy -= a.cost;
      r.spent += a.cost;
      if (r.nextCharge === null) r.nextCharge = t + a.recharge;
      r.pendingAt = t + a.cast;
      r.busyUntil = t + a.cast + a.recovery;
    }
    if (t === s.horizon - 1) break;
    let canStartAt = Infinity;
    if (r.remaining > 0 && a.cost <= s.energyCap) {
      const energyAt = r.energy >= a.cost ? t + 1 :
        s.regen > 0 ? t + Math.ceil((a.cost - r.energy) / s.regen) : Infinity;
      canStartAt = Math.max(t + 1, r.busyUntil, energyAt,
        r.pendingAt === null ? t + 1 : r.pendingAt,
        r.charges > 0 ? t + 1 : r.nextCharge);
    }
    const next = Math.min(
      s.horizon - 1,
      r.pendingAt === null ? Infinity : r.pendingAt,
      r.nextCharge === null ? Infinity : r.nextCharge,
      canStartAt
    );
    if (!(next > t)) throw new Error("non-monotonic clock");
    t = next;
  }
  return finish(a, s, r);
}
function upperBound(a0, s0) {
  const a = ability(a0), s = scenario(s0);
  const lastStart = s.horizon - 1 - a.cast;
  if (lastStart < 0 || a.cost > s.energyCap) return 0;
  const byLock = 1 + Math.floor(lastStart / (a.cast + a.recovery));
  const byCharge = a.capacity + Math.floor(lastStart / a.recharge);
  const byEnergy = Math.floor((s.initial + s.regen * lastStart) / a.cost);
  return Math.min(s.demand,
    a.amount * Math.min(byLock, byCharge, byEnergy));
}
function rawDominates(a0, b0) {
  const a = ability(a0), b = ability(b0);
  const gains = ["amount", "capacity"], losses = ["cost", "cast", "recovery", "recharge"];
  return gains.every(k => a[k] >= b[k]) && losses.every(k => a[k] <= b[k]) &&
    (gains.some(k => a[k] > b[k]) || losses.some(k => a[k] < b[k]));
}
function resultDominates(a, b) {
  const af = a.firstCommit === null ? Infinity : a.firstCommit;
  const bf = b.firstCommit === null ? Infinity : b.firstCommit;
  return a.effective >= b.effective && a.spent <= b.spent && af <= bf &&
    (a.effective > b.effective || a.spent < b.spent || af < bf);
}
function front(rows) {
  return rows.filter(x => !rows.some(y => y !== x &&
    resultDominates(y.result, x.result))).map(x => x.id).sort();
}
const catalog = [
  ability({ id: "giot", amount: 12, cost: 3, cast: 1, recovery: 1,
    recharge: 8, capacity: 1 }),
  ability({ id: "phun", amount: 30, cost: 9, cast: 3, recovery: 2,
    recharge: 20, capacity: 2 }),
  ability({ id: "song", amount: 54, cost: 18, cast: 6, recovery: 4,
    recharge: 35, capacity: 1 })
];
const scene = (x = {}) => scenario({
  horizon: 100, energyCap: 18, initial: 18, regen: 1,
  demand: 1000000, ...x
});
const short = scene({ horizon: 10 });
const scarce = scene({ horizon: 50, regen: 0 });
const tiny = scene({ horizon: 10, demand: 12 });
const quick = scene({ horizon: 3 });
const long = scene({ horizon: 600 });
const scenarios = { quick, short, scarce, tiny, long };
const report = {};
for (const [name, s] of Object.entries(scenarios)) {
  const rows = catalog.map(a => ({ id: a.id, result: simulate(a, s) }));
  for (const row of rows) {
    eq(row.result, byEvents(catalog.find(a => a.id === row.id), s));
    check(row.result.effective <= upperBound(catalog.find(a => a.id === row.id), s));
  }
  report[name] = {
    results: rows.map(({ id, result: r }) => ({
      id, effective: r.effective, spent: r.spent, first: r.firstCommit,
      starts: r.starts, commits: r.commits, pending: r.pending,
      overflow: r.overflow
    })),
    pareto: front(rows)
  };
}
eq(report.short.results.map(r => r.effective), [24, 60, 54]);
eq(report.scarce.results.map(r => r.effective), [72, 60, 54]);
eq(report.tiny.results.map(r => r.effective), [12, 12, 12]);
eq(report.long.results.map(r => r.effective), [900, 930, 918]);
eq(simulate(catalog[1], short).commitsAt, [3, 8]);
eq(simulate(catalog[2], scene({ horizon: 6 })).commits, 0);
eq(simulate(catalog[2], scene({ horizon: 7 })).commitsAt, [6]);
eq(simulate(catalog[0], scene({ energyCap: 2, initial: 2 })).starts, 0);
eq(simulate(catalog[0], scene({ demand: 0 })).starts, 0);
eq(simulate(catalog[0], scene({ horizon: 9 })).commitsAt, [1]);
eq(simulate(catalog[0], scene({ horizon: 10 })).commitsAt, [1, 9]);
const dull = ability({ ...catalog[0], id: "kem", amount: 10, cost: 4,
  cast: 2, recovery: 2, recharge: 10 });
check(rawDominates(catalog[0], dull));
check(!rawDominates(catalog[0], catalog[0]));
check(!rawDominates(catalog[0], catalog[1]));
check(!rawDominates(catalog[1], catalog[0]));
fails(() => ability({ ...catalog[0], cost: 0 }));
fails(() => ability({ ...catalog[0], recharge: 0 }));
fails(() => ability({ ...catalog[0], cast: NaN }));
fails(() => scenario({ ...short, initial: 19 }));
fails(() => scenario({ ...short, horizon: Infinity }));

let seed = 123456789;
const next = n => {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed % n;
};
for (let i = 0; i < 256; i++) {
  const a = ability({
    id: "test", amount: 1 + next(80), cost: 1 + next(25),
    cast: 1 + next(12), recovery: next(10), recharge: 1 + next(25),
    capacity: 1 + next(4)
  });
  const cap = next(40);
  const s = scenario({
    horizon: 1 + next(150), energyCap: cap, initial: next(cap + 1),
    regen: next(4), demand: next(300)
  });
  const r = simulate(a, s), oracle = byEvents(a, s);
  eq(r, oracle);
  check(r.effective <= upperBound(a, s));
  eq(r.regenAccepted + r.regenLost, s.regen * (s.horizon - 1));
  const extended = simulate(a, { ...s, horizon: s.horizon + 1 });
  check(extended.effective >= r.effective);
  check(extended.spent >= r.spent);
}

const candidate = ability({ ...catalog[2], amount: 63 });
eq(simulate(candidate, short).effective, 63);
eq(simulate(candidate, long).effective, 1071);
eq(simulate(candidate, scarce).effective, 63);
eq(simulate(candidate, tiny).overflow, 51);
eq(front(catalog.map(a => ({ id: a.id, result: simulate(
  a.id === "song" ? candidate : a, short) }))), ["giot", "phun", "song"]);
const fasterRecharge = ability({ ...catalog[2], recharge: 34 });
eq(simulate(fasterRecharge, long).effective, 972);
eq(simulate(catalog[2], scene({ horizon: 601 })).effective, 918);
eq(simulate(catalog[2], scene({ horizon: 602 })).effective, 972);
console.log(JSON.stringify({ report, checks }, null, 2));


```

### 7.1. Đọc kết quả mà không nhầm số kiểm tra với số người chơi

Chương trình in JSON cho năm cảnh, kèm `checks = 259170` trong phiên bản nguyên vẹn này. Đây là số lần kiểm tra trong chương trình, phần lớn đến từ việc kiểm tra sáu bất biến tại nhiều tick. **Không phải** 259.170 tình huống độc lập và càng không phải số lượt chơi thật.

Ngoài năm cảnh cố định, có 256 cấu hình giả lập từ chuỗi số xác định. Chúng thay lượng, phí, niệm, hồi phục, hồi lượt, dung lượng, nguồn năng lượng, độ dài cửa sổ và nhu cầu. Mỗi cấu hình được đối chiếu giữa lịch từng tick và lịch sự kiện; thêm một tick không được làm giảm lượng hữu ích hoặc phí đã trả dưới cùng chính sách không nhìn trước.

Đó là kiểm tra tính nhất quán trong miền đã định. Nó không phủ mọi số nguyên trong miền, không tìm chính sách tối ưu và không kiểm tra thứ chưa được mô hình hóa. Hai cách có thể cùng mang lỗi hợp đồng, nên các ví dụ giải tay vẫn cần thiết.

Phần tóm tắt quan trọng có thể đọc như sau:

| Cảnh | Đường Pareto theo nước/phí/tick đầu |
|---|---|
| quick | giot |
| short | giot, phun |
| scarce | giot |
| tiny | giot |
| long | giot, phun |

Chạy lại trên cùng mã cho cùng cấu hình phải giữ được các giá trị. Nếu sửa một kiểm tra làm số `checks` đổi, đừng coi đó tự nó là thay đổi cân bằng. Thứ cần đối chiếu là hành vi, đầu ra, mốc sự kiện và bất biến có còn đúng không.

### 7.2. Những kiểm tra có chủ đích

- Hai lịch cùng xử lý năng lượng hồi giữa sự kiện, kể cả khi bình đầy.
- Giá trị chặn nhu cầu thỏa `raw = effective + overflow`.
- Không có năng lượng âm hoặc lượt vượt dung lượng.
- Mỗi lần bắt đầu tiêu đúng một lượt; tổng lượt hiện có bằng lượt đầu cộng lượt trả trừ lượt đã dùng.
- Tối đa một hành động chờ trong mô hình một kênh.
- Không tạo nước khi chưa kịp commit.
- Không bắt đầu khi phí vượt dung lượng bình.
- Nhu cầu 0 không gây tiêu năng lượng.
- Giá trị `NaN`, vô hạn, phí bằng 0 và cấu hình bình không hợp lệ bị từ chối.
- Cấu hình Sóng tưới 63 nước và biến thể hồi 34 tick được kiểm tra riêng, không cộng hai thay đổi.

Miền `cost >= 1`, `cast >= 1`, `recharge >= 1` không khẳng định game không được có kỹ năng miễn phí hoặc tức thì. Nó loại các trường hợp phải thiết kế thuật toán khác. Nếu cần miễn phí, không chia cho 0; nếu cần commit cùng tick, phải ngăn vòng lặp không tiến thời gian.

### 7.3. Những kết quả không nên suy ra từ bộ thử

Không suy ra “giữ nút luôn là tốt nhất”. Mô hình cố ý luôn dùng ngay để khảo sát một baseline công suất. Một chính sách chờ đủ nhu cầu có thể giảm nước dư; chính sách giữ lượt cho cơ hội sau có thể hoàn thành nhiệm vụ tốt hơn.

Không suy ra người mới dùng công cụ giống người thành thạo. Input không có lỗi, quan sát hoàn hảo và không có thời gian chọn đối tượng.

Không suy ra bản chơi 30 FPS và 144 FPS giống nhau chỉ vì JavaScript này không phụ thuộc renderer. Engine adapter vẫn có thể lấy sai đồng hồ, mất input hoặc commit hai lần.

Không gọi phần nhảy sự kiện là tối ưu vật lý. Nó chỉ là một cách chạy thứ hai của cùng hệ luật số học. Số kiểm tra và thời gian Node.js không đại diện chi phí CPU/GPU của trò chơi.

## 8. Dùng Pareto và đường chi phí đúng phạm vi

### 8.1. Hai phép trội trong chương trình là hai câu hỏi khác nhau

`rawDominates` xét thông số tĩnh:

- Muốn lượng và dung lượng lượt không thấp hơn.
- Muốn phí, niệm, hồi phục và hồi lượt không cao hơn.
- Phải tốt hơn nghiêm ngặt ở ít nhất một trường.

Công cụ giả `kem` có lượng 10, phí 4, niệm 2, hồi phục 2, hồi lượt 10, dung lượng 1. Giọt nhỏ có lượng 12, phí 3, niệm 1, hồi phục 1, hồi lượt 8, dung lượng 1, nên trội theo tập trục tĩnh này.

Phép thử hữu ích để phát hiện dữ liệu có vẻ vô nghĩa khi hai công cụ có cùng điều kiện sử dụng. Nhưng nó không phải định lý rằng chính sách tham lam của A sẽ tiêu ít năng lượng tổng hơn B trong mọi cửa sổ: A dùng nhanh hơn cũng có thể tự chi nhiều lần hơn. Nó cũng chưa biết vùng phủ, điều kiện kích hoạt hay vai trò khác.

`resultDominates` xét kết quả một cảnh: nước hữu ích, phí đã trả, tick đầu. Nó có thể kết luận trội dù cấu hình thô có đánh đổi, vì một số điểm yếu không có tác dụng trong cảnh ấy.

Vì vậy, báo cáo cần ghi rõ đang lọc **bảng thiết kế**, **kết quả chính sách**, hay **kết quả người chơi thật**.

### 8.2. Đường chi phí cần có điểm neo

Chọn một kỹ năng neo đã có vai trò hợp lý, chẳng hạn Giọt nhỏ là lựa chọn tiết kiệm và phản hồi nhanh. Các lựa chọn mới phải trả giá cho lợi ích khác bằng ràng buộc có ý nghĩa.

Một bảng tương đối giúp thấy hướng, không thay dữ liệu gốc:

| Chỉ tiêu so với Giọt nhỏ | Phun gọn | Sóng tưới |
|---|---:|---:|
| Lượng mỗi commit | 2,5 lần | 4,5 lần |
| Phí mỗi bắt đầu | 3 lần | 6 lần |
| Niệm | 3 lần | 6 lần |
| Hồi một lượt | 2,5 lần | 4,375 lần |
| Dung lượng lượt | 2 lần | 1 lần |

Không cộng các “lần” này thành một điểm duy nhất nếu chưa có lý do cho trọng số. Dung lượng lượt gấp đôi không tương đương niệm giảm một nửa trong mọi tình huống.

Phần giới thiệu phiên GDC của Ian Schreiber mô tả việc suy ra quan hệ chi phí/lợi ích để giảm đoán mò. Điều đó hỗ trợ cách dùng toán như công cụ thiết kế, không thay xác minh trải nghiệm cụ thể của nhà kính. [Thông tin phiên GDC](https://www.gdcvault.com/play/1023564/Math-for-Game-Programmers-Balancing).

### 8.3. Nếu cần một điểm tổng hợp, công khai cách đổi

Ví dụ một chế độ muốn hoàn thành ít nhất 50 nước trước tick 10, nhưng tiết kiệm năng lượng khi đã đủ. Có thể dùng bài toán hai bước:

1. Lọc phương án đạt hạn và ngưỡng nước.
2. Trong phương án hợp lệ, xét phí, độ sớm và tiêu chí phụ.

Cách này không tương đương cộng “nước + năng lượng còn lại - thời gian” bằng các đơn vị không tương thích.

Nếu đội thiết kế vẫn chọn tổng trọng số:

- Chuẩn hóa đơn vị theo các mốc có ý nghĩa.
- Ghi rõ trọng số thuộc chế độ nào.
- Thử độ nhạy khi đổi trọng số.
- Báo cáo cả các giá trị thành phần.
- Không giấu một lỗi bắt buộc đằng sau điểm tổng cao.

Một kỹ năng không đạt cửa sổ bắt buộc không nên bù bằng điểm đẹp về hiệu suất trong một phút. Ràng buộc cứng và sở thích mềm cần được tách.

### 8.4. Kiểm tra vùng vai trò, không chỉ một dòng bảng

Một bộ tình huống nhỏ nhưng có chủ ý nên gồm:

- Nhu cầu nhỏ hơn lượng mỗi lần.
- Nhu cầu đủ lớn cho nhiều commit.
- Nguồn năng lượng hữu hạn không hồi.
- Nguồn hồi thấp hơn, gần bằng và cao hơn chi phí trung bình.
- Dung lượng bình thấp hơn phí.
- Bắt đầu đầy lượt và bắt đầu cạn lượt, nếu hợp đồng cho phép.
- Cơ hội rất ngắn, vừa và dài.
- Chính sách dùng ngay và chính sách chờ có điều kiện.
- Các điều kiện đặc thù thật sự thuộc vai trò: vùng phủ, khoảng cách, chuyển đối tượng.

Mô hình hiện tại chỉ triển khai phần được nêu ở mục 6 và các biến thể kiểm thử. Bắt đầu cạn lượt hoặc đa mục tiêu là mở rộng cần thêm trạng thái, không phải đã được xác minh.

## 9. Đưa thông số vào vòng lặp trò chơi mà không làm đổi luật

### 9.1. Một nguồn sự thật cho phí và commit

Tách ba lớp:

1. **Dữ liệu thiết kế:** thông số, đơn vị, phiên bản.
2. **Trạng thái thực thi:** năng lượng, lượt, hành động chờ, các mốc đồng hồ.
3. **Trình bày:** hoạt ảnh, thanh hồi, âm thanh, thông báo.

Input gửi ý định. Lớp thực thi kiểm tra đủ điều kiện và xác nhận bắt đầu. Một animation event có thể giúp đồng bộ hình ảnh, nhưng không nên tự trừ phí lần thứ hai. HUD đọc trạng thái xác nhận, không cộng thêm lượng nước chỉ vì thấy hiệu ứng.

Khi thay cấu hình giữa một lần niệm, chọn rõ một chính sách:

- Đóng băng thông số của lần đã bắt đầu; lần tiếp theo dùng cấu hình mới.
- Hoặc chuyển trạng thái theo quy tắc công khai, có kiểm tra lại.

Không lấy `amount` từ phiên bản cũ nhưng `cost`, `cast` từ bản mới một cách tình cờ. Trong thử cân bằng, dễ nhất là khởi động lượt mới với cùng trạng thái đầu để cô lập biến.

### 9.2. Chọn đồng hồ có ý thức

Nếu game tạm dừng, niệm và hồi có dừng không? Tùy chế độ, nhưng phải nhất quán giữa luật và hiển thị. Trong phiên chia sẻ, mở menu cá nhân không tự dừng đồng hồ chung.

Godot `Timer` chịu ảnh hưởng `Engine.time_scale` trừ khi bật `ignore_time_scale`; cách nó xử lý còn gắn với callback cập nhật. Unity cũng phân biệt thời gian có scale và các nhịp cập nhật. Đây là lý do cần kiểm tra adapter với đúng phiên bản, không phải lý do dùng mặc định của engine làm quyết định cân bằng. [Godot Timer](https://docs.godotengine.org/en/4.6/classes/class_timer.html), [Unity Time.timeScale](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale).

Với tick 100 ms của bài, thời gian UI được tính từ mốc luật. Nếu thanh hồi mượt hơn mỗi frame, nội suy chỉ là trình bày; không tự cấp lượt sớm khi thanh trông đã đầy.

Nếu bỏ lỡ frame, không phát hàng loạt kết quả mới chỉ để “bù hoạt ảnh” ngoài hợp đồng. Hệ luật cần xử lý đủ mốc hoặc chính sách tụt nhịp đã công bố, trong khi âm thanh và hiệu ứng có thể gộp/giảm theo chính sách trình bày riêng.

### 9.3. Hủy, rời cảnh và đổi công cụ là phần mở rộng riêng

Chương trình không có hủy. Muốn thêm phải trả lời:

- Hủy trước commit có hoàn phí không, hoàn bao nhiêu?
- Lượt đã tiêu có trả lại không hay vẫn hồi theo mốc cũ?
- Đã commit rồi có được hủy phần hồi phục không?
- Rời cảnh có cho callback cũ ghi vào cảnh mới không?
- Đổi công cụ có giữ thời gian hồi hay reset?
- Nếu tải lại checkpoint, trạng thái được khôi phục thuộc thời điểm nào?

Một hệ thống cho reset hồi bằng việc đóng/mở UI có thể làm mọi con số trên bảng vô nghĩa. Kiểm tra lifecycle là kiểm tra tính đúng của luật, không phải một cách hợp lệ để “tăng kỹ năng người chơi”.

Không cần triển khai toàn bộ hủy trong bài này. Cần không tuyên bố đã đo nó. Khi có thêm hợp đồng, viết fixtures trước/sau commit, đúng deadline và stale callback.

### 9.4. Trình bày đánh đổi đủ rõ để lựa chọn có nghĩa

Đừng chỉ hiện số lượng tưới lớn nhất bằng chữ nổi bật. Có thể hiển thị:

- Lượng mỗi commit.
- Phí mỗi lần.
- Thời gian đến kết quả hoặc dấu hiệu chuẩn bị rõ ràng.
- Lượt hiện có/tối đa và lượt tiếp theo đang hồi.
- Lý do chưa thể dùng, bằng văn bản/biểu tượng ngoài màu.

Cụm “hồi 2 giây” với hai lượt cần nói là hồi từng lượt nối tiếp hay cả hai. Khi bình nhỏ hơn phí, đừng chỉ để nút xám vô nghĩa; cung cấp lời giải thích trong phạm vi game.

Tùy chọn giữ để lặp có thể giúp giảm gánh nặng thao tác nhưng không nên tự đổi chi phí, tốc độ commit hoặc nguồn hồi. Nếu chế độ trợ giúp thực sự thay luật, công bố như một tùy chọn riêng và kiểm tra cùng các bất biến.

Các nguyên tắc hiển thị ở đây là đề xuất thiết kế. Không có renderer, bộ đọc màn hình, âm thanh hay thiết bị thật nào được thử bởi chương trình.

## 10. Quy trình sửa một thông số và lưu lại lý do

Một vòng lặp thực tế có thể đi theo sơ đồ:

```mermaid
flowchart TD
    A["Chọn vai trò và hoàn cảnh"] --> B["Khóa đơn vị và hợp đồng thời gian"]
    B --> C["Tính tỉ lệ và cận"]
    C --> D["Chạy các cảnh độc lập"]
    D --> E["Đối chiếu lịch và bất biến"]
    E --> F{"Mô hình nhất quán?"}
    F -- "Chưa" --> B
    F -- "Có" --> G["Đọc trục Pareto và trường hợp yếu"]
    G --> H["Đổi đúng một tham số"]
    H --> I["Chạy lại toàn bộ fixtures"]
    I --> J["Thử trong bản chơi và quan sát có đồng ý"]
    J --> K["Ghi kết quả, giới hạn và quyết định"]
    K --> A
```

Sơ đồ diễn tả quá trình quyết định, không có nghĩa bài đã chạy bước bản chơi/human testing.

### 10.1. Phiếu giả thuyết nhỏ

Ví dụ:

- **Vấn đề:** Sóng tưới bị Phun gọn trội trong hai cảnh công suất đã xét.
- **Giả thuyết:** tăng lượng 54 lên 63 giúp giữ lợi ích dồn một commit, đổi lại vẫn chậm và tốn nhiều năng lượng/lần.
- **Giữ cố định:** phí, mốc thời gian, lượt, trạng thái đầu, nhu cầu và chính sách.
- **Kỳ vọng:** `short` từ 54 lên 63, `long` từ 918 lên 1.071; các cảnh khan hiếm và nhu cầu nhỏ không làm nó thành lựa chọn mặc định.
- **Kiểm tra chặn:** không âm năng lượng, không thêm commit, không đổi thời điểm.
- **Chưa biết:** độ dễ đọc, sự hài lòng và lợi ích thật khi chậu phân tán.

Một thay đổi không đạt kỳ vọng số học phải được giải thích trước khi mời người chơi thử. Nhưng đạt kỳ vọng số học vẫn chưa đủ để kết luận thiết kế tốt.

### 10.2. Tách thay đổi công thức khỏi thay đổi dữ liệu

Đổi `amount` là thay dữ liệu. Đổi “hồi bắt đầu khi niệm” thành “hồi sau hồi phục” là thay luật. Đổi hồi nối tiếp thành song song cũng là thay luật.

Nếu cả luật và dữ liệu thay trong một bản, lưu riêng fixtures cũ và kỳ vọng mới. Không cập nhật số chuẩn tự động chỉ để mọi kiểm thử xanh. Một golden mới cần lý do thiết kế, không chỉ lý do chương trình đang in khác.

### 10.3. Thử thật nhưng không thu thập quá mức

Trong bản chơi nonviolent, có thể quan sát:

- Người chơi hiểu lúc nào kỹ năng có kết quả không?
- Có chủ động giữ lượt hay bấm liên tục vì không đọc được phản hồi?
- Công cụ ít được dùng vì chỉ số, vì vị trí trong UI hay vì chưa được giới thiệu?
- Người dùng thiết bị khác có thực hiện được thao tác với cùng tùy chọn trợ giúp không?
- Khoản năng lượng bị dư do kỹ năng không cần thiết hay do không thấy tình huống dùng?

Giải thích mục đích, cho phép dừng và chỉ lưu dữ liệu cần cho câu hỏi. Không suy “không chọn” đồng nghĩa “khách quan yếu”; có thể là vấn đề dạy cơ chế hoặc cách hiển thị. Không gom các chế độ, giai đoạn và mức quen thuộc thành một tỉ lệ nếu chúng khác điều kiện.

Bài không chứa dữ liệu người thật và không tiến hành bước này.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Kiểm tra và sửa |
|---|---|---|
| Hai công cụ cùng nước/phút nhưng một cái luôn được chọn | Bỏ qua niệm, phí cơ hội hoặc lượt đầu | So các cửa sổ và trục phản hồi, không chỉ tổng dài hạn |
| Tăng tốc hồi không tăng lượng | Khóa hành động hoặc năng lượng đang là nút thắt | Tính ba cận riêng, thay nguồn lực một cách có kiểm soát |
| Công cụ đắt không bao giờ dùng được | Phí vượt dung lượng bình | Kiểm tra điều kiện tức thời, không so với tổng hồi cả phút |
| Năng suất hai lượt cao gần gấp đôi dự kiến | Hồi song song thay vì nối tiếp | In mốc trả từng lượt, ghi loại bộ hồi trong cấu hình |
| Hai lượt hồi về chậm bất thường | Mỗi lần dùng dời lại timer đang chạy | Chỉ khởi bộ hồi khi nó rảnh theo hợp đồng |
| Số liệu 60 giây khác rất nhiều khi thêm 0,1 giây | Commit nằm sát biên cuối | In starts/commits/pending và dùng cùng quy tắc cửa sổ |
| Tỉ lệ hiệu quả đẹp bất thường | Chỉ tính phí của commit đã thấy | Hạch toán mọi start, tách hành động đang chờ |
| Công cụ lớn luôn thắng trong mô phỏng | Dùng lượng danh nghĩa và nhu cầu vô hạn | Thêm bão hòa hữu ích và ngữ cảnh hợp lý |
| Công cụ nhỏ bị đánh giá yếu vì nhiều thao tác | Mô hình hóa input khác nhau hoặc thiếu tùy chọn | Kiểm tra abstraction/hỗ trợ giữ để lặp, không mặc định ép spam |
| Kết quả thay theo FPS | Timer luật lấy số frame hoặc UI làm nguồn | Chọn đồng hồ luật, kiểm tra adapter ở nhiều nhịp vẽ |
| Cùng seed nhưng số liệu thay sau sửa giao diện | Trạng thái dùng chung hoặc UI phát lại kết quả | Tách data/runtime/presentation, dùng xác nhận một nguồn |
| Mô phỏng “chứng minh” cảm giác công bằng | Nhầm đầu ra số với hiểu biết của người chơi | Giữ kết luận ở phạm vi mô hình, thử nhiệm vụ thật có đồng ý |
| Pareto loại lựa chọn có vai trò thật | Tập trục thiếu điều kiện quan trọng | Bổ sung vai trò và tình huống trước khi cân trọng số |
| Dữ liệu sai âm thầm được ép thành 0 | Validator sửa dữ kiện ngoài chủ ý | Từ chối rõ trường lỗi, không dùng số đã sửa để kết luận |
| Kiểm thử rất nhiều nhưng vẫn sai công thức | Hai cách dùng chung giả định sai | Thêm trace giải tay, các cận và phản ví dụ độc lập |
| Bản sửa làm cả ba mạnh lên nên ai cũng hài lòng | Không giữ mục tiêu và giới hạn chế độ | So thời gian hoàn thành, cạn nguồn và nhịp chơi với mục tiêu ban đầu |

Đây là hướng điều tra trong game của bạn. Đừng chọn một nguyên nhân chỉ từ một chỉ tiêu hoặc một biểu đồ.

## Bài thực hành

Mỗi bài độc lập. Dùng đúng dữ kiện trong bài đó, không cộng số dư từ bài trước. Có thể dùng các hàm ở mục 7, trừ khi đề ghi rõ cần mô hình hồi khác.

### Bài 1 — Đúng ở giữa cửa sổ, sai ở biên

Kỹ năng M có `amount=24`, `cost=6`, `cast=2`, `recovery=3`, `recharge=8`, `capacity=1`. Bình tối đa 18, ban đầu 18, không hồi năng lượng, nhu cầu 1.000.

1. Với cửa sổ 25 tick, liệt kê starts và commits, tổng nước, phí và lượt còn.
2. Chạy lại từ đầu với cửa sổ 18 tick.
3. Vì sao không được tính phí bằng số commit nhân 6 trong lần chạy thứ hai?

Đầu ra cần có bảng mốc và ít nhất một kiểm tra commit ở đúng biên.

### Bài 2 — Hai lượt không nói rõ hai timer

Dùng Phun gọn gốc, nhưng bình tối đa/ban đầu đều 100, không hồi năng lượng, nhu cầu 1.000, cửa sổ 50 tick.

1. Với hồi nối tiếp như mã, liệt kê mọi start và commit.
2. Với hồi song song, mỗi lượt được trả đúng 20 tick sau lần đã tiêu nó, giữ cùng khóa 5 tick, liệt kê lại.
3. So tổng nước/phí. Hàm gốc có tự chạy trường hợp thứ hai không?

Bản trả lời cần nói rõ quy tắc chọn/dùng lượt đã hồi. Không được chỉ đổi dung lượng rồi gọi đó là song song.

### Bài 3 — Cùng tỉ lệ thô, khác giá trị hữu ích

Hai kỹ năng, đều một lượt, hồi một lượt 10 tick:

- A: lượng 15, phí 3, niệm 1, hồi phục 1.
- B: lượng 30, phí 6, niệm 2, hồi phục 1.

Mỗi lần thử: bình 12/12, không hồi năng lượng, nhu cầu 10, cửa sổ 10 tick.

Tính nước hữu ích, dư, phí, tick đầu và đường Pareto. Giải thích vì sao tỉ lệ thô 5 nước/năng lượng của cả hai không đủ kết luận.

### Bài 4 — Cận dài hạn không cấm đợt dồn đầu

Một kỹ năng lượng 24, phí 6, niệm 0,2 giây, hồi phục 0,3 giây, hồi lượt 0,8 giây, một lượt. Nguồn hồi dài hạn là 3 năng lượng/giây; bình tối đa/ban đầu 18.

1. Tính cận tần suất do khóa, hồi lượt, năng lượng và cận nước/giây.
2. Vì sao một lần thử một giây vẫn có thể tạo 24 nước?
3. Có được đặt `regen=3` trong mã tick 100 ms để biểu diễn 3 năng lượng/giây không?

Đây là phép phân tích giới hạn theo giây. Muốn mô phỏng chính xác nguồn 0,3 năng lượng/tick bằng số nguyên cần đổi đơn vị năng lượng hoặc phân giải mô hình, không làm tròn tùy tiện.

### Bài 5 — Kết quả bằng nhau không trội nhau

Trong cùng một cảnh, có bốn kết quả:

| ID | Nước hữu ích | Phí | Tick đầu |
|---|---:|---:|---:|
| a | 24 | 6 | 1 |
| b | 60 | 18 | 3 |
| c | 54 | 18 | 6 |
| d | 60 | 18 | 3 |

Dùng đúng định nghĩa `resultDominates`:

1. ID nào trên đường Pareto?
2. b có trội d không?
3. Nếu chỉ muốn chọn một đại diện cho hai kết quả bằng nhau, nên giải quyết ở đâu thay vì sửa định nghĩa trội?

### Bài 6 — Thay lượng và thay timer là hai thí nghiệm

Mỗi biến thể đều bắt đầu từ Sóng tưới gốc, không cộng thay đổi:

- X: lượng 63, mọi trường khác giữ nguyên.
- Y: hồi lượt 34 tick, mọi trường khác giữ nguyên.

Với cảnh `short` và `long` gốc, xác định nước hữu ích, phí đã trả và số pending cho X. Với `long`, xác định các chỉ tiêu tương tự cho Y.

Sau đó giải thích vì sao giảm timer khoảng 2,86% có thể tăng lượng hữu hạn khoảng 5,88%, và nêu một điều chưa thể kết luận về người chơi.

<details>
<summary>Đáp án và lập luận cho các bài tập</summary>

### Đối chiếu bài 1

Cửa sổ 25:

- Starts: 0, 8, 16.
- Commits: 2, 10, 18.
- 72 nước hữu ích, phí 18, không pending.
- Lượt tiếp trả ở tick 24; không còn năng lượng nên không dùng. Lượt cuối kỳ bằng 1.

Cửa sổ 18 gồm tick 0–17:

- Starts vẫn 0, 8, 16.
- Chỉ commits 2 và 10.
- 48 nước, phí 18, một pending hẹn tick 18.
- Hai commit nhân 6 chỉ cho 12, bỏ khoản 6 đã trả cho start ở tick 16.

Một kiểm tra rõ là chạy 18 tick chưa thấy commit 18; chạy 19 tick thấy. Không cần thay lượng hay phí để tạo khác biệt này.

### Đối chiếu bài 2

Hồi nối tiếp:

- Starts 0, 5, 20, 40.
- Commits 3, 8, 23, 43.
- 120 nước, phí 36.

Hồi song song theo từng lượt:

- Starts 0, 5, 20, 25, 40, 45.
- Commits 3, 8, 23, 28, 43, 48.
- 180 nước, phí 54.

Trong song song, lượt tiêu ở 0 trả ở 20, lượt tiêu ở 5 trả ở 25; sau dùng lại ở 20 và 25, chúng trả ở 40 và 45. Bình 100 đủ chi nên không làm lệch lịch.

Hàm gốc chỉ có `nextCharge` cho một bộ hồi nối tiếp, không chạy trường hợp song song. Muốn triển khai cần trạng thái đủ biểu diễn nhiều mốc và kiểm tra hồi không vượt dung lượng.

### Đối chiếu bài 3

A commit tick 1: hữu ích 10, dư 5, phí 3. B commit tick 2: hữu ích 10, dư 20, phí 6. Cả hai dừng sau đó vì hết nhu cầu.

A không kém về lượng hữu ích, rẻ hơn và sớm hơn; đường Pareto chỉ có A. Tỉ lệ thô đã đếm lượng nước không còn giá trị ở cảnh nhu cầu nhỏ.

### Đối chiếu bài 4

- Khóa: \(1/(0{,}2+0{,}3)=2\) lần/giây.
- Hồi lượt: \(1/0{,}8=1{,}25\) lần/giây.
- Năng lượng: \(3/6=0{,}5\) lần/giây.
- Cận dài hạn: 0,5 lần/giây, tương ứng 12 nước/giây.

Bình ban đầu đủ cho start ở 0, commit ở 0,2 giây. Start tiếp sớm nhất ở 0,8, commit ở 1,0 không thuộc cửa sổ một giây nửa kín. Vì có năng lượng và lượt đầu, 24 nước trong giây đầu không vi phạm cận dài hạn 12.

`regen=3` tương đương 30 năng lượng/giây ở tick 100 ms, sai gấp 10. Có thể đổi mọi giá trị năng lượng sang đơn vị phần mười, rồi kiểm tra giới hạn số mới; không chỉ sửa một trường.

### Đối chiếu bài 5

Đường Pareto gồm a, b, d. c bị b và d trội. a rẻ hơn/sớm hơn nhưng lượng thấp hơn, nên không bị b/d trội.

b không trội d, vì không có trục tốt hơn nghiêm ngặt. Nếu cần gộp bản sao, dùng bước nhóm theo bộ chỉ tiêu hoặc chọn đại diện theo chính sách rõ ràng như ID ổn định. Đó là trình bày/khử trùng, không phải sửa quan hệ trội.

### Đối chiếu bài 6

X, chỉ đổi lượng:

- `short`: 63 nước, phí 18, pending 0.
- `long`: 1.071 nước, phí 324, pending 1.
- Lịch vẫn là lịch Sóng tưới gốc: 17 commit, 18 start trong 600 tick.

Y, chỉ đổi hồi 35 thành 34:

- Starts 0, 34, 68, …, 578, tổng 18.
- Commits 6, 40, 74, …, 584, tổng 18.
- 972 nước, phí 324, pending 0.

Giảm timer đẩy thêm một commit vào cửa sổ 600 tick; số lần là rời rạc. Không suy rằng người chơi thực tế sẽ hoàn thành nhanh hơn đúng 5,88%, thích công cụ hơn hay cảm thấy công bằng hơn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng tỉ lệ nước/năng lượng không bảo đảm hai công cụ tương đương?
2. “Hồi 2 giây, hai lượt” còn thiếu dữ kiện nào?
3. Hành động đã trả phí nhưng chưa commit cuối kỳ nên được báo cáo thế nào?
4. Khi nào giảm thời gian hồi không cải thiện năng suất?
5. Pareto trong một cảnh chứng minh được điều gì và không chứng minh điều gì?
6. Vì sao kết quả 60 giây có thể thay nhiều dù timer chỉ giảm một tick?
7. Tại sao hai lịch cho cùng kết quả chưa đủ xác nhận trò chơi thật?
8. Làm sao giữ lựa chọn trợ giúp thao tác không vô tình đổi luật cân bằng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tỉ lệ thô bỏ qua lượng dư, niệm, chi phí cơ hội, bình tối đa, dung lượng lượt và hoàn cảnh. Cần lợi ích hữu ích trong cùng hợp đồng.
2. Cần mốc bắt đầu hồi, nối tiếp hay song song, trạng thái ban đầu, dừng khi đầy, thứ tự tick và tác động của pause/time scale.
3. Vẫn tính phí trong `spent`, ghi `pending` và mốc commit dự kiến. Không tự hoàn phí hoặc kết luận lượng đó mất vĩnh viễn.
4. Khi khóa hành động, nguồn năng lượng, nhu cầu hoặc điều kiện khác đã là nút thắt. Phải đo cả trục phản hồi, không chỉ công suất.
5. Một kết quả không kém mọi trục đã xét và tốt hơn ít nhất một trục. Không chứng minh chính sách tối ưu, trục đầy đủ hay mọi hoàn cảnh đều giống nhau.
6. Một commit vượt qua biên cuối. Số lần dùng là rời rạc nên không nhất thiết đổi theo cùng phần trăm timer.
7. Hai lịch chung hợp đồng, chưa mô phỏng input, hình học, engine và người chơi. Chúng là lớp xác minh số học, cần trace độc lập và kiểm tra adapter/bản chơi.
8. Tách gesture khỏi ý định gameplay, giữ phí và mốc commit trong cùng lớp luật; nếu trợ giúp đổi luật thì là tùy chọn riêng, công khai và kiểm tra lại.

</details>

## Checklist nghiệm thu

- [ ] Ghi được mỗi trường có đơn vị gì và mốc nào dùng cùng đồng hồ.
- [ ] Ghi mốc trả phí, commit, hết khóa và hồi lượt.
- [ ] Nêu rõ bộ hồi nối tiếp hay song song, trạng thái đầu và quy tắc khi đầy.
- [ ] Mọi lần chạy độc lập có đầu vào được lưu và không mượn số dư từ cảnh khác.
- [ ] Báo cáo lượng hữu ích, dư, phí, starts, commits và pending.
- [ ] Có kiểm tra sát biên cửa sổ và trường phí vượt dung lượng.
- [ ] Có tình huống khan hiếm năng lượng, bão hòa nhu cầu và dồn lượt ban đầu.
- [ ] Không cộng các chỉ tiêu khác đơn vị mà không nêu cách quy đổi.
- [ ] Mọi kết luận trội ghi rõ trục và tập cảnh.
- [ ] Chỉ đổi một tham số trong thí nghiệm đầu, giữ bản nền để so.
- [ ] Không dùng số kiểm tra hay đầu ra tổng hợp làm bằng chứng trải nghiệm người thật.
- [ ] Trước khi chốt thông số, kiểm tra adapter thời gian, lifecycle và nhiệm vụ trong bản chơi thật với các điều kiện có ý nghĩa.

Bảng cân bằng tốt không chỉ có con số mới. Nó còn ghi được vì sao thay, điều gì phải giữ nguyên, kiểm tra nào đã chạy và điều gì vẫn chưa biết.

## Tài liệu tham khảo

Các liên kết sau đã được kiểm tra khi soạn bài. Chúng hỗ trợ khái niệm hoặc API nền, không xác nhận dữ liệu robot, ba kỹ năng, bộ mô phỏng hay kết luận thiết kế của ví dụ này.

1. [Ian Schreiber — Level 3: Transitive Mechanics and Cost Curves](https://gamebalanceconcepts.wordpress.com/2010/07/21/level-3-transitive-mechanics-and-cost-curves/). Bài giảng của chính tác giả về quan hệ chi phí/lợi ích và cách định giá tương đối.
2. [GDC — Math for Game Programmers: Balancing TCGs With Algebra, Not Magic](https://www.gdcvault.com/play/1023564/Math-for-Game-Programmers-Balancing). Trang phiên nói của Ian Schreiber, mô tả ứng dụng quan hệ chi phí/lợi ích; không cần xem đây là bằng chứng cho thông số nhà kính.
3. [Godot 4.6 — Timer](https://docs.godotengine.org/en/4.6/classes/class_timer.html). Đối chiếu callback, time scale và thuộc tính timer khi viết adapter; khóa phiên bản khớp dự án.
4. [Unity 6000.0 — Time.timeScale](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale). Đối chiếu ảnh hưởng thang thời gian; không sao chép lựa chọn đồng hồ mà chưa xét chế độ chơi.
5. [Node.js — Assert](https://nodejs.org/api/assert.html). Tài liệu chính thức cho các phép kiểm tra dùng trong chương trình; bản ví dụ đã chạy bằng Node.js 24.
6. [ECMAScript — Number và giới hạn số nguyên an toàn](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.max_safe_integer). Đối chiếu ngữ nghĩa số; trang đặc tả trực tuyến có thể tiếp tục cập nhật.
