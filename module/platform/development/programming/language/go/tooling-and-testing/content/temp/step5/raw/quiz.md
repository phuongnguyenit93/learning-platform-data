1. Một nhóm tách dịch vụ Go mới khỏi kho mã cũ và muốn tạo module độc lập với đường dẫn import chính thức. Lệnh khởi tạo nào phù hợp?
A. Chạy go work init với tên package gốc của dịch vụ.
B. Chạy go test với đường dẫn module dự định công bố.
C. Chạy go env với đường dẫn module để tạo tệp go.mod.
D. Chạy go mod init với module path chính thức của dự án.
Đáp án đúng: D

2. Ứng dụng đã đổi địa chỉ repository nhưng import nội bộ vẫn dùng tiền tố module cũ và không tìm được package. Cần rà thành phần nào trước?
A. Kiểm tra module directive và tiền tố import của package.
B. Đối chiếu tên thư mục testdata với đường dẫn import.
C. Đối chiếu các dòng Output của Example trong bộ test.
D. Đối chiếu phiên bản gofmt với tiền tố import của package.
Đáp án đúng: A

3. Một thư mục chứa file khai báo package api và file khác khai báo package worker, làm lệnh build báo lỗi. Cách tổ chức nào đúng?
A. Đổi cả hai tên file thành cùng tiền tố trước khi chạy build.
B. Đặt các package sản phẩm khác nhau trong thư mục khác nhau.
C. Thêm hai module directive để Go chọn package theo file.
D. Đặt comment build ở mọi file để Go tự trộn hai package.
Đáp án đúng: B

4. Thư viện có package internal/auth, nhưng một module ở repository hoàn toàn khác không thể import trực tiếp. Quy tắc nào giải thích?
A. Package internal chỉ được import khi chạy với cờ -race.
B. Package internal chỉ được import từ các file *_test.go.
C. Package internal chỉ được import khi có tệp go.work chung.
D. Chỉ import internal từ cây thư mục cha được phép.
Đáp án đúng: D

5. Hai package trong dự án Go trực tiếp import lẫn nhau và compiler từ chối xây dựng. Hướng xử lý nào phù hợp?
A. Thêm lệnh go mod tidy để cho phép import vòng trong module.
B. Đổi cả hai package thành main để import vòng được hợp lệ.
C. Chuyển mỗi package vào workspace khác để bỏ lỗi import cycle.
D. Phá vòng phụ thuộc bằng tách giao diện hoặc package chung.
Đáp án đúng: D

6. Một tiện ích dòng lệnh đã có thư mục cmd/tool và khai báo package main nhưng biên dịch không có entrypoint thực thi. Cần bổ sung gì?
A. Khai báo func main() bên trong package main.
B. Khai báo hàm TestMain trong package main khi build.
C. Khai báo biến init trong module gốc để Go tự thực thi.
D. Khai báo file go.work ở thư mục chứa package main.
Đáp án đúng: A

7. Nhóm thêm test trong nhiều package con, nhưng trên CI chỉ chạy go test tại một thư mục và bỏ sót lỗi. Lệnh nào bao phủ các package bên dưới?
A. Chạy go test . từ gốc module để quét mọi package.
B. Chạy go test -run ./... trong một package bất kỳ.
C. Chạy go test ./... từ gốc module cần kiểm thử.
D. Chạy go test -bench ./... để duyệt tất cả test.
Đáp án đúng: C

8. Một suite lớn có nhiều test nhưng developer chỉ muốn chạy riêng hàm TestDecode trong package đang đứng. Cách lọc nào phù hợp?
A. Dùng go test -bench '^TestDecode$' để khớp tên test.
B. Dùng go test -run '^TestDecode$' để khớp tên test.
C. Dùng go test -count '^TestDecode$' để chọn test.
D. Dùng go test -shuffle '^TestDecode$' để chọn test.
Đáp án đúng: B

9. Một lỗi test xuất hiện lần đầu rồi biến mất ở các lần gọi giống nhau do kết quả test được cache. Cách ép chạy mới nào phù hợp?
A. Dùng go test -run=1 để đặt lại bộ nhớ cache của test.
B. Dùng go test -cover=1 để xóa cache trước khi chạy.
C. Dùng go test -count=1 để bỏ dùng kết quả test cache.
D. Dùng go test -bench=1 để bắt buộc chạy lại test.
Đáp án đúng: C

10. Các test dựa vào trạng thái toàn cục chạy đạt khi đúng thứ tự nhưng thất bại nếu hoán đổi. Cờ nào giúp phát hiện phụ thuộc thứ tự?
A. Dùng go test -count=0 để tự trộn các test.
B. Dùng go test -benchmem để thay đổi thứ tự test.
C. Dùng go test -race để bắt buộc xáo trộn test.
D. Dùng go test -shuffle=on để trộn thứ tự test.
Đáp án đúng: D

11. Nhóm kiểm tra hàm parse với nhiều dữ liệu đầu vào và mong mỗi trường hợp có tên riêng trong báo cáo. Cách làm nào phù hợp?
A. Dùng benchmark cho từng input và đọc log bộ nhớ.
B. Dùng table-driven test và tạo subtest với t.Run.
C. Dùng TestMain để chạy từng input như một package.
D. Dùng build tags để tạo một binary cho từng input.
Đáp án đúng: B

12. Một test gọi t.Parallel rồi sửa chung map toàn cục, khiến kết quả phụ thuộc test chạy cùng lúc. Cách kiểm soát nào đúng?
A. Thêm t.Parallel ở mọi subtest để tự tránh data race.
B. Chỉ đổi tên test để scheduler tránh dùng chung map.
C. Đặt map trong file testdata để mọi write đều an toàn.
D. Cô lập dữ liệu từng test hoặc đồng bộ truy cập map.
Đáp án đúng: D

13. Hai integration test cùng ghi file cố định dưới /tmp và đôi khi xóa dữ liệu của nhau khi chạy song song. Công cụ nào phù hợp?
A. Dùng t.TempDir cho từng test để cách ly tệp được tạo.
B. Dùng go mod vendor để mỗi test có thư mục riêng.
C. Dùng gofmt để thay đường dẫn tạm trước khi chạy.
D. Dùng go work init để cách ly file của từng test.
Đáp án đúng: A

14. Một test tạo server cục bộ và cần chắc chắn server được đóng kể cả khi test kết thúc sớm. Cách đăng ký dọn dẹp nào phù hợp?
A. Đăng ký đóng server bằng t.Cleanup của test.
B. Dùng t.Log để Go tự đóng tài nguyên sau test.
C. Dùng t.Helper để scheduler tự gọi hàm đóng.
D. Dùng t.Skip để kích hoạt dọn dẹp khi test xong.
Đáp án đúng: A

15. Package có các file dữ liệu mẫu dưới thư mục testdata và nhóm muốn go test sử dụng nhưng không xem chúng là package. Cách tổ chức nào phù hợp?
A. Đổi tên thư mục thành main để Go bỏ qua nó.
B. Đưa fixture vào go.sum để Go tự lấy khi test.
C. Đưa fixture vào go.work để Go quản lý như module.
D. Đọc fixture trong testdata từ các hàm kiểm thử.
Đáp án đúng: D

16. Bộ test cần khởi tạo database giả một lần cho package và đóng sau khi các test kết thúc. Cơ chế phù hợp nào?
A. Dùng TestMain(*testing.M) để setup và teardown của suite.
B. Dùng BenchmarkMain với *testing.B để quản lý suite.
C. Dùng ExampleMain để khởi tạo tài nguyên trước test.
D. Dùng t.Parallel trong mọi hàm Test để có setup chung.
Đáp án đúng: A

17. Một bộ tài liệu muốn kiểm tra ví dụ hàm công khai bằng cách so kết quả in ra với giá trị mong đợi. Cách làm nào?
A. Viết BenchmarkX và comment Output để go test so sánh.
B. Viết FuzzX và comment Output để go test so sánh.
C. Viết TestMain và comment Output để gofmt so sánh.
D. Viết ExampleX và comment Output để go test kiểm tra.
Đáp án đúng: D

18. Một phép thử cập nhật shared map thất bại ngẫu nhiên dưới tải, nhưng unit test thông thường thường đạt. Công cụ nào giúp phát hiện race?
A. Chạy go test -short để bật detector trên mọi thread.
B. Chạy go test -cover để khóa tất cả truy cập map.
C. Chạy go test -race để tìm data race khi thực thi.
D. Chạy go test -benchmem để phát hiện ghi đồng thời.
Đáp án đúng: C

19. Một test dùng time.Sleep cố định để chờ worker xử lý xong, nên lúc quá tải thường thất bại. Hướng viết lại nào phù hợp?
A. Tăng sleep lên gấp mười để test luôn xác định.
B. Chạy test song song hơn để worker được lập lịch trước.
C. Chờ tín hiệu hoàn tất hoặc đồng bộ với timeout rõ ràng.
D. Tắt toàn bộ timeout để worker hoàn thành lúc nào cũng được.
Đáp án đúng: C

20. Nhóm muốn xem các dòng code được test thực thi, không chỉ biết bao nhiêu trường hợp đã đạt. Cách thu dữ liệu nào phù hợp?
A. Chạy go test -benchmem rồi xem báo cáo bằng go tool cover.
B. Chạy go mod graph rồi xem báo cáo bằng go tool cover.
C. Chạy gofmt -w rồi xem báo cáo bằng go tool cover.
D. Dùng -coverprofile và go tool cover xem vùng được test.
Đáp án đúng: D

21. CI cần phát hiện những mẫu mã đáng ngờ như định dạng gọi Printf không đúng mà compiler vẫn chấp nhận. Lệnh nào phù hợp?
A. Chạy go mod tidy để phân tích chuỗi định dạng trong code.
B. Chạy go vet ./... để tìm những mẫu mã đáng ngờ.
C. Chạy go work sync để kiểm tra format string của mã nguồn.
D. Chạy go mod verify để phát hiện lỗi dùng Printf.
Đáp án đúng: B

22. Một PR có nhiều tệp Go định dạng lệch chuẩn khiến diff khó duyệt và CI kiểm tra style thất bại. Công cụ nào thích hợp?
A. Dùng go vet để tự sắp xếp toàn bộ dấu cách trong file.
B. Dùng go mod tidy để tự sắp xếp câu lệnh trong function.
C. Dùng gofmt để thống nhất cách định dạng tệp Go.
D. Dùng go test -race để tự chuẩn hóa format của file.
Đáp án đúng: C

23. Nhóm bắt đầu fuzz parser dữ liệu người dùng và muốn Go thử nhiều đầu vào biến dị. Hình thức entrypoint nào?
A. Định nghĩa hàm TestParse nhận tham số *testing.B.
B. Định nghĩa hàm BenchParse nhận tham số *testing.T.
C. Định nghĩa hàm FuzzParse nhận tham số *testing.F.
D. Định nghĩa hàm MainParse nhận tham số *testing.F.
Đáp án đúng: C

24. Một fuzz target cần khởi tạo các input hợp lệ tiêu biểu trước khi engine biến dị dữ liệu. Cách làm nào đúng?
A. Dùng t.Log để thêm các seed vào corpus của fuzz engine.
B. Dùng b.ReportAllocs để bổ sung seed trong benchmark.
C. Dùng go mod init để thêm seed vào metadata của module.
D. Dùng f.Add đưa seed vào corpus ban đầu của fuzzer.
Đáp án đúng: D

25. Fuzzer tìm thấy đầu vào làm parser panic và lưu ca thất bại vào corpus kiểm thử. Nhóm nên làm gì để tránh hồi quy?
A. Xóa corpus lỗi để fuzzer tìm một input hoàn toàn mới.
B. Giữ input lỗi làm trường hợp kiểm thử và sửa parser.
C. Chỉ tăng số worker fuzz để che lỗi panic của parser.
D. Đổi tên fuzz target để không chạy input đã từng lỗi.
Đáp án đúng: B

26. Nhóm muốn dành một khoảng thời gian cố định để chạy fuzz campaign thay vì chỉ thực thi seed corpus. Lệnh nào phù hợp?
A. Chạy go test -fuzz=FuzzParse -fuzztime=30s.
B. Chạy go test -run=FuzzParse -fuzztime=30s.
C. Chạy go test -bench=FuzzParse -fuzztime=30s.
D. Chạy go test -race=FuzzParse -fuzztime=30s.
Đáp án đúng: A

27. Một thư viện muốn đo tốc độ Encode theo khung benchmark chuẩn của Go. Chữ ký hàm nào phù hợp?
A. Dùng BenchmarkEncode với tham số kiểu *testing.B.
B. Khai báo TestEncode với tham số *testing.B.
C. Khai báo FuzzEncode với tham số *testing.T.
D. Khai báo ExampleEncode với tham số *testing.F.
Đáp án đúng: A

28. Một benchmark encode chỉ chạy một lượt mỗi lần gọi và kết quả biến động lớn khi bộ thử hiệu chỉnh số vòng. Cách triển khai nào đúng?
A. Gọi thao tác đúng một lần rồi báo thời gian cho b.N.
B. Tăng b.N trực tiếp trong vòng lặp cho tới khi đủ lâu.
C. Lặp thao tác cần đo đúng theo b.N trong benchmark.
D. Dùng t.Parallel để Go tự lặp lại body benchmark.
Đáp án đúng: C

29. Nhóm so sánh hai bộ mã hóa và muốn xem thời gian cùng cấp phát trên từng thao tác. Cờ nào phù hợp?
A. Chạy go test -run=. -shuffle=on để hiện phân bổ.
B. Chạy go test -bench=. -benchmem để đo cấp phát.
C. Chạy go test -cover -count=1 để hiện phân bổ.
D. Chạy go test -race -short để hiện phân bổ.
Đáp án đúng: B

30. Benchmark tạo fixture rất lớn trước khi lặp Encode, khiến số đo đầu tiên tính cả giai đoạn chuẩn bị. Cách xử lý nào phù hợp?
A. Gọi b.ResetTimer ở cuối benchmark sau khi đo xong.
B. Đặt fixture trong vòng lặp để mọi lượt đều tính setup.
C. Chuẩn bị fixture rồi gọi b.ResetTimer trước vòng đo.
D. Dùng b.StopTimer sau vòng lặp để xóa thời gian chuẩn bị.
Đáp án đúng: C

31. Một benchmark tăng tốc độ nhưng vẫn cấp phát bất thường; nhóm muốn đo riêng nơi dùng CPU trong giai đoạn test. Cách làm nào phù hợp?
A. Chạy go test với -coverprofile để tạo profile CPU.
B. Chạy go test với -race để tạo profile CPU.
C. Chạy go test với -cpuprofile để tạo profile CPU.
D. Chạy go test với -shuffle để tạo profile CPU.
Đáp án đúng: C

32. Sau khi xóa một import và thêm dependency cho test, go.mod vẫn giữ yêu cầu cũ hoặc thiếu metadata. Bước nào phù hợp?
A. Chạy go mod verify để tự thay toàn bộ import trong mã.
B. Chạy go mod tidy để cập nhật go.mod và go.sum.
C. Chạy go work init để tự xóa dependency không dùng.
D. Chạy gofmt -w để sửa lại các phiên bản trong go.mod.
Đáp án đúng: B

33. Dự án cần nâng trực tiếp dependency example.org/lib lên một version được chỉ định. Lệnh nào phù hợp?
A. Dùng go mod init example.org/lib@v1.4.2 trong module.
B. Dùng go test example.org/lib@v1.4.2 để đổi yêu cầu.
C. Dùng go get example.org/lib@v1.4.2 trong module.
D. Dùng gofmt example.org/lib@v1.4.2 để đổi phiên bản.
Đáp án đúng: C

34. Hai dependency yêu cầu tối thiểu hai phiên bản khác nhau của cùng module, nhưng dự án Go không chọn bản mới nhất trên Internet. Nguyên tắc nào?
A. MVS chọn phiên bản tối thiểu đáp ứng graph yêu cầu.
B. MVS luôn lấy bản phát hành có ngày công bố gần nhất.
C. MVS luôn giữ phiên bản thấp nhất trong mọi go.mod của graph.
D. MVS tự nâng tất cả module lên phiên bản latest tại build.
Đáp án đúng: A

35. Một thành viên xóa go.sum vì nghĩ đây chỉ là file lock pin toàn bộ dependencies, rồi CI tải module khác hành vi. Vai trò phù hợp của go.sum?
A. Lưu checksum để xác minh nội dung module đã tải.
B. Khóa chính xác toàn bộ version đang chọn lúc build.
C. Chứa mã nguồn đã vendor của tất cả module phụ thuộc.
D. Chứa tên các package test được phép chạy trong CI.
Đáp án đúng: A

36. CI không tải được module nội bộ vì cố truy vấn proxy công khai và checksum database cho path riêng. Cấu hình nào cần xem?
A. Đặt GOARCH bằng tên host đang chứa repository.
B. Đặt GOCACHE trỏ trực tiếp tới đường dẫn module.
C. Đặt GOFMT bằng tên miền của kho Git nội bộ.
D. Đặt GOPRIVATE tương ứng với tiền tố module nội bộ.
Đáp án đúng: D

37. Nhóm muốn dùng bản fork tạm thời của dependency khi phát triển một main module mà chưa đổi mã import. Cách cấu hình nào đúng?
A. Dùng retract trong go.mod để ánh xạ module sang bản fork.
B. Dùng exclude trong go.mod để ánh xạ module sang bản fork.
C. Dùng replace trong go.mod để ánh xạ module sang bản fork.
D. Dùng toolchain trong go.mod để ánh xạ module sang bản fork.
Đáp án đúng: C

38. Hai module độc lập ở cùng máy cần được chỉnh cùng lúc mà không publish phiên bản phụ thuộc liên tục. Công cụ nào phù hợp?
A. Dùng go mod tidy để gộp hai module thành một package.
B. Dùng gofmt để gộp hai go.mod thành module chung.
C. Dùng go test -run để chỉ định module cùng workspace.
D. Dùng go work use để thêm các module vào workspace.
Đáp án đúng: D

39. Sau khi cập nhật dependency trong workspace, nhóm muốn đồng bộ các yêu cầu phù hợp trở lại go.mod của các module thành viên. Lệnh nào?
A. Dùng go work sync để đồng bộ phiên bản đã chọn.
B. Dùng go work init để xóa mọi version trong go.mod.
C. Dùng go mod verify để tự cập nhật toàn bộ go.mod.
D. Dùng go test -race để ghi lại dependency từ workspace.
Đáp án đúng: A

40. Thử nghiệm trong workspace chạy đạt vì một module local được ưu tiên, nhưng gói phát hành ngoài workspace lại lỗi. Cách kiểm chứng nào?
A. Chạy test với GOMAXPROCS=1 để tắt local workspace.
B. Chạy test với GOARCH=off để bỏ module phụ thuộc.
C. Chạy test với GOPATH=off để cưỡng bức dùng workspace.
D. Chạy test với GOWORK=off theo module graph phát hành.
Đáp án đúng: D

41. Một đội muốn lưu snapshot dependency source trong repository và build với bản đã vendor thay vì mạng. Quy trình nào phù hợp?
A. Chạy go mod tidy rồi build với -mod=latest.
B. Chạy go mod vendor rồi build với -mod=vendor.
C. Chạy go work init rồi build với -mod=remote.
D. Chạy go test -shuffle rồi build với -mod=cache.
Đáp án đúng: B

42. Thư viện nâng lên major version v2 nhưng các import của client vẫn dùng path không có /v2 và Go không tìm thấy API. Cần sửa gì?
A. Dùng hậu tố /v2 trong module path và import tương ứng.
B. Giữ nguyên module path và chỉ thêm nhãn tag v2.
C. Đổi tên package thành v2 trong mọi tệp mã nguồn.
D. Đổi tất cả go.sum thành định dạng của major v2.
Đáp án đúng: A

43. Một release module được phát hiện có lỗi nghiêm trọng và tác giả muốn Go cảnh báo người dùng không nên chọn version đó. Cơ chế nào?
A. Khai báo replace cho mọi module trên máy người dùng.
B. Khai báo retract cho version có lỗi trong go.mod.
C. Khai báo go work use để ẩn release với mọi client.
D. Khai báo toolchain để xóa tag trên máy chủ Git.
Đáp án đúng: B

44. Một package có mã dùng syscall chỉ hoạt động trên Linux, nhưng CI còn build cho Windows. Cách chọn file nào phù hợp?
A. Gắn //go:build linux vào file chỉ dành cho Linux.
B. Dùng comment //go:run linux để giới hạn file source.
C. Dùng tên package linux trong mọi file cross-platform.
D. Dùng go mod tidy để tự ẩn syscall khi build Windows.
Đáp án đúng: A

45. Nhóm muốn tạo binary Go cho linux/arm64 từ máy phát triển Windows và không dựa vào Cgo. Cấu hình nào phù hợp?
A. Đặt GOOS=arm64, GOARCH=linux và CGO_ENABLED=0.
B. Đặt GOPRIVATE=linux và GOWORK=arm64 khi build.
C. Đặt GOMODCACHE=arm64 và GOTOOLCHAIN=linux khi build.
D. Đặt GOOS=linux, GOARCH=arm64 và CGO_ENABLED=0.
Đáp án đúng: D

46. Một package dùng cgo liên kết thư viện C bên ngoài, nhưng pipeline đặt CGO_ENABLED=0 rồi vẫn muốn build cùng tính năng. Nhóm cần làm gì?
A. Giữ CGO_ENABLED=0 vì Go sẽ tự link C lúc chạy.
B. Bật cgo với đúng compiler và thư viện C trên target.
C. Đặt GO111MODULE=off để cgo tự hoạt động không cần C.
D. Đặt GOPROXY=direct để Go tự sinh ra thư viện C thiếu.
Đáp án đúng: B

47. Một artifact release chứa đường dẫn tuyệt đối của máy build, khiến hai build từ hai thư mục khác nhau khó tái lập. Tùy chọn nào giúp giảm thông tin đường dẫn?
A. Dùng go build -race để bỏ đường dẫn lúc build.
B. Dùng go build -cover để chuẩn hóa đường dẫn máy.
C. Dùng go build -trimpath khi tạo binary phát hành.
D. Dùng go build -shuffle để loại đường dẫn khỏi binary.
Đáp án đúng: C

48. Nhóm thêm go:generate vào source và kỳ vọng go test tự sinh mã trước mọi lần chạy, khiến test dùng file cũ. Cách sửa quy trình nào?
A. Chỉ gọi gofmt vì nó tự chạy mọi directive generate.
B. Gọi go generate rõ ràng trước bước build hoặc test.
C. Chỉ gọi go test -race vì nó kích hoạt generate.
D. Chỉ gọi go mod tidy để mã nguồn được tạo lại.
Đáp án đúng: B

49. Một bản thư viện chuẩn bị phát hành v1.5.0 nhưng không muốn tag vào một commit mà unit test chưa đạt. Luồng release nào phù hợp?
A. Gắn tag trước rồi đợi test xác minh commit sau.
B. Kiểm thử commit trước rồi gắn tag v1.5.0 lên chính commit.
C. Chỉ sửa số version trong go.sum là đủ để phát hành.
D. Đẩy nhánh không tag rồi Go sẽ tự đặt v1.5.0.
Đáp án đúng: B

50. Dự án phát hành Go nhiều kiến trúc, nhưng CI chỉ test trên một máy và dùng binary đó cho mọi hệ điều hành. Kế hoạch nào phù hợp?
A. Chỉ đổi phần mở rộng tệp để tạo artifact cho mọi target.
B. Dùng một binary GOOS=windows để chạy chung trên Linux.
C. Dùng matrix GOOS/GOARCH và xác minh binary từng target.
D. Chỉ chạy gofmt một lần để xác nhận mọi bản phát hành.
Đáp án đúng: C

51. Một module đã có source tải về trong module cache, nhưng nhóm muốn xác minh nội dung cache không bị thay so với checksum ghi nhận. Lệnh nào?
A. Dùng go mod tidy để tự kiểm toán mã độc của module.
B. Dùng go mod verify để kiểm tra byte trong module cache.
C. Dùng go mod graph để tự sửa checksum của module.
D. Dùng go work sync để đối chiếu byte trong module cache.
Đáp án đúng: B

52. Nhóm muốn xem danh sách phiên bản module đang được chọn từ đồ thị phụ thuộc mà không chỉnh go.mod. Cách nào đúng?
A. Dùng go list -m all để liệt kê các module trong build list.
B. Dùng go mod tidy để liệt kê các module mà không thay tệp.
C. Dùng go mod vendor để liệt kê các module mà không ghi.
D. Dùng go generate để liệt kê các phiên bản module.
Đáp án đúng: A