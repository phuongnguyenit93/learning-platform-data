# Nhánh không khả thi và mã không thể tiếp cận

Khi đo bao phủ cấu trúc, báo cáo có thể cho thấy một nhánh chưa từng được thực thi. Điều đó chưa đủ để kết luận nhánh không thể chạy. Có thể test chưa chuẩn bị đúng dữ liệu, thiếu trạng thái tiền điều kiện, chưa bật cấu hình cần thiết hoặc chưa đi qua đúng chuỗi thao tác. Cũng có thể nhánh thực sự không thể xảy ra theo hợp đồng đầu vào, hoặc đoạn mã không có đường đi hợp lệ từ điểm vào của chương trình.

Phân biệt những trường hợp này rất quan trọng. Nếu xem mọi nhánh chưa được bao phủ là không khả thi, nhóm có thể bỏ sót lỗi. Nếu cố tạo dữ liệu trái với hợp đồng chỉ để tăng phần trăm bao phủ, test sẽ kiểm tra một tình huống không đại diện cho hành vi được hỗ trợ. Nếu giữ mã không thể tiếp cận mà không có lý do, mã nguồn trở nên khó hiểu và làm sai lệch tín hiệu chất lượng.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bài học này hướng dẫn cách phân biệt **nhánh không khả thi (*infeasible branch*)** với **mã không thể tiếp cận (*unreachable code*)**, thu thập bằng chứng, đánh giá ảnh hưởng tới chỉ số bao phủ và quyết định nên bổ sung test, sửa logic, loại bỏ mã hay ghi nhận ngoại lệ có kiểm soát.

## 1. Bao phủ cấu trúc và nhánh chưa được thực thi

Bao phủ cấu trúc đo xem test đã thực thi những phần nào của cấu trúc chương trình. Tùy công cụ và ngôn ngữ, các chỉ số thường gặp gồm:

- **Statement coverage:** tỷ lệ câu lệnh được thực thi.
- **Branch coverage:** tỷ lệ nhánh hoặc cạnh quyết định được thực thi, thường gồm cả kết quả đúng và sai của điều kiện.
- **Condition coverage:** tỷ lệ điều kiện con nhận đủ giá trị đúng và sai.
- **Decision coverage:** tỷ lệ quyết định tổng thể nhận đủ kết quả đúng và sai.
- **Path coverage:** tỷ lệ đường đi qua chương trình đã được thực thi; với vòng lặp và số nhánh lớn, số đường đi có thể tăng rất nhanh hoặc không hữu hạn.

Ví dụ:

```python
def shipping_fee(weight, express):
    if weight <= 0:
        return None

    if express:
        return 50000

    return 20000
```

Để bao phủ hai kết quả của quyết định `if express`, cần ít nhất một trường hợp có `express=True` và một trường hợp có `express=False`, đồng thời phải vượt qua điều kiện kiểm tra khối lượng. Test chỉ gửi `weight=0` sẽ thoát ở nhánh đầu và không thực thi quyết định về tốc độ giao.

Khi một nhánh chưa được chạy, có ít nhất ba khả năng:

1. **Thiếu test:** nhánh có thể chạy với đầu vào hoặc trạng thái hợp lệ nhưng bộ test chưa tạo được tình huống đó.
2. **Nhánh không khả thi trong phạm vi đã xác định:** không có đầu vào, trạng thái và cấu hình hợp lệ nào làm nhánh được chọn.
3. **Mã không thể tiếp cận:** không tồn tại đường thực thi hợp lệ từ điểm vào được xác định tới đoạn mã đó.

Chỉ báo cáo bao phủ thấp không cho biết trường hợp nào đang xảy ra. Cần điều tra đường đi và ràng buộc trước khi quyết định loại nhánh khỏi phạm vi.

## 2. Phân biệt các khái niệm

### Nhánh chưa được bao phủ

Nhánh chưa được bao phủ (*uncovered branch*) là nhánh mà báo cáo cho biết chưa được thực thi trong lần chạy hoặc tập test đang đo. Đây chỉ là quan sát về test hiện có, chưa phải kết luận về khả năng thực thi.

Ví dụ, một nhánh xử lý khách hàng thành viên chưa được chạy có thể do chưa tạo được tài khoản thành viên còn hiệu lực. Nếu có thể tạo tài khoản hợp lệ và đi tới nhánh đó, đây là khoảng trống kiểm thử.

### Nhánh không khả thi

Nhánh không khả thi (*infeasible branch*) là nhánh không thể được chọn khi xét các điều kiện tiền đề, ràng buộc dữ liệu, trạng thái, cấu hình và môi trường thuộc phạm vi được xác định.

Ví dụ:

```python
def classify(value):
    if value > 10:
        if value < 5:
            return "impossible"
    return "other"
```

Để đi tới `return "impossible"`, chương trình phải đồng thời thỏa `value > 10` và `value < 5`. Không tồn tại giá trị số nào đáp ứng cả hai điều kiện. Nhánh trong không khả thi đối với kiểu số được xét.

### Mã không thể tiếp cận

Mã không thể tiếp cận (*unreachable code*) là câu lệnh hoặc đoạn mã không thể được thực thi từ các điểm vào hợp lệ của chương trình trong phạm vi cấu hình đã xác định.

Ví dụ:

```python
def normalize(value):
    return value.strip()
    log_normalized(value)  # Không thể thực thi sau return
```

Lệnh `log_normalized` không có đường thực thi vì hàm đã trả về trước đó. Đây là mã không thể tiếp cận do luồng điều khiển.

### Mã chết và mã phòng vệ

Thuật ngữ *dead code* thường được dùng cho mã không thể được thực thi hoặc mã không còn tạo ra tác động có thể quan sát. Cần làm rõ đang nói tới câu lệnh không thể chạy, nhánh không khả thi hay phép gán không ảnh hưởng kết quả.

Mã phòng vệ (*defensive code*) có thể được thiết kế để xử lý đầu vào sai, trạng thái hỏng hoặc vi phạm hợp đồng ở ranh giới hệ thống. Dù một đường đi hiếm khi xuất hiện trong luồng bình thường, nó vẫn có thể cần thiết khi dữ liệu đến từ dịch vụ ngoài, tệp nhập hoặc thành phần không đáng tin cậy. Không được xóa mã phòng vệ chỉ vì chưa thấy nhánh đó chạy.

| Khái niệm | Điều đã biết | Việc cần làm |
|---|---|---|
| Chưa được bao phủ | Chưa có test thực thi nhánh | Tìm dữ liệu, trạng thái và đường đi còn thiếu |
| Không khả thi | Không có tổ hợp điều kiện hợp lệ để chọn nhánh trong phạm vi | Chứng minh ràng buộc và ghi nhận ngoại lệ bao phủ nếu được phê duyệt |
| Không thể tiếp cận | Không có đường đi hợp lệ tới đoạn mã từ điểm vào đã xác định | Xem xét xóa, sửa luồng điều khiển hoặc ghi rõ mã sinh tự động/đặc thù |
| Mã phòng vệ | Có thể chỉ chạy khi hợp đồng bị vi phạm hoặc môi trường lỗi | Kiểm tra qua ranh giới phù hợp hoặc bằng test thành phần có chủ đích |

## 3. Khả thi luôn phụ thuộc phạm vi và giả định

Không nên gọi một nhánh là “không thể xảy ra” mà không nói rõ trong điều kiện nào. Khả năng thực thi phụ thuộc vào:

- Điểm vào được xét: hàm công khai, API, tiến trình nền, callback hay toàn chương trình.
- Miền đầu vào: kiểu, giá trị, định dạng và ràng buộc của dữ liệu.
- Tiền điều kiện: trạng thái tài khoản, quyền, dữ liệu đã tồn tại hoặc bước trước đó.
- Cấu hình: feature flag, biến môi trường, loại khách hàng hoặc phiên bản triển khai.
- Môi trường: hệ điều hành, kiến trúc, dịch vụ ngoài, dữ liệu nền và quyền hệ thống.
- Thời điểm: ngày giờ, timeout, thứ tự sự kiện hoặc trạng thái đồng thời.
- Hợp đồng: những trường hợp được hỗ trợ và những trường hợp phải bị từ chối.

Ví dụ, nhánh `if region == "EU"` có thể không chạy trong bộ test chỉ dùng dữ liệu Việt Nam. Điều đó không làm nhánh không khả thi nếu sản phẩm hỗ trợ người dùng EU. Nếu một bản triển khai chỉ phục vụ Việt Nam và cấu hình phát hành không thể bật khu vực khác, nhánh có thể nằm ngoài phạm vi cấu hình đó; tuy nhiên, vẫn cần xem xét liệu cùng mã nguồn có được dùng ở bản triển khai khác hay không.

### Xác định miền đầu vào hợp lệ

Trước khi chứng minh nhánh không khả thi, cần biết miền đầu vào lấy từ đâu:

- Schema hoặc hợp đồng API.
- Kiểu dữ liệu và giới hạn của ngôn ngữ.
- Ràng buộc dữ liệu được xác thực trước khi gọi hàm.
- Quy tắc nghiệp vụ đã phê duyệt.
- Trạng thái mà hệ thống có thể đạt tới qua các chuyển đổi hợp lệ.

Nếu một hàm nội bộ nhận `age` trong khoảng 18 đến 65 vì caller đã xác thực, không thể kết luận mọi đầu vào ngoài khoảng đó là bất khả thi ở toàn hệ thống nếu API công khai có thể gọi hàm mà không qua bước xác thực. Phải xét toàn bộ đường gọi thực tế.

### Xác định cấu hình và điểm vào

Một nhánh có thể không khả thi trong một cấu hình nhưng khả thi trong cấu hình khác. Nếu test chỉ chạy `FEATURE_X=false`, nhánh bật tính năng sẽ chưa được bao phủ. Hãy xác định ma trận cấu hình được hỗ trợ trước khi loại trừ nhánh.

Tương tự, một hàm không được gọi trực tiếp trong luồng chính có thể được gọi thông qua plugin, reflection, dependency injection, callback hoặc đăng ký sự kiện. Phân tích call graph cần xét những cơ chế gọi gián tiếp thuộc kiến trúc thực tế.

## 4. Chứng minh một nhánh không khả thi

Một nhánh chỉ nên được ghi nhận là không khả thi khi có lập luận dựa trên điều kiện và miền đầu vào, không chỉ vì nhóm chưa tìm được dữ liệu.

### Bước 1: Xác định chính xác nhánh

Ghi file, hàm, quyết định và nhánh đang xét. Nêu rõ nhánh đúng hay sai của điều kiện nào, hoặc đường đi gồm những quyết định nào.

Ví dụ:

```text
Hàm: classify_quantity
Đường đi: quantity >= 1 AND quantity <= 30 AND quantity > 50
Nhánh cần xét: return "invalid-high"
```

### Bước 2: Viết điều kiện đường đi (*path condition*)

Điều kiện đường đi là tập điều kiện phải đồng thời đúng để thực thi nhánh. Với ví dụ trên:

\[
1 \leq q \leq 30 \quad \land \quad q > 50
\]

Không có giá trị `q` nào thỏa điều kiện này. Đây là bằng chứng logic về tính không khả thi nếu miền và cách so sánh được mô tả chính xác.

### Bước 3: Ghi các ràng buộc đầu vào và tiền điều kiện

Ràng buộc có thể đến từ schema, bước xác thực trước, trạng thái mô hình hoặc cấu hình. Cần nêu nguồn của từng ràng buộc và xác nhận nó thực sự được bảo đảm ở mọi đường gọi thuộc phạm vi.

### Bước 4: Kiểm tra có đường đi khác làm thay đổi điều kiện không

Xem xét vòng lặp, cập nhật biến, callback, exception handler và các tác động phụ có thể thay đổi dữ liệu giữa các điều kiện. Một suy luận chỉ hợp lệ nếu giá trị không thể bị thay đổi theo cách phá vỡ ràng buộc.

### Bước 5: Dùng bằng chứng phù hợp

Tùy độ phức tạp, bằng chứng có thể là:

- Lập luận đại số hoặc logic đơn giản.
- Phân tích luồng điều khiển và luồng dữ liệu.
- Static analysis hoặc abstract interpretation.
- Symbolic execution để tạo điều kiện đường đi.
- SAT/SMT solver để tìm nghiệm hoặc chứng minh không có nghiệm trong mô hình ràng buộc.
- Model checking cho mô hình trạng thái hữu hạn.
- Phân tích call graph và điểm vào để đánh giá khả năng tiếp cận.

### Bước 6: Ghi rõ giới hạn chứng minh

Nếu công cụ chỉ xét một hàm, một cấu hình hoặc độ sâu đường đi giới hạn, không được diễn giải kết quả thành chứng minh cho toàn bộ sản phẩm. Ghi rõ giả định, phiên bản, cấu hình, thư viện và giới hạn phân tích.

## 5. Ví dụ: nhánh không khả thi do điều kiện mâu thuẫn

Xét đoạn mã:

```python
def shipping_discount(order_total):
    if order_total >= 500_000:
        if order_total < 300_000:
            return 50_000
    return 0
```

Để đi tới nhánh giảm 50.000 đồng, `order_total` phải đồng thời:

\[
order\_total \geq 500000
\]

và

\[
order\_total < 300000
\]

Hai điều kiện mâu thuẫn. Không có giá trị số nào thỏa cả hai. Nhánh trả về 50.000 đồng không khả thi theo logic hiện tại.

Tuy nhiên, không nên vội ghi nhận đây là ngoại lệ bao phủ và kết thúc điều tra. Có thể điều kiện thứ hai bị viết sai, ví dụ người viết định kiểm tra tổng đơn dưới 300.000 đồng nhưng lại đặt bên trong nhánh từ 500.000 đồng trở lên. Đây có thể là lỗi logic thật sự cần sửa.

### Cách xử lý

1. Đối chiếu yêu cầu giảm phí với mã nguồn.
2. Xác nhận ngưỡng và toán tử so sánh đúng.
3. Nếu logic sai, sửa điều kiện theo quyết định nghiệp vụ và tạo test cho hai phía biên.
4. Nếu yêu cầu xác nhận nhánh không bao giờ được dùng, cân nhắc xóa nhánh hoặc ghi nhận lý do còn giữ.
5. Chỉ loại nhánh khỏi mẫu số bao phủ khi công cụ hỗ trợ và ngoại lệ đã được phê duyệt, có bằng chứng truy vết.

Không nên giữ một nhánh mâu thuẫn chỉ để tránh thay đổi mã hoặc làm đẹp báo cáo coverage.

## 6. Ví dụ: nhánh không khả thi do bất biến trạng thái

Giả sử một hệ thống đặt chỗ có sức chứa `capacity` và số chỗ đã giữ `reserved`. Quy tắc đảm bảo:

\[
0 \leq reserved \leq capacity
\]

Đoạn mã:

```python
def remaining_seats(capacity, reserved):
    if reserved > capacity:
        return -1
    return capacity - reserved
```

Nếu bất biến trên được bảo đảm ở mọi điểm gọi, nhánh trả `-1` không thể được thực thi từ trạng thái hợp lệ. Nhưng có hai cách hiểu khác nhau:

- Nếu hàm chỉ được gọi sau khi dữ liệu đã được xác thực và bất biến luôn được duy trì, nhánh có thể không khả thi trong luồng nghiệp vụ hợp lệ.
- Nếu hàm là ranh giới tiếp nhận dữ liệu từ hệ thống ngoài hoặc cơ sở dữ liệu có thể hỏng, `reserved > capacity` có thể là tình huống cần xử lý phòng vệ.

Trước khi loại nhánh, hãy xác định hàm có phải nơi bảo vệ bất biến hay chỉ dựa vào caller. Nếu nó là lớp bảo vệ dữ liệu, cần có test thành phần hoặc test tích hợp có chủ đích để xác minh hành vi khi bất biến bị vi phạm.

### Kiểm tra bất biến tại đúng ranh giới

Một test cho luồng hợp lệ có thể tạo `capacity=10`, `reserved=8` và xác minh còn 2 chỗ. Một test cho ranh giới xác thực có thể gửi dữ liệu `reserved=11` và xác minh hệ thống từ chối trước khi gọi logic tính số chỗ. Nếu nhánh phòng vệ nằm trong hàm được gọi trực tiếp, test thành phần có thể kiểm tra phản hồi khi dữ liệu sai được truyền tới hàm.

Hai test kiểm tra hai hợp đồng khác nhau: hợp đồng đầu vào công khai và hành vi phòng vệ nội bộ. Không nên trộn chúng thành một luồng nghiệp vụ giả tạo.

## 7. Chứng minh mã không thể tiếp cận

Để đánh giá mã không thể tiếp cận, cần xem cấu trúc điều khiển và mọi đường gọi hợp lệ từ các điểm vào thuộc phạm vi.

### Mã sau lệnh kết thúc vô điều kiện

```python
def parse_amount(raw):
    if raw is None:
        raise ValueError("amount is required")
        audit_missing_amount(raw)

    return int(raw)
```

Nếu `raise` được thực thi, lệnh `audit_missing_amount` phía sau không thể chạy trên đường đi đó. Nếu ý định là ghi audit trước khi phát sinh lỗi, thứ tự câu lệnh cần được sửa.

### Nhánh hằng luôn sai

```python
def legacy_mode():
    if False:
        run_legacy_flow()
```

Trong đúng ngữ cảnh ngôn ngữ và cấu hình này, nhánh không thể được chọn. Cần xem đây là mã cũ có thể xóa, hay là đoạn mã được giữ để tạo khác biệt giữa cấu hình/phiên bản. Nếu phụ thuộc build-time flag, phân tích từng cấu hình được hỗ trợ.

### Hàm không có đường gọi

```python
def obsolete_export():
    write_old_format()

def main():
    start_application()
```

Nếu `obsolete_export` không được gọi từ bất kỳ điểm vào nào và không được đăng ký qua plugin, callback, reflection hoặc cơ chế nạp động, nó có thể là hàm không thể tiếp cận. Tuy nhiên, việc tìm không thấy lời gọi tĩnh không đủ để chứng minh điều đó trong hệ thống có gọi động.

### Quy trình phân tích mã không thể tiếp cận

1. Xác định phạm vi chương trình và các điểm vào hợp lệ.
2. Xây call graph hoặc đồ thị điều khiển từ điểm vào.
3. Tìm đoạn mã không có đường tới từ các điểm vào.
4. Kiểm tra các cơ chế gọi gián tiếp: reflection, plugin, callback, dependency injection, event registry, dynamic import hoặc mã sinh tự động.
5. Kiểm tra cấu hình build và feature flag.
6. Xác minh đoạn mã không được gọi bởi tác vụ vận hành, migration, command-line hoặc công cụ nội bộ nằm trong phạm vi.
7. Ghi bằng chứng và giới hạn phân tích.
8. Đề xuất xóa, sửa, giữ có lý do hoặc kiểm tra trong cấu hình khác.

## 8. Nhánh không khả thi và mã không thể tiếp cận có thể báo cáo khác nhau

Nhánh không khả thi thường là một kết quả của điều kiện logic tại một điểm quyết định. Mã không thể tiếp cận thường nói về đoạn mã hoặc nút trong đồ thị điều khiển không có đường đi từ điểm vào. Hai khái niệm có thể trùng nhau: nếu một nhánh điều kiện luôn sai, toàn bộ thân nhánh là mã không thể thực thi trong phạm vi xét.

Tuy vậy, cách xử lý có thể khác:

- Nhánh không khả thi do điều kiện mâu thuẫn thường gợi ý lỗi điều kiện hoặc một ngoại lệ coverage cần chứng minh.
- Mã sau `return`, `raise` hoặc `break` có thể là lỗi thứ tự câu lệnh và nên được sửa.
- Hàm không có caller có thể là mã cũ cần xóa hoặc một entrypoint động cần được xác định.
- Nhánh chỉ không khả thi trong một cấu hình có thể cần test ở cấu hình khác.
- Nhánh phòng vệ chỉ kích hoạt khi dữ liệu hỏng có thể cần test ở ranh giới thành phần, dù không thuộc luồng đầu-cuối hợp lệ.

Không nên gộp tất cả vào một danh sách “coverage excluded”. Mỗi loại cần có lý do, phạm vi và quyết định riêng.

## 9. Công cụ hỗ trợ phân tích tính khả thi

### Static analysis

Static analysis đọc mã mà không cần chạy chương trình để phát hiện một số vấn đề như mã sau lệnh kết thúc, điều kiện hằng, biến không dùng hoặc đường điều khiển đáng ngờ. Kết quả phụ thuộc khả năng phân tích của công cụ và ngôn ngữ.

Static analysis có thể cảnh báo một nhánh luôn đúng hoặc luôn sai trong ngữ cảnh đã phân tích. Tuy nhiên, nếu dữ liệu đến từ cấu hình động hoặc lời gọi gián tiếp, công cụ có thể không biết đủ thông tin.

### Symbolic execution

Symbolic execution chạy mô hình chương trình với biến tượng trưng thay vì một giá trị cụ thể. Khi đi qua các nhánh, nó tích lũy điều kiện đường đi. Bộ giải có thể tìm giá trị làm điều kiện thỏa mãn hoặc xác định hệ ràng buộc không có nghiệm trong mô hình.

Ví dụ, điều kiện `x > 10` rồi `x < 5` tạo ràng buộc không thể đồng thời đúng. Symbolic execution có thể phát hiện đường đi đó không có nghiệm.

Giới hạn thường gặp:

- Vòng lặp hoặc đệ quy làm không gian trạng thái tăng.
- Gọi dịch vụ ngoài, hệ thống tệp hoặc thư viện native cần mô hình hóa.
- Pointer, concurrency và trạng thái chia sẻ có thể làm phân tích khó hơn.
- Công cụ có thể giới hạn thời gian hoặc độ sâu, nên kết quả “không tìm thấy đường đi” chưa chắc là chứng minh tuyệt đối.

### SAT/SMT solver

SAT/SMT solver giải bài toán thỏa mãn ràng buộc. Nếu mô hình hóa chính xác điều kiện đường đi và miền đầu vào, solver có thể tìm một nghiệm hoặc chứng minh hệ ràng buộc không có nghiệm trong miền đã mô tả.

Kết quả chỉ có giá trị trong mô hình được đưa vào solver. Nếu bỏ sót ràng buộc, sai kiểu số hoặc không mô hình hóa tràn số, kết luận có thể không phản ánh chương trình thực.

### Abstract interpretation và model checking

Abstract interpretation phân tích các miền trừu tượng như khoảng số, tập giá trị hoặc trạng thái để suy ra tính chất của chương trình. Model checking có thể kiểm tra thuộc tính trên một mô hình trạng thái hữu hạn.

Các kỹ thuật này hữu ích với chương trình có nhiều trạng thái hoặc ràng buộc, nhưng vẫn phụ thuộc mô hình, giả định và giới hạn trạng thái. Cần ghi rõ kết quả là chứng minh trên mô hình hay quan sát thực nghiệm.

### Kiểm tra động và test sinh dữ liệu

Fuzzing, property-based testing và test sinh dữ liệu có thể tìm ra đầu vào kích hoạt nhánh. Nếu tìm được một đầu vào hợp lệ, nhánh rõ ràng không phải không khả thi trong miền đã kiểm tra.

Ngược lại, không tìm được đầu vào sau nhiều lần chạy không chứng minh nhánh không thể xảy ra. Kiểm thử động cung cấp bằng chứng tồn tại khi tìm được đường đi; để chứng minh không có đường đi cần lập luận hoặc phân tích đủ mạnh.

## 10. Phân biệt “không tìm được” với “không tồn tại”

Đây là một trong những sai lầm quan trọng nhất khi xử lý coverage thấp.

- “Chưa tìm được dữ liệu” là trạng thái của quá trình tìm kiếm.
- “Công cụ không tìm thấy đường đi trong thời gian giới hạn” là kết quả phân tích có giới hạn.
- “Điều kiện đường đi mâu thuẫn theo miền đã xác định” là lập luận về tính không khả thi.
- “Không có đường từ bất kỳ điểm vào hợp lệ nào trong mọi cấu hình được hỗ trợ” là kết luận rộng hơn, cần bằng chứng rộng hơn.

Ví dụ, chạy 100.000 dữ liệu ngẫu nhiên mà không vào nhánh không chứng minh nhánh bất khả thi. Có thể nhánh chỉ cần một tổ hợp hiếm như tài khoản thành viên hết hạn đúng lúc giao dịch được retry.

Ngược lại, nếu đường đi yêu cầu `age >= 18` và `age < 18` đồng thời, lập luận logic đủ để chứng minh không có giá trị tuổi nào thỏa mãn, miễn là các điều kiện được đánh giá trên cùng một giá trị không bị thay đổi giữa hai điểm.

### Mức độ bằng chứng

| Bằng chứng | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Chưa có test chạy nhánh | Nhánh chưa được bao phủ | Nhánh có khả thi hay không |
| Thử nhiều dữ liệu nhưng chưa kích hoạt | Chưa tìm được dữ liệu | Không có dữ liệu kích hoạt |
| Static analysis cảnh báo | Có cấu trúc đáng ngờ theo phân tích | Không thể chạy trong mọi cấu hình nếu công cụ thiếu thông tin |
| Điều kiện đường đi mâu thuẫn | Không có nghiệm trong miền và giả định đã nêu | Không có nghiệm nếu miền hoặc giả định bị mô hình hóa sai |
| Solver chứng minh UNSAT | Hệ ràng buộc được đưa vào không có nghiệm | Mã thực không có đường đi nếu mô hình bỏ sót hành vi |
| Phân tích call graph đầy đủ theo điểm vào đã xác định | Không có đường gọi tĩnh trong phạm vi | Không có lời gọi động nếu reflection/plugin chưa được xét |

## 11. Ảnh hưởng tới báo cáo bao phủ

Nhánh không khả thi có thể làm mẫu số branch coverage không phản ánh phần hành vi có thể kiểm tra. Một số công cụ cho phép đánh dấu nhánh không thể bao phủ (*uncoverable*) hoặc loại trừ đoạn mã bằng cấu hình. Việc này cần được thực hiện có kiểm soát.

Nguyên tắc:

- Không loại nhánh chỉ vì khó viết test.
- Không dùng exclusion để che lỗi hoặc tăng phần trăm coverage.
- Ghi rõ ID nhánh, vị trí mã, lý do, bằng chứng và người phê duyệt.
- Phân biệt exclusion theo cấu hình với exclusion áp dụng cho mọi cấu hình.
- Giữ lịch sử khi điều kiện hoặc kiến trúc thay đổi.
- Báo cáo cả số lượng nhánh bị loại và tỷ lệ coverage trên phạm vi còn lại.

Ví dụ, báo cáo có thể nêu:

```text
Branch coverage đo được: 92/100 nhánh = 92%
Nhánh được xác minh không khả thi và phê duyệt loại trừ: 2
Phạm vi có thể bao phủ sau loại trừ: 98 nhánh
Coverage trên phạm vi có thể bao phủ: 92/98 = 93,88%
```

Các con số trên chỉ minh họa. Báo cáo thực tế phải giữ cả số gốc và số sau loại trừ để người đọc hiểu tác động của exclusion. Nếu công cụ đã tự bỏ nhánh không thể bao phủ khỏi mẫu số, cần nêu rõ quy ước của công cụ và tránh tính lại lần nữa.

### Loại trừ có thời hạn và tái đánh giá

Một nhánh có thể không khả thi trong phiên bản hiện tại nhưng trở nên khả thi sau khi thêm trạng thái, cấu hình hoặc loại người dùng. Exclusion cần gắn với phiên bản hoặc điều kiện cụ thể, có ngày rà soát hoặc sự kiện kích hoạt rà soát.

Nếu điều kiện đầu vào thay đổi, cấu hình mới được hỗ trợ hoặc một caller mới xuất hiện, phải xem lại kết luận trước đó. Ngoại lệ bao phủ không phải quyết định vĩnh viễn.

## 12. Quyết định xử lý sau khi xác minh

Sau khi điều tra, thường có một trong các hướng xử lý sau.

### Bổ sung test

Chọn hướng này khi nhánh có thể chạy trong phạm vi được hỗ trợ nhưng test hiện tại chưa chuẩn bị đúng dữ liệu, trạng thái hoặc cấu hình.

Ví dụ: nhánh áp dụng cho người dùng có quyền quản trị chưa được chạy vì fixture chỉ tạo người dùng thường. Bổ sung tài khoản quản trị hợp lệ và test hành động tương ứng.

### Sửa logic hoặc điều kiện

Chọn hướng này khi điều kiện mâu thuẫn do lỗi lập trình hoặc không phản ánh yêu cầu. Sau khi sửa, tạo test cho nhánh đúng và các giá trị biên liên quan.

Ví dụ: `if total >= 500000` chứa nhánh con `if total < 300000`. Nếu nghiệp vụ thực sự giảm phí cho đơn dưới 300.000 đồng, điều kiện cần được sắp xếp hoặc viết lại theo quy tắc.

### Xóa mã không còn cần thiết

Chọn hướng này khi đoạn mã không có đường gọi hợp lệ, không thuộc cấu hình được hỗ trợ và không còn mục đích vận hành. Xóa mã giảm độ phức tạp và tránh người đọc hiểu nhầm rằng một hành vi vẫn được hỗ trợ.

Trước khi xóa, xác minh không có gọi động, plugin, migration, command-line hoặc công cụ vận hành sử dụng đoạn mã.

### Giữ mã phòng vệ và kiểm thử ở ranh giới phù hợp

Nếu nhánh bảo vệ một thành phần trước dữ liệu hỏng hoặc phản hồi ngoài không đáng tin cậy, hãy kiểm thử tại ranh giới nơi dữ liệu đó có thể xuất hiện. Có thể dùng test thành phần hoặc test tích hợp với phản hồi lỗi giả lập.

Không cần ép một luồng người dùng hợp lệ đi vào trạng thái không thể xảy ra chỉ để tăng branch coverage. Nhưng cũng không được loại bỏ cơ chế bảo vệ cần thiết mà chưa đánh giá rủi ro.

### Ghi nhận exclusion có phê duyệt

Chỉ dùng khi nhánh được chứng minh không khả thi trong phạm vi rõ ràng, không có thay đổi mã cần thiết và công cụ/báo cáo yêu cầu xử lý riêng. Lưu bằng chứng và người phê duyệt. Nếu có thể, ưu tiên cấu hình công cụ hỗ trợ đánh dấu nhánh không thể bao phủ thay vì chèn chỉ thị loại trừ vào mã nguồn nghiệp vụ.

## 13. Thiết kế test khi nhánh chỉ khả thi qua cấu hình hoặc môi trường

Một số nhánh không thể được kích hoạt trong cấu hình mặc định nhưng lại thuộc một cấu hình được hỗ trợ. Trường hợp này không nên ghi là không khả thi toàn cục.

Ví dụ:

```python
def calculate_tax(amount, region):
    if region == "EU":
        return calculate_vat(amount)
    return calculate_default_tax(amount)
```

Nếu bộ test chỉ chạy với `region="VN"`, nhánh EU chưa được bao phủ. Nếu sản phẩm hỗ trợ cả VN và EU, cần có test trong cấu hình dữ liệu tương ứng. Nếu bản triển khai hiện tại chỉ phục vụ VN nhưng mã nguồn được chia sẻ cho nhiều bản triển khai, hãy ghi phạm vi build và xác định pipeline nào chịu trách nhiệm kiểm tra EU.

### Kiểm tra ma trận cấu hình

| Cấu hình | Nhánh có thể xảy ra? | Trách nhiệm kiểm thử |
|---|---|---|
| `region=VN` | Không chọn nhánh EU | Bao phủ logic thuế mặc định |
| `region=EU` | Có | Test logic VAT và các biên liên quan |
| `region` không hỗ trợ | Có thể vào nhánh từ chối | Test xác thực và phản hồi lỗi |

Nếu một nhánh được biên dịch bỏ đi ở cấu hình nào đó, báo cáo coverage của cấu hình đó không nên bị diễn giải như thể mã nhánh vẫn tồn tại và đã được kiểm tra. Cần lưu cấu hình build cùng báo cáo.

## 14. Dùng test sinh dữ liệu để tìm đường đi

Khi điều kiện đường đi phức tạp, có thể dùng property-based testing hoặc symbolic execution để tìm dữ liệu kích hoạt nhánh.

Quy trình thử nghiệm:

1. Xác định nhánh chưa được bao phủ.
2. Thu thập điều kiện đường đi và các ràng buộc từ tiền điều kiện.
3. Sinh dữ liệu thỏa điều kiện, ưu tiên giá trị biên và trạng thái đại diện.
4. Chạy test trên SUT và xác nhận nhánh đã được thực thi bằng báo cáo hoặc instrumentation.
5. Kiểm tra kết quả nghiệp vụ bằng oracle độc lập.
6. Nếu không tìm được dữ liệu, phân tích xem do ràng buộc mâu thuẫn, giới hạn công cụ hay thiếu mô hình hóa.
7. Lưu seed, dữ liệu và chuỗi thao tác để tái hiện.

### Không hy sinh tính hợp lệ của dữ liệu

Một test có thể gọi hàm nội bộ với giá trị tùy ý để kích hoạt nhánh. Điều đó hữu ích cho test thành phần nếu hợp đồng hàm cho phép. Nhưng nếu giá trị vi phạm hợp đồng công khai, không nên dùng kết quả đó để tuyên bố luồng nghiệp vụ hợp lệ đã được kiểm tra.

Hãy gắn nhãn rõ loại test:

- Test theo hợp đồng công khai.
- Test thành phần với dữ liệu giả lập có chủ đích.
- Test lỗi hoặc dữ liệu hỏng tại ranh giới tin cậy.
- Test cấu hình hoặc môi trường đặc biệt.

Mỗi loại trả lời một câu hỏi khác nhau và cần được báo cáo đúng phạm vi.

## 15. Ví dụ hoàn chỉnh: kiểm tra nhánh trong quy tắc quyền truy cập

Giả sử một chức năng chỉ cho phép sửa hồ sơ khi người dùng đăng nhập, tài khoản đang hoạt động và người dùng là chủ hồ sơ hoặc có quyền quản trị.

Mã giả:

```python
def can_edit(user, profile):
    if not user.authenticated:
        return False

    if user.status != "ACTIVE":
        return False

    if user.id == profile.owner_id:
        return True

    if user.role == "ADMIN":
        return True

    return False
```

Các nhánh quan trọng gồm chưa đăng nhập, tài khoản không hoạt động, là chủ hồ sơ, là quản trị viên và không có quyền.

### Xác định nhánh chưa được bao phủ

Giả sử coverage cho thấy nhánh `user.role == "ADMIN"` chưa được thực thi. Không thể kết luận nhánh không khả thi chỉ vì fixture hiện tại không tạo admin.

### Kiểm tra tiền điều kiện và đường đi

Để tới điều kiện admin, cần:

\[
authenticated = True
\]

\[
status = ACTIVE
\]

\[
user.id \ne profile.owner\_id
\]

\[
role = ADMIN
\]

Các điều kiện này có thể đồng thời đúng nếu hệ thống cho phép tài khoản admin đang hoạt động sửa hồ sơ của người khác. Do đó nhánh có khả thi theo quy tắc giả định.

### Test case cụ thể

| ID | Đăng nhập | Trạng thái | Chủ hồ sơ? | Vai trò | Kỳ vọng |
|---|---|---|---|---|---|
| AUTH-01 | Có | ACTIVE | Có | USER | Cho phép |
| AUTH-02 | Có | ACTIVE | Không | ADMIN | Cho phép |
| AUTH-03 | Có | ACTIVE | Không | USER | Từ chối |
| AUTH-04 | Không | ACTIVE | Không | ADMIN | Từ chối |
| AUTH-05 | Có | SUSPENDED | Không | ADMIN | Từ chối |

AUTH-02 bao phủ nhánh admin. AUTH-04 và AUTH-05 xác nhận các điều kiện trước đó vẫn có quyền từ chối, dù vai trò là ADMIN. Đây là ví dụ cho thấy cần kiểm tra cả điều kiện đường đi lẫn thứ tự guard.

Nếu chính sách thực tế quy định tài khoản ADMIN không thể ở trạng thái `ACTIVE`, hoặc admin luôn là chủ của mọi hồ sơ được kiểm tra, cần xác minh mô hình dữ liệu và quy tắc. Khi đó nhánh có thể không khả thi trong phạm vi cụ thể, nhưng phải có bằng chứng và không được suy luận chỉ từ dữ liệu fixture hiện có.

## 16. Quản lý ngoại lệ bao phủ có truy vết

Khi đã xác minh một nhánh không khả thi hoặc mã không thể tiếp cận, ghi nhận ngoại lệ trong hồ sơ kiểm thử hoặc công cụ quản lý coverage theo quy trình của nhóm.

Thông tin nên có:

- ID ngoại lệ.
- File, hàm, dòng hoặc định danh nhánh theo báo cáo coverage.
- Loại: nhánh không khả thi, mã không thể tiếp cận, cấu hình ngoài phạm vi hoặc mã sinh tự động.
- Phạm vi áp dụng: entrypoint, phiên bản, cấu hình, môi trường và miền đầu vào.
- Điều kiện đường đi hoặc phân tích call graph.
- Ràng buộc và nguồn xác nhận.
- Công cụ, phiên bản và giới hạn phân tích.
- Quyết định: sửa, xóa, kiểm thử ở ranh giới khác hoặc loại trừ.
- Người phê duyệt và ngày rà soát.
- Điều kiện khiến ngoại lệ cần được đánh giá lại.

### Mẫu hồ sơ ngoại lệ

| Trường | Nội dung |
|---|---|
| Exception ID | Mã ngoại lệ duy nhất |
| Vị trí mã | Module, file, hàm và nhánh/câu lệnh |
| Loại | Infeasible branch / unreachable code / configuration-specific |
| Phạm vi | Điểm vào, cấu hình, phiên bản và miền đầu vào |
| Path condition | Điều kiện cần để thực thi nhánh |
| Bằng chứng | Lập luận, static analysis, solver hoặc call graph |
| Giả định | Tiền điều kiện và ràng buộc được dùng |
| Quyết định | Test / sửa / xóa / giữ / exclusion |
| Truy vết | Yêu cầu hoặc quy tắc liên quan |
| Phê duyệt | Người chịu trách nhiệm và ngày xác nhận |
| Tái đánh giá | Sự kiện hoặc thời điểm cần xem xét lại |

Ngoại lệ cần được quản lý như một quyết định kỹ thuật có thể xem xét lại, không phải một cách làm cho báo cáo coverage đẹp hơn.

## 17. Sai lầm thường gặp

- **Coi nhánh chưa được chạy là nhánh không khả thi.** Thiếu test không chứng minh không có đầu vào hợp lệ.
- **Chỉ dựa vào thử ngẫu nhiên.** Không tìm thấy dữ liệu sau nhiều lần chạy không chứng minh không tồn tại dữ liệu.
- **Bỏ qua tiền điều kiện và trạng thái.** Nhánh có thể cần một chuỗi sự kiện hoặc vai trò chưa được tạo.
- **Chỉ phân tích một cấu hình.** Nhánh có thể khả thi trong cấu hình hoặc bản triển khai khác.
- **Không xét lời gọi gián tiếp.** Hàm có thể được gọi qua callback, plugin, reflection hoặc registry.
- **Nhầm mã phòng vệ với mã chết.** Một nhánh hiếm có thể bảo vệ ranh giới trước dữ liệu hỏng.
- **Loại trừ để tăng coverage.** Làm sai lệch tín hiệu và che giấu khoảng trống kiểm thử.
- **Giữ mã mâu thuẫn mà không điều tra.** Nhánh bất khả thi có thể là dấu hiệu lỗi logic.
- **Không ghi giả định.** Kết luận không thể tái sử dụng hoặc rà soát khi hệ thống thay đổi.
- **Dùng test nội bộ trái hợp đồng để tuyên bố bao phủ nghiệp vụ.** Phải ghi rõ test đang kiểm tra lớp nào.
- **Không tái đánh giá ngoại lệ.** Thay đổi caller, cấu hình hoặc miền dữ liệu có thể làm nhánh trở nên khả thi.

## 18. Quy trình xử lý nhánh chưa được bao phủ

1. **Đọc báo cáo coverage.** Xác định đúng nhánh hoặc câu lệnh chưa được thực thi và loại coverage đang đo.
2. **Xác định phạm vi.** Ghi điểm vào, phiên bản, cấu hình, môi trường và miền đầu vào được hỗ trợ.
3. **Tìm đường đi.** Lần ngược điều kiện, trạng thái và các bước cần thiết để tới nhánh.
4. **Viết path condition.** Kết hợp các điều kiện phải đúng và ràng buộc từ tiền điều kiện.
5. **Tìm dữ liệu kích hoạt.** Dùng phân tích thủ công, test sinh dữ liệu, symbolic execution hoặc solver khi phù hợp.
6. **Đánh giá kết quả.** Phân biệt thiếu test, nhánh không khả thi, mã không thể tiếp cận hoặc nhánh chỉ có trong cấu hình khác.
7. **Kiểm tra ý nghĩa nghiệp vụ.** Xác định điều kiện có phản ánh yêu cầu hay là lỗi trong mã.
8. **Chọn cách xử lý.** Bổ sung test, sửa logic, xóa mã, kiểm thử phòng vệ ở ranh giới phù hợp hoặc đề xuất exclusion.
9. **Ghi bằng chứng và truy vết.** Lưu path condition, công cụ, giả định, quyết định và người phê duyệt.
10. **Cập nhật báo cáo.** Nêu số nhánh gốc, số nhánh được phê duyệt loại trừ và coverage trên phạm vi có thể bao phủ.
11. **Tái đánh giá khi thay đổi.** Xem lại ngoại lệ khi có caller, cấu hình, trạng thái hoặc yêu cầu mới.

### Mẫu điều tra nhánh chưa được bao phủ

| Câu hỏi | Kết quả cần ghi |
|---|---|
| Nhánh nào chưa được chạy? | File, hàm, quyết định và nhánh |
| Phạm vi nào đang xét? | Điểm vào, cấu hình, môi trường và miền dữ liệu |
| Điều kiện đường đi là gì? | Biểu thức kết hợp các điều kiện |
| Có dữ liệu hợp lệ thỏa điều kiện không? | Dữ liệu cụ thể hoặc bằng chứng không có nghiệm |
| Có đường gọi khác không? | Call graph, callback, plugin hoặc entrypoint khác |
| Mã có ý nghĩa phòng vệ không? | Rủi ro và ranh giới dữ liệu không tin cậy |
| Quyết định là gì? | Test, sửa, xóa, giữ hoặc exclusion |
| Ai phê duyệt và khi nào rà soát lại? | Người chịu trách nhiệm và điều kiện tái đánh giá |

## 19. Tự rà soát trước khi chấp nhận exclusion

Trước khi đánh dấu một nhánh là không khả thi hoặc mã là không thể tiếp cận, hãy xác nhận:

- Đã xác định chính xác nhánh/câu lệnh và loại coverage.
- Phạm vi điểm vào, cấu hình và môi trường đã được nêu rõ.
- Miền đầu vào và các tiền điều kiện có nguồn xác nhận.
- Path condition hoặc call graph đã được phân tích đầy đủ trong phạm vi.
- Đã xét vòng lặp, cập nhật biến, exception, callback và gọi động liên quan.
- Kết luận dựa trên bằng chứng, không chỉ dựa vào việc chưa tìm được test data.
- Đã xem xét liệu điều kiện mâu thuẫn có phải lỗi logic cần sửa.
- Đã đánh giá vai trò của mã phòng vệ và ranh giới tin cậy.
- Quyết định test, sửa, xóa, giữ hoặc loại trừ có lý do rõ.
- Exclusion có người phê duyệt, nguồn truy vết và điều kiện tái đánh giá.
- Báo cáo coverage giữ minh bạch số liệu gốc và số liệu sau loại trừ.

Nhánh không được thực thi là một tín hiệu cần điều tra, không phải kết luận về khả năng thực thi. Khi path condition, miền đầu vào, trạng thái và cấu hình được xác định rõ, nhóm mới có thể phân biệt thiếu test với nhánh không khả thi hoặc mã không thể tiếp cận. Bằng chứng và quyết định có truy vết giúp giữ báo cáo bao phủ trung thực, đồng thời chỉ ra khi nào nên bổ sung test, sửa logic, loại bỏ mã cũ hoặc bảo vệ một ngoại lệ hợp lệ.
