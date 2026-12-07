# Đưa giá trị thuần vào ngữ cảnh bằng `pure`

Trong **Functional Programming**, ta thường có một giá trị thông thường, chẳng hạn số `5`, chuỗi `"An"` hoặc hàm cộng. Nhưng nhiều phép tính không chỉ làm việc với giá trị đơn lẻ: kết quả có thể **vắng mặt** (`Maybe`), **thất bại** (`Either`), chứa **nhiều khả năng** (danh sách), hoặc là kết quả của một **hành động I/O**. Làm sao đưa một giá trị thông thường vào cùng kiểu ngữ cảnh để kết hợp với những phép tính đó?

**`pure` là thao tác đưa một giá trị vào một ngữ cảnh Applicative mà không tự bổ sung hiệu ứng của ngữ cảnh ấy.** Ví dụ trong Haskell:

~~~haskell
pure 5 :: Maybe Int
-- Just 5

pure 5 :: [Int]
-- [5]

pure 5 :: Either String Int
-- Right 5
~~~

Cùng một lời gọi `pure 5`, **kiểu kết quả** quyết định cách diễn giải: giá trị có mặt, một khả năng trong danh sách, hoặc một phép tính thành công. Đây không chỉ là tiện ích tạo đối tượng. `pure` đóng vai trò nền tảng trong **Applicative**, cho phép áp dụng hàm thuần lên các giá trị đã ở trong ngữ cảnh và tuân theo các luật đại số nhất quán.

Bài thuộc chương **Applicative** của module **FUNCTIONAL_PROGRAMMING**. Bạn sẽ học cách đọc kiểu của `pure`, hiểu các ví dụ thực tế, tránh lẫn `pure` với tính thuần của hàm và đánh giá những giới hạn của phép hợp thành khi có tác dụng phụ.

## 1. Vấn đề: giá trị thuần và giá trị trong ngữ cảnh

Xét một hàm thuần tính giá sau thuế:

~~~haskell
addTax :: Int -> Int -> Int
addTax percent amount =
  amount + (amount * percent) `div` 100

addTax 10 200
-- 220
~~~

Hàm nhận hai số `Int`, trả số `Int`. Nó không đọc tệp, truy vấn cơ sở dữ liệu hay sửa trạng thái bên ngoài. Bây giờ giả sử giá tiền được lấy từ dữ liệu đầu vào và **có thể không hợp lệ**:

~~~haskell
price :: Maybe Int
price = Just 200
~~~

Ta không thể truyền trực tiếp `price` vào vị trí yêu cầu `Int` vì `Maybe Int` và `Int` là hai kiểu khác nhau. Một hướng là áp dụng hàm lên giá trị *bên trong* ngữ cảnh:

~~~haskell
fmap (addTax 10) price
-- Just 220
~~~

Nhưng nếu muốn **đưa chính hàm `addTax 10` vào ngữ cảnh `Maybe`** trước, ta dùng `pure`:

~~~haskell
pure (addTax 10) :: Maybe (Int -> Int)
-- Just <hàm>  (biểu diễn khái niệm; không in trực tiếp hàm)

(pure (addTax 10) <*> price) :: Maybe Int
-- Just 220
~~~

`pure` tạo một **hàm nằm trong ngữ cảnh**; toán tử `<*>` áp dụng hàm ấy cho giá trị nằm trong cùng loại ngữ cảnh. Từ hai thao tác cơ bản này, ta có thể kết hợp cả chuỗi phép tính mà vẫn biểu diễn khả năng thất bại, nhập xuất hoặc các ngữ cảnh khác một cách tường minh.

## 2. Đọc chữ ký kiểu của `pure`

Trong Haskell:

~~~haskell
pure :: Applicative f => a -> f a
~~~

Có thể đọc lần lượt:

| Thành phần | Ý nghĩa |
| --- | --- |
| `a` | Kiểu giá trị thông thường, như `Int`, `String` hoặc kiểu hàm |
| `f` | Cấu trúc kiểu/ngữ cảnh như `Maybe`, `[]`, `Either String`, `IO` |
| `f a` | Giá trị kiểu `a` đã được đặt trong ngữ cảnh `f` |
| `Applicative f =>` | `f` phải cung cấp một cách triển khai Applicative tuân theo các luật của cấu trúc này |

Điểm quan trọng: **`f` ở đây không phải một hàm xử lý dữ liệu**. Nó là một **type constructor** nhận một kiểu giá trị rồi tạo thành kiểu mới. Ví dụ:

~~~text
f = Maybe            thì f a = Maybe a
f = []               thì f a = [a]
f = Either String    thì f a = Either String a
f = IO               thì f a = IO a
~~~

Đối với `Either`, phải cố định kiểu nhánh lỗi trước: `Either String` nhận kiểu thành công `a` để tạo ra `Either String a`. Haskell suy luận `f` từ ngữ cảnh xung quanh hoặc chú thích kiểu.

~~~haskell
integerMaybe :: Maybe Int
integerMaybe = pure 42

integerEither :: Either String Int
integerEither = pure 42

integerList :: [Int]
integerList = pure 42
~~~

Trong lời gọi `pure 42` đứng một mình, nếu không có đủ ràng buộc kiểu, trình biên dịch **không thể đoán duy nhất ngữ cảnh mong muốn**. Vì vậy, khi học hoặc thử bằng GHCi, hãy ghi chú kiểu cụ thể.

## 3. `pure` nằm ở đâu trong Applicative?

Trong Haskell hiện đại, lớp `Applicative` có hai thao tác cốt lõi:

~~~haskell
class Functor f => Applicative f where
  pure  :: a -> f a
  (<*>) :: f (a -> b) -> f a -> f b
~~~

Đây là phần giao diện cốt lõi được giản lược để dễ học; thư viện còn cung cấp một số phương thức và mặc định liên quan.

- **`pure`** nhận một giá trị/hàm thông thường rồi đưa vào ngữ cảnh `f`.
- **`<*>`** nhận **một hàm trong ngữ cảnh `f`** và **một đối số trong cùng ngữ cảnh `f`**, rồi tạo ra kết quả cũng trong ngữ cảnh đó.
- **`fmap`** của `Functor` nhận hàm thông thường `a -> b`, biến đổi giá trị `f a` thành `f b`.

Sơ đồ kiểu:

~~~text
                        pure
              a -----------------> f a

                       pure
         (a -> b) ----------------> f (a -> b)
                                     |
                                     |  <*>  f a
                                     v
                                    f b
~~~

Ví dụ:

~~~haskell
pure (+1) :: Maybe (Int -> Int)
-- Just <hàm>

pure (+1) <*> Just 2
-- Just 3

pure (+1) <*> Nothing
-- Nothing
~~~

Vì `(+1)` là hàm thuần, `pure (+1)` tạo một hàm được đặt trong `Maybe`. Khi áp dụng bằng `<*>`, kết quả có mặt nếu đối số có mặt; nếu đối số là `Nothing`, kết quả cũng là `Nothing`.

**`pure` không tự kiểm tra thành công hay thất bại**. Nó cung cấp **điểm khởi đầu không thêm lỗi/hiệu ứng** cho việc áp dụng hàm trong ngữ cảnh.

## 4. Trong `Maybe`, `pure` biểu diễn một giá trị chắc chắn hiện diện

`Maybe a` mô hình hóa phép tính có thể cho `Just value` hoặc không có kết quả (`Nothing`). Quy tắc:

~~~haskell
pure x = Just x       -- riêng cho Applicative Maybe
~~~

Ví dụ:

~~~haskell
pure "An" :: Maybe String
-- Just "An"

pure 0 :: Maybe Int
-- Just 0

pure True :: Maybe Bool
-- Just True
~~~

Điểm cần phân biệt:

~~~haskell
Nothing :: Maybe Int
-- Không có giá trị Int

pure 0 :: Maybe Int
-- Just 0: có giá trị Int bằng 0

pure Nothing :: Maybe (Maybe Int)
-- Just Nothing: có một giá trị Maybe Int, và giá trị bên trong là Nothing
~~~

`pure Nothing` **không đồng nhất với** `Nothing`. Biểu thức đầu có **hai lớp ngữ cảnh**, lớp ngoài báo rằng một giá trị `Maybe Int` đã được đưa vào thành công.

### 4.1. Áp dụng hàm hai tham số

~~~haskell
total :: Int -> Int -> Int
total price shipping = price + shipping

result :: Maybe Int
result = pure total <*> Just 200 <*> Just 30
-- Just 230
~~~

Các bước theo kiểu:

~~~text
pure total
  :: Maybe (Int -> Int -> Int)

pure total <*> Just 200
  :: Maybe (Int -> Int)

pure total <*> Just 200 <*> Just 30
  :: Maybe Int
~~~

Nhờ **currying**, sau lần `<*>` thứ nhất, ta có một hàm đang chờ tham số tiếp theo. Nếu một đối số là `Nothing`:

~~~haskell
pure total <*> Just 200 <*> Nothing
-- Nothing
~~~

Đây là cách **kết hợp các đầu vào tùy chọn** mà không phải viết thủ công những nhánh `case` lồng nhau.

## 5. Ví dụ thực tế: tạo dữ liệu khi các trường đều hợp lệ

Giả sử hệ thống nhận tên và số đêm lưu trú từ biểu mẫu. Dữ liệu có thể bị thiếu hoặc không đúng định dạng. Ta muốn **tách logic kiểm tra thuần** khỏi thao tác tạo bản ghi.

~~~haskell
import Text.Read (readMaybe)

data Booking = Booking
  { guestName :: String
  , nights    :: Int
  } deriving (Eq, Show)

nonEmpty :: String -> Maybe String
nonEmpty input =
  if null input then Nothing else Just input

positiveInt :: String -> Maybe Int
positiveInt input =
  case readMaybe input of
    Just n | n > 0 -> Just n
    _              -> Nothing

makeBooking :: String -> String -> Maybe Booking
makeBooking guestInput nightsInput =
  pure Booking
    <*> nonEmpty guestInput
    <*> positiveInt nightsInput
~~~

Sử dụng:

~~~haskell
makeBooking "Lan" "3"
-- Just (Booking {guestName = "Lan", nights = 3})

makeBooking "" "3"
-- Nothing

makeBooking "Lan" "-2"
-- Nothing
~~~

`Booking` là **data constructor** có kiểu tương đương `String -> Int -> Booking`. `pure Booking` đưa constructor ấy vào `Maybe`, rồi `<*>` lần lượt đưa các trường đã kiểm tra vào.

Ta cũng có thể viết gọn bằng `fmap`:

~~~haskell
makeBooking guestInput nightsInput =
  Booking <$> nonEmpty guestInput <*> positiveInt nightsInput
~~~

Hai cách viết cho cùng kết quả trong `Maybe`, bởi có luật:

~~~haskell
pure f <*> value == fmap f value
~~~

Điểm đáng học là **`pure` cung cấp hàm xây dựng ban đầu**, còn `<*>` diễn đạt cách hợp thành các giá trị có thể thất bại. `Maybe` chỉ cho biết có/không có kết quả; nếu cần **thông báo lỗi chi tiết** hoặc **tích lũy đồng thời nhiều lỗi**, cần chọn kiểu và phép hợp thành phù hợp hơn.

## 6. Trong `Either`, `pure` tạo nhánh thành công

`Either e a` thường dùng để giữ nguyên **lỗi `e`** hoặc **giá trị thành công `a`**. Khi `f = Either String`:

~~~haskell
pure 42 :: Either String Int
-- Right 42

pure "OK" :: Either String String
-- Right "OK"
~~~

**`pure` của `Either e` dùng `Right`**, bởi đây là giá trị có mặt trong ngữ cảnh thành công; nó không tự tạo một lỗi.

~~~haskell
sumEither :: Either String Int
sumEither = pure (+) <*> Right 10 <*> Right 20
-- Right 30

failed :: Either String Int
failed = pure (+) <*> Left "gia khong hop le" <*> Right 20
-- Left "gia khong hop le"
~~~

Nếu có lỗi, Applicative chuẩn của `Either` **dừng ở lỗi phù hợp theo cấu trúc áp dụng**, chứ không tự gom tất cả lỗi vào một danh sách. Muốn **tích lũy lỗi**, một số thư viện cung cấp kiểu kiểm tra hợp lệ riêng (thường gọi là `Validation`) với Applicative kết hợp lỗi thông qua một cấu trúc gộp.

Một bẫy về **ngữ cảnh lồng nhau**:

~~~haskell
pure (Left "bad" :: Either String Int)
  :: Either String (Either String Int)
-- Right (Left "bad")
~~~

`pure` **không nhìn vào nội dung `Left` để tự biến nó thành lỗi của lớp ngoài**. Nó chỉ đưa **toàn bộ giá trị `Left "bad"`** vào nhánh thành công `Right` của `Either` bên ngoài.

## 7. Trong danh sách, `pure` tạo một khả năng duy nhất

Applicative cho danh sách `[]` mô hình hóa việc kết hợp **nhiều khả năng kết quả**:

~~~haskell
pure 5 :: [Int]
-- [5]

pure "hi" :: [String]
-- ["hi"]
~~~

Đây là **danh sách một phần tử**, không phải danh sách vô hạn. Ví dụ:

~~~haskell
[(+1), (*2)] <*> [10,20]
-- [11,21,20,40]
~~~

Applicative của danh sách thông thường áp dụng **mỗi hàm cho mọi giá trị** (theo thứ tự hàm rồi đến giá trị), tạo ra các kết hợp khả dĩ:

~~~text
(+1) với 10, 20  -> 11, 21
(*2) với 10, 20  -> 20, 40
Kết quả          -> [11,21,20,40]
~~~

Khi đưa hàm thuần vào danh sách bằng `pure`, ta chỉ có **một hàm**, nên:

~~~haskell
pure (+1) <*> [10,20]
-- [11,21]
~~~

Nếu đưa **một danh sách làm giá trị**, ngữ cảnh sẽ thêm một lớp:

~~~haskell
pure [1,2] :: [[Int]]
-- [[1,2]]
~~~

Đừng nhầm `pure [1,2]` với `[1,2]`: một bên là **danh sách chứa một danh sách**, bên kia là danh sách chứa hai số.

## 8. Trong `ZipList`, `pure` có thể biểu diễn một dãy lặp vô hạn

Điểm thú vị là cùng cấu trúc dữ liệu gần giống danh sách, **quy tắc Applicative có thể khác**. `ZipList` trong `Control.Applicative` kết hợp các phần tử **theo cùng vị trí**, khác với kiểu kết hợp mọi cặp của danh sách thông thường.

~~~haskell
import Control.Applicative (ZipList(..))

getZipList (ZipList [(+1), (*2)] <*> ZipList [10,20])
-- [11,40]
~~~

Vậy `pure` phải hoạt động thế nào để luật **`pure id <*> v = v`** đúng với một danh sách có bất kỳ số lượng phần tử nào?

Nếu `pure id` chỉ chứa **một** hàm `id`, phép zip sẽ chỉ sinh được tối đa **một** giá trị, làm mất các phần tử còn lại. Vì thế, `pure x` của `ZipList` dùng một **dãy lặp giá trị x**:

~~~haskell
take 4 (getZipList (pure 7 :: ZipList Int))
-- [7,7,7,7]

getZipList (pure (+1) <*> ZipList [10,20,30])
-- [11,21,31]
~~~

Dãy lặp này **có thể vô hạn dưới ngữ nghĩa lazy của Haskell**. Không cần tạo toàn bộ dãy để lấy ba kết quả. Đây là ví dụ rõ rằng **`pure` không đơn giản là gọi một constructor cố định**; ý nghĩa triển khai phụ thuộc cấu trúc Applicative và các luật nó phải thỏa.

| Ngữ cảnh | `pure 7` có ý nghĩa gì? |
| --- | --- |
| `Maybe Int` | `Just 7`: giá trị có mặt |
| `Either String Int` | `Right 7`: thành công |
| `[Int]` | `[7]`: một khả năng |
| `ZipList Int` | Dãy giá trị 7 được lặp để áp dụng theo vị trí |

## 9. Trong `IO`, `pure` tạo hành động trả giá trị mà không tự làm I/O

`IO a` là kiểu của một **hành động I/O** có thể tạo ra giá trị kiểu `a` khi được thực thi. Với `IO`:

~~~haskell
pure "xin chao" :: IO String
~~~

Biểu thức này là một **hành động trả chuỗi**, bản thân nó **không đọc tệp, in màn hình hay gọi API**.

~~~haskell
main :: IO ()
main = do
  message <- pure "Xin chao"
  putStrLn message
~~~

Ở đây, **`putStrLn` mới là hành động tạo hiệu ứng in ra màn hình**. `pure` chỉ đặt giá trị chuỗi vào cấu trúc chương trình `IO`.

### 9.1. `pure` không thực thi hành động I/O được đặt bên trong

Đây là ví dụ rất dễ nhầm:

~~~haskell
outer :: IO (IO ())
outer = pure (putStrLn "Hello")
~~~

`outer` là hành động `IO` mà khi chạy sẽ **trả về một hành động `IO ()` khác**. Chỉ chạy lớp ngoài chưa thực thi hành động in bên trong.

~~~haskell
main :: IO ()
main = do
  inner <- outer
  inner
~~~

Đoạn `main` mới in `"Hello"` vì **`inner` được thực thi**. `pure` không có phép màu "tẩy sạch" tác dụng phụ của một hành động, cũng không tự chạy hành động được bọc.

Ở các ngôn ngữ đa phong cách, việc bọc giá trị vào `Promise`, `Task`, `Result` hay `Option` có thể dùng tên `of`, `unit`, `succeed`, `resolve` hoặc `pure` tùy thư viện. **Không nên đồng nhất chúng chỉ dựa vào tên**: `Promise.resolve` của JavaScript có cơ chế hấp thụ promise/thenable đặc thù và Promise bắt đầu lịch thực thi theo quy tắc riêng. Muốn khẳng định một API là triển khai `pure` hợp lệ, phải xét ngữ nghĩa và luật Applicative cụ thể.

## 10. Ngữ cảnh hàm: `pure` không nhất thiết tạo container hiển thị được

Ngoài `Maybe`, danh sách và `IO`, **hàm nhận cùng một kiểu đầu vào** cũng có thể tạo thành Applicative. Với ngữ cảnh hàm `(->) r`, giá trị:

~~~haskell
pure 42 :: Int -> Int
~~~

chính là **một hàm hằng**, luôn trả `42` và không sử dụng đối số:

~~~haskell
answer :: Int -> Int
answer = pure 42

answer 99
-- 42

answer (-7)
-- 42
~~~

Ý tưởng là: khi ngữ cảnh đại diện cho **các phép tính phụ thuộc một môi trường `r`**, đưa giá trị thuần vào ngữ cảnh nghĩa là **tạo phép tính không phụ thuộc môi trường**.

Mô hình này gần với cách đọc **Reader** trong FP: các hàm khác có thể sử dụng môi trường, còn `pure x` luôn trả `x`. Một lần nữa, không thể giải thích `pure` chỉ bằng câu "bọc trong `Just`"; nó phụ thuộc cách ngữ cảnh được định nghĩa.

## 11. Các luật Applicative làm rõ vai trò của `pure`

`pure` và `<*>` không được triển khai tùy tiện. Một Applicative đúng nghĩa cần tuân theo các **luật đại số**. Các luật dưới đây áp dụng trong mô hình ngữ nghĩa thích hợp cho một Applicative hợp lệ:

| Luật | Biểu thức | Ý nghĩa |
| --- | --- | --- |
| **Identity** | `pure id <*> v = v` | Đưa hàm đồng nhất vào ngữ cảnh rồi áp dụng không đổi kết quả |
| **Homomorphism** | `pure f <*> pure x = pure (f x)` | Tính trên giá trị thuần rồi đưa vào ngữ cảnh tương đương với áp dụng sau khi đưa cả hai vào |
| **Interchange** | `u <*> pure y = pure ($ y) <*> u` | Có thể biểu diễn việc áp dụng một giá trị thuần từ phía còn lại |
| **Composition** | `pure (.) <*> u <*> v <*> w = u <*> (v <*> w)` | Cách hợp thành các hàm trong ngữ cảnh phải nhất quán |

Trong bảng, `v`, `u`, `w` là những giá trị đã ở ngữ cảnh thích hợp; `f`, `x`, `y` là hàm hoặc giá trị thông thường. Ký hiệu `($ y)` trong Haskell là hàm nhận một hàm `g` rồi trả `g y`.

### 11.1. Luật Homomorphism trực tiếp liên quan tới `pure`

~~~haskell
pure (+3) <*> pure 5 :: Maybe Int
-- Just 8

pure ((+3) 5) :: Maybe Int
-- Just 8
~~~

Điều luật phát biểu: **nếu cả hàm và đối số đều xuất phát từ giá trị thuần**, việc áp dụng chúng trong ngữ cảnh tương đương với tính trước rồi đưa kết quả vào ngữ cảnh.

~~~text
Hướng 1: pure f   <*>   pure x
                      |
                      v
                    f a

Hướng 2:      f x  -- tính trên giá trị thuần
                  |
                 pure
                  |
                  v
                 f a
~~~

Lưu ý ký hiệu `f a` trong sơ đồ ở đây chỉ **kiểu kết quả đã ở ngữ cảnh**, còn chữ `f` được dùng làm hàm thông thường trong biểu thức `pure f`; khi đọc mã Haskell, hãy dựa vào chữ ký kiểu để phân biệt hai vai trò tên này.

### 11.2. Identity giải thích việc chọn triển khai cho từng ngữ cảnh

Với `Maybe`:

~~~haskell
pure id <*> Just 10
-- Just 10
~~~

Với `ZipList`, `pure id` phải cung cấp hàm `id` cho **mọi vị trí** để phép zip không cắt mất kết quả. Chính các **luật** giúp ta hiểu vì sao triển khai `pure` trên các ngữ cảnh khác nhau lại khác nhau.

**Không có luật nào yêu cầu mọi Applicative đều cho phép chạy hiệu ứng song song hoặc hoán đổi thứ tự hiệu ứng.** Luật composition chỉ nói về tính nhất quán của cấu trúc áp dụng. Muốn hoán đổi hiệu ứng, cần thêm giả thiết về tính độc lập và cách quan sát của ngữ cảnh.

## 12. Phân biệt `pure`, `fmap`, `<*>`, `liftA2` và `>>=`

Các thao tác này liên quan chặt chẽ nhưng giải quyết những việc khác nhau:

| Thao tác | Kiểu khái niệm | Dùng khi |
| --- | --- | --- |
| **`pure`** | `a -> f a` | Có giá trị thường, muốn đưa vào Applicative |
| **`fmap`** | `(a -> b) -> f a -> f b` | Có hàm thường, muốn biến đổi giá trị đã ở ngữ cảnh |
| **`<*>`** | `f (a -> b) -> f a -> f b` | Hàm và đối số đều ở cùng ngữ cảnh |
| **`liftA2`** | `(a -> b -> c) -> f a -> f b -> f c` | Áp dụng hàm hai tham số lên hai giá trị trong ngữ cảnh |
| **`>>=`** | `m a -> (a -> m b) -> m b` | Bước tiếp theo phụ thuộc vào **giá trị đã nhận** từ phép tính trước, trong ngữ cảnh Monad |

Ví dụ tương đương trong `Maybe`:

~~~haskell
fmap (+1) (Just 2)
-- Just 3

pure (+1) <*> Just 2
-- Just 3

pure (+) <*> Just 2 <*> Just 5
-- Just 7

liftA2 (+) (Just 2) (Just 5)
-- Just 7
~~~

Để dùng `liftA2`, có thể nhập:

~~~haskell
import Control.Applicative (liftA2)
~~~

Hai biểu thức `fmap f x` và `pure f <*> x` là tương đương với Applicative hợp lệ. Vì vậy, ở vị trí **hàm đầu tiên** của một pipeline, nhiều người chọn viết **`Constructor <$> x <*> y`** thay cho **`pure Constructor <*> x <*> y`** vì gọn hơn. Cách viết thứ hai thường giúp người học nhìn thấy rõ vai trò của `pure`.

### 12.1. Vì sao Applicative khác Monad?

Với Applicative, **cấu trúc các phép tính cần kết hợp đã được xác định**, dù mỗi phép tính vẫn có thể sinh tác dụng phụ theo ngữ nghĩa của ngữ cảnh. Giá trị của bước trước được truyền cho **hàm thuần** trong ngữ cảnh, chứ không trực tiếp dùng để chọn **một cấu trúc hiệu ứng mới**.

Với Monad, hàm bên phải của `>>=` có thể dựa trên giá trị vừa nhận để **quyết định phép tính tiếp theo**:

~~~haskell
import Text.Read (readMaybe)

chooseShipping :: Int -> Maybe String
chooseShipping weight
  | weight <= 0 = Nothing
  | weight > 20 = Just "freight"
  | otherwise   = Just "standard"

shippingFor :: String -> Maybe String
shippingFor input =
  (readMaybe input :: Maybe Int) >>= chooseShipping
~~~

Ở đây, sau khi đọc được số cân nặng, `chooseShipping` quyết định giá trị ngữ cảnh tiếp theo. Với `Maybe`, cùng kết quả này cũng có thể được biểu diễn bằng `fmap` rồi xử lý một lớp ngữ cảnh lồng nhau; điểm phân biệt **tổng quát** là Monad cung cấp `>>=` để hợp thành những bước **trả ngữ cảnh** theo giá trị.

Một ví dụ biểu thị rõ việc chọn **hành động I/O** dựa trên giá trị:

~~~haskell
loadConfig :: IO String
loadConfig = do
  mode <- getLine
  if mode == "prod"
    then readFile "production.conf"
    else readFile "development.conf"
~~~

Hành động đọc tệp được chọn **sau khi biết** `mode`. `pure` chỉ đưa một giá trị vào `IO`; nó không thay thế việc điều phối các bước có phụ thuộc như trên. Trong một pipeline thực tế, có thể dùng cả Applicative và Monad ở các vị trí thích hợp.

## 13. `pure` trong ngôn ngữ đa phong cách

Haskell có lớp kiểu `Applicative` ở cấp ngôn ngữ. TypeScript hoặc JavaScript thường triển khai mô hình tương tự qua **API của từng kiểu dữ liệu**. Để hiểu ý tưởng, xem một `Option` tối giản:

~~~typescript
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({ tag: "none" });

function ap<A, B>(
  wrappedFn: Option<(value: A) => B>,
  wrappedValue: Option<A>
): Option<B> {
  if (wrappedFn.tag === "none" ||
      wrappedValue.tag === "none") {
    return none<B>();
  }
  return some(wrappedFn.value(wrappedValue.value));
}

const result = ap(
  some((x: number) => x + 1),
  some(4)
);

console.log(result); // { tag: "some", value: 5 }
~~~

Ở đây, **`some(value)` đóng vai trò tương tự `pure` của `Maybe`**; `ap` tương tự `<*>`. Hai hàm cài đặt không thực hiện I/O và trả dữ liệu mới, phù hợp lối thiết kế với **hàm thuần** và **dữ liệu bất biến**.

Tuy nhiên, điều này **chưa tự tạo một lớp kiểu Applicative tổng quát trong TypeScript**. Mỗi ngữ cảnh cần thiết kế API, quy tắc kết hợp và kiểm tra luật tương ứng; `readonly` của TypeScript là kiểm tra kiểu, không tự đóng băng mọi đối tượng ở runtime.

Một bài học chuyển giao: khi thấy `of`, `unit`, `success`, `some` hoặc `pure` trong thư viện, hãy **kiểm tra kiểu đầu ra và hợp đồng kết hợp** thay vì suy luận chỉ từ tên hàm.

## 14. Tính thuần, tác dụng phụ và chi phí thực thi

Tên **`pure`** có thể khiến người mới hiểu nhầm là một công cụ kiểm tra hoặc ép mọi phép tính thành **pure function**. Thực tế:

- `pure` là **tên thao tác trong Applicative**; nó không phân tích một hàm để xem hàm đó có tác dụng phụ hay không.
- `pure` tạo một phép tính **không tự bổ sung hiệu ứng của ngữ cảnh**. Nhưng *giá trị được đưa vào* có thể là mô tả của một hành động hiệu ứng, chẳng hạn `IO ()`.
- Lời gọi một hàm thuần có thể **không kết thúc** hoặc có chi phí lớn. `pure` không bảo đảm tính kết thúc, độ phức tạp hay độ an toàn của dữ liệu.
- Khi dùng `pure` với cấu trúc lazy như `ZipList`, dữ liệu có thể được **sinh theo nhu cầu**; `pure` không nhất thiết vật chất hóa mọi giá trị.
- `pure` không tự bảo đảm các phép tính Applicative có thể **chạy song song**. Tính độc lập ở cấp cấu trúc, thứ tự hiệu ứng và khả năng song song hóa là những câu hỏi khác nhau.

Ví dụ về tính lười:

~~~haskell
take 3 (getZipList (pure 9 :: ZipList Int))
-- [9,9,9]
~~~

Không có chuyện cần lưu một danh sách vô hạn số `9` trong RAM trước khi `take` trả kết quả. Tuy nhiên, nếu người dùng cố yêu cầu **toàn bộ** một dãy vô hạn, phép tính sẽ không thể vật chất hóa hết danh sách trong thời gian hữu hạn.

Ví dụ về tính kết thúc:

~~~haskell
neverFinishes :: Maybe Integer
neverFinishes = pure (sum [1..])
~~~

Biểu thức có thể tạo cấu trúc ngoài `Just` theo đánh giá lười, nhưng nếu **cần giá trị tổng bên trong**, phép tính `sum [1..]` trên dãy vô hạn không kết thúc. `pure` không biến một phép tính không kết thúc thành kết quả hoàn chỉnh.

## 15. Các lỗi thường gặp

| Nhận định | Sửa lại cho đúng |
| --- | --- |
| "`pure` có nghĩa là hàm đưa vào đã được kiểm tra là thuần." | `pure` là thao tác của Applicative, không phải bộ kiểm định tác dụng phụ. |
| "`pure x` luôn tương đương `Just x`." | Chỉ đúng trong `Maybe`; `Either`, `[]`, `ZipList`, `IO` có quy tắc riêng. |
| "`pure Nothing` chính là `Nothing`." | Với ngữ cảnh ngoài `Maybe`, `pure Nothing` là `Just Nothing`, tức hai lớp ngữ cảnh. |
| "`pure [1,2] :: [[Int]]` sẽ ra `[1,2]`." | Kết quả là `[[1,2]]`: phần tử duy nhất là một danh sách. |
| "`pure (putStrLn \"X\")` lập tức in `X`." | `pure` đặt hành động vào một lớp `IO` khác; chỉ khi hành động bên trong được chạy mới in. |
| "`pure` của danh sách và `ZipList` giống nhau." | Danh sách thường dùng singleton; `ZipList` dùng dãy lặp để bảo đảm các luật. |
| "Có Applicative là có thể chạy mọi thứ song song." | Phải xét thứ tự và ý nghĩa hiệu ứng của ngữ cảnh cụ thể. |
| "Nếu `pure x` có kiểu `f a` thì mọi `f` đều hợp lệ." | `f` phải có triển khai Applicative tương ứng và đúng luật. |
| "Applicative và Monad chỉ khác cú pháp." | Monad cho phép chọn phép tính tiếp theo dựa trên giá trị vừa nhận. |
| "`pure` giải quyết mọi vấn đề về lỗi và trạng thái." | Kiểu ngữ cảnh và phép hợp thành quyết định cách xử lý lỗi, I/O và trạng thái. |

## 16. Bài tập thực hành có lời giải

### Bài 1. Dự đoán kết quả theo ngữ cảnh

Hãy tính:

~~~haskell
A. pure 8 :: Maybe Int
B. pure 8 :: [Int]
C. pure 8 :: Either String Int
D. pure Nothing :: Maybe (Maybe Int)
E. pure [2,4] :: [[Int]]
~~~

**Lời giải:**

~~~text
A. Just 8
B. [8]
C. Right 8
D. Just Nothing
E. [[2,4]]
~~~

Hai câu D và E kiểm tra khả năng phân biệt **giá trị được đưa vào** với **ngữ cảnh bên ngoài**.

### Bài 2. Xây dựng phép tính bằng `pure` và `<*>`

Cho:

~~~haskell
makePair :: Int -> String -> (Int, String)
makePair x label = (x, label)
~~~

Hãy tính:

~~~haskell
pure makePair <*> Just 3 <*> Just "red"
pure makePair <*> Just 3 <*> Nothing
~~~

**Lời giải:** biểu thức đầu có kết quả `Just (3,"red")`, biểu thức sau là `Nothing` (có thể chú thích kiểu `Maybe (Int, String)`). `pure makePair` tạo một hàm hai tham số trong `Maybe`, mỗi lần `<*>` cung cấp thêm một đối số.

### Bài 3. So sánh list và ZipList

~~~haskell
[(+1), (*2)] <*> [3,4]
getZipList (ZipList [(+1), (*2)] <*> ZipList [3,4])
take 3 (getZipList (pure 0 :: ZipList Int))
~~~

**Đáp án:** lần lượt là `[4,5,6,8]`, `[4,8]`, `[0,0,0]`. Phép áp dụng cho danh sách thường tạo các kết hợp; `ZipList` chỉ áp dụng theo vị trí, còn `pure` lặp giá trị đủ để không cắt ngắn phép zip.

### Bài 4. Phát hiện nhầm lẫn hai lớp hiệu ứng

Một người viết:

~~~haskell
action :: IO (IO ())
action = pure (putStrLn "Saved")
~~~

Họ kỳ vọng thực thi `action` sẽ in `"Saved"`. Nhận định này đúng không?

**Lời giải:** chưa đúng. Chạy `action` trả về **một hành động I/O khác**. Muốn in, phải thực thi hành động trong:

~~~haskell
main :: IO ()
main = do
  inner <- action
  inner
~~~

### Bài 5. Kiểm tra luật Homomorphism

Với `f = (*3)`, `x = 4`, ngữ cảnh `Maybe`, hãy đối chiếu:

~~~haskell
pure (*3) <*> pure 4 :: Maybe Int
pure ((*3) 4) :: Maybe Int
~~~

**Lời giải:** cả hai đều cho `Just 12`. Đây là **một trường hợp minh họa** cho luật Homomorphism; một vài ví dụ đúng chưa đủ chứng minh một triển khai Applicative bất kỳ luôn đúng luật.

### Bài 6. Chọn thao tác phù hợp

Hãy chọn `pure`, `fmap`, `<*>` hoặc `>>=` cho từng nhu cầu:

1. Có số `12`, muốn tạo `Maybe Int`.
2. Có `Maybe Int`, muốn tăng số bên trong thêm 1.
3. Có `Maybe (Int -> Int)` và `Maybe Int`, muốn áp dụng hàm.
4. Có một giá trị từ bước trước và phải dựa vào nó để **quyết định hành động I/O tiếp theo**.

**Đáp án:** (1) `pure`; (2) `fmap`; (3) `<*>`; (4) thường dùng `>>=` hoặc cú pháp `do` của Monad.

## 17. Tự kiểm tra khi dùng `pure` trong thiết kế

Khi bắt gặp `pure` trong mã FP, hãy tự trả lời:

1. **Ngữ cảnh là gì?** `Maybe`, `Either`, danh sách, `ZipList`, `IO`, hàm môi trường hay kiểu tự định nghĩa?
2. **Giá trị được đưa vào có kiểu gì?** Một số, một bản ghi, một constructor, một hàm hay một hành động nằm trong ngữ cảnh khác?
3. **`pure` tạo ra cấu trúc nào?** `Just`, `Right`, singleton, dãy lặp, hành động trả giá trị hay hàm hằng?
4. **Giá trị đã ở trong ngữ cảnh chưa?** Nếu có, gọi `pure` lần nữa có thể **tạo thêm một lớp** không mong muốn.
5. **Dùng với thao tác nào tiếp theo?** `fmap` cho hàm thường, `<*>` cho hàm trong ngữ cảnh, `liftA2` cho hàm hai tham số, `>>=` khi cần hợp thành các bước phụ thuộc.
6. **Các luật Applicative có được giữ không?** Đặc biệt là Identity và Homomorphism khi thiết kế một instance mới.
7. **Có hiệu ứng hay lỗi nào được hiểu sai không?** `pure` không thực thi I/O, không tự tích lũy lỗi và không chuyển tác vụ không kết thúc thành tác vụ kết thúc.

**`pure` là cầu nối từ giá trị thông thường sang một cách tính toán có ngữ cảnh.** Trong `Maybe` nó biểu diễn giá trị hiện diện; trong `Either` là thành công; trong danh sách là một khả năng; trong `ZipList` là giá trị được lặp; trong `IO` là hành động trả kết quả không tự tạo hiệu ứng. Nhờ kết hợp `pure` với `<*>` và tuân theo các luật Applicative, ta có thể đưa các hàm thuần vào các luồng xử lý có khả năng thất bại, nhiều kết quả hoặc nhập xuất mà vẫn giữ ranh giới và ý nghĩa của từng ngữ cảnh rõ ràng.
