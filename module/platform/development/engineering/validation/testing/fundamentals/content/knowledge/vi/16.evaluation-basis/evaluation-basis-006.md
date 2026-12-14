# Kiểm tra thuộc tính bất biến khi khó liệt kê mọi đầu ra cụ thể

Với nhiều chức năng, người kiểm thử có thể xác định một đầu vào cụ thể và viết kết quả mong đợi tương ứng. Ví dụ, nhập mã học viên hợp lệ thì hệ thống trả về hồ sơ của học viên đó. Nhưng có những bài toán mà số lượng đầu vào hoặc đầu ra có thể rất lớn, dữ liệu có nhiều tổ hợp, hoặc không dễ tính trước chính xác kết quả cho từng trường hợp. Khi đó, chỉ viết một danh sách ví dụ cố định có thể bỏ sót nhiều lỗi.

Một cách tiếp cận hữu ích là xác định **thuộc tính phải luôn đúng** đối với một tập đầu vào hoặc trong suốt quá trình thay đổi trạng thái, rồi kiểm tra thuộc tính đó trên nhiều dữ liệu được sinh tự động. Ví dụ, dù có hàng nghìn cách chuyển tiền khác nhau, tổng số dư của hai tài khoản vẫn phải được bảo toàn nếu không có phí; dù danh sách đầu vào có nhiều phần tử và thứ tự khác nhau, kết quả sắp xếp vẫn phải có thứ tự đúng và giữ nguyên các phần tử. Nhóm có thể kiểm tra quy tắc tổng quát mà không cần viết trước đầu ra chính xác cho từng bộ dữ liệu.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách dùng thuộc tính bất biến làm căn cứ đánh giá khi khó liệt kê mọi đầu ra cụ thể, cùng các kỹ thuật property-based testing và metamorphic testing để mở rộng khả năng phát hiện lỗi.

Sau bài học, người học có thể:

- Giải thích thuộc tính bất biến (invariant) và phân biệt nó với một kết quả mong đợi cho ví dụ đơn lẻ.
- Nhận diện bất biến về dữ liệu, trạng thái, quan hệ, số lượng, quyền và giao dịch.
- Thiết kế property-based test để kiểm tra thuộc tính trên nhiều đầu vào được sinh tự động.
- Xây dựng generator có ràng buộc, bao gồm dữ liệu hợp lệ, không hợp lệ, biên và tổ hợp hiếm.
- Sử dụng seed và shrinking để tái hiện, thu nhỏ và chẩn đoán failure.
- Phân biệt invariant-based testing, property-based testing và metamorphic testing.
- Viết quan hệ metamorphic khi không có oracle trực tiếp cho từng đầu ra.
- Kết hợp kiểm thử dựa trên thuộc tính với test case ví dụ, kiểm thử trạng thái và kiểm thử theo rủi ro.
- Đánh giá giới hạn của kết quả kiểm thử và báo cáo bằng chứng một cách chính xác.

## 1. Khi nào đầu ra cụ thể khó xác định?

Kiểm thử dựa trên ví dụ (example-based testing) chọn một số đầu vào cụ thể, xác định kết quả mong đợi rồi so sánh với kết quả thực tế. Cách này rất cần thiết vì các ví dụ nghiệp vụ giúp xác nhận những trường hợp quan trọng. Tuy nhiên, có những tình huống khiến việc liệt kê đầy đủ đầu vào hoặc tính trước mọi đầu ra trở nên khó khăn.

### 1.1. Không gian đầu vào quá lớn

Một API nhận danh sách số nguyên có thể nhận danh sách với nhiều độ dài, giá trị âm/dương, số trùng lặp và thứ tự khác nhau. Nếu mỗi phần tử có hàng triệu giá trị khả dĩ, số tổ hợp tăng rất nhanh. Viết một test case cho từng tổ hợp là không thực tế.

### 1.2. Đầu ra phụ thuộc vào tính toán phức tạp

Một thuật toán tối ưu hóa, lập lịch, phân bổ tài nguyên hoặc tính toán phân tán có thể có nhiều đầu ra hợp lệ. Người kiểm thử khó xác định một đầu ra duy nhất cho mọi đầu vào, nhưng vẫn có thể kiểm tra các điều kiện mà mọi đầu ra hợp lệ phải thỏa mãn.

Ví dụ, một thuật toán xếp lịch có thể chọn nhiều lịch khác nhau với cùng mức tối ưu. Thay vì yêu cầu đúng một lịch cố định, có thể kiểm tra rằng không có hai lịch đặt cùng một phòng vào cùng khoảng thời gian, mọi yêu cầu bắt buộc đều được xếp, và các ràng buộc về thời gian đều được tôn trọng.

### 1.3. Trạng thái thay đổi qua chuỗi thao tác

Một hệ thống tài khoản, kho hàng hoặc đăng ký khóa học thay đổi trạng thái sau mỗi thao tác. Đầu ra của một thao tác phụ thuộc vào trạng thái trước đó và các thao tác đã thực hiện. Viết riêng từng ca cho mọi chuỗi thao tác có thể tạo ra không gian kiểm thử rất lớn.

Thay vào đó, nhóm có thể kiểm tra các bất biến phải đúng sau mỗi thao tác hoặc ở trạng thái cuối, chẳng hạn tổng tiền được bảo toàn, số lượng tồn kho không âm, hoặc số lượt đăng ký xác nhận không vượt sức chứa.

### 1.4. Không có oracle dễ tính cho từng đầu ra

Một số chức năng không có kết quả tham chiếu độc lập dễ xây dựng. Ví dụ, thuật toán chuyển đổi dữ liệu lớn, bộ phân tích cú pháp phức tạp hoặc mô hình xử lý ảnh có thể tạo ra kết quả khó dự đoán chính xác. Nhóm vẫn có thể kiểm tra các tính chất, quan hệ hoặc giới hạn đã biết của kết quả.

Khi đó, câu hỏi chuyển từ “đầu ra phải chính xác bằng giá trị nào?” sang “đầu ra này phải luôn thỏa mãn những điều kiện nào?” hoặc “nếu đầu vào thay đổi theo cách xác định, đầu ra phải thay đổi theo quan hệ nào?”.

## 2. Thuộc tính bất biến là gì?

**Thuộc tính bất biến (invariant)** là một điều kiện hoặc quy tắc phải luôn đúng trong phạm vi và điều kiện đã xác định. Bất biến có thể áp dụng cho một kết quả, một trạng thái hoặc toàn bộ chuỗi chuyển trạng thái. Nó thường diễn đạt một sự thật mà hệ thống phải duy trì dù đầu vào, thứ tự thao tác hoặc dữ liệu cụ thể thay đổi.

Ví dụ:

- Số dư tài khoản không được âm nếu sản phẩm không cho phép thấu chi.
- Số lượng đăng ký xác nhận không vượt sức chứa khóa học.
- Mỗi cặp `(studentId, courseId)` chỉ có tối đa một đăng ký đang hiệu lực.
- Tổng số tiền trước và sau chuyển khoản được bảo toàn nếu không có phí và giao dịch hoàn tất.
- Kết quả sắp xếp luôn không giảm và chứa đúng các phần tử đầu vào.
- Người dùng không thể đọc dữ liệu nằm ngoài phạm vi quyền của mình.

Một bất biến cần có phạm vi và điều kiện áp dụng rõ. Ví dụ “tổng tiền được bảo toàn” chỉ đúng khi không có phí, thuế, quy đổi tiền tệ hoặc giao dịch khác chen vào. Nếu không nêu điều kiện, test có thể báo lỗi giả hoặc bỏ sót sai lệch.

### 2.1. Bất biến khác với ví dụ đầu ra

Giả sử hàm `sort(items)` nhận danh sách và trả về danh sách đã sắp xếp.

- Test theo ví dụ: với đầu vào `[3, 1, 2]`, mong đợi `[1, 2, 3]`.
- Test theo bất biến: với mọi danh sách đầu vào, kết quả phải được sắp xếp không giảm và phải chứa đúng các phần tử của đầu vào.

Ví dụ cụ thể vẫn có giá trị vì dễ đọc và kiểm tra trường hợp quan trọng. Bất biến bổ sung một quy tắc tổng quát có thể được kiểm tra trên nhiều dữ liệu khác nhau.

### 2.2. Các nhóm bất biến thường gặp

| Nhóm | Nội dung | Ví dụ |
| --- | --- | --- |
| Bất biến dữ liệu | Giá trị và quan hệ dữ liệu luôn thỏa điều kiện. | Mã định danh duy nhất; khóa ngoại trỏ tới bản ghi tồn tại. |
| Bất biến số lượng | Tổng, số đếm hoặc giới hạn được duy trì. | Số đăng ký xác nhận không vượt sức chứa. |
| Bất biến trạng thái | Chỉ các chuyển trạng thái hợp lệ mới được phép. | Đăng ký đã hủy không tự chuyển lại thành xác nhận nếu không có thao tác hợp lệ. |
| Bất biến giao dịch | Nhiều thay đổi liên quan phải nhất quán. | Chuyển tiền hoàn tất thì tài khoản nguồn giảm và tài khoản đích tăng cùng số tiền. |
| Bất biến quyền | Tác nhân chỉ thực hiện hành động được phép. | Người học chỉ đọc được hồ sơ thuộc quyền của mình. |
| Bất biến cấu trúc | Kết quả phải giữ cấu trúc hoặc quan hệ cần thiết. | Cây tìm kiếm nhị phân thỏa điều kiện thứ tự ở mọi nút. |
| Bất biến thời gian | Quan hệ thời gian phải được duy trì. | Thời điểm kết thúc không sớm hơn thời điểm bắt đầu. |
| Bất biến tài nguyên | Tài nguyên được cấp phát và giải phóng đúng. | Không có reservation mồ côi sau khi giao dịch bị rollback. |

### 2.3. Bất biến tiền điều kiện và bất biến sau thao tác

Một bất biến có thể mô tả điều kiện phải đúng trước khi thực hiện thao tác, hoặc điều kiện phải tiếp tục đúng sau khi thao tác hoàn tất.

Ví dụ với chuyển tiền:

- Tiền điều kiện: số tiền chuyển lớn hơn 0; tài khoản nguồn tồn tại và có đủ số dư.
- Hậu điều kiện khi thành công: số dư nguồn giảm đúng số tiền; số dư đích tăng đúng số tiền; tổng hai số dư không đổi nếu không có phí.
- Hậu điều kiện khi thất bại: không có thay đổi một phần làm mất tiền hoặc tạo tiền.

Khi kiểm thử, cần xác định trạng thái nào được xem là trạng thái hợp lệ và thời điểm nào bất biến phải được thỏa mãn. Trong một giao dịch đang xử lý, trạng thái trung gian có thể chưa được quan sát bởi bên ngoài; bất biến thường phải đúng sau khi giao dịch commit hoặc rollback theo hợp đồng.

## 3. Property-based testing

**Property-based testing (PBT)** là cách tiếp cận kiểm thử trong đó người kiểm thử mô tả một hoặc nhiều thuộc tính tổng quát của chương trình, sau đó công cụ sinh nhiều đầu vào để kiểm tra các thuộc tính đó. Thay vì chỉ viết một số ví dụ cố định, nhóm định nghĩa miền dữ liệu, bộ sinh (generator), thuộc tính (property) và cách đánh giá kết quả.

Một vòng PBT thường gồm:

1. Xác định hành vi hoặc quy tắc phải đúng.
2. Xác định miền đầu vào và các ràng buộc hợp lệ.
3. Xây dựng generator để tạo nhiều trường hợp.
4. Chạy chương trình với từng đầu vào được sinh.
5. Kiểm tra property trên kết quả hoặc trạng thái.
6. Khi phát hiện failure, thu nhỏ đầu vào để tìm ví dụ đơn giản hơn.
7. Lưu seed và ví dụ gây lỗi để tái hiện.

PBT không có nghĩa tạo dữ liệu ngẫu nhiên tùy tiện rồi quan sát chương trình. Generator cần phản ánh miền nghiệp vụ và có chủ đích; property phải dựa trên yêu cầu hoặc nguyên tắc đúng đã được xác nhận.

### 3.1. Cấu trúc một property

Một property thường có dạng:

> Với mọi đầu vào `x` thuộc miền `D` thỏa các tiền điều kiện `P`, kết quả `f(x)` phải thỏa thuộc tính `Q`.

Có thể biểu diễn:

\[
\forall x \in D,\quad P(x) \Rightarrow Q(x, f(x))
\]

Ví dụ với hàm sắp xếp:

- Miền `D`: mọi danh sách số nguyên.
- Tiền điều kiện `P`: danh sách là dữ liệu có thể xử lý theo hợp đồng.
- Thuộc tính `Q1`: kết quả được sắp xếp không giảm.
- Thuộc tính `Q2`: kết quả chứa đúng các phần tử và số lần xuất hiện như đầu vào.
- Thuộc tính `Q3`: sắp xếp kết quả một lần nữa không làm thay đổi nó.

Một property cần diễn đạt đủ rõ để chuyển thành assertion. Tránh câu mơ hồ như “kết quả hợp lý” hoặc “hệ thống hoạt động ổn định”.

### 3.2. Ví dụ: kiểm tra hàm sắp xếp

Thay vì liệt kê hàng chục danh sách cố định, có thể sinh danh sách có độ dài và giá trị khác nhau, rồi kiểm tra các thuộc tính:

```python
def check_sort_properties(sort_fn, values):
    result = sort_fn(values)

    # Thuộc tính 1: kết quả có thứ tự không giảm.
    assert all(
        result[i] <= result[i + 1]
        for i in range(len(result) - 1)
    )

    # Thuộc tính 2: không mất hoặc nhân đôi phần tử.
    assert sorted(result) == sorted(values)

    # Thuộc tính 3: tính idempotent.
    assert sort_fn(result) == result
```

Đoạn mã là ví dụ minh họa. Trong test thực tế, cần bảo đảm cách kiểm tra thuộc tính không dùng lại chính thuật toán đang kiểm thử theo cách khiến cùng một defect xuất hiện ở cả implementation và oracle. Với kiểu dữ liệu phức tạp, phép so sánh phần tử cũng cần được định nghĩa rõ.

### 3.3. Property không phải là khẳng định quá rộng

Một property có thể đúng trong miền này nhưng sai trong miền khác. Ví dụ “sắp xếp giữ nguyên thứ tự của các phần tử bằng nhau” chỉ áp dụng nếu thuật toán được yêu cầu stable sort. “Tổng số dư không đổi” chỉ áp dụng khi không có phí, lãi, thuế, làm tròn hoặc giao dịch khác. “Gửi lại cùng request không tạo side effect” cần điều kiện idempotency key và khoảng thời gian theo hợp đồng.

Hãy ghi rõ:

- Miền dữ liệu áp dụng.
- Tiền điều kiện.
- Trạng thái hoặc thời điểm đánh giá.
- Các ngoại lệ được phép.
- Kết quả mong đợi và cách đo.

## 4. Thiết kế generator có chất lượng

Generator quyết định những trường hợp nào được kiểm tra. Nếu generator chỉ tạo dữ liệu đơn giản, PBT có thể chạy hàng nghìn lần nhưng vẫn bỏ qua vùng có rủi ro cao.

### 4.1. Bắt đầu từ mô hình miền dữ liệu

Hãy mô tả kiểu dữ liệu, giới hạn, quan hệ và ràng buộc trước khi tạo generator. Với chức năng đăng ký khóa học, miền dữ liệu có thể gồm:

- Học viên với trạng thái tài khoản, quyền và danh sách tiên quyết.
- Khóa học với sức chứa, thời gian mở/đóng và trạng thái.
- Các lượt đăng ký với trạng thái `PENDING`, `CONFIRMED`, `CANCELLED` hoặc `REJECTED`.
- Chuỗi thao tác như đăng ký, hủy, gửi lại và thay đổi sức chứa.

Không nên tạo các đối tượng hoàn toàn ngẫu nhiên nếu chúng vi phạm mọi ràng buộc nghiệp vụ. Dữ liệu vô nghĩa có thể khiến chương trình từ chối ngay ở bước xác thực, không đi vào logic cần kiểm tra.

### 4.2. Tạo dữ liệu hợp lệ và không hợp lệ

Một generator tốt có thể tạo cả hai nhóm:

- **Dữ liệu hợp lệ:** thỏa tiền điều kiện để kiểm tra luồng nghiệp vụ.
- **Dữ liệu không hợp lệ:** vi phạm có chủ đích một hoặc nhiều ràng buộc để kiểm tra xử lý từ chối.

Ví dụ:

| Dữ liệu | Cách sinh | Mục tiêu |
| --- | --- | --- |
| Số chỗ hợp lệ | Số nguyên từ 1 đến giới hạn cấu hình. | Kiểm tra đăng ký bình thường. |
| Hết chỗ | Số chỗ bằng 0. | Xác nhận từ chối và không giữ chỗ. |
| Sức chứa không hợp lệ | Giá trị âm hoặc vượt giới hạn cho phép. | Kiểm tra validation đầu vào. |
| Trạng thái học viên | Chọn từ enum hợp lệ. | Kiểm tra quy tắc theo trạng thái. |
| Mã khóa học | Sinh mã tồn tại và mã không tồn tại. | Kiểm tra liên kết và lỗi tham chiếu. |
| Trạng thái tiên quyết | Sinh tổ hợp đã hoàn thành, chưa hoàn thành, đang học. | Kiểm tra quy tắc đủ điều kiện. |

### 4.3. Tập trung vào giá trị biên và phân phối

Generator nên tăng cơ hội tạo ra các giá trị dễ gây lỗi:

- Giá trị nhỏ nhất, lớn nhất, 0, -1 và sát giới hạn.
- Danh sách rỗng, một phần tử, nhiều phần tử và phần tử trùng.
- Chuỗi rỗng, rất dài, Unicode và ký tự đặc biệt.
- Ngày giờ ở ranh giới, múi giờ khác nhau và thời điểm chuyển ngày.
- Trạng thái hiếm hoặc tổ hợp điều kiện ít gặp.
- Số lượng request đồng thời và thứ tự hoàn tất khác nhau.

Không phải mọi generator đều nên phân phối đều. Nếu phần lớn dữ liệu thực tế tập trung ở một vùng, generator có thể kết hợp dữ liệu phổ biến với các mẫu biên và hiếm. Cần ghi cách phân phối để hiểu kết quả và tránh tin rằng số lần chạy lớn đồng nghĩa bao phủ tốt.

### 4.4. Ràng buộc và tính hợp lệ của generator

Generator nên kiểm tra hoặc bảo đảm dữ liệu đầu ra thỏa ràng buộc cần thiết. Nếu dùng bước lọc (filter) quá nhiều, phần lớn dữ liệu sinh ra có thể bị loại, khiến test chạy chậm hoặc thiếu đa dạng.

Ví dụ, thay vì sinh ngẫu nhiên mọi ngày rồi loại ngày kết thúc trước ngày bắt đầu, có thể sinh ngày bắt đầu trước, sau đó sinh thời lượng không âm để tạo ngày kết thúc hợp lệ. Nếu mục tiêu là kiểm tra dữ liệu không hợp lệ, hãy tạo một generator riêng cho trường hợp đó.

### 4.5. Kết hợp generator và dữ liệu ví dụ

Các test case cố định vẫn cần cho những tình huống quan trọng, dễ hiểu và có tính đại diện. PBT bổ sung bằng cách mở rộng số trường hợp và tìm tổ hợp bất ngờ. Một chiến lược tốt thường gồm:

- Ví dụ cố định cho quy tắc cốt lõi và defect từng gặp.
- Generator cho miền dữ liệu rộng.
- Generator tập trung vào biên và trạng thái hiếm.
- Kịch bản trạng thái cho chuỗi thao tác.
- Test hồi quy lưu lại mọi ví dụ nhỏ đã từng phát hiện lỗi.

## 5. Shrinking: thu nhỏ đầu vào gây lỗi

Khi generator tạo ra một đầu vào lớn làm property thất bại, đầu vào đó có thể chứa nhiều yếu tố không cần thiết. **Shrinking** là quá trình tìm một đầu vào nhỏ hơn nhưng vẫn làm property thất bại. Mục tiêu là tạo ví dụ đơn giản để hiểu nguyên nhân và viết test hồi quy.

Ví dụ, một lỗi trong xử lý danh sách chỉ xuất hiện với 80 phần tử, trong đó có nhiều giá trị trùng và số âm. Shrinker có thể giảm danh sách xuống còn ba phần tử `[0, -1, -1]` mà vẫn tái hiện lỗi. Ví dụ nhỏ dễ giúp nhóm xác định lỗi liên quan đến phần tử trùng hoặc xử lý số âm.

### 5.1. Shrinking có thể giảm những gì?

- Giảm độ dài danh sách hoặc số lượng bản ghi.
- Giảm số thao tác trong một chuỗi trạng thái.
- Giảm độ lớn của số hoặc độ dài chuỗi.
- Loại bỏ trường tùy chọn hoặc thuộc tính không cần thiết.
- Giảm số tác nhân đồng thời.
- Đưa giá trị về 0, 1, giá trị biên hoặc một enum đơn giản.

### 5.2. Shrinking không phải lúc nào cũng tìm ra nguyên nhân gốc

Ví dụ nhỏ hơn chỉ giúp cô lập điều kiện, không tự giải thích vì sao defect tồn tại. Có thể có nhiều đầu vào tối thiểu khác nhau hoặc shrinker dừng ở một kết quả chưa phải nhỏ nhất toàn cục. Người kiểm thử vẫn cần phân tích mã, hợp đồng, trace và mô hình nghiệp vụ.

### 5.3. Giữ lại ví dụ đã thu nhỏ

Khi tìm được đầu vào gây lỗi, hãy lưu:

- Dữ liệu đã thu nhỏ.
- Seed và phiên bản generator.
- Property bị vi phạm.
- Build, môi trường và cấu hình.
- Bước tái hiện hoặc chuỗi thao tác.
- Kết quả mong đợi và thực tế.

Sau khi sửa, chuyển ví dụ đó thành test hồi quy cố định hoặc lưu thành regression corpus. Điều này giúp lỗi đã phát hiện không bị quên khi generator hoặc thuật toán thay đổi.

## 6. Seed và khả năng tái lập

Nhiều công cụ PBT sử dụng bộ sinh giả ngẫu nhiên. **Seed** xác định chuỗi giá trị được sinh ra, giúp tái tạo một lần chạy khi các điều kiện khác tương đương.

Khi một property thất bại, cần lưu seed cùng với:

- Phiên bản thư viện và generator.
- Phiên bản chương trình được kiểm tra.
- Cấu hình số lần chạy và giới hạn kích thước dữ liệu.
- Môi trường và các phụ thuộc có liên quan.
- Ví dụ đã shrink nếu công cụ cung cấp.

Chỉ lưu seed đôi khi chưa đủ. Nếu generator, thư viện, thuật toán hoặc thứ tự gọi thay đổi, cùng seed có thể tạo ra dữ liệu khác. Với lỗi phụ thuộc thời gian, mạng hoặc đồng thời, cần lưu thêm điều kiện môi trường và cách đồng bộ.

### 6.1. Phân biệt seed cố định và seed thay đổi

- **Seed cố định:** giúp test có tính lặp lại trong môi trường ổn định, hữu ích cho test hồi quy và điều tra.
- **Seed thay đổi theo lần chạy:** mở rộng khả năng khám phá dữ liệu, nhưng cần ghi seed của lần thất bại để tái hiện.

Một cách làm là dùng seed cố định trong một số test CI quan trọng, đồng thời chạy một chiến dịch PBT với seed thay đổi theo lịch hoặc theo đợt. Khi thất bại, ghi lại seed và đầu vào thu nhỏ để chuyển thành regression test.

### 6.2. Không che failure bằng cách chạy lại seed khác

Nếu một seed tạo ra failure, không nên bỏ qua nó bằng cách chạy lại với seed mới rồi chỉ báo Pass. Cần lưu lần thất bại, xác minh có thể tái hiện và phân loại nguyên nhân. Seed mới có thể giúp khám phá thêm, nhưng không thay thế việc điều tra đầu vào gây lỗi.

## 7. Metamorphic testing khi không có oracle trực tiếp

Trong một số bài toán, ngay cả khi có đầu vào, nhóm vẫn khó biết đầu ra chính xác. **Metamorphic testing** giải quyết vấn đề oracle bằng cách xác định quan hệ giữa nhiều lần thực thi. Nếu biến đổi đầu vào theo một quy tắc nhất định, đầu ra cần thay đổi theo quan hệ đã biết.

Quan hệ đó gọi là **metamorphic relation**. Nó không nhất thiết cho biết chính xác từng đầu ra, nhưng cho biết cách các đầu ra liên hệ với nhau.

### 7.1. Ví dụ với tìm kiếm

Giả sử hàm `search(items, key)` trả về các phần tử khớp khóa. Có thể xác định:

- Thêm một phần tử chắc chắn không khớp khóa thì tập kết quả không thay đổi.
- Thêm một phần tử khớp khóa thì kết quả phải chứa phần tử đó.
- Nếu đầu vào chỉ thay đổi thứ tự và chức năng không yêu cầu giữ thứ tự kết quả, tập kết quả vẫn phải tương đương.

Nhóm không cần tự viết trước toàn bộ kết quả cho mọi danh sách. Chỉ cần so sánh kết quả giữa đầu vào gốc và đầu vào đã biến đổi theo quan hệ đúng.

### 7.2. Ví dụ với phép sắp xếp

Với một danh sách `x`:

- Sắp xếp `x` và sắp xếp một hoán vị của `x` phải cho kết quả tương đương nếu thuật toán chỉ phụ thuộc tập phần tử.
- Sắp xếp kết quả một lần nữa không làm thay đổi kết quả.
- Thêm một phần tử lớn hơn mọi phần tử hiện có thì phần tử đó phải đứng cuối trong thứ tự tăng dần.

Những quan hệ này cần được điều chỉnh nếu hợp đồng quy định stable ordering hoặc có quy tắc xử lý phần tử bằng nhau.

### 7.3. Ví dụ với phân trang

Giả sử API trả danh sách theo thứ tự ổn định và có phân trang. Với cùng một snapshot dữ liệu, cùng bộ lọc và cùng tiêu chí sắp xếp:

- Ghép các trang theo thứ tự phải tương đương với danh sách đầy đủ.
- Không có bản ghi bị lặp hoặc mất giữa các trang.
- Thay đổi page size không làm thay đổi tập bản ghi tổng thể.

Điều kiện “cùng snapshot” rất quan trọng. Nếu dữ liệu thay đổi giữa các request, kết quả có thể thay đổi hợp lệ theo chính sách phân trang của hệ thống. Test phải kiểm soát hoặc mô tả điều kiện này.

### 7.4. Ví dụ với chuyển đổi dữ liệu

Một hàm encode/decode có thể có quan hệ:

\[
decode(encode(x)) = x
\]

Quan hệ này chỉ đúng trên miền dữ liệu mà codec hỗ trợ và khi không có mất mát thông tin theo thiết kế. Nếu chuyển đổi có chuẩn hóa hoặc làm tròn, quan hệ đúng có thể là tương đương theo một chuẩn đã định nghĩa thay vì bằng tuyệt đối.

### 7.5. Ví dụ với tổng hợp dữ liệu

Giả sử hàm tính tổng nhận một danh sách số. Có thể kiểm tra quan hệ:

\[
sum(A \mathbin{+!!+} B) = sum(A) + sum(B)
\]

Trong đó `++` biểu thị nối danh sách. Quan hệ này cần xem xét kiểu số, tràn số, độ chính xác dấu phẩy động và quy tắc làm tròn. Với số thực, so sánh có thể cần sai số cho phép.

### 7.6. Phân biệt metamorphic relation với invariant

Invariant thường kiểm tra một điều kiện phải đúng trên một kết quả hoặc trạng thái, hoặc được duy trì qua chuỗi thao tác. Metamorphic relation so sánh kết quả giữa các lần chạy có đầu vào liên hệ với nhau.

Hai cách có thể bổ sung cho nhau. Ví dụ, với chức năng sắp xếp:

- Invariant: kết quả luôn không giảm và giữ nguyên đa tập phần tử.
- Metamorphic relation: hoán vị đầu vào không làm thay đổi kết quả sắp xếp theo giá trị.

## 8. Kiểm thử bất biến cho hệ thống có trạng thái

Với hệ thống có trạng thái, chỉ kiểm tra đầu ra của một thao tác có thể không đủ. Cần xác minh các bất biến vẫn đúng sau nhiều thao tác hợp lệ và cả khi thao tác thất bại.

### 8.1. Mô hình trạng thái và thao tác

Ví dụ với đăng ký khóa học, trạng thái gồm:

- Khóa học: sức chứa tối đa, số chỗ còn lại và trạng thái mở/đóng.
- Học viên: trạng thái tài khoản và tiên quyết.
- Đăng ký: `PENDING`, `CONFIRMED`, `CANCELLED`, `REJECTED`.

Các thao tác có thể là `register`, `cancel`, `reopen`, `close` và `retryRequest`. Generator sinh chuỗi thao tác hợp lệ hoặc có chủ đích không hợp lệ. Sau mỗi thao tác, test kiểm tra bất biến.

### 8.2. Ví dụ bất biến của đăng ký

Trong điều kiện hệ thống đã hoàn tất xử lý và dữ liệu được đọc từ nguồn nhất quán:

- Số lượt đăng ký `CONFIRMED` không vượt sức chứa.
- Mỗi học viên chỉ có tối đa một lượt đăng ký hiệu lực cho cùng khóa học.
- Học viên không đủ tiên quyết không có đăng ký được xác nhận.
- Một lượt đăng ký đã hủy không chiếm chỗ nếu chính sách quy định hủy giải phóng chỗ.
- Một request logic được gửi lại không tạo side effect trùng nếu hợp đồng bảo đảm idempotency.

Không áp dụng bất biến ngoài điều kiện của nó. Ví dụ, trong một giao dịch chưa commit hoặc một hệ thống nhất quán cuối cùng, trạng thái tạm thời có thể khác trạng thái ổn định. Cần xác định thời điểm quan sát và mức nhất quán mà hệ thống cam kết.

### 8.3. Stateful property-based testing

Một số công cụ cho phép sinh chuỗi thao tác thay vì chỉ sinh một đầu vào đơn. Cách tiếp cận có thể gồm:

1. Xây dựng mô hình đơn giản biểu diễn trạng thái kỳ vọng.
2. Sinh chuỗi lệnh như đăng ký, hủy, gửi lại, đóng khóa học.
3. Thực thi lệnh lên hệ thống thật hoặc thành phần đang kiểm thử.
4. Cập nhật mô hình theo quy tắc đã xác nhận.
5. So sánh trạng thái hệ thống với mô hình và kiểm tra bất biến.
6. Khi lỗi xảy ra, shrink chuỗi lệnh để tìm trình tự tối thiểu gây sai lệch.

Ví dụ, một chuỗi 40 thao tác có thể được thu nhỏ thành `register(A)`, `cancel(A)`, `retryCancel(A)` và vẫn làm hệ thống giải phóng hai chỗ thay vì một. Chuỗi tối thiểu giúp điều tra lỗi xử lý hủy lặp.

### 8.4. Phân biệt model và implementation

Mô hình tham chiếu nên độc lập ở mức đủ để không lặp lại cùng lỗi với implementation. Nếu model sao chép chính logic sản phẩm, cả hai có thể cùng sai và test vẫn Pass. Hãy xây dựng model dựa trên quy tắc nghiệp vụ đã xác nhận, đơn giản hóa có chủ đích và review các giả định.

## 9. Viết property có ý nghĩa và tránh assertion yếu

PBT chỉ tốt khi property đúng. Một generator rất đa dạng cũng không giúp nếu assertion không phát hiện được hành vi sai.

### 9.1. Bắt đầu từ quy tắc có thể kiểm chứng

Một property nên có:

- Phát biểu rõ ràng và không mâu thuẫn.
- Miền đầu vào xác định.
- Tiền điều kiện và ngoại lệ.
- Thời điểm đánh giá.
- Cách đo hoặc assertion độc lập.
- Lý do nghiệp vụ hoặc kỹ thuật giải thích vì sao property phải đúng.

### 9.2. Tránh property hiển nhiên hoặc trùng logic

Ví dụ, kiểm tra `result == function(input)` khi `result` chính là giá trị trả về của function là assertion vô nghĩa. Kiểm tra output của implementation bằng cùng một helper có cùng defect cũng không tạo oracle độc lập.

Với phép tính phức tạp, hãy tìm một property độc lập như bảo toàn tổng, giới hạn, tính đơn điệu hoặc quan hệ với trường hợp đơn giản hơn. Review property với người hiểu miền nghiệp vụ.

### 9.3. Tránh giả định sai về tính giao hoán hoặc kết hợp

Không phải mọi phép toán đều có thể đổi thứ tự. Ví dụ, phép trừ không giao hoán; phép nối chuỗi có thể phụ thuộc thứ tự; cập nhật trạng thái có thể không giao hoán; phép tính dấu phẩy động có thể khác do sai số làm tròn.

Trước khi dùng metamorphic relation như “hoán vị đầu vào không đổi kết quả”, hãy xác minh hợp đồng thật sự không phụ thuộc thứ tự.

### 9.4. Xác định độ chính xác số học

Với số thực, so sánh bằng tuyệt đối có thể không phù hợp do sai số dấu phẩy động. Dùng tolerance theo yêu cầu, đơn vị và miền giá trị. Với tiền tệ, ưu tiên kiểu số thập phân hoặc số nguyên theo đơn vị nhỏ nhất nếu kiến trúc và quy tắc nghiệp vụ cho phép.

## 10. Tổ chức chạy và đánh giá kết quả PBT

PBT có thể chạy trong unit test, component test, integration test hoặc một chiến dịch riêng. Nhóm cần cân bằng độ sâu khám phá với thời gian thực thi và khả năng tái lập.

### 10.1. Số lượng ví dụ không đồng nghĩa bao phủ đầy đủ

Chạy 10.000 đầu vào không đảm bảo đã kiểm tra mọi nhánh hoặc tổ hợp quan trọng. Kết quả phụ thuộc:

- Generator có tạo đúng miền và đa dạng dữ liệu không.
- Các giá trị biên và trường hợp hiếm có được ưu tiên không.
- Property có đủ mạnh để phát hiện defect không.
- Có bao phủ các trạng thái và chuỗi thao tác quan trọng không.
- Số lần chạy và chiến lược phân phối có phù hợp không.

Hãy theo dõi loại dữ liệu đã sinh, phân vùng đầu vào, trạng thái, nhánh hoặc đặc điểm quan trọng được bao phủ. Có thể kết hợp generator với coverage feedback, nhưng không xem code coverage là bằng chứng thay thế cho tính đúng của property.

### 10.2. Chia mức chạy

Một chiến lược thực tế có thể gồm:

- **Trong mỗi commit:** một số property nhanh, seed cố định, giới hạn kích thước vừa phải.
- **Trong pull request hoặc pipeline mở rộng:** nhiều trường hợp hơn, dữ liệu biên và stateful test trọng yếu.
- **Theo lịch hoặc trước phát hành:** chiến dịch dài hơn với seed đa dạng, cấu hình và nền tảng bổ sung.
- **Sau defect:** thêm ví dụ đã shrink vào bộ hồi quy cố định.

Các mức chạy cần báo cáo rõ để người đọc biết một lần CI nhanh đã kiểm tra những gì và phần nào được chạy ở chiến dịch mở rộng.

### 10.3. Trạng thái và bằng chứng

Khi property thất bại, ghi nhận:

- Tên property và phiên bản.
- Seed, số lần chạy và cấu hình generator.
- Đầu vào ban đầu và đầu vào đã shrink.
- Build, môi trường và phụ thuộc.
- Kết quả thực tế, điều kiện mong đợi và assertion bị vi phạm.
- Trace hoặc log cần thiết.
- Tần suất tái hiện và cách tái hiện lại.

Nếu không tái hiện được khi chạy lại, không xóa kết quả ban đầu. Có thể failure phụ thuộc seed, thời gian, môi trường hoặc trạng thái dùng chung.

## 11. Kết hợp bất biến với các kỹ thuật kiểm thử khác

Invariant-based testing và PBT không thay thế các phương pháp nền tảng. Chúng bổ sung cho test case ví dụ, kiểm thử theo yêu cầu, kiểm thử cấu trúc và kiểm thử thăm dò.

### 11.1. Với phân vùng tương đương và giá trị biên

Phân vùng tương đương giúp chia miền dữ liệu thành các nhóm có hành vi tương tự; giá trị biên tập trung vào ranh giới. Generator có thể dùng các phân vùng và biên làm trọng tâm thay vì phân phối ngẫu nhiên hoàn toàn.

Ví dụ, với sức chứa khóa học, generator cần tạo các giá trị âm, 0, 1, giới hạn tối đa và ngay trên giới hạn, ngoài các giá trị thông thường.

### 11.2. Với bảng quyết định và chuyển trạng thái

Bảng quyết định giúp xác định tổ hợp điều kiện và hành động. Mô hình trạng thái giúp sinh chuỗi thao tác và kiểm tra bất biến sau mỗi chuyển đổi. Hai kỹ thuật này có thể cung cấp generator có cấu trúc và property phù hợp.

### 11.3. Với kiểm thử hồi quy

Mỗi failure được phát hiện bởi PBT nên được phân tích, thu nhỏ và lưu thành test hồi quy nếu có thể. Property tổng quát tiếp tục khám phá các trường hợp khác; regression example bảo vệ chính defect đã biết.

### 11.4. Với kiểm thử thăm dò

Người kiểm thử có thể dùng hiểu biết từ các failure PBT để đặt câu hỏi mới, thử nghiệm giả thuyết và mở rộng miền dữ liệu. Ngược lại, phát hiện từ exploratory testing có thể dẫn tới property tổng quát hơn.

## 12. Ví dụ thực hành: bất biến trong chuyển tiền

Giả sử một dịch vụ chuyển tiền giữa hai tài khoản trong cùng một loại tiền tệ. Khi giao dịch thành công và không có phí, tổng số dư của hai tài khoản phải được bảo toàn.

### 12.1. Xác định quy tắc

Với số dư ban đầu `A` và `B`, số tiền chuyển `t`:

- `t > 0`.
- `A >= t` nếu không cho phép thấu chi.
- Sau giao dịch thành công: `A' = A - t` và `B' = B + t`.
- Tổng được bảo toàn: `A' + B' = A + B`.
- Sau giao dịch thất bại: số dư không thay đổi một phần.

Các quy tắc cần điều chỉnh nếu có phí, hạn mức, làm tròn, khóa tài khoản hoặc xử lý đa tiền tệ.

### 12.2. Sinh dữ liệu

Generator có thể tạo:

- Số dư không âm trong miền cho phép.
- Số tiền bằng 1 đơn vị nhỏ nhất, bằng số dư và lớn hơn số dư.
- Hai tài khoản khác nhau và tài khoản nguồn/đích trùng nhau.
- Tài khoản bị khóa hoặc không tồn tại.
- Nhiều giao dịch liên tiếp và giao dịch đồng thời.

### 12.3. Thuộc tính cần kiểm tra

- Giao dịch hợp lệ thành công và tổng số dư được bảo toàn.
- Số dư tài khoản nguồn không âm nếu không cho phép thấu chi.
- Giao dịch thất bại không làm thay đổi một phần số dư.
- Mã giao dịch duy nhất và không tạo giao dịch trùng khi retry theo hợp đồng idempotency.
- Lịch sử ghi nợ và ghi có khớp nhau.

### 12.4. Shrink và hồi quy

Nếu property phát hiện tổng tiền không được bảo toàn sau một chuỗi 25 giao dịch, shrinker có thể giảm số giao dịch và giá trị tiền để tìm chuỗi tối thiểu. Ví dụ nhỏ có thể cho thấy lỗi chỉ xảy ra khi chuyển số tiền bằng toàn bộ số dư rồi retry sau timeout. Sau khi sửa, lưu chuỗi tối thiểu thành regression test và tiếp tục giữ property tổng quát.

## 13. Ví dụ thực hành: bất biến trong đăng ký khóa học

Một nền tảng có khóa học với sức chứa giới hạn và nhiều học viên gửi yêu cầu đồng thời.

### 13.1. Xác định bất biến

Giả sử chính sách nghiệp vụ quy định:

- Chỉ học viên đủ tiên quyết và tài khoản đang hoạt động mới được đăng ký.
- Một học viên chỉ có tối đa một đăng ký hiệu lực cho một khóa học.
- Số đăng ký xác nhận không vượt sức chứa.
- Hủy thành công giải phóng đúng một chỗ.
- Gửi lại cùng request logic không tạo side effect trùng.

### 13.2. Sinh chuỗi thao tác

Generator có thể tạo các lệnh:

- Tạo học viên và khóa học.
- Đăng ký một học viên.
- Gửi lại request.
- Hủy đăng ký.
- Đóng hoặc mở đăng ký.
- Thay đổi sức chứa theo quyền.
- Gửi hai yêu cầu đồng thời.

Một model đơn giản theo dõi số chỗ, trạng thái học viên và đăng ký. Sau mỗi lệnh, so sánh model với hệ thống và kiểm tra các bất biến.

### 13.3. Các trường hợp cần ưu tiên

- Sức chứa 0, 1 và giới hạn tối đa.
- Một học viên gửi nhiều yêu cầu.
- Nhiều học viên tranh chỗ cuối.
- Hủy một đăng ký đã xác nhận rồi đăng ký lại.
- Gửi lại thao tác hủy.
- Đóng khóa học khi có yêu cầu đang xử lý.
- Timeout sau khi server commit nhưng trước khi client nhận response.

### 13.4. Đánh giá kết quả

Không chỉ kiểm tra response từng request. Sau khi tất cả thao tác hoàn tất, truy vấn trạng thái nhất quán và xác minh số lượt xác nhận, số chỗ, tính duy nhất và lịch sử sự kiện. Nếu hệ thống nhất quán cuối cùng, xác định thời điểm chờ và điều kiện ổn định trước khi đánh giá bất biến.

## 14. Những sai lầm thường gặp

- **Viết bất biến quá chung:** không nêu miền, điều kiện hoặc thời điểm áp dụng.
- **Nhầm bất biến với một ví dụ:** kiểm tra vài đầu vào cố định rồi kết luận quy tắc tổng quát đã được xác minh.
- **Generator không phản ánh nghiệp vụ:** sinh nhiều dữ liệu vô nghĩa và không đi vào logic quan trọng.
- **Chỉ sinh dữ liệu phổ biến:** bỏ qua biên, trạng thái hiếm và tổ hợp có rủi ro cao.
- **Property yếu hoặc không độc lập:** implementation và oracle có thể cùng mắc một lỗi.
- **Không lưu seed:** không tái hiện được failure ngẫu nhiên.
- **Không shrink:** đầu vào quá lớn làm việc điều tra khó khăn.
- **Coi shrinking là nguyên nhân gốc:** ví dụ nhỏ chỉ giúp cô lập, vẫn cần phân tích.
- **Dùng metamorphic relation sai:** giả định tính giao hoán, đơn điệu hoặc bảo toàn không đúng với hợp đồng.
- **Bỏ qua sai số số học:** so sánh số thực bằng tuyệt đối hoặc dùng tolerance không có căn cứ.
- **Chạy nhiều lần nhưng không theo dõi phân phối:** số lượng lớn tạo cảm giác bao phủ giả.
- **Chỉ lưu kết quả cuối:** mất attempt đầu tiên hoặc failure đã được retry.
- **Không chuyển failure thành regression:** lỗi đã tìm được có thể xuất hiện lại.
- **Bỏ qua trạng thái nhất quán:** kiểm tra quá sớm trong hệ thống bất đồng bộ và kết luận sai.

## 15. Checklist thiết kế kiểm thử dựa trên bất biến

### Xác định property

- [ ] Bất biến được diễn đạt rõ, có căn cứ nghiệp vụ hoặc kỹ thuật.
- [ ] Miền đầu vào, tiền điều kiện và ngoại lệ được xác định.
- [ ] Thời điểm kiểm tra và trạng thái hệ thống được nêu rõ.
- [ ] Assertion có thể phát hiện hành vi sai và không lặp lại cùng logic implementation.
- [ ] Các quan hệ metamorphic (nếu dùng) đã được xác minh theo hợp đồng.

### Generator và thực thi

- [ ] Generator tạo dữ liệu hợp lệ và không hợp lệ có chủ đích.
- [ ] Giá trị biên, dữ liệu rỗng, trùng lặp và trạng thái hiếm được xem xét.
- [ ] Ràng buộc generator không loại bỏ phần lớn dữ liệu một cách vô tình.
- [ ] Seed, số lần chạy, cấu hình và phiên bản được ghi lại.
- [ ] Shrinking tạo ví dụ nhỏ dễ hiểu khi có failure.
- [ ] Test có thể chạy lại và không phụ thuộc trạng thái còn sót.

### Kết quả và bảo trì

- [ ] Failure đầu tiên được lưu, không bị che bởi retry.
- [ ] Ví dụ đã shrink được lưu thành regression test khi phù hợp.
- [ ] Mức bao phủ dữ liệu và rủi ro được đánh giá, không chỉ đếm số lần chạy.
- [ ] Giới hạn của oracle, generator và môi trường được ghi rõ.
- [ ] Property được cập nhật khi yêu cầu hoặc quy tắc nghiệp vụ thay đổi.

## Kết luận

Khi không thể liệt kê hoặc tính trước mọi đầu ra cụ thể, nhóm có thể kiểm tra các thuộc tính phải luôn đúng thay vì phụ thuộc hoàn toàn vào từng ví dụ. Invariant mô tả điều kiện được duy trì trên kết quả hoặc trạng thái; property-based testing sinh nhiều đầu vào để kiểm tra điều kiện đó; shrinking giúp thu nhỏ failure; seed hỗ trợ tái hiện; còn metamorphic testing kiểm tra quan hệ giữa kết quả của nhiều lần chạy khi thiếu oracle trực tiếp. Các kỹ thuật này hiệu quả khi property có căn cứ, generator phản ánh miền nghiệp vụ, điều kiện được kiểm soát và bằng chứng được lưu đầy đủ. Chúng bổ sung cho test case cụ thể và kiểm thử theo rủi ro, giúp tìm các lỗi khó thấy trong không gian dữ liệu và chuỗi trạng thái lớn.
