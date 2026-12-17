Một TextBlock không tự đặt DataContext nhưng cửa sổ cha gắn ViewModel; Binding mặc định tìm dữ liệu từ đâu?
A. Từ thuộc tính Tag của TextBlock đang hiển thị
B. Từ Resources của ứng dụng theo khóa trùng tên
C. Từ tên lớp ViewModel khai báo trong mã XAML
D. Từ DataContext kế thừa của phần tử cha
Đáp án đúng: D

Người dùng sửa TextBox.Text nhưng thuộc tính nguồn chưa đổi cho đến khi rời ô; mặc định do cơ chế nào?
A. Binding của TextBox.Text mặc định không ghi nguồn
B. UpdateSourceTrigger của Text thường là LostFocus
C. UpdateSourceTrigger của Text luôn là Explicit
D. Mode của TextBox.Text mặc định là OneTime
Đáp án đúng: B

Muốn ViewModel nhận từng ký tự người dùng nhập trong TextBox thay vì chờ mất focus, cần đặt gì?
A. Chọn UpdateSourceTrigger là PropertyChanged
B. Đặt TextBox.IsReadOnly thành false
C. Đặt UpdateSourceTrigger là LostFocus
D. Đặt Binding Mode thành OneTime trên TextBox
Đáp án đúng: A

Một label bind tới TotalAmount nhưng không cập nhật khi setter của ViewModel thay đổi giá trị; cần bổ sung gì?
A. Chuyển mọi setter sang Dispatcher.Invoke
B. Đổi label thành đối tượng ObservableCollection
C. Phát PropertyChanged khi thuộc tính nguồn đổi
D. Gọi UpdateLayout sau mọi lần gán giá trị nguồn
Đáp án đúng: C

Một danh sách ListBox cần tự phản ánh khi ViewModel thêm hoặc xóa dòng; nên dùng kiểu tập hợp nào?
A. IEnumerable chỉ đọc với phép duyệt một lần
B. ReadOnlyCollection không có tín hiệu thay đổi tập
C. ObservableCollection báo đổi khi thêm hay xóa item
D. List có Add nhưng không thông báo khi thay đổi tập
Đáp án đúng: C

Một Binding đặt trên TextBlock.Text muốn nhận dữ liệu từ ViewModel CLR property; điều kiện nào áp dụng cho đích binding?
A. Thuộc tính nguồn phải là DependencyProperty mọi lúc
B. Thuộc tính đích thường phải là DependencyProperty
C. Thuộc tính đích cần tự cài INotifyPropertyChanged
D. Thuộc tính nguồn bắt buộc là trường public trên VM
Đáp án đúng: B

Một TextBox cần lấy Width từ một Slider có x:Name là zoomSlider cùng XAML; cách binding nào đúng?
A. Đặt ElementName là zoomSlider cho nguồn binding
B. Dùng RelativeSource Self để đọc slider khác
C. Dùng Source tìm phần tử theo tên file XAML
D. Dùng Path trỏ đến kiểu Slider trong ViewModel
Đáp án đúng: A

Trong DataTemplate, nút cần đọc thuộc tính của ListBox cha thay vì của từng item; nên dùng gì?
A. Dùng Path mặc định trên item rồi truy tìm cha
B. Dùng RelativeSource Self tới item đang tạo nút
C. RelativeSource FindAncestor trỏ tới ListBox cha
D. Dùng ElementName trỏ tới mỗi phần tử dữ liệu
Đáp án đúng: C

Cần hiển thị từng Product bằng ảnh và hai dòng chữ trong ItemsControl; nên định nghĩa gì?
A. Style chỉ lưu state từng item từ cơ sở dữ liệu
B. ResourceDictionary tự sinh ảnh và tên của item
C. ControlTemplate thay đối tượng dữ liệu của mọi item
D. DataTemplate quy định cách trình bày từng dữ liệu
Đáp án đúng: D

Muốn thay cây hình ảnh bên trong Button nhưng vẫn giữ API Button và lệnh Click; nên dùng gì?
A. ValueConverter để dựng lại toàn bộ VisualTree
B. DataTemplate để thay dữ liệu nguồn của Button
C. ControlTemplate thay cấu trúc hiển thị Button
D. ItemTemplate để thay ControlTemplate của Button
Đáp án đúng: C

Một Button cần đổi Background khi IsMouseOver thành true, không đổi state ViewModel; chọn cách nào?
A. Storyboard chỉnh sửa trực tiếp model nghiệp vụ
B. DataContext Trigger dựa trên một lệnh ViewModel
C. Style Trigger dựa trên thuộc tính IsMouseOver
D. Converter thực hiện gọi Button.Click tự động
Đáp án đúng: C

Ứng dụng thay bộ màu theme bằng cách thay ResourceDictionary trong lúc chạy; kiểu tham chiếu nào phù hợp?
A. DynamicResource tra cứu lại resource khi thay đổi
B. x:Static cập nhật lại thành viên khi thay dictionary
C. StaticResource tự cập nhật mọi tham chiếu khi đổi theme
D. Binding OneTime tự dựng lại mọi resource đã tải
Đáp án đúng: A

Một Grid có cột thông tin chỉ rộng bằng nội dung và cột chiếm phần còn lại; nên đặt Width ra sao?
A. Hai cột đều cố định bằng kích thước pixel
B. Cột đầu sao, cột sau luôn bằng Auto
C. Hai cột đều Auto để tự chia đều không gian
D. Cột đầu Auto, cột sau dùng kích thước sao
Đáp án đúng: D

ListBox chứa 50.000 bản ghi bị chậm sau khi thay ItemsPanel bằng WrapPanel thường; nguyên nhân khả dĩ nào?
A. ObservableCollection bắt buộc render đồng thời
B. WrapPanel thường không có ảo hóa phần tử khi cuộn
C. WrapPanel luôn tự tạo ít phần tử hơn dạng stack
D. DataTemplate vô hiệu hóa khả năng cuộn của ListBox
Đáp án đúng: B

Một CheckBox.IsChecked cần điều khiển Visibility của một khung mà không đổi kiểu thuộc tính VM; nên dùng gì?
A. CollectionViewSource tự chuyển kiểu giá trị binding
B. IMultiValueConverter chỉ chuyển string thành bool
C. CommandParameter tự điều khiển thuộc tính Visibility
D. IValueConverter chuyển Boolean thành Visibility
Đáp án đúng: D

Khi Path của Binding sai khiến WPF không lấy được giá trị nguồn, thuộc tính nào cấp giá trị dự phòng?
A. FallbackValue khi Binding không giải được giá trị
B. TargetNullValue cho mọi lỗi không tìm được Path
C. UpdateSourceTrigger tự chọn giá trị dự phòng
D. StringFormat tự trả dữ liệu khi thiếu thuộc tính
Đáp án đúng: A

Binding đã tìm đúng thuộc tính nguồn nhưng giá trị thực sự là null; nên dùng thuộc tính nào thay thế?
A. Mode OneTime để đổi null thành chuỗi rỗng
B. TargetNullValue khi nguồn được resolve là null
C. FallbackValue chỉ để thay thế tất cả giá trị null
D. NotifyOnSourceUpdated để tạo giá trị null khác
Đáp án đúng: B

Một Form kiểm tra bất đồng bộ và một trường có thể có nhiều lỗi thay đổi trong lúc nhập; interface nào hợp lý?
A. IDataErrorInfo chỉ hỗ trợ Task từ nhiều nguồn
B. INotifyPropertyChanged tự trả danh sách lỗi nhập
C. INotifyDataErrorInfo báo nhiều lỗi động theo trường
D. ICommand.CanExecuteChanged lưu mọi validation error
Đáp án đúng: C

ObservableCollection thêm mục mới đã cập nhật UI, nhưng sửa tên của một mục cũ không đổi giao diện; cần gì ở kiểu mục?
A. Model phải kế thừa trực tiếp từ Window của WPF
B. ListBox tự gọi Refresh khi từng trường item đổi
C. Collection thay mọi item bằng mảng mới khi render
D. Item phát PropertyChanged khi thuộc tính Name đổi
Đáp án đúng: D

ListBox.SelectedItem phải phản ánh lựa chọn vào thuộc tính CurrentProduct trên ViewModel theo hai chiều; cần thiết lập gì?
A. Binding DisplayMemberPath với Mode TwoWay tới nguồn
B. Binding SelectedItem với Mode TwoWay tới nguồn
C. Binding SelectedValuePath với Mode OneWay tới nguồn
D. Binding ItemsSource với Mode OneTime tới nguồn
Đáp án đúng: B

Một Button gắn ICommand từ ViewModel; WPF dựa vào thành viên nào để quyết định nút có thể thực hiện?
A. CanExecute cho biết command có thể chạy khi bấm
B. PropertyChanged để luôn trả true cho command
C. CommandParameter để tự phát CanExecuteChanged
D. Execute để tính trước khả năng bấm command
Đáp án đúng: A

Một nút trong từng hàng cần chuyển đúng đối tượng Product vào lệnh DeleteProduct; cần binding gì?
A. CommandTarget nhận collection thay cho tham số lệnh
B. Button.Tag tự gọi Execute mà không có binding
C. CommandBinding tự gửi Product từ mọi hàng cùng lúc
D. CommandParameter truyền Product của hàng được chọn
Đáp án đúng: D

Một RelayCommand đổi khả năng thực thi sau khi IsBusy thay đổi nhưng nút vẫn giữ trạng thái cũ; cần báo gì?
A. Phát CanExecuteChanged để cập nhật khả năng bấm
B. Gọi Execute thêm lần nữa để cập nhật trạng thái
C. Thay đổi DataTemplate để buộc nút đánh giá lại
D. Phát CollectionChanged trên danh sách sản phẩm
Đáp án đúng: A

Nút Xóa bên trong DataTemplate có DataContext là item, nhưng command lại nằm trên ViewModel của ListBox; cần lấy nguồn nào?
A. DataContext mặc định của item trong template
B. DataContext của ListBox cha qua FindAncestor
C. DataContext của Button qua RelativeSource Self
D. DataContext từ ResourceDictionary của ứng dụng
Đáp án đúng: B

Code-behind của View gọi repository và xử lý nghiệp vụ trong Click, khiến test khó tách giao diện; hướng MVVM nào hợp lý?
A. Đưa truy vấn vào DataTemplate để bỏ code-behind
B. Giữ truy vấn trong Click và thêm nhiều UI event
C. Gọi repository trực tiếp từ ValueConverter của view
D. Chuyển logic nghiệp vụ vào command của ViewModel
Đáp án đúng: D

Khi unit test command lưu dữ liệu của ViewModel, làm sao kiểm tra không cần mở Window thật?
A. Thay repository bằng fake rồi kiểm state kết quả
B. Tạo DispatcherTimer để repository luôn thực thi
C. Gọi Window.ShowDialog để test logic qua giao diện
D. Dùng binding expression để thay toàn bộ repository
Đáp án đúng: A

Một lệnh SaveAsync đang chạy nhưng người dùng vẫn bấm Lưu liên tục gây request trùng; giải pháp nào phù hợp?
A. Gọi Thread.Sleep trên UI đến khi lưu hoàn tất
B. Để Click handler tạo Task.Run mới mỗi lần bấm
C. Quản lý IsBusy và CanExecute trong command
D. Đổi mọi tác vụ thành Dispatcher.Invoke đồng bộ
Đáp án đúng: C

Một ViewModel dùng thuộc tính IsLoading, Error và Data khi tải danh sách; cách nào giảm trạng thái giao diện mâu thuẫn?
A. Duy trì mọi cờ độc lập không kiểm thứ tự chuyển
B. Mô hình hóa các bước loading, success, error
C. Chỉ cập nhật Error trong code-behind của Window
D. Để UI tự đoán trạng thái từ số lượng hàng hiện có
Đáp án đúng: B

Một đối tượng UI WPF bị sửa trực tiếp từ Task.Run khiến lỗi luồng; nguyên tắc nào đúng?
A. DispatcherObject phải theo luồng đã tạo ra UI
B. Binding OneWay cho phép sửa UI ở thread tùy ý
C. Mọi đối tượng DependencyObject đều an toàn đa luồng
D. Task.Run tự động đổi các lệnh UI sang Dispatcher
Đáp án đúng: A

Trước khi cập nhật thuộc tính của một control từ callback có thể chạy nền, nên kiểm tra gì?
A. Dispatcher.HasShutdownFinished để xác định dữ liệu
B. SynchronizationContext.Current để ép mọi thread hợp lệ
C. Task.IsCompleted để xác định ownership của control
D. Dispatcher.CheckAccess kiểm tra quyền truy cập luồng
Đáp án đúng: D

Một tiến trình tính toán nền cần gửi giá trị về TextBlock mà không khóa worker; API nào phù hợp?
A. Dispatcher.Invoke để luôn chạy bất đồng bộ không chờ
B. Thread.Sleep để nhường lượt cập nhật cho UI
C. Dispatcher.InvokeAsync đưa cập nhật vào UI queue
D. Task.Wait để chuyển công việc sang UI dispatcher
Đáp án đúng: C

Ứng dụng xử lý ảnh CPU-bound hàng giây khiến UI không cuộn được; chiến lược nào phù hợp?
A. Thực hiện Thread.Sleep trên UI để tách xử lý
B. Đưa tính toán CPU vào Task.Run rồi await kết quả
C. Đặt toàn bộ tính toán vào Dispatcher.Invoke
D. Chỉ thêm async vào method nhưng chạy CPU trên UI
Đáp án đúng: B

Một màn hình tải danh sách qua HTTP bất đồng bộ và cần giữ giao diện phản hồi; cách nào hợp lý?
A. Dùng Task.Run bao ngoài mọi HTTP call là bắt buộc
B. Await I/O bất đồng bộ mà không block UI thread
C. Gọi Thread.Sleep cho đến khi request hoàn tất
D. Gọi GetAwaiter().GetResult() ngay trên UI
Đáp án đúng: B

Một sự kiện Click trên UI gọi Task.Result của tác vụ có continuation chờ UI context, dẫn đến treo; rủi ro nào chính?
A. DispatcherTimer tự phát hiện và giải phóng khóa
B. Await sẽ luôn chạy đồng bộ giống Task.Result
C. Blocking UI thread gây deadlock do context
D. Result tự động ưu tiên callback sang thread pool
Đáp án đúng: C

Một handler UI await Task mạng mà không dùng ConfigureAwait(false); continuation thông thường chạy ở đâu?
A. Luôn trở về thread pool bất kể nơi gọi ban đầu
B. Không bao giờ được thực thi nếu form đang hiển thị
C. Trở về UI synchronization context đã capture
D. Luôn tạo Dispatcher mới độc lập với cửa sổ gốc
Đáp án đúng: C

Một thư viện dùng ConfigureAwait(false) khi await, sau đó muốn sửa trực tiếp TextBox của WPF; điều cần lưu ý gì?
A. TextBox tự tạo bản sao để nhận sửa từ background
B. Không mặc định continuation còn ở UI thread sau await
C. Dispatcher.CheckAccess luôn trả true trong thư viện
D. ConfigureAwait(false) luôn bảo đảm trở lại UI thread
Đáp án đúng: B

Một đồng hồ hiển thị thời gian mỗi giây bằng DispatcherTimer; Tick handler chạy ở đâu?
A. Trên worker với quyền sửa control không hạn chế
B. Trong luồng nền tạo bởi mỗi lần đồng hồ Tick
C. Trong hàng đợi của Dispatcher gắn với UI thread
D. Trong thread pool riêng không liên quan giao diện
Đáp án đúng: C

Một System.Threading.Timer cập nhật dữ liệu rồi muốn đổi Label.Content; nên làm gì?
A. Marshal thao tác sửa Label qua Dispatcher của UI
B. Đổi Label.Content trực tiếp vì timer là UI event
C. Dùng await Task.Delay để tự vào luồng WPF
D. Dùng PropertyChanged để cho phép sửa Label mọi luồng
Đáp án đúng: A

ObservableCollection gắn ItemsSource bị thêm phần tử từ một worker thread và phát lỗi; cách xử lý thường dùng nào?
A. Bọc collection bằng List rồi sửa trực tiếp trên worker
B. Thay ObservableCollection bằng ArrayList đa luồng
C. Đặt Binding Mode OneTime để bỏ yêu cầu đồng bộ
D. Điều phối thao tác sửa collection về UI Dispatcher
Đáp án đúng: D

Cửa sổ đóng khi đang tải tệp lớn bằng HttpClient; cách tổ chức hủy nào phù hợp?
A. Dùng Dispatcher.Invoke để tự hủy kết nối ngoài
B. Gọi Abort của Thread đang thực hiện tải I/O
C. Đóng Window để mọi HTTP tự bị hủy tức thì
D. Lưu CancellationTokenSource để Cancel khi đóng
Đáp án đúng: D

Khi gọi CancellationTokenSource.Cancel(), điều gì đúng về tác vụ đang chạy?
A. Hệ điều hành luôn cưỡng bức dừng mọi đoạn mã ngay
B. Cancel bảo đảm Task hoàn thành thành công ngay lập tức
C. Tác vụ hợp tác hủy bằng cách quan sát token
D. Cancel tự xóa dữ liệu đã ghi vào database
Đáp án đúng: C

Người dùng nhập query mới khi request tìm kiếm cũ chưa xong; cách tránh hiển thị kết quả cũ nào phù hợp?
A. Đợi mọi lượt xong rồi hiển thị theo thứ tự gọi
B. Hủy lượt cũ và đối chiếu mã lượt khi cập nhật UI
C. Chỉ dùng Dispatcher.Invoke để buộc request mới hơn
D. Giảm thời gian debounce mà không kiểm response
Đáp án đúng: B

Worker tải tệp muốn báo tiến độ theo phần trăm tới ViewModel được tạo trên UI thread; nên dùng gì?
A. Task.Run trả trực tiếp TextBlock vào ViewModel
B. DispatcherTimer tạo trên worker để sửa UI tự do
C. CancellationToken tự phát phần trăm hoàn thành
D. Progress<T> tạo trên UI context để chuyển callback
Đáp án đúng: D

Một lệnh bất đồng bộ ném exception sau await, nhưng UI cần hiển thị lỗi không làm sập ứng dụng; cách nào phù hợp?
A. Bắt exception chỉ trước khi tạo Task bất đồng bộ
B. Await trong try/catch tại handler xử lý lệnh
C. Đưa exception vào PropertyChanged của TextBox
D. Gọi Task.Run rồi bỏ qua Task không giữ reference
Đáp án đúng: B

Một nút Hủy cần dừng phép xử lý có nhiều bước await, nhưng nút chỉ vô hiệu hóa SaveCommand; cần đổi gì?
A. Nút Hủy gọi Cancel trên CTS đã truyền qua các bước
B. Nút Hủy gọi Dispatcher.DisableProcessing cho tác vụ
C. Nút Hủy gỡ DataContext khỏi Window để dừng I/O
D. Nút Hủy gọi CanExecuteChanged để dừng mọi Task
Đáp án đúng: A

Một ViewModel đăng ký event trên singleton service và Window đóng nhưng ViewModel vẫn không được thu hồi; nên xem xét gì?
A. Chuyển event thành DependencyProperty trên service
B. Chỉ đổi Window.Visibility thành Collapsed khi đóng
C. Giữ singleton event để tránh phát sinh đối tượng mới
D. Hủy đăng ký hoặc dùng WeakEventManager khi phù hợp
Đáp án đúng: D

Một màn hình 10.000 dòng đang dùng ListBox ảo hóa nhưng dữ liệu mỗi hàng tạo object nặng; bước đo nào hợp lý?
A. Profile chi phí tạo item và render DataTemplate
B. Gọi UpdateLayout sau mỗi dòng để tránh đo chậm
C. Tắt virtualization để giảm số sự kiện cuộn
D. Dùng Dispatcher.Invoke cho mỗi item để tăng tốc
Đáp án đúng: A

ViewModel cần lọc sản phẩm theo từ khóa mà không xóa phần tử khỏi ObservableCollection gốc; nên dùng cơ chế nào?
A. Dùng ICollectionView.Filter trên collection view
B. Gọi ObservableCollection.Clear rồi tải lại dữ liệu
C. Đổi DataTemplate thành ControlTemplate cho item
D. Đặt Binding Mode OneTime trên ItemsSource
Đáp án đúng: A
